# SCENE MODULE KNOWLEDGE BASE

## OVERVIEW
Scene classes — the rendering entry point. Every animation runs inside a Scene.construct().

## STRUCTURE
```
scene/
├── scene.py               # Base Scene class (1829 lines)
├── scene_file_writer.py   # Video file output (969 lines)
├── moving_camera_scene.py # MovingCameraScene
├── vector_space_scene.py  # LinearTransformationScene (1281 lines)
├── three_d_scene.py       # ThreeDScene
├── zoomed_scene.py        # ZoomedScene
└── section.py             # Section/bookmark utilities
```

## WHERE TO LOOK
| Task | File | Notes |
|------|------|-------|
| Scene lifecycle | `scene.py` | Scene.__init__, construct(), render(), play() |
| Add animations | `scene.py` | play(), wait(), remove() |
| Camera control | `scene.py` | Scene.camera, set_camera_orientation() |
| 3D scenes | `three_d_scene.py` | ThreeDScene: 3D camera, lighting |
| Moving camera | `moving_camera_scene.py` | MovingCameraScene: pan, zoom |
| Linear algebra | `vector_space_scene.py` | LinearTransformationScene: grid transforms |
| Zoom effects | `zoomed_scene.py` | ZoomedScene: magnifying glass effect |
| Video writing | `scene_file_writer.py` | SceneFileWriter: output config, file format |
| Sections/chapters | `section.py` | Section: bookmarks for long videos |

## KEY CONVENTIONS
1. `Scene.__init__()` — sets up camera, renderer, file writer
2. `Scene.construct()` — **user implements this**: play(), wait(), add(), remove()
3. `Scene.render()` — calls construct(), renders frames, writes video
4. `Scene.play(*animations)` — plays with run_time and rate_func respected
5. `Scene.wait(duration=1)` — holds current frame for N seconds
6. `Scene.add(*mobjects)` / `Scene.remove(*mobjects)` — manage visible mobjects
7. `Scene.camera.frame` — camera frame mobject (moves/zooms to follow action)
8. `Scene.embed()` — drops into IPython shell for live debugging (Jupyter)

## ANTI-PATTERNS (this module)
- Never call `self.render()` from within `construct()` — triggers recursive render
- Never create mobjects in `__init__` — create in `construct()` for proper lifecycle
- Never modify `config` after Scene is instantiated — set via CLI flags or before init
- Never use `time.sleep()` for delays — use `self.wait(n)` (respects frame rate)
- Never access `self.renderer` directly — use Scene methods (play, wait, add, remove)