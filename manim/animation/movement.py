"""Animations related to movement."""

from __future__ import annotations

__all__ = [
    "Homotopy",
    "SmoothedVectorizedHomotopy",
    "ComplexHomotopy",
    "PhaseFlow",
    "MoveAlongPath",
]

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

import numpy as np

from ..animation.animation import Animation
from ..utils.rate_functions import linear

if TYPE_CHECKING:
    from typing import Self

    from manim.mobject.types.vectorized_mobject import VMobject
    from manim.type_aliases import MappingFunction, Point3D
    from manim.utils.rate_functions import RateFunction

    from ..mobject.mobject import Mobject


class Homotopy(Animation):
    """A Homotopy.

    This is an animation transforming the points of a mobject according
    to the specified transformation function. With the parameter :math:`t`
    moving from 0 to 1 throughout the animation and :math:`(x, y, z)`
    describing the coordinates of the point of a mobject,
    the function passed to the ``homotopy`` keyword argument should
    transform the tuple :math:`(x, y, z, t)` to :math:`(x', y', z')`,
    the coordinates the original point is transformed to at time :math:`t`.

    Parameters
    ----------
    homotopy
        A function mapping :math:`(x, y, z, t)` to :math:`(x', y', z')`.
    mobject
        The mobject transformed under the given homotopy.
    run_time
        The run time of the animation.
    apply_function_kwargs
        Keyword arguments propagated to :meth:`.Mobject.apply_function`.
    kwargs
        Further keyword arguments passed to the parent class.

    Examples
    --------

    .. manim:: HomotopyExample

        class HomotopyExample(Scene):
            def construct(self):
                square = Square()

                def homotopy(x, y, z, t):
                    if t <= 0.25:
                        progress = t / 0.25
                        return (x, y + progress * 0.2 * np.sin(x), z)
                    else:
                        wave_progress = (t - 0.25) / 0.75
                        return (x, y + 0.2 * np.sin(x + 10 * wave_progress), z)

                self.play(Homotopy(homotopy, square, rate_func= linear, run_time=2))

    """

    def __init__(
        self,
        homotopy: Callable[[float, float, float, float], tuple[float, float, float]],
        mobject: Mobject,
        run_time: float = 3,
        apply_function_kwargs: dict[str, Any] | None = None,
        **kwargs: Any,
    ):
        self.homotopy = homotopy
        self.apply_function_kwargs = (
            apply_function_kwargs if apply_function_kwargs is not None else {}
        )
        # r9: None until the first interpolate decides whether this homotopy
        # can be vectorized bit-identically (see _vectorized_matches_scalar).
        self._vec_ok: bool | None = None
        super().__init__(mobject, run_time=run_time, **kwargs)

    def function_at_time_t(self, t: float) -> MappingFunction:
        def mapping_function(p: Point3D) -> Point3D:
            x, y, z = p
            return np.array(self.homotopy(x, y, z, t))

        return mapping_function

    def interpolate_submobject(
        self,
        submobject: Mobject,
        starting_submobject: Mobject,
        alpha: float,
    ) -> Self:
        # r9 fast path: the homotopy is usually written elementwise in numpy
        # (x, y, z are per-point coordinates), so evaluating it on the whole
        # (N, 3) point array once is far cheaper than np.apply_along_axis
        # running it once per point. The result comes back either as (3, N)
        # (homotopies built with ``np.array([fx, fy, fz])``) or (N, 3)
        # directly; both are accepted. Vectorization is only trusted after a
        # one-time per-animation check that the vectorized result matches the
        # per-point path on the first few points — non-elementwise homotopies
        # (e.g. ones that reduce over x) silently fall back to the original
        # path. About-point/edge kwargs keep the original path since they
        # modify the coordinate frame.
        if not self.apply_function_kwargs:
            points = starting_submobject.points
            n = points.shape[0]
            if n != 3:  # avoid the ambiguous (3, 3) orientation case
                if self._vec_ok is None:
                    self._vec_ok = self._vectorized_matches_scalar(points)
                if self._vec_ok:
                    try:
                        x, y, z = points[:, 0], points[:, 1], points[:, 2]
                        out = np.asarray(
                            self.homotopy(x, y, z, alpha), dtype=points.dtype
                        )
                        if out.ndim == 2 and out.shape[0] == 3 and out.shape[1] == n:
                            out = out.T
                        if out.shape != points.shape:
                            raise ValueError(f"homotopy returned {out.shape}")
                        submobject.points = out
                        return self
                    except (TypeError, ValueError, IndexError):
                        self._vec_ok = False
        submobject.points = starting_submobject.points
        submobject.apply_function(
            self.function_at_time_t(alpha),
            **self.apply_function_kwargs,
        )
        return self

    def _vectorized_matches_scalar(self, points) -> bool:
        """One-time check that vectorizing this homotopy keeps bit-identity.

        Runs both the vectorized and the per-point (apply_along_axis) path on
        the first few points at alpha=0 and compares the results. Non-vector
        elementwise homotopies produce identical output; anything else falls
        back to the original slow path for the whole animation.
        """
        probe = points[: min(points.shape[0], 8)]
        try:
            x, y, z = probe[:, 0], probe[:, 1], probe[:, 2]
            vec = np.asarray(self.homotopy(x, y, z, 0.0), dtype=points.dtype)
            if vec.ndim == 2 and vec.shape[0] == 3 and vec.shape[1] == probe.shape[0]:
                vec = vec.T
            scalar = np.apply_along_axis(self.function_at_time_t(0.0), 1, probe)
            return vec.shape == scalar.shape and bool(np.array_equal(vec, scalar))
        except (TypeError, ValueError, IndexError):
            return False


