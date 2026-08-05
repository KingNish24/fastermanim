"""Basic canvas for animations."""

from __future__ import annotations

from manim.utils.parameter_parsing import flatten_iterable_parameters

from ..mobject.mobject import _AnimationBuilder

__all__ = ["Scene"]

import copy
import datetime
import inspect
import os
import platform
import random
import threading
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from queue import Queue
from typing import TYPE_CHECKING, Any

import numpy as np

from manim import __version__
from manim.data_structures import MethodWithArgs
from manim.mobject.mobject import Mobject
from manim.scene.section import DefaultSectionType

from .. import config, logger
from ..animation.animation import Animation, Wait, prepare_animation
from ..camera.camera import Camera
from ..constants import DEFAULT_WAIT_TIME, ORIGIN
from ..renderer.cairo_renderer import CairoRenderer
from ..utils.exceptions import EndSceneEarlyException, RerunSceneException
from ..utils.family import extract_mobject_family_members
from ..utils.file_ops import open_media_file
from ..utils.iterables import list_difference_update, list_update
from ..utils.module_ops import scene_classes_from_file

if TYPE_CHECKING:
    from typing import Self, TypeAlias

    from manim.type_aliases import Point3D

    SceneInteractAction: TypeAlias = (
        MethodWithArgs | "SceneInteractContinue" | "SceneInteractRerun"
    )
    """The SceneInteractAction type alias is used for elements in the queue
    used by :meth:`.Scene.interact()`.

    The elements can be one of the following three:

    - a :class:`~.MethodWithArgs` object, which represents a :class:`Scene`
      method to be called along with its args and kwargs,
    - a :class:`~.SceneInteractContinue` object, indicating that the scene
      interaction is over and the scene will continue rendering after that, or
    - a :class:`~.SceneInteractRerun` object, indicating that the scene should
      render again.
    """


@dataclass
class SceneInteractContinue:
    """Object which, when encountered in :meth:`.Scene.interact`, triggers
    the end of the scene interaction, continuing with the rest of the
    animations, if any. This object can be queued in :attr:`.Scene.queue`
    for later use in :meth:`.Scene.interact`.

    Attributes
    ----------
    sender : str
        The name of the entity which issued the end of the scene interaction,
        such as ``"gui"`` or ``"keyboard"``.
    """

    __slots__ = ["sender"]

    sender: str


class SceneInteractRerun:
    """Object which, when encountered in :meth:`.Scene.interact`, triggers
    the rerun of the scene. This object can be queued in :attr:`.Scene.queue`
    for later use in :meth:`.Scene.interact`.

    Attributes
    ----------
    sender : str
        The name of the entity which issued the rerun of the scene, such as
        ``"gui"``, ``"keyboard"``, ``"play"`` or ``"file"``.
    kwargs : dict[str, Any]
        Additional keyword arguments when rerunning the scene. Currently,
        only ``"from_animation_number"`` is being used, which determines the
        animation from which to start rerunning the scene.
    """

    __slots__ = ["sender", "kwargs"]

    def __init__(self, sender: str, **kwargs: Any) -> None:
        self.sender = sender
        self.kwargs = kwargs


class RerunSceneHandler:
    """A class to handle rerunning a Scene after the input file is modified."""

    def __init__(self, queue: Queue[SceneInteractAction]) -> None:
        self.queue = queue

    def on_modified(self, event: Any) -> None:
        self.queue.put(SceneInteractRerun("file"))


class _PassthroughProgress:
    """Minimal tqdm-compatible wrapper used when progress bars are disabled."""

    def __init__(self, times: Iterable[float]) -> None:
        self._times = times

    def __iter__(self) -> Iterable[float]:
        return iter(self._times)

    def close(self) -> None:
        return None


_UNIFIED_TQDM: Any | None = None
_UNIFIED_TQDM_TOTAL_PRESET: int | None = None


class _UnifiedTqdmProgress:
    def __init__(self, times: Iterable[float], progress_bar: Any) -> None:
        self._times = iter(times)
        self._progress_bar = progress_bar

    def __iter__(self) -> _UnifiedTqdmProgress:
        return self

    def __next__(self) -> float:
        time = next(self._times)
        if self._progress_bar is not None:
            self._progress_bar.update(1)
        return time

    def close(self) -> None:
        return None


def _make_unified_tqdm_progress(
    times: Iterable[float],
    description: str,
    n_iterations: int | None,
) -> Any:
    from tqdm import tqdm

    global _UNIFIED_TQDM
    global _UNIFIED_TQDM_TOTAL_PRESET

    total = n_iterations
    if total is None and total != -1:
        try:
            total = len(times)
        except TypeError:
            total = None

    if total == -1:
        total = None

    if _UNIFIED_TQDM is None:
        _UNIFIED_TQDM = tqdm(
            total=(
                _UNIFIED_TQDM_TOTAL_PRESET
                if _UNIFIED_TQDM_TOTAL_PRESET is not None
                else total if total and total > 0 else 0
            ),
            desc="Rendering",
            leave=config["progress_bar"] == "leave",
            ascii=True if platform.system() == "Windows" else None,
            smoothing=0.05,
        )
    elif (
        _UNIFIED_TQDM_TOTAL_PRESET is None
        and total is not None
        and total > 0
    ):
        _UNIFIED_TQDM.total += total
    if total is not None and total > 0:
        _UNIFIED_TQDM.n = min(_UNIFIED_TQDM.n, _UNIFIED_TQDM.total)

    _UNIFIED_TQDM.refresh()

    return _UnifiedTqdmProgress(times, _UNIFIED_TQDM)


def _set_unified_tqdm_total(total_frames: int, description: str = "Rendering") -> None:
    global _UNIFIED_TQDM
    global _UNIFIED_TQDM_TOTAL_PRESET

    if _UNIFIED_TQDM is not None:
        _UNIFIED_TQDM.close()

    _UNIFIED_TQDM_TOTAL_PRESET = max(total_frames, 0)
    if config["progress_bar"] == "none":
        _UNIFIED_TQDM = None
        return

    from tqdm import tqdm

    _UNIFIED_TQDM = tqdm(
        total=_UNIFIED_TQDM_TOTAL_PRESET,
        desc="Rendering",
        leave=config["progress_bar"] == "leave",
        ascii=True if platform.system() == "Windows" else None,
        smoothing=0.05,
    )


def _close_unified_tqdm_progress() -> None:
    global _UNIFIED_TQDM
    global _UNIFIED_TQDM_TOTAL_PRESET
    if _UNIFIED_TQDM is not None:
        _UNIFIED_TQDM.close()
        _UNIFIED_TQDM = None
    _UNIFIED_TQDM_TOTAL_PRESET = None


