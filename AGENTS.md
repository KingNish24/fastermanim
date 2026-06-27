# PROJECT KNOWLEDGE BASE

**Generated:** 2026-06-27 17:07
**Commit:** 4b387f6
**Branch:** detached HEAD

## OVERVIEW

Manim Community v0.19.2 — Animation engine for explanatory math videos. Forked as fastermanim by KingNish24. Generates manim animations from diff code (one-shot, no caching). Written in Python, renders via Cairo/OpenGL.

## STRUCTURE

```
fastermanim/
├── manim/            # Main library (100+ .py files)
│   ├── __main__.py   # CLI entry: `manim` command
│   ├── animation/    # All animation types
│   ├── camera/       # Camera implementations
│   ├── cli/          # CLI command groups (render, cfg, checkhealth, init)
│   ├── mobject/      # Visual objects (core + geometry, graphing, text, svg, types)
│   ├── renderer/     # Cairo renderer
│   ├── scene/        # Scene classes (Scene, ThreeDScene, etc.)
│   └── utils/        # Utilities (color, bezier, hashing, testing, etc.)
├── tests/            # ~100 test files (unit + graphical_units + scene_rendering)
└── scripts/          # Release, docs, frame extraction
```

## WHERE TO LOOK

| Task | Location | Notes |
|------|----------|-------|
| CLI usage / rendering | `manim/cli/render/commands.py` | Main entry for scene rendering |
| Scene lifecycle | `manim/scene/scene.py` | Scene.play(), construct(), rendering loop |
| Animation types | `manim/animation/` | Each file = one family (creation, transform, fading, etc.) |
| Base mobject | `manim/mobject/mobject.py` | 3397 lines — core Mobject class |
| VMobject | `manim/mobject/types/vectorized_mobject.py` | 2933 lines — vector graphics |
| Config system | `manim/_config/utils.py` | Global config dict, CLI ctx settings |
| Animations from code | `manim/cli/render/commands.py` | `manim render file.py ClassName` |
| Caching (disable) | `manim/utils/caching.py` | Not needed for one-shot usage |

## CONVENTIONS

- **`from __future__ import annotations`** required on every file (ruff enforced)
- **Line length**: 88 (ruff-format)
- **Docstrings**: NumPy style (ruff pydocstyle D413)
- **Linting**: ruff (select: A, B, C4, D, E, F, I, NPY, PERF, PGH, PT, SIM, UP, W)
- **Formatting**: ruff-format with docstring-code-format
- **Wildcard imports** (`from .module import *`) allowed in `__init__.py` — project convention
- **Type hints**: Partial mypy — 45+ core modules set `ignore_errors = True`
- **Test framework**: pytest with xdist (`-n auto --dist=loadfile`), coverage via pytest-cov
- **Tests**: `@pytest.mark.slow` for slow tests, `--skip_slow` to skip

## ANTI-PATTERNS (THIS PROJECT)

- **Do NOT** use `as any` or `@ts-ignore` (Python, not TS — prefer `# type: ignore[code]`)
- **Do NOT** import from `manim` inside the package; use relative imports
- **Do NOT** suppress mypy errors with `ignore_errors = True` for new files
- **Do NOT** use mutable default args in new code (B006/B008 ignored for legacy only)
- **Do NOT** break the `from __future__ import annotations` rule — ruff enforces it

## UNIQUE STYLES

- Package uses leading underscore for internal-only modules (`manim/_config/`)
- Test helpers live both in `manim/utils/testing/` (source) and `tests/utils/` (test-side)
- `manim/mobject/three_d/` exists as empty package (legacy — code moved to scene/camera)
- `manim/plugins/` and `tests/test_plugins/` are empty — placeholder for future plugin system

## COMMANDS

```bash
# Render a scene
uv run manim render file.py SceneName -p

# Run tests
uv run pytest                                       # all tests, parallel
uv run pytest -n 1 --skip_slow                      # single-threaded, skip slow
uv run pytest tests/module/                         # unit tests only

# Lint & format
uv run ruff check .                                 # lint
uv run ruff format --check .                        # check formatting
uv run pre-commit run --all-files                   # full pre-commit suite

# Type check
uv run mypy manim/                                  # partial — many modules excluded
```

## NOTES

- **One-shot usage**: Caching (`manim/utils/caching.py`) is irrelevant — each run is unique diff-to-animation
- **Default CLI command** is `render` — `manim` alone calls `manim render`
- **No GitHub Actions CI** — relies on pre-commit, Codecov, LGTM, ReadTheDocs
- **Build system**: hatchling via pyproject.toml (no setup.py)
- **Package deps**: pycairo, numpy, Pillow, networkx, manimpango, cloup, rich, tqdm
