"""Manim's default subcommand, render.

Manim's render subcommand is accessed in the command-line interface via
``manim``, but can be more explicitly accessed with ``manim render``. Here you
can specify options, and arguments for the render command.

"""

from __future__ import annotations

import os
import sys
from argparse import Namespace
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import cloup

from manim import __version__
from manim._config import (
    config,
    console,
    error_console,
    logger,
    tempconfig,
)
from manim.cli.render.ease_of_access_options import ease_of_access_options
from manim.cli.render.global_options import global_options
from manim.cli.render.output_options import output_options
from manim.cli.render.render_options import render_options
from manim.constants import EPILOG
from manim.utils.module_ops import scene_classes_from_file

__all__ = ["render"]


class ClickArgs(Namespace):
    def __init__(self, args: dict[str, Any]) -> None:
        for name in args:
            setattr(self, name, args[name])

    def _get_kwargs(self) -> list[tuple[str, Any]]:
        return list(self.__dict__.items())

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ClickArgs):
            return NotImplemented
        return vars(self) == vars(other)

    def __contains__(self, key: str) -> bool:
        return key in self.__dict__

    def __repr__(self) -> str:
        return str(self.__dict__)


def _preprocess_scene_total(
    file: Path,
    scene_name: str,
    config_snapshot: dict[str, Any],
) -> int:
    from manim._config import tempconfig
    from manim.utils.module_ops import scene_classes_from_file

    with tempconfig(config_snapshot):
        for SceneClass in scene_classes_from_file(file):
            if SceneClass.__name__ == scene_name:
                return SceneClass().preprocess()

    raise ValueError(f"Scene {scene_name!r} could not be found in {file}.")


def _compute_preprocess_total_frames(file: Path, scene_classes: list[type]) -> int | None:
    scene_names = [SceneClass.__name__ for SceneClass in scene_classes]
    if not scene_names:
        return 0

    config_snapshot = config.copy()
    has_unknown_total = False
    total_frames = 0
    max_workers = min(len(scene_names), max(1, os.cpu_count() or 1))

    if max_workers <= 1:
        scene_totals = [
            _preprocess_scene_total(file, scene_name, config_snapshot)
            for scene_name in scene_names
        ]
    else:
        scene_totals = []
        with ProcessPoolExecutor(max_workers=max_workers) as executor:
            futures = [
                executor.submit(
                    _preprocess_scene_total,
                    file,
                    scene_name,
                    config_snapshot,
                )
                for scene_name in scene_names
            ]
            for future in as_completed(futures):
                scene_totals.append(future.result())

    for scene_total in scene_totals:
        if scene_total < 0:
            has_unknown_total = True
            continue
        total_frames += scene_total

    if has_unknown_total:
        return None
    return total_frames


@cloup.command(
    context_settings=None,
    no_args_is_help=True,
    epilog=EPILOG,
)
@cloup.argument("file", type=cloup.Path(path_type=Path), required=True)
@cloup.argument("scene_names", required=False, nargs=-1)
@global_options
@output_options
@render_options
@ease_of_access_options
def render(**kwargs: Any) -> ClickArgs | dict[str, Any]:
    """Render SCENE(S) from the input FILE.

    FILE is the file path of the script or a config file.

    SCENES is an optional list of scenes in the file.
    """
    if kwargs["save_as_gif"]:
        logger.warning("--save_as_gif is deprecated, please use --format=gif instead!")
        kwargs["format"] = "gif"

    if kwargs["save_pngs"]:
        logger.warning("--save_pngs is deprecated, please use --format=png instead!")
        kwargs["format"] = "png"

    if kwargs["show_in_file_browser"]:
        logger.warning(
            "The short form of show_in_file_browser is deprecated and will be moved to support --format.",
        )

    click_args = ClickArgs(kwargs)
    if kwargs["jupyter"]:
        return click_args

    config.digest_args(click_args)
    file = Path(config.input_file)
    from manim.scene.scene import (
        _close_unified_tqdm_progress,
        _set_unified_tqdm_total,
    )

    scene_classes = list(scene_classes_from_file(file))
    if config.preprocess:
        try:
            total_frames = _compute_preprocess_total_frames(file, scene_classes)
        except Exception:
            error_console.print_exception()
            sys.exit(1)
        if total_frames is not None:
            _set_unified_tqdm_total(total_frames)

    try:
        for SceneClass in scene_classes:
            try:
                with tempconfig({}):
                    scene = SceneClass()
                    scene.render()
            except Exception:
                error_console.print_exception()
                sys.exit(1)
    finally:
        _close_unified_tqdm_progress()

    return kwargs