class Scene:
    """A Scene is the canvas of your animation.

    The primary role of :class:`Scene` is to provide the user with tools to manage
    mobjects and animations.  Generally speaking, a manim script consists of a class
    that derives from :class:`Scene` whose :meth:`Scene.construct` method is overridden
    by the user's code.

    Mobjects are displayed on screen by calling :meth:`Scene.add` and removed from
    screen by calling :meth:`Scene.remove`.  All mobjects currently on screen are kept
    in :attr:`Scene.mobjects`.  Animations are played by calling :meth:`Scene.play`.

    A :class:`Scene` is rendered internally by calling :meth:`Scene.render`.  This in
    turn calls :meth:`Scene.setup`, :meth:`Scene.construct`, and
    :meth:`Scene.tear_down`, in that order.

    It is not recommended to override the ``__init__`` method in user Scenes.  For code
    that should be ran before a Scene is rendered, use :meth:`Scene.setup` instead.

    Examples
    --------
    Override the :meth:`Scene.construct` method with your code.

    .. code-block:: python

        class MyScene(Scene):
            def construct(self):
                self.play(Write(Text("Hello World!")))

    """

    def __init__(
        self,
        renderer: CairoRenderer | None = None,
        camera_class: type[Camera] = Camera,
        always_update_mobjects: bool = False,
        random_seed: int | None = None,
        skip_animations: bool = False,
    ) -> None:
        self.camera_class = camera_class
        self.always_update_mobjects = always_update_mobjects
        self.random_seed = random_seed if random_seed is not None else config.seed
        self.skip_animations = skip_animations

        self.animations: list[Animation] | None = None
        self.stop_condition: Callable[[], bool] | None = None
        self.moving_mobjects: list[Mobject] = []
        self.static_mobjects: list[Mobject] = []
        self.time_progression: Any = None
        self.duration: float = 0.0
        self.last_t = 0.0
        self.queue: Queue[SceneInteractAction] = Queue()
        self.skip_animation_preview = False
        self.camera_target = ORIGIN
        self.widgets: list[dict[str, Any]] = []
        self.dearpygui_imported = False
        self.updaters: list[Callable[[float], None]] = []
        self.key_to_function_map: dict[str, Callable[[], None]] = {}
        self.mouse_press_callbacks: list[Callable[[], None]] = []
        self.interactive_mode = False
        self._preprocess = False
        self._preprocess_total_frames = 0
        self._preprocess_has_unknown = False

        if renderer is None:
            self.renderer: CairoRenderer = CairoRenderer(
                camera_class=self.camera_class,
                skip_animations=self.skip_animations,
            )
        else:
            self.renderer = renderer
        self.renderer.init_scene(self)

        self.mobjects: list[Mobject] = []
        # TODO, remove need for foreground mobjects
        self.foreground_mobjects: list[Mobject] = []

        random.seed(self.random_seed)
        np.random.seed(self.random_seed)  # noqa: NPY002 (only way to set seed globally)

    @property
    def camera(self) -> Camera:
        return self.renderer.camera

    @property
    def time(self) -> float:
        """The time since the start of the scene."""
        return self.renderer.time

    def __deepcopy__(self, clone_from_id: dict[int, Any]) -> Scene:
        cls = self.__class__
        result = cls.__new__(cls)
        clone_from_id[id(self)] = result
        for k, v in self.__dict__.items():
            if k in ["renderer", "time_progression"]:
                continue
            if k == "camera_class":
                setattr(result, k, v)
            setattr(result, k, copy.deepcopy(v, clone_from_id))

        return result

    def render(self, preview: bool = False) -> bool:
        """
        Renders this Scene.

        Parameters
        ---------
        preview
            If true, opens scene in a file viewer.
        """
        self.setup()
        try:
            self.construct()
        except EndSceneEarlyException:
            pass
        except RerunSceneException:
            self.remove(*self.mobjects)
            self.renderer.num_plays = 0
            return True
        self.tear_down()
        # We have to reset these settings in case of multiple renders.
        self.renderer.scene_finished(self)

        # Show info only if animations are rendered or to get image
        if (
            self.renderer.num_plays
            or config["format"] == "png"
            or config["save_last_frame"]
        ):
            logger.info(
                f"Rendered {str(self)}\nPlayed {self.renderer.num_plays} animations",
            )

        # If preview open up the render after rendering.
        if preview:
            config["preview"] = True

        if config["preview"] or config["show_in_file_browser"]:
            open_media_file(self.renderer.file_writer)

        return False

    def setup(self) -> None:
        """
        This is meant to be implemented by any scenes which
        are commonly subclassed, and have some common setup
        involved before the construct method is called.
        """
        pass

    def tear_down(self) -> None:
        """
        This is meant to be implemented by any scenes which
        are commonly subclassed, and have some common method
        to be invoked before the scene ends.
        """
        pass

    def construct(self) -> None:
        """Add content to the Scene.

        From within :meth:`Scene.construct`, display mobjects on screen by calling
        :meth:`Scene.add` and remove them from screen by calling :meth:`Scene.remove`.
        All mobjects currently on screen are kept in :attr:`Scene.mobjects`.  Play
        animations by calling :meth:`Scene.play`.

        Notes
        -----
        Initialization code should go in :meth:`Scene.setup`.  Termination code should
        go in :meth:`Scene.tear_down`.

        Examples
        --------
        A typical manim script includes a class derived from :class:`Scene` with an
        overridden :meth:`Scene.construct` method:

        .. code-block:: python

            class MyScene(Scene):
                def construct(self):
                    self.play(Write(Text("Hello World!")))

        See Also
        --------
        :meth:`Scene.setup`
        :meth:`Scene.render`
        :meth:`Scene.tear_down`

        """
        pass  # To be implemented in subclasses

    def next_section(
        self,
        name: str = "unnamed",
        section_type: str = DefaultSectionType.NORMAL,
        skip_animations: bool = False,
    ) -> None:
        """Create separation here; the last section gets finished and a new one gets created.
        ``skip_animations`` skips the rendering of all animations in this section.
        Refer to :doc:`the documentation</tutorials/output_and_config>` on how to use sections.
        """
        self.renderer.file_writer.next_section(name, section_type, skip_animations)

    def __str__(self) -> str:
        return self.__class__.__name__

    def get_attrs(self, *keys: str) -> list[Any]:
        """
        Gets attributes of a scene given the attribute's identifier/name.

        Parameters
        ----------
        *keys
            Name(s) of the argument(s) to return the attribute of.

        Returns
        -------
        list
            List of attributes of the passed identifiers.
        """
        return [getattr(self, key) for key in keys]

    def update_mobjects(self, dt: float) -> None:
        """
        Begins updating all mobjects in the Scene.

        Parameters
        ----------
        dt
            Change in time between updates. Defaults (mostly) to 1/frames_per_second
        """
        for mobj in self.mobjects:
            mobj.update(dt)

    def update_meshes(self, dt: float) -> None:
        """Update meshes (no-op when using Cairo renderer)."""
        pass

    def update_self(self, dt: float) -> None:
        """Run all scene updater functions.

        Among all types of update functions (mobject updaters, mesh updaters,
        scene updaters), scene update functions are called last.

        Parameters
        ----------
        dt
            Scene time since last update.

        See Also
        --------
        :meth:`.Scene.add_updater`
        :meth:`.Scene.remove_updater`
        """
        for func in self.updaters:
            func(dt)

    def should_update_mobjects(self) -> bool:
        """
        Returns True if the mobjects of this scene should be updated.

        In particular, this checks whether

        - the :attr:`always_update_mobjects` attribute of :class:`.Scene`
          is set to ``True``,
        - the :class:`.Scene` itself has time-based updaters attached,
        - any mobject in this :class:`.Scene` has time-based updaters attached.

        This is only called when a single Wait animation is played.
        """
        assert self.animations is not None
        wait_animation = self.animations[0]
        assert isinstance(wait_animation, Wait)
        if wait_animation.is_static_wait is None:
            should_update = (
                self.always_update_mobjects
                or self.updaters
                or wait_animation.stop_condition is not None
                or any(
                    mob.has_time_based_updater()
                    for mob in self.get_mobject_family_members()
                )
            )
            wait_animation.is_static_wait = not should_update
        return not wait_animation.is_static_wait

    def get_top_level_mobjects(self) -> list[Mobject]:
        """
        Returns all mobjects which are not submobjects.

        Returns
        -------
        list
            List of top level mobjects.
        """
        # Return only those which are not in the family
        # of another mobject from the scene
        families = [m.get_family() for m in self.mobjects]

        def is_top_level(mobject: Mobject) -> bool:
            num_families = sum((mobject in family) for family in families)
            return num_families == 1

        return list(filter(is_top_level, self.mobjects))

    def get_mobject_family_members(self) -> list[Mobject]:
        """
        Returns list of family-members of all mobjects in scene.
        If a Circle() and a VGroup(Rectangle(),Triangle()) were added,
        it returns not only the Circle(), Rectangle() and Triangle(), but
        also the VGroup() object.

        Returns
        -------
        list
            List of mobject family members.
        """
        return extract_mobject_family_members(
            self.mobjects,
            use_z_index=self.renderer.camera.use_z_index,
        )

    def add(self, *mobjects: Mobject) -> Self:
        """
        Mobjects will be displayed, from background to
        foreground in the order with which they are added.

        Parameters
        ---------
        *mobjects
            Mobjects to add.

        Returns
        -------
        Scene
            The same scene after adding the Mobjects in.

        """
        new_and_foreground_mobjects: list[Mobject] = [
            *mobjects,
            *self.foreground_mobjects,
        ]
        self.restructure_mobjects(to_remove=new_and_foreground_mobjects)
        self.mobjects += new_and_foreground_mobjects
        if self.moving_mobjects:
            self.restructure_mobjects(
                to_remove=new_and_foreground_mobjects,
                mobject_list_name="moving_mobjects",
            )
            self.moving_mobjects += new_and_foreground_mobjects
        return self

    def add_mobjects_from_animations(self, animations: list[Animation]) -> None:
        curr_mobjects = self.get_mobject_family_members()
        for animation in animations:
            if animation.is_introducer():
                continue
            # Anything animated that's not already in the
            # scene gets added to the scene
            mob = animation.mobject
            if mob is not None and mob not in curr_mobjects:
                self.add(mob)
                curr_mobjects += mob.get_family()  # type: ignore[arg-type]

    def remove(self, *mobjects: Mobject) -> Self:
        """
        Removes mobjects in the passed list of mobjects
        from the scene and the foreground, by removing them
        from "mobjects" and "foreground_mobjects"

        Parameters
        ----------
        *mobjects
            The mobjects to remove.
        """
        for list_name in "mobjects", "foreground_mobjects":
            self.restructure_mobjects(mobjects, list_name, False)
        return self

    def replace(self, old_mobject: Mobject, new_mobject: Mobject) -> None:
        """Replace one mobject in the scene with another, preserving draw order.

        If ``old_mobject`` is a submobject of some other Mobject (e.g. a
        :class:`.Group`), the new_mobject will replace it inside the group,
        without otherwise changing the parent mobject.

        Parameters
        ----------
        old_mobject
            The mobject to be replaced. Must be present in the scene.
        new_mobject
            A mobject which must not already be in the scene.

        """
        if old_mobject is None or new_mobject is None:
            raise ValueError("Specified mobjects cannot be None")

        def replace_in_list(
            mobj_list: list[Mobject], old_m: Mobject, new_m: Mobject
        ) -> bool:
            # Avoid duplicate references to the same object in self.mobjects
            if new_m in mobj_list:
                if old_m is new_m:
                    # In this case, one could say that the old Mobject was already found.
                    # No replacement is needed, since old_m is new_m, so no action is required.
                    # This might be unexpected, so raise a warning.
                    logger.warning(
                        f"Attempted to replace {type(old_m).__name__} "
                        "with itself in Scene.mobjects."
                    )
                    return True
                mobj_list.remove(new_m)

            # We use breadth-first search because some Mobjects get very deep and
            # we expect top-level elements to be the most common targets for replace.
            for i in range(0, len(mobj_list)):
                # Is this the old mobject?
                if mobj_list[i] == old_m:
                    # If so, write the new object to the same spot and stop looking.
                    mobj_list[i] = new_m
                    return True
            # Now check all the children of all these mobs.
            for mob in mobj_list:  # noqa: SIM110
                if replace_in_list(mob.submobjects, old_m, new_m):
                    # If we found it in a submobject, stop looking.
                    return True
            # If we did not find the mobject in the mobject list or any submobjects,
            # (or the list was empty), indicate we did not make the replacement.
            return False

        # Make use of short-circuiting conditionals to check mobjects and then
        # foreground_mobjects
        replaced = replace_in_list(
            self.mobjects, old_mobject, new_mobject
        ) or replace_in_list(self.foreground_mobjects, old_mobject, new_mobject)

        if not replaced:
            raise ValueError(f"Could not find {old_mobject} in scene")

    def add_updater(self, func: Callable[[float], None]) -> None:
        """Add an update function to the scene.

        The scene updater functions are run every frame,
        and they are the last type of updaters to run.

        .. WARNING::

            When using the Cairo renderer, scene updaters that
            modify mobjects are not detected in the same way
            that mobject updaters are. To be more concrete,
            a mobject only modified via a scene updater will
            not necessarily be added to the list of *moving
            mobjects* and thus might not be updated every frame.

            TL;DR: Use mobject updaters to update mobjects.

        Parameters
        ----------
        func
            The updater function. It takes a float, which is the
            time difference since the last update (usually equal
            to the frame rate).

        See also
        --------
        :meth:`.Scene.remove_updater`
        :meth:`.Scene.update_self`
        """
        self.updaters.append(func)

    def remove_updater(self, func: Callable[[float], None]) -> None:
        """Remove an update function from the scene.

        Parameters
        ----------
        func
            The updater function to be removed.

        See also
        --------
        :meth:`.Scene.add_updater`
        :meth:`.Scene.update_self`
        """
        self.updaters = [f for f in self.updaters if f is not func]

    def restructure_mobjects(
        self,
        to_remove: Sequence[Mobject],
        mobject_list_name: str = "mobjects",
        extract_families: bool = True,
    ) -> Scene:
        """
        tl:wr
            If your scene has a Group(), and you removed a mobject from the Group,
            this dissolves the group and puts the rest of the mobjects directly
            in self.mobjects or self.foreground_mobjects.

        In cases where the scene contains a group, e.g. Group(m1, m2, m3), but one
        of its submobjects is removed, e.g. scene.remove(m1), the list of mobjects
        will be edited to contain other submobjects, but not m1, e.g. it will now
        insert m2 and m3 to where the group once was.

        Parameters
        ----------
        to_remove
            The Mobject to remove.

        mobject_list_name
            The list of mobjects ("mobjects", "foreground_mobjects" etc) to remove from.

        extract_families
            Whether the mobject's families should be recursively extracted.

        Returns
        -------
        Scene
            The Scene mobject with restructured Mobjects.
        """
        if extract_families:
            to_remove = extract_mobject_family_members(
                to_remove,
                use_z_index=self.renderer.camera.use_z_index,
            )
        _list = getattr(self, mobject_list_name)
        new_list = self.get_restructured_mobject_list(_list, to_remove)
        setattr(self, mobject_list_name, new_list)
        return self

    def get_restructured_mobject_list(
        self, mobjects: Iterable[Mobject], to_remove: Iterable[Mobject]
    ) -> list[Mobject]:
        """
        Given a list of mobjects and a list of mobjects to be removed, this
        filters out the removable mobjects from the list of mobjects.

        Parameters
        ----------

        mobjects
            The Mobjects to check.

        to_remove
            The list of mobjects to remove.

        Returns
        -------
        list
            The list of mobjects with the mobjects to remove removed.
        """
        new_mobjects: list[Mobject] = []

        def add_safe_mobjects_from_list(
            list_to_examine: Iterable[Mobject], set_to_remove: set[Mobject]
        ) -> None:
            for mob in list_to_examine:
                if mob in set_to_remove:
                    continue
                intersect = set_to_remove.intersection(mob.get_family())
                if intersect:
                    add_safe_mobjects_from_list(mob.submobjects, intersect)
                else:
                    new_mobjects.append(mob)

        add_safe_mobjects_from_list(mobjects, set(to_remove))
        return new_mobjects

    # TODO, remove this, and calls to this
    def add_foreground_mobjects(self, *mobjects: Mobject) -> Scene:
        """
        Adds mobjects to the foreground, and internally to the list
        foreground_mobjects, and mobjects.

        Parameters
        ----------
        *mobjects
            The Mobjects to add to the foreground.

        Returns
        ------
        Scene
            The Scene, with the foreground mobjects added.
        """
        self.foreground_mobjects = list_update(self.foreground_mobjects, mobjects)
        self.add(*mobjects)
        return self

    def add_foreground_mobject(self, mobject: Mobject) -> Scene:
        """
        Adds a single mobject to the foreground, and internally to the list
        foreground_mobjects, and mobjects.

        Parameters
        ----------
        mobject
            The Mobject to add to the foreground.

        Returns
        ------
        Scene
            The Scene, with the foreground mobject added.
        """
        return self.add_foreground_mobjects(mobject)

    def remove_foreground_mobjects(self, *to_remove: Mobject) -> Scene:
        """
        Removes mobjects from the foreground, and internally from the list
        foreground_mobjects.

        Parameters
        ----------
        *to_remove
            The mobject(s) to remove from the foreground.

        Returns
        ------
        Scene
            The Scene, with the foreground mobjects removed.
        """
        self.restructure_mobjects(to_remove, "foreground_mobjects")
        return self

    def remove_foreground_mobject(self, mobject: Mobject) -> Scene:
        """
        Removes a single mobject from the foreground, and internally from the list
        foreground_mobjects.

        Parameters
        ----------
        mobject
            The mobject to remove from the foreground.

        Returns
        ------
        Scene
            The Scene, with the foreground mobject removed.
        """
        return self.remove_foreground_mobjects(mobject)

    def bring_to_front(self, *mobjects: Mobject) -> Scene:
        """
        Adds the passed mobjects to the scene again,
        pushing them to he front of the scene.

        Parameters
        ----------
        *mobjects
            The mobject(s) to bring to the front of the scene.

        Returns
        ------
        Scene
            The Scene, with the mobjects brought to the front
            of the scene.
        """
        self.add(*mobjects)
        return self

    def bring_to_back(self, *mobjects: Mobject) -> Scene:
        """
        Removes the mobject from the scene and
        adds them to the back of the scene.

        Parameters
        ----------
        *mobjects
            The mobject(s) to push to the back of the scene.

        Returns
        ------
        Scene
            The Scene, with the mobjects pushed to the back
            of the scene.
        """
        self.remove(*mobjects)
        self.mobjects = list(mobjects) + self.mobjects
        return self

    def clear(self) -> Self:
        """
        Removes all mobjects present in self.mobjects
        and self.foreground_mobjects from the scene.

        Returns
        ------
        Scene
            The Scene, with all of its mobjects in
            self.mobjects and self.foreground_mobjects
            removed.
        """
        self.mobjects = []
        self.foreground_mobjects = []
        return self

    def get_moving_mobjects(self, *animations: Animation) -> list[Mobject]:
        """
        Gets all moving mobjects in the passed animation(s).

        Parameters
        ----------
        *animations
            The animations to check for moving mobjects.

        Returns
        ------
        list
            The list of mobjects that could be moving in
            the Animation(s)
        """
        # Go through mobjects from start to end, and
        # as soon as there's one that needs updating of
        # some kind per frame, return the list from that
        # point forward.
        animation_mobjects = {anim.mobject for anim in animations}
        fg_set = set(self.foreground_mobjects)
        mobjects = self.get_mobject_family_members()
        for i, mob in enumerate(mobjects):
            update_possibilities = [
                mob in animation_mobjects,
                len(mob.get_family_updaters()) > 0,
                mob in fg_set,
            ]
            if any(update_possibilities):
                return mobjects[i:]
        return []

    def get_moving_and_static_mobjects(
        self, animations: Iterable[Animation]
    ) -> tuple[list[Mobject], list[Mobject]]:
        all_mobjects = list_update(self.mobjects, self.foreground_mobjects)
        all_mobject_families = extract_mobject_family_members(
            all_mobjects,
            use_z_index=self.renderer.camera.use_z_index,
            only_those_with_points=True,
        )
        moving_mobjects = self.get_moving_mobjects(*animations)
        all_moving_mobject_families = extract_mobject_family_members(
            moving_mobjects,
            use_z_index=self.renderer.camera.use_z_index,
        )
        static_mobjects = list_difference_update(
            all_mobject_families,
            all_moving_mobject_families,
        )
        return all_moving_mobject_families, static_mobjects

    def compile_animations(
        self,
        *args: Animation | Mobject | _AnimationBuilder,
        **kwargs: Any,
    ) -> list[Animation]:
        """
        Creates _MethodAnimations from any _AnimationBuilders and updates animation
        kwargs with kwargs passed to play().

        Parameters
        ----------
        *args
            Animations to be played.
        **kwargs
            Configuration for the call to play().

        Returns
        -------
        Tuple[:class:`Animation`]
            Animations to be played.
        """
        animations = []
        arg_anims = flatten_iterable_parameters(args)
        # Allow passing a generator to self.play instead of comma separated arguments
        for arg in arg_anims:
            try:
                animations.append(prepare_animation(arg))  # type: ignore[arg-type]
            except TypeError as e:
                if inspect.ismethod(arg):
                    raise TypeError(
                        "Passing Mobject methods to Scene.play is no longer"
                        " supported. Use Mobject.animate instead.",
                    ) from e
                else:
                    raise TypeError(
                        f"Unexpected argument {arg} passed to Scene.play().",
                    ) from e

        for animation in animations:
            for k, v in kwargs.items():
                setattr(animation, k, v)

        return animations

    def _get_animation_time_progression(
        self, animations: list[Animation], duration: float
    ) -> Any:
        """
        You will hardly use this when making your own animations.
        This method is for Manim's internal use.

        Uses :func:`~.get_time_progression` to obtain a
        CommandLine ProgressBar whose ``fill_time`` is
        dependent on the qualities of the passed Animation,

        Parameters
        ----------
        animations
            The list of animations to get
            the time progression for.

        duration
            duration of wait time

        Returns
        -------
        time_progression
            The CommandLine Progress Bar.
        """
        if len(animations) == 1 and isinstance(animations[0], Wait):
            stop_condition = animations[0].stop_condition
            if stop_condition is not None:
                time_progression = self.get_time_progression(
                    duration,
                    f"Waiting for {stop_condition.__name__}",
                    n_iterations=-1,  # So it doesn't show % progress
                    override_skip_animations=True,
                )
            else:
                time_progression = self.get_time_progression(
                    duration,
                    f"Waiting {self.renderer.num_plays}",
                )
        else:
            time_progression = self.get_time_progression(
                duration,
                "".join(
                    [
                        f"Animation {self.renderer.num_plays}: ",
                        str(animations[0]),
                        (", etc." if len(animations) > 1 else ""),
                    ],
                ),
            )
        return time_progression

    def get_time_progression(
        self,
        run_time: float,
        description: str,
        n_iterations: int | None = None,
        override_skip_animations: bool = False,
    ) -> Any:
        """
        You will hardly use this when making your own animations.
        This method is for Manim's internal use.

        Returns a CommandLine ProgressBar whose ``fill_time``
        is dependent on the ``run_time`` of an animation,
        the iterations to perform in that animation
        and a bool saying whether or not to consider
        the skipped animations.

        Parameters
        ----------
        run_time
            The ``run_time`` of the animation.

        n_iterations
            The number of iterations in the animation.

        override_skip_animations
            Whether or not to show skipped animations in the progress bar.

        Returns
        -------
        time_progression
            The CommandLine Progress Bar.
        """
        if self.renderer.skip_animations and not override_skip_animations:
            times: Iterable[float] = [run_time]
        else:
            step = 1 / config["frame_rate"]
            times = np.arange(0, run_time, step)
        if config["progress_bar"] == "none":
            return _PassthroughProgress(times)

        if config["faster"] or config["preprocess"]:
            return _make_unified_tqdm_progress(
                times,
                description,
                n_iterations=n_iterations,
            )

        from tqdm import tqdm

        return tqdm(
            times,
            desc=description,
            total=n_iterations,
            leave=config["progress_bar"] == "leave",
            ascii=True if platform.system() == "Windows" else None,
            smoothing=0.05,
        )

    @classmethod
    def validate_run_time(
        cls,
        run_time: float,
        method: Callable[[Any], Any],
        parameter_name: str = "run_time",
    ) -> float:
        method_name = f"{cls.__name__}.{method.__name__}()"
        if run_time <= 0:
            raise ValueError(
                f"{method_name} has a {parameter_name} of "
                f"{run_time:g} <= 0 seconds which Manim cannot render. "
                f"The {parameter_name} must be a positive number."
            )

        # config.frame_rate holds the number of frames per second
        fps = config.frame_rate
        seconds_per_frame = 1 / fps
        if run_time < seconds_per_frame:
            logger.warning(
                f"The original {parameter_name} of {method_name}, "
                f"{run_time:g} seconds, is too short for the current frame "
                f"rate of {fps:g} FPS. Rendering with the shortest possible "
                f"{parameter_name} of {seconds_per_frame:g} seconds instead."
            )
            run_time = seconds_per_frame

        return run_time

    def get_run_time(self, animations: list[Animation]) -> float:
        """
        Gets the total run time for a list of animations.

        Parameters
        ----------
        animations
            A list of the animations whose total
            ``run_time`` is to be calculated.

        Returns
        -------
        float
            The total ``run_time`` of all of the animations in the list.
        """
        run_time = max(animation.run_time for animation in animations)
        run_time = self.validate_run_time(run_time, self.play, "total run_time")
        return run_time

    def _estimate_time_progression_length(
        self,
        run_time: float,
        n_iterations: int | None,
        override_skip_animations: bool = False,
        include_waits: bool = True,
    ) -> int | None:
        if self.renderer.skip_animations and not override_skip_animations:
            return 1
        if not include_waits and n_iterations is None:
            return 0
        if n_iterations == -1:
            return None
        if n_iterations is not None:
            return n_iterations
        return len(np.arange(0, run_time, 1 / config["frame_rate"]))

    def preprocess(self) -> int:
        """Run construct to estimate frame count before real rendering."""
        from manim.mobject.text.tex_mobject import (
            clear_preprocess_tex_jobs,
            set_preprocess_mode,
        )

        self._preprocess = True
        self._preprocess_total_frames = 0
        self._preprocess_has_unknown = False
        self.renderer.time = 0.0
        clear_preprocess_tex_jobs()
        set_preprocess_mode(True)
        try:
            rerun = True
            while rerun:
                rerun = False
                try:
                    self.setup()
                    self.construct()
                except EndSceneEarlyException:
                    pass
                except RerunSceneException:
                    self.remove(*self.mobjects)
                    self.animations = None
                    rerun = True
            self.tear_down()
            self._preprocess_assets()
        finally:
            set_preprocess_mode(False)
            self._preprocess = False
        if self._preprocess_has_unknown:
            return -1
        return self._preprocess_total_frames

    def _preprocess_assets(self) -> None:
        """Warm up preprocess-heavy assets (TeX/SVG/audio) in advance."""
        if self.renderer.file_writer is None:
            return

        from manim.mobject.svg.svg_mobject import SVGMobject
        from manim.mobject.text.tex_mobject import (
            SingleStringMathTex,
            _preprocess_placeholder_svg_file,
            drain_preprocess_tex_jobs,
        )
        from manim.utils.tex_file_writing import delete_nonsvg_files, tex_to_svg_file

        all_mobjects = extract_mobject_family_members(
            list_update(self.mobjects, self.foreground_mobjects),
            use_z_index=self.renderer.camera.use_z_index,
            only_those_with_points=False,
        )
        max_workers = min(8, max(1, os.cpu_count() or 1))
        tex_jobs: dict[Path, tuple[str, str | None, object]] = dict(
            drain_preprocess_tex_jobs()
        )
        svg_jobs: set[Path] = set()
        placeholder_svg_path = _preprocess_placeholder_svg_file()
        has_audio = bool(self.renderer.file_writer.sound_file_paths)
        path_jobs: list[Any] = []

        for mob in all_mobjects:
            if isinstance(mob, SingleStringMathTex):
                tex_file = mob.file_name
                if (
                    tex_file is not None
                    and Path(tex_file) != placeholder_svg_path
                    and Path(tex_file).suffix.lower() == ".svg"
                ):
                    tex_jobs[tex_file] = (
                        mob.tex_string,
                        mob.tex_environment,
                        mob.tex_template,
                    )
            file_name = getattr(mob, "file_name", None)
            if (
                file_name is not None
                and Path(file_name) != placeholder_svg_path
                and Path(file_name).suffix.lower() == ".svg"
            ):
                svg_jobs.add(Path(file_name))

        tasks = [
            (tex_to_svg_file, (tex_string, environment, template))
            for tex_file, (tex_string, environment, template) in tex_jobs.items()
        ] + [
            (SVGMobject, (svg_path,))
            for svg_path in svg_jobs
        ]
        tasks.extend((path_preprocessor, ()) for path_preprocessor in path_jobs)
        if has_audio:
            tasks.append((self.renderer.file_writer.warmup_sound_cache, ()))

        if not tasks:
            return

        import asyncio

        async def run_preprocess_jobs() -> None:
            semaphore = asyncio.Semaphore(max_workers)

            async def run_task(fn: Any, args: tuple[Any, ...]) -> None:
                async with semaphore:
                    if fn is tex_to_svg_file:
                        await asyncio.to_thread(fn, *args, clean_up=False)
                    else:
                        await asyncio.to_thread(fn, *args)

            await asyncio.gather(
                *[
                    run_task(fn, args)
                    for fn, args in tasks
                ]
            )

        print(f"Preprocessing {len(tasks)} assets with {max_workers} workers...")
        asyncio.run(run_preprocess_jobs())

        if not config["no_latex_cleanup"]:
            delete_nonsvg_files()

    def play(
        self,
        *args: Animation | Mobject | _AnimationBuilder,
        subcaption: str | None = None,
        subcaption_duration: float | None = None,
        subcaption_offset: float = 0,
        **kwargs: Any,
    ) -> None:
        r"""Plays an animation in this scene.

        Parameters
        ----------

        args
            Animations to be played.
        subcaption
            The content of the external subcaption that should
            be added during the animation.
        subcaption_duration
            The duration for which the specified subcaption is
            added. If ``None`` (the default), the run time of the
            animation is taken.
        subcaption_offset
            An offset (in seconds) for the start time of the
            added subcaption.
        kwargs
            All other keywords are passed to the renderer.

        """
        if self._preprocess:
            flat_args = flatten_iterable_parameters(args)
            if (
                len(flat_args) == 1
                and isinstance(flat_args[0], Wait)
            ):
                self.renderer.time += flat_args[0].run_time
                return

            self.compile_animation_data(*args, **kwargs)

            estimate = self._estimate_time_progression_length(
                self.duration,
                n_iterations=None,
                override_skip_animations=True,
                include_waits=True,
            )
            if estimate is not None and estimate > 0:
                self._preprocess_total_frames += estimate
            elif estimate is None:
                self._preprocess_has_unknown = True

            self.renderer.time += self.duration
            return

        start_time = self.time
        self.renderer.play(self, *args, **kwargs)
        run_time = self.time - start_time
        if subcaption:
            if subcaption_duration is None:
                subcaption_duration = run_time
            # The start of the subcaption needs to be offset by the
            # run_time of the animation because it is added after
            # the animation has already been played (and Scene.time
            # has already been updated).
            self.add_subcaption(
                content=subcaption,
                duration=subcaption_duration,
                offset=-run_time + subcaption_offset,
            )

    def wait(
        self,
        duration: float = DEFAULT_WAIT_TIME,
        stop_condition: Callable[[], bool] | None = None,
        frozen_frame: bool = True,
    ) -> None:
        """Plays a "no operation" animation.

        Parameters
        ----------
        duration
            The run time of the animation.
        stop_condition
            A function without positional arguments that is evaluated every time
            a frame is rendered. The animation only stops when the return value
            of the function is truthy, or when the time specified in ``duration``
            passes.
        frozen_frame
            If True, updater functions are not evaluated, and the animation outputs
            a frozen frame. If False, updater functions are called and frames
            are rendered as usual. If None (the default), the scene tries to
            determine whether or not the frame is frozen on its own.

        See also
        --------
        :class:`.Wait`, :meth:`.should_mobjects_update`
        """
        duration = self.validate_run_time(duration, self.wait, "duration")
        self.play(
            Wait(
                run_time=duration,
                stop_condition=stop_condition,
                frozen_frame=frozen_frame,
            )
        )

    def pause(self, duration: float = DEFAULT_WAIT_TIME) -> None:
        """Pauses the scene (i.e., displays a frozen frame).

        This is an alias for :meth:`.wait` with ``frozen_frame``
        set to ``True``.

        Parameters
        ----------
        duration
            The duration of the pause.

        See also
        --------
        :meth:`.wait`, :class:`.Wait`
        """
        duration = self.validate_run_time(duration, self.pause, "duration")
        self.wait(duration=duration, frozen_frame=True)

    def wait_until(
        self, stop_condition: Callable[[], bool], max_time: float = 60
    ) -> None:
        """Wait until a condition is satisfied, up to a given maximum duration.

        Parameters
        ----------
        stop_condition
            A function with no arguments that determines whether or not the
            scene should keep waiting.
        max_time
            The maximum wait time in seconds.
        """
        max_time = self.validate_run_time(max_time, self.wait_until, "max_time")
        self.wait(max_time, stop_condition=stop_condition)

    def compile_animation_data(
        self,
        *animations: Animation | Mobject | _AnimationBuilder,
        **play_kwargs: Any,
    ) -> Self | None:
        """Given a list of animations, compile the corresponding
        static and moving mobjects, and gather the animation durations.

        This also begins the animations.

        Parameters
        ----------
        animations
            Animation or mobject with mobject method and params
        play_kwargs
            Named parameters affecting what was passed in ``animations``,
            e.g. ``run_time``, ``lag_ratio`` and so on.

        Returns
        -------
        self, None
            None if there is nothing to play, or self otherwise.
        """
        # NOTE TODO : returns statement of this method are wrong. It should return nothing, as it makes a little sense to get any information from this method.
        # The return are kept to keep webgl renderer from breaking.
        if len(animations) == 0:
            raise ValueError("Called Scene.play with no animations")

        self.animations = self.compile_animations(*animations, **play_kwargs)
        self.add_mobjects_from_animations(self.animations)

        self.last_t = 0
        self.stop_condition = None
        self.moving_mobjects = []
        self.static_mobjects = []

        self.duration = self.get_run_time(self.animations)
        if len(self.animations) == 1 and isinstance(self.animations[0], Wait):
            if self.should_update_mobjects():
                self.update_mobjects(dt=0)  # Any problems with this?
                self.stop_condition = self.animations[0].stop_condition
            else:
                # Static image logic when the wait is static is done by the renderer, not here.
                self.animations[0].is_static_wait = True
                return None

        return self

    def begin_animations(self) -> None:
        """Start the animations of the scene."""
        assert self.animations is not None
        for animation in self.animations:
            animation._setup_scene(self)
            animation.begin()

        # Paint all non-moving objects onto the screen, so they don't
        # have to be rendered every frame
        (
            self.moving_mobjects,
            self.static_mobjects,
        ) = self.get_moving_and_static_mobjects(self.animations)

    def is_current_animation_frozen_frame(self) -> bool:
        """Returns whether the current animation produces a static frame (generally a Wait)."""
        assert self.animations is not None
        return (
            isinstance(self.animations[0], Wait)
            and len(self.animations) == 1
            and self.animations[0].is_static_wait
        )

    def play_internal(self, skip_rendering: bool = False) -> None:
        """
        This method is used to prep the animations for rendering,
        apply the arguments and parameters required to them,
        render them, and write them to the video file.

        Parameters
        ----------
        skip_rendering
            Whether the rendering should be skipped, by default False
        """
        assert self.animations is not None
        self.time_progression = self._get_animation_time_progression(
            self.animations,
            self.duration,
        )
        self._first_frame = True
        for t in self.time_progression:
            self.update_to_time(t, skip_begin_interpolate=self._first_frame)
            self._first_frame = False
            if not skip_rendering and not self.skip_animation_preview:
                self.renderer.render(self, t, self.moving_mobjects)
            if self.stop_condition is not None and self.stop_condition():
                self.time_progression.close()
                break

        for animation in self.animations:
            animation.finish()
            animation.clean_up_from_scene(self)
        if not self.renderer.skip_animations:
            self.update_mobjects(0)
        self.renderer.static_image = None  # type: ignore[union-attr]
        # Closing the progress bar at the end of the play.
        self.time_progression.close()

    def check_interactive_embed_is_valid(self) -> bool:
        """Whether interactive embedding is available (always False; OpenGL was removed)."""
        return False

    def interactive_embed(self) -> None:
        """Like embed(), but allows for screen interaction."""
        raise RuntimeError(
            "The OpenGL renderer has been removed. Interactive embedding is no longer "
            "supported."
        )

    def interact(self, shell: Any, keyboard_thread: threading.Thread) -> None:
        raise RuntimeError(
            "The OpenGL renderer has been removed. Scene interaction is no longer "
            "supported."
        )

    def embed(self) -> None:
        raise RuntimeError(
            "The OpenGL renderer has been removed. embed() is no longer supported."
        )

    def _configure_pygui(self, update: bool = True) -> None:
        try:
            import dearpygui.dearpygui as dpg
        except ImportError:
            raise RuntimeError("Attempted to use DearPyGUI when it isn't imported.")
        if not self.dearpygui_imported:
            dpg.create_context()
            self.dearpygui_imported = True
        window = getattr(self, "_dpg_window", None)
        if window is None:
            window = dpg.generate_uuid()
            self._dpg_window = window
        if update:
            dpg.delete_item(window)
        else:
            dpg.create_viewport()
            dpg.setup_dearpygui()
            dpg.show_viewport()

        dpg.set_viewport_title(title=f"Manim Community v{__version__}")
        dpg.set_viewport_width(1015)
        dpg.set_viewport_height(540)

        def rerun_callback(sender: Any, data: Any) -> None:
            self.queue.put(SceneInteractRerun("gui"))

        def continue_callback(sender: Any, data: Any) -> None:
            self.queue.put(SceneInteractContinue("gui"))

        def scene_selection_callback(sender: Any, data: Any) -> None:
            config["scene_names"] = (dpg.get_value(sender),)
            self.queue.put(SceneInteractRerun("gui"))

        scene_classes = scene_classes_from_file(
            Path(config["input_file"]), full_list=True
        )  # type: ignore[call-overload]
        scene_names = [scene_class.__name__ for scene_class in scene_classes]

        with dpg.window(
            id=window,
            label="Manim GUI",
            pos=[config["gui_location"][0], config["gui_location"][1]],
            width=1000,
            height=500,
        ):
            dpg.set_global_font_scale(2)
            dpg.add_button(label="Rerun", callback=rerun_callback)
            dpg.add_button(label="Continue", callback=continue_callback)
            dpg.add_combo(
                label="Selected scene",
                items=scene_names,
                callback=scene_selection_callback,
                default_value=config["scene_names"][0],
            )
            dpg.add_separator()
            if len(self.widgets) != 0:
                with dpg.collapsing_header(
                    label=f"{config['scene_names'][0]} widgets",
                    default_open=True,
                ):
                    for widget_config in self.widgets:
                        widget_config_copy = widget_config.copy()
                        name = widget_config_copy["name"]
                        widget = widget_config_copy["widget"]
                        if widget != "separator":
                            del widget_config_copy["name"]
                            del widget_config_copy["widget"]
                            getattr(dpg, f"add_{widget}")(
                                label=name, **widget_config_copy
                            )
                        else:
                            dpg.add_separator()

        if not update:
            dpg.start_dearpygui()

    def update_to_time(self, t: float, *, skip_begin_interpolate: bool = False) -> None:
        dt = t - self.last_t
        self.last_t = t
        assert self.animations is not None
        for animation in self.animations:
            animation.update_mobjects(dt)
            if (
                skip_begin_interpolate
                and getattr(animation, "_begin_interpolated", False)
            ):
                # begin() already interpolated this animation to t=0 (see
                # Animation.begin); the first frame would recompute the exact
                # same state, so skip the duplicate.
                continue
            alpha = t / animation.run_time
            animation.interpolate(alpha)
        self.update_mobjects(dt)
        self.update_self(dt)

    def add_subcaption(
        self, content: str, duration: float = 1, offset: float = 0
    ) -> None:
        r"""Adds an entry in the corresponding subcaption file
        at the current time stamp.

        The current time stamp is obtained from ``Scene.time``.

        Parameters
        ----------

        content
            The subcaption content.
        duration
            The duration (in seconds) for which the subcaption is shown.
        offset
            This offset (in seconds) is added to the starting time stamp
            of the subcaption.

        Examples
        --------

        This example illustrates both possibilities for adding
        subcaptions to Manimations::

            class SubcaptionExample(Scene):
                def construct(self):
                    square = Square()
                    circle = Circle()

                    # first option: via the add_subcaption method
                    self.add_subcaption("Hello square!", duration=1)
                    self.play(Create(square))

                    # second option: within the call to Scene.play
                    self.play(
                        Transform(square, circle), subcaption="The square transforms."
                    )

        """
        import srt  # noqa: PLC0415

        subtitle = srt.Subtitle(
            index=len(self.renderer.file_writer.subcaptions),
            content=content,
            start=datetime.timedelta(seconds=float(self.time + offset)),
            end=datetime.timedelta(seconds=float(self.time + offset + duration)),
        )
        self.renderer.file_writer.subcaptions.append(subtitle)

    def add_sound(
        self,
        sound_file: str,
        time_offset: float = 0,
        gain: float | None = None,
        **kwargs: Any,
    ) -> None:
        """
        This method is used to add a sound to the animation.

        Parameters
        ----------

        sound_file
            The path to the sound file.
        time_offset
            The offset in the sound file after which
            the sound can be played.
        gain
            Amplification of the sound.

        Examples
        --------
        .. manim:: SoundExample
            :no_autoplay:

            class SoundExample(Scene):
                # Source of sound under Creative Commons 0 License. https://freesound.org/people/Druminfected/sounds/250551/
                def construct(self):
                    dot = Dot().set_color(GREEN)
                    self.add_sound("click.wav")
                    self.add(dot)
                    self.wait()
                    self.add_sound("click.wav")
                    dot.set_color(BLUE)
                    self.wait()
                    self.add_sound("click.wav")
                    dot.set_color(RED)
                    self.wait()

        Download the resource for the previous example `here <https://github.com/ManimCommunity/manim/blob/main/docs/source/_static/click.wav>`_ .
        """
        if self.renderer.skip_animations:
            return
        time = self.time + time_offset
        self.renderer.file_writer.add_sound(sound_file, time, gain, **kwargs)

    def on_mouse_motion(self, point: Point3D, d_point: Point3D) -> None:
        raise RuntimeError(
            "The OpenGL renderer has been removed. Mouse interaction is no longer "
            "supported."
        )

    def on_mouse_scroll(self, point: Point3D, offset: Point3D) -> None:
        raise RuntimeError(
            "The OpenGL renderer has been removed. Mouse interaction is no longer "
            "supported."
        )

    def on_key_press(self, symbol: int, modifiers: int) -> None:
        raise RuntimeError(
            "The OpenGL renderer has been removed. Keyboard interaction is no longer "
            "supported."
        )

    def on_key_release(self, symbol: int, modifiers: int) -> None:
        pass

    def on_mouse_drag(
        self,
        point: Point3D,
        d_point: Point3D,
        buttons: int,
        modifiers: int,
    ) -> None:
        raise RuntimeError(
            "The OpenGL renderer has been removed. Mouse interaction is no longer "
            "supported."
        )

    def mouse_scroll_orbit_controls(self, point: Point3D, offset: Point3D) -> None:
        raise RuntimeError(
            "The OpenGL renderer has been removed. Camera controls are no longer "
            "supported."
        )

    def mouse_drag_orbit_controls(
        self,
        point: Point3D,
        d_point: Point3D,
        buttons: int,
        modifiers: int,
    ) -> None:
        raise RuntimeError(
            "The OpenGL renderer has been removed. Camera controls are no longer "
            "supported."
        )

    def set_key_function(self, char: str, func: Callable[[], Any]) -> None:
        self.key_to_function_map[char] = func

    def on_mouse_press(self, point: Point3D, button: str, modifiers: int) -> None:
        for func in self.mouse_press_callbacks:
            func()