class SmoothedVectorizedHomotopy(Homotopy):
    def interpolate_submobject(
        self,
        submobject: Mobject,
        starting_submobject: Mobject,
        alpha: float,
    ) -> Self:
        assert isinstance(submobject, VMobject)
        super().interpolate_submobject(submobject, starting_submobject, alpha)
        submobject.make_smooth()
        return self


class ComplexHomotopy(Homotopy):
    def __init__(
        self,
        complex_homotopy: Callable[[complex, float], float],
        mobject: Mobject,
        **kwargs: Any,
    ):
        """Complex Homotopy a function Cx[0, 1] to C"""

        def homotopy(
            x: float,
            y: float,
            z: float,
            t: float,
        ) -> tuple[float, float, float]:
            c = complex_homotopy(complex(x, y), t)
            return (c.real, c.imag, z)

        super().__init__(homotopy, mobject, **kwargs)


class PhaseFlow(Animation):
    def __init__(
        self,
        function: Callable[[np.ndarray], np.ndarray],
        mobject: Mobject,
        virtual_time: float = 1,
        suspend_mobject_updating: bool = False,
        rate_func: RateFunction = linear,
        **kwargs: Any,
    ):
        self.virtual_time = virtual_time
        self.function = function
        # r9-style: None until the first interpolate decides whether this phase
        # function can be vectorized bit-identically (see
        # _phase_vec_matches_scalar). _phase_affine_mb caches the (M, b) of an
        # affine f(p) = p@M + b when the affine fast path passed the guard.
        self._phase_vec_ok: bool | None = None
        self._phase_affine_mb: tuple[np.ndarray, np.ndarray] | None = None
        super().__init__(
            mobject,
            suspend_mobject_updating=suspend_mobject_updating,
            rate_func=rate_func,
            **kwargs,
        )

    def _first_points(self) -> np.ndarray | None:
        """Points of the first family member that has any, or None.

        PhaseFlow mobjects are usually VGroups whose own ``points`` array is
        empty; the per-member points are what the scalar path actually
        transforms, so the guard must probe those.
        """
        for mob in self.mobject.family_members_with_points():
            if len(mob.points) > 0:
                return mob.points
        return None

    def _phase_affine(self, points) -> tuple[np.ndarray, np.ndarray] | None:
        """If ``f(p) = p @ M + b`` exactly (bitwise) on the probe, return (M, b).

        Catches per-point-indexing functions like ``np.array([p[1], -p[0], 0])``
        that whole-array evaluation cannot express (indexing an (N,3) array
        with ``p[0]``/``p[1]`` selects rows, not per-point columns). The fit is
        verified bitwise against the scalar path on every probe point; anything
        non-affine returns None and falls back to the generic path or the
        original slow path.
        """
        probe = points[: min(points.shape[0], 16)]
        try:
            p0 = probe[0]
            b0 = np.asarray(self.function(p0), dtype=float)
            if b0.shape != (3,):
                return None
            M = np.zeros((3, 3))
            for j in range(3):
                ej = p0.copy()
                ej[j] = p0[j] + 1.0
                M[j, :] = np.asarray(self.function(ej), dtype=float) - b0
            b = b0 - p0 @ M  # intercept at the origin: f(p) = p @ M + b
            for p in probe[1:]:
                if not np.array_equal(
                    np.asarray(self.function(p), dtype=float), p @ M + b
                ):
                    return None
            return M, b
        except (TypeError, ValueError, IndexError, KeyError):
            return None

    def _phase_vec_matches_scalar(self, points) -> bool:
        """One-time check that vectorizing this phase function keeps bit-identity.

        Runs the vectorized candidate(s) (affine ``p @ M + b``; generic
        whole-array evaluation) and the per-point (apply_along_axis) path on
        the first few points at dt=1.0 and compares them. Elementwise phase
        functions produce identical output; anything else falls back to the
        original slow path for the whole animation.
        """
        dt = 1.0
        probe = points[: min(points.shape[0], 16)]
        try:
            scalar = np.apply_along_axis(
                lambda p: p + dt * self.function(p), 1, probe
            )
            mb = self._phase_affine(probe)
            if mb is not None:
                M, b = mb
                cand = probe @ M + b
                if np.array_equal(probe + dt * cand, scalar):
                    self._phase_affine_mb = (M, b)
                    return True
            vec = np.asarray(self.function(probe), dtype=probe.dtype)
            if (
                vec.ndim == 2
                and vec.shape[0] == 3
                and vec.shape[1] == probe.shape[0]
            ):
                vec = vec.T
            if vec.shape == probe.shape and np.array_equal(
                probe + dt * vec, scalar
            ):
                return True
            return False
        except (TypeError, ValueError, IndexError):
            return False

    def interpolate_mobject(self, alpha: float) -> None:
        if hasattr(self, "last_alpha"):
            dt = self.virtual_time * (
                self.rate_func(alpha) - self.rate_func(self.last_alpha)
            )
            if dt != 0:
                if self._phase_vec_ok is None:
                    pts = self._first_points()
                    if pts is not None:
                        self._phase_vec_ok = self._phase_vec_matches_scalar(pts)
                    else:
                        self._phase_vec_ok = False
                if self._phase_vec_ok:
                    # vectorized: whole (N,3) array at once (r9 pattern)
                    fn = self.function
                    try:
                        for mob in self.mobject.family_members_with_points():
                            pts = mob.points
                            if self._phase_affine_mb is not None:
                                M, b = self._phase_affine_mb
                                out = pts @ M + b
                            else:
                                n = pts.shape[0]
                                out = np.asarray(fn(pts), dtype=pts.dtype)
                                if (
                                    out.ndim == 2
                                    and out.shape[0] == 3
                                    and out.shape[1] == n
                                ):
                                    out = out.T
                                if out.shape != pts.shape:
                                    raise ValueError(
                                        f"phase function returned {out.shape}"
                                    )
                            mob.points = pts + dt * out
                    except (TypeError, ValueError, IndexError):
                        # non-elementwise function: fall back permanently
                        self._phase_vec_ok = False
                        self.mobject.apply_function(
                            lambda p: p + dt * self.function(p)
                        )
                else:
                    self.mobject.apply_function(
                        lambda p: p + dt * self.function(p)
                    )
        self.last_alpha: float = alpha


class MoveAlongPath(Animation):
    """Make one mobject move along the path of another mobject.

    .. manim:: MoveAlongPathExample

        class MoveAlongPathExample(Scene):
            def construct(self):
                d1 = Dot().set_color(ORANGE)
                l1 = Line(LEFT, RIGHT)
                l2 = VMobject()
                self.add(d1, l1, l2)
                l2.add_updater(lambda x: x.become(Line(LEFT, d1.get_center()).set_color(ORANGE)))
                self.play(MoveAlongPath(d1, l1), rate_func=linear)
    """

    def __init__(
        self,
        mobject: Mobject,
        path: VMobject,
        suspend_mobject_updating: bool = False,
        **kwargs: Any,
    ):
        self.path = path
        super().__init__(
            mobject, suspend_mobject_updating=suspend_mobject_updating, **kwargs
        )

    def interpolate_mobject(self, alpha: float) -> None:
        point = self.path.point_from_proportion(self.rate_func(alpha))
        self.mobject.move_to(point)
