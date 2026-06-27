"""Benchmarks for scene creation and rendering.

These measure the full pipeline: import → scene construction → render.
"""
from __future__ import annotations

import subprocess
import sys

import pytest

from manim import *  # noqa: F401,F403
from manim import config, tempconfig


def test_scene_creation(benchmark):
    """Measure Scene.__init__() construction time."""
    from manim.scene.scene import Scene

    def _create():
        scene = Scene()
        return scene

    result = benchmark(_create)
    assert result is not None


def test_scene_create_with_mobjects(benchmark):
    """Measure Scene construction + basic mobject creation."""
    from manim.scene.scene import Scene

    def _create():
        scene = Scene()
        circle = Circle()
        circle.set_fill(RED, opacity=0.5)
        square = Square()
        square.next_to(circle, RIGHT)
        scene.add(circle, square)
        return scene

    result = benchmark(_create)
    assert result is not None


def test_scene_full_render_minimal(benchmark):
    """Measure full render of a minimal scene.

    This is the most important benchmark — measures the entire pipeline.
    Uses tempconfig to prevent actual file writes.
    """
    from manim.scene.scene import Scene

    class BenchMinimalScene(Scene):
        def construct(self):
            circle = Circle()
            circle.set_fill(RED, opacity=0.5)
            square = Square()
            square.next_to(circle, RIGHT)
            self.add(circle, square)
            self.play(
                circle.animate.shift(UP),
                square.animate.shift(DOWN),
                run_time=0.1,
            )
            self.wait(0.05)

    def _render():
        with tempconfig({
            "write_to_movie": False,
            "save_last_frame": False,
            "save_pngs": False,
            "progress_bar": "none",
            "quiet": True,
            "preview": False,
            "pixel_height": 480,
            "pixel_width": 640,
            "frame_rate": 15,
        }):
            scene = BenchMinimalScene()
            scene.render()
        return scene

    result = benchmark(_render)
    assert result is not None


def test_mobject_creation(benchmark):
    """Measure time to create various mobject types."""
    def _create():
        mobs = []
        for _ in range(10):
            mobs.append(Circle())
            mobs.append(Square())
            mobs.append(Triangle())
            mobs.append(Line(LEFT, RIGHT))
            mobs.append(Dot())
            mobs.append(Arrow(LEFT, RIGHT))
        return VGroup(*mobs)

    result = benchmark(_create)
    assert len(result) > 0


def test_full_render_subprocess(benchmark):
    """Measure end-to-end render in a fresh subprocess (cold start).

    This is the TRUE one-shot cost — includes import + construction + render.
    """
    scene_code = """
from __future__ import annotations
from manim import *

class BenchScene(Scene):
    def construct(self):
        circle = Circle()
        circle.set_fill(RED, opacity=0.5)
        square = Square()
        square.next_to(circle, RIGHT)
        self.add(circle, square)
        self.play(
            circle.animate.shift(UP),
            square.animate.shift(DOWN),
            run_time=0.1,
        )
        self.wait(0.05)

if __name__ == "__main__":
    import manim
    with manim.tempconfig({
        "write_to_movie": False,
        "save_last_frame": False,
        "progress_bar": "none",
        "quiet": True,
        "pixel_height": 480,
        "pixel_width": 640,
        "frame_rate": 15,
    }):
        scene = BenchScene()
        scene.render()
"""
    cmd = [sys.executable, "-c", scene_code]

    def _run():
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60,
        )
        return proc.returncode

    result = benchmark(_run)
    assert result == 0
