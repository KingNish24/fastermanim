"""Utilities for working with mobjects."""

from __future__ import annotations

__all__ = [
    "get_mobject_class",
    "get_point_mobject_class",
    "get_vectorized_mobject_class",
]

from .mobject import Mobject
from .types.point_cloud_mobject import PMobject
from .types.vectorized_mobject import VMobject


def get_mobject_class() -> type:
    """Gets the base mobject class (Cairo renderer)."""
    return Mobject


def get_vectorized_mobject_class() -> type:
    """Gets the vectorized mobject class (Cairo renderer)."""
    return VMobject


def get_point_mobject_class() -> type:
    """Gets the point cloud mobject class (Cairo renderer)."""
    return PMobject
