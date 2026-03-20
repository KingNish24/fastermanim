from __future__ import annotations

import numpy as np

from manim.constants import RIGHT
from manim.mobject.geometry.polygram import Square


def test_Data():
    """Test that a Square's position can be read and updated via get/set API."""
    a = Square().move_to(RIGHT)
    # Square of side length 2 centered at (1, 0, 0): left at 0, center at 1, right at 2
    np.testing.assert_array_equal(a.get_center(), np.array([1.0, 0.0, 0.0]))
    np.testing.assert_array_equal(a.get_left(), np.array([0.0, 0.0, 0.0]))
    np.testing.assert_array_equal(a.get_right(), np.array([2.0, 0.0, 0.0]))

    # Test that set() updates attributes and they can be read back
    a.set(foo=42)
    assert a.foo == 42
