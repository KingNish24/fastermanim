# ANIMATION PACKAGE — AGENTS.md

## OVERVIEW

Base Animation class + all animation types used by Scene.play().

## STRUCTURE

| File | Description |
|------|-------------|
| `animation.py` | Base Animation class (749 lines). Core lifecycle: begin, interpolate, finish. Handles rate_func, run_time, remover flag. |
| `transform.py` | Transform, ReplacementTransform, ApplyMethod (922 lines). |
| `creation.py` | Create, DrawBorderThenFill, Write, Unwrite, ShowPassingFlash (846 lines). |
| `composition.py` | AnimationGroup, Succession, LaggedStart. |
| `fading.py` | FadeIn, FadeOut, FadeInFrom, FadeOutAndShift. |
| `growing.py` | GrowFromPoint, GrowArrow, GrowFromCenter. |
| `indication.py` | Indicate, Flash, Circumscribe, Wiggle (729 lines). |
| `movement.py` | MoveAlongPath, Homotopy, SmoothedVectorizedHomotopy, PhaseFlow. |
| `rotation.py` | Rotate, Rotating. |
| `numbers.py` | ChangeDecimalToValue. |
| `changing.py` | UpdateFromFunc, UpdateFromAlphaFunc. |
| `speedmodifier.py` | SpeedModifier (speeds up/slowdown animations). |
| `specialized.py` | TracedPath and other specialized animations. |
| `transform_matching_parts.py` | TransformMatchingShapes, TransformMatchingTex. |
| `updaters/update.py` | Always, AlwaysRotate, and related updater animations. |
| `updaters/mobject_update_utils.py` | Mobject update helper utilities. |

## WHERE TO LOOK

| Task | File |
|------|------|
| Add custom animation | `animation.py` — extend Animation |
| Animate property/method calls | `transform.py` — ApplyMethod |
| Animate drawing/writing | `creation.py` — Create, Write |
| Combine animations | `composition.py` — AnimationGroup, Succession |
| Highlight/pulse effects | `indication.py` — Indicate, Flash |
| Move along path | `movement.py` — MoveAlongPath |
| Animate number changes | `numbers.py` — ChangeDecimalToValue |
| Transform between similar mobjects | `transform_matching_parts.py` — TransformMatchingTex |

## CREATING NEW ANIMATIONS

- Subclass Animation, implement `interpolate_mobject(self, alpha)`. Alpha comes from rate_func, ranges 0→1 over run_time.
- Use `self.starting_mobject` and `self.mobject` for state interpolation.
- For multi-mobject animations: operate on `self.mobject.family_members_with_points()`.
- Set `self.remover = True` to remove mobject after animation finishes.
- Rate functions: import from `manim.utils.rate_functions` (smooth, rush_into, there_and_back, etc.).
- For Transform subclasses: override `begin()` to capture target state, apply interpolation in `interpolate()`.

## ANTI-PATTERNS

- Do not modify mobject directly outside `interpolate_mobject`. Use the begin/interpolate/finish lifecycle.
- Do not reimplement the animation loop. Extend Animation and let Scene.play() handle frame generation.
- Do not skip rate_func. Always pass alpha through rate_func for proper easing.
- Do not use mutable default args in new animation classes.