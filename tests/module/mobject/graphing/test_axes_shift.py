from __future__ import annotations

import numpy as np

from manim.mobject.graphing.coordinate_systems import Axes
from manim.mobject.graphing.scale import LogBase


def test_axes_origin_shift():
    ax = Axes(x_range=(5, 10, 1), y_range=(40, 45, 0.5))
    np.testing.assert_allclose(ax.coords_to_point(5, 40), ax.x_axis.number_to_point(5))
    np.testing.assert_allclose(ax.coords_to_point(5, 40), ax.y_axis.number_to_point(40))


def test_axes_origin_shift_logbase():
    ax = Axes(
        x_range=(5, 10, 1),
        y_range=(3, 8, 1),
        x_axis_config={"scaling": LogBase()},
        y_axis_config={"scaling": LogBase()},
    )
    np.testing.assert_allclose(
        ax.coords_to_point(10**5, 10**3), ax.x_axis.number_to_point(10**5)
    )
    np.testing.assert_allclose(
        ax.coords_to_point(10**5, 10**3), ax.y_axis.number_to_point(10**3)
    )



