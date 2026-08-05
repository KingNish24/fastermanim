from __future__ import annotations

from collections.abc import Iterable
from queue import Empty, Queue
from typing import TYPE_CHECKING, Any

import numpy as np

from .. import config, logger
from ..camera.camera import Camera
from ..mobject.mobject import Mobject, _AnimationBuilder
from ..scene.scene_file_writer import SceneFileWriter
from ..utils.exceptions import EndSceneEarlyException
from ..utils.iterables import list_update

if TYPE_CHECKING:
    from manim.animation.animation import Animation
    from manim.scene.scene import Scene
    from manim.type_aliases import PixelArray

__all__ = ["CairoRenderer"]


class CairoRenderer:
    """A renderer using Cairo.

    Attributes
    ----------
    num_plays : int
        Number of play() functions in the scene.

    time : float
        Time elapsed since initialisation of scene.
    """

    def __init__(
        self,
        file_writer_class: type[SceneFileWriter] = SceneFileWriter,
        camera_class: type[Camera] | None = None,
        skip_animations: bool = False,
        **kwargs: Any,
    ):
        self._file_writer_class = file_writer_class
        camera_cls = camera_class if camera_class is not None else Camera
        self.camera = camera_cls()
        self._original_skipping_status = skip_animations
        self.skip_animations = skip_animations
        self.num_plays = 0
        self.time = 0.0
        self.static_image: PixelArray | None = None
        # r7: bounded frame-buffer pool. The renderer renders into a pool
        # buffer, hands the buffer to the async writer queue WITHOUT copying
        # (get_frame copy eliminated), and the writer returns the buffer to
        # the pool once it has finished converting/writing it. The pool is
        # never empty in steady state because the writer (5.2 ms/f) is faster
        # than the render loop (7.7 ms/f); if the writer ever lags, the
        # renderer blocks on acquire — backpressure, same wall time as the
        # writer would have taken anyway.
        self._frame_pool: Queue[np.ndarray] = Queue()
        self._pool_allocated = 0
        self._pool_target = 4  # renderer+1 in flight is enough; extra absorbs jitter
        self._pool_shape: tuple[int, ...] | None = None
        self._pool_dtype: Any = None
        self._scratch: np.ndarray | None = None

    def init_scene(self, scene: Scene) -> None:
        self.file_writer: Any = self._file_writer_class(
            self,
            scene.__class__.__name__,
        )

    def play(
        self,
        scene: Scene,
        *args: Animation | Mobject | _AnimationBuilder,
        **kwargs: Any,
    ) -> None:
        self.skip_animations = self._original_skipping_status
        self.update_skipping_status()

        scene.compile_animation_data(*args, **kwargs)

        if self.skip_animations:
            logger.debug(f"Skipping animation {self.num_plays}")
            self.time += scene.duration

        self.file_writer.begin_animation(not self.skip_animations)
        scene.begin_animations()

        self.save_static_frame_data(scene, scene.static_mobjects)

        if scene.is_current_animation_frozen_frame():
            self.update_frame(scene, mobjects=scene.moving_mobjects)
            self.freeze_current_frame(scene.duration)
        else:
            scene.play_internal()
        self.file_writer.end_animation(not self.skip_animations)

        self.num_plays += 1

    def update_frame(
        self,
        scene: Scene,
        mobjects: Iterable[Mobject] | None = None,
        include_submobjects: bool = True,
        ignore_skipping: bool = True,
        **kwargs: Any,
    ) -> None:
        if self.skip_animations and not ignore_skipping:
            return
        if not mobjects:
            mobjects = list_update(
                scene.mobjects,
                scene.foreground_mobjects,
            )
        if self.static_image is not None:
            self.camera.set_frame_to_background(self.static_image)
        else:
            self.camera.reset()

        kwargs["include_submobjects"] = include_submobjects
        self.camera.capture_mobjects(mobjects, **kwargs)

    def _acquire_frame_buffer(self) -> np.ndarray:
        """Return a free RGBA buffer from the pool, allocating lazily on first use.

        The renderer holds the buffer exclusively until it is enqueued; the
        writer returns it via :meth:`_release_frame_buffer` once it is done
        converting/writing it. Blocking on an empty pool is correct
        backpressure: it can only happen when the writer thread is behind.
        """
        try:
            return self._frame_pool.get_nowait()
        except Empty:
            pass
        if not self._pool_allocated:
            self._pool_allocated = 1
            self._pool_shape = self.camera.pixel_array.shape
            self._pool_dtype = self.camera.pixel_array.dtype
            assert self._pool_shape is not None
            return np.empty(self._pool_shape, dtype=self._pool_dtype)
        if self._pool_allocated < self._pool_target:
            # still building up the pipelining pool: hand out a fresh buffer
            # rather than blocking, so the renderer can render frame N+1
            # while the writer encodes frame N
            self._pool_allocated += 1
            assert self._pool_shape is not None
            return np.empty(self._pool_shape, dtype=self._pool_dtype)
        # Pool exhausted at target size: the writer is holding every buffer
        # (it is behind). Blocking is correct backpressure — the writer
        # always returns each buffer after encoding it.
        assert self._pool_shape is not None
        return self._frame_pool.get()

    def _release_frame_buffer(self, frame: np.ndarray) -> None:
        """Return a buffer to the pool (called by the writer thread)."""
        try:
            self._frame_pool.put_nowait(frame)
        except Exception:
            pass

    def _scratch_buffer(self) -> np.ndarray:
        """A single persistent buffer that camera.pixel_array points at between
        frames. Code outside render() (save_static_frame_data at play
        boundaries, show_frame) mutates camera.pixel_array in place; it must
        never alias a buffer the writer is still converting/writing, so we
        park pixel_array on this scratch instead of on a pooled frame buffer.
        """
        if self._scratch is None:
            assert self._pool_shape is not None
            self._scratch = np.empty(self._pool_shape, dtype=self._pool_dtype)
        return self._scratch

    def render(
        self,
        scene: Scene,
        time: float,
        moving_mobjects: Iterable[Mobject] | None = None,
    ) -> None:
        # r7: render directly into a pooled buffer and hand it to the async
        # writer without copying. The writer releases the buffer back to the
        # pool after encode, so the queue never sees an overwritten frame
        # while the renderer can never be blocked on a stale copy.
        buf = self._acquire_frame_buffer()
        self.camera.pixel_array = buf
        self.update_frame(scene, moving_mobjects)
        self._enqueue_frame(buf)
        # Park pixel_array on the scratch buffer (NOT a pool acquire — that
        # would steal a circulating buffer and deadlock when the pool is
        # empty). The scratch is exclusively the renderer's; the pool only
        # ever holds in-flight frame buffers that the writer returns.
        self.camera.pixel_array = self._scratch_buffer()

    def _enqueue_frame(self, frame: np.ndarray, num_frames: int = 1) -> None:
        dt = 1 / self.camera.frame_rate
        if self.skip_animations:
            self._release_frame_buffer(frame)
            return
        self.time += num_frames * dt
        self.file_writer.write_frame(frame, num_frames=num_frames)

    def get_frame(self) -> PixelArray:
        """Gets the current frame as a fresh NumPy array copy.

        Kept for callers outside the render loop (freeze/static-image paths)
        that need an independent buffer.

        Returns
        -------
        PixelArray
            NumPy array of pixel values of each pixel in screen.
            The shape of the array is height x width x 4 (RGBA).
        """
        return self.camera.pixel_array.copy()

    def add_frame(self, frame: PixelArray, num_frames: int = 1) -> None:
        """Adds a frame to the video_file_stream

        Parameters
        ----------
        frame
            The frame to add, as a pixel array.
        num_frames
            The number of times to add frame.
        """
        dt = 1 / self.camera.frame_rate
        if self.skip_animations:
            return
        self.time += num_frames * dt
        self.file_writer.write_frame(frame, num_frames=num_frames)
        self.camera.swap_buffers()

    def freeze_current_frame(self, duration: float) -> None:
        """Adds a static frame to the movie for a given duration. The static frame is the current frame.

        Parameters
        ----------
        duration
            [description]
        """
        dt = 1 / self.camera.frame_rate
        num_frames = int(duration / dt)
        if self.skip_animations:
            return
        self.time += num_frames * dt
        self.file_writer.write_repeated_frame(
            self.get_frame(),
            num_frames=num_frames,
        )

    def show_frame(self, scene: Scene) -> None:
        """Opens the current frame in the Default Image Viewer
        of your system.
        """
        self.update_frame(scene, ignore_skipping=True)
        self.camera.get_image().show()

    def save_static_frame_data(
        self,
        scene: Scene,
        static_mobjects: Iterable[Mobject],
    ) -> PixelArray | None:
        """Compute and save the static frame, that will be reused at each frame
        to avoid unnecessarily computing static mobjects.

        Parameters
        ----------
        scene
            The scene played.
        static_mobjects
            Static mobjects of the scene. If None, self.static_image is set to None.

        Returns
        -------
        PixelArray | None
            The static image computed. The return value is None if there are no static mobjects in the scene.
        """
        self.static_image = None
        if not static_mobjects:
            return None
        self.update_frame(scene, mobjects=static_mobjects)
        self.static_image = self.camera.pixel_array.copy()
        return self.static_image

    def update_skipping_status(self) -> None:
        """This method is used internally to check if the current
        animation needs to be skipped or not. It also checks if
        the number of animations that were played correspond to
        the number of animations that need to be played, and
        raises an EndSceneEarlyException if they don't correspond.
        """
        if self.file_writer.sections[-1].skip_animations:
            self.skip_animations = True
        if config["save_last_frame"]:
            self.skip_animations = True
        if (
            config.from_animation_number > 0
            and self.num_plays < config.from_animation_number
        ):
            self.skip_animations = True
        if (
            config.upto_animation_number >= 0
            and self.num_plays > config.upto_animation_number
        ):
            self.skip_animations = True
            raise EndSceneEarlyException()

    def scene_finished(self, scene: Scene) -> None:
        if self.num_plays:
            self.file_writer.finish()
        elif config.write_to_movie:
            config.save_last_frame = True
            config.write_to_movie = False
        else:
            self.static_image = None
            self.update_frame(scene)

        if config["save_last_frame"]:
            self.static_image = None
            self.update_frame(scene)
            self.file_writer.save_image(self.camera.get_image())
