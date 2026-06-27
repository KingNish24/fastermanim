# MOBJECT — Visual Objects

Visual objects — Mobject base + geometry, graphing, text, SVG, and type classes.

## STRUCTURE

```
mobject/
├── mobject.py                # Base Mobject (3397 lines)
├── geometry/                  # Arc, Circle, Line, Polygon, Arrow, Tips (8 files)
│   ├── arc.py                # Arc, Circle, Annulus, Sector (1376 lines)
│   ├── line.py               # Line, Arrow, DoubleArrow, DashedLine (1168 lines)
│   ├── polygram.py           # Polygon, RegularPolygon, Star
│   ├── tips.py               # ArrowTip, LineTip
│   ├── boolean_ops.py        # boolean combination ops
│   ├── shape_matchers.py     # SurroundingRectangle, BackgroundRectangle
│   └── labeled.py            # LabeledLine
├── graphing/                  # Axes, NumberLine, FunctionGraph, BarChart (6 files)
│   ├── coordinate_systems.py # Axes, ThreeDAxes (3482 lines)
│   ├── number_line.py        # NumberLine
│   ├── functions.py          # ParametricFunction, ImplicitFunction
│   ├── probability.py        # BarChart, Histogram
│   └── scale.py              # LogBase
├── text/                      # Text, MarkupText, Tex, MathTex, Code (4 files)
│   ├── text_mobject.py       # Text, MarkupText (1516 lines)
│   ├── tex_mobject.py        # Tex, MathTex
│   ├── numbers.py            # Integer, DecimalNumber
│   └── code_mobject.py       # Code
├── svg/                       # SVGMobject, Brace (2 files)
│   ├── svg_mobject.py        # SVGMobject
│   └── brace.py              # Brace, BraceLabel, BraceText
├── types/                     # VMobject, VGroup, ImageMobject, PointCloud (4 files)
│   ├── vectorized_mobject.py # VMobject, VGroup (2933 lines)
│   ├── image_mobject.py      # ImageMobject, PictureInPicture
│   └── point_cloud_mobject.py # PMobject, PGroup
├── graph.py                   # Graph, DiGraph (1779 lines)
├── table.py                   # Table, DecimalTable
├── matrix.py                  # Matrix, IntegerMatrix
├── vector_field.py            # VectorField
├── value_tracker.py           # ValueTracker
├── frame.py                   # ScreenRectangle
├── logo.py                    # ManimBanner
└── utils.py                   # mobject utilities
```

**3D shapes live in `scene/three_d_scene.py` + `camera/three_d_camera.py` — NOT in `mobject/three_d/`.**

## WHERE TO LOOK

| Task | File | Notes |
|------|------|-------|
| Any mobject behavior | `mobject.py` | Position, rotation, scaling, color, alignment |
| Vector graphics | `types/vectorized_mobject.py` | VMobject (2933 lines), VGroup — bezier paths |
| Shape creation | `geometry/polygram.py` | Polygon, RegularPolygon, Star |
| Arcs & circles | `geometry/arc.py` | Arc, Circle, Annulus, Sector (1376 lines) |
| Lines & arrows | `geometry/line.py` | Line, Arrow, DoubleArrow, DashedLine (1168 lines) |
| Arrow tips | `geometry/tips.py` | ArrowTip, LineTip |
| Boolean shapes | `geometry/boolean_ops.py` | intersect, difference, union |
| Shape matchers | `geometry/shape_matchers.py` | SurroundingRectangle, BackgroundRectangle |
| Text rendering | `text/text_mobject.py` | Text, MarkupText (1516 lines) |
| LaTeX rendering | `text/tex_mobject.py` | Tex, MathTex |
| Numbers | `text/numbers.py` | Integer, DecimalNumber |
| Code blocks | `text/code_mobject.py` | Code |
| Coordinate axes | `graphing/coordinate_systems.py` | Axes, ThreeDAxes (3482 lines) |
| Number lines | `graphing/number_line.py` | NumberLine |
| Functions | `graphing/functions.py` | ParametricFunction, ImplicitFunction |
| Charts | `graphing/probability.py` | BarChart, Histogram |
| Graphs | `graph.py` | Graph, DiGraph (1779 lines) |
| Tables | `table.py` | Table (1168 lines) |
| SVG imports | `svg/svg_mobject.py` | SVGMobject |
| Braces | `svg/brace.py` | Brace, BraceLabel, BraceText |
| Value tracking | `value_tracker.py` | ValueTracker |
| Vector fields | `vector_field.py` | VectorField |

## KEY CONVENTIONS

- `Mobject` handles: position (center, shift, move_to, next_to), rotation (rotate), scaling (scale), color (set_color, set_fill, set_stroke), alignment (align_to)
- `VMobject` handles: bezier curves, point arrays, submobjects, stroke/fill rendering
- Two coordinate systems: scene coordinates (floating point, center at ORIGIN) and mobject-local (relative to mobject center)
- `add()` and `remove()` manage submobject hierarchy — affects rendering order and transformations
- `.points` stores bezier control points as numpy array (shape: N×3)

## ANTI-PATTERNS

- Don't modify `.points` directly — use VMobject methods (add_points_to_back, etc.)
- Don't create mobjects outside `construct()` — Scene manages rendering state
- Don't deep-copy hierarchy manually — use `.copy()`
- Don't ignore `z_index` for layering — render order follows submobject list + z_index
