#!/usr/bin/env python
"""Lazy-loading entry point for manim.

This module defers importing submodules until their symbols are first
accessed. This dramatically reduces startup time for one-shot rendering.
"""
from __future__ import annotations

# __version__ is resolved lazily via __getattr__ to defer importlib.metadata (~266ms)
_VERSION_LOADED = False
_UNSET = object()  # sentinel to distinguish "not yet loaded" from module-level attr


# isort: off

# Importing the config module should be the first thing we do, since other
# modules depend on the global config dict for initialization.
from ._config import *

# many scripts depend on this -> has to be loaded first
# NOTE: commands is now fully lazy-loaded via _LAZY_MODULES below

# isort: on

__all__ = ['AS2700', 'AbstractImageMobject', 'Add', 'AddTextLetterByLetter', 'AddTextWordByWord', 'Angle', 'AnimatedBoundary', 'Animation', 'AnimationGroup', 'AnnotationDot', 'AnnularSector', 'Annulus', 'ApplyComplexFunction', 'ApplyFunction', 'ApplyMatrix', 'ApplyMethod', 'ApplyPointwiseFunction', 'ApplyPointwiseFunctionToCenter', 'ApplyWave', 'Arc', 'ArcBetweenPoints', 'ArcBrace', 'ArcPolygon', 'ArcPolygonFromArcs', 'Arrow', 'ArrowCircleFilledTip', 'ArrowCircleTip', 'ArrowSquareFilledTip', 'ArrowSquareTip', 'ArrowTip', 'ArrowTriangleFilledTip', 'ArrowTriangleTip', 'ArrowVectorField', 'Axes', 'BLACK', 'BLUE', 'BLUE_A', 'BLUE_B', 'BLUE_C', 'BLUE_D', 'BLUE_E', 'BOLD', 'BOOK', 'BS381', 'BackgroundColoredVMobjectDisplayer', 'BackgroundRectangle', 'BarChart', 'Blink', 'Brace', 'BraceBetweenPoints', 'BraceLabel', 'BraceText', 'Broadcast', 'BulletedList', 'CHOOSE_NUMBER_MESSAGE', 'CONTEXT_SETTINGS', 'CTRL_VALUE', 'CairoRenderer', 'Camera', 'CapStyleType', 'ChangeDecimalToValue', 'ChangeSpeed', 'ChangingDecimal', 'Circle', 'Circumscribe', 'ClockwiseTransform', 'Code', 'ComplexHomotopy', 'ComplexPlane', 'ComplexValueTracker', 'ConvexHull', 'CoordinateSystem', 'CounterclockwiseTransform', 'Create', 'Cross', 'CubicBezier', 'CurvedArrow', 'CurvedDoubleArrow', 'CurvesAsSubmobjects', 'Cutout', 'CyclicReplace', 'DARKER_GRAY', 'DARKER_GREY', 'DARK_BLUE', 'DARK_BROWN', 'DARK_GRAY', 'DARK_GREY', 'DEFAULT_ARROW_TIP_LENGTH', 'DEFAULT_DASH_LENGTH', 'DEFAULT_DOT_RADIUS', 'DEFAULT_FONT_SIZE', 'DEFAULT_MOBJECT_TO_EDGE_BUFFER', 'DEFAULT_MOBJECT_TO_MOBJECT_BUFFER', 'DEFAULT_POINTWISE_FUNCTION_RUN_TIME', 'DEFAULT_POINT_DENSITY_1D', 'DEFAULT_POINT_DENSITY_2D', 'DEFAULT_QUALITY', 'DEFAULT_SMALL_DOT_RADIUS', 'DEFAULT_STROKE_WIDTH', 'DEFAULT_WAIT_TIME', 'DEGREES', 'DL', 'DOWN', 'DR', 'DVIPSNAMES', 'DashedLine', 'DashedVMobject', 'DecimalMatrix', 'DecimalNumber', 'DecimalTable', 'DefaultSectionType', 'DiGraph', 'DictAsObject', 'Difference', 'Dot', 'DoubleArrow', 'DrawBorderThenFill', 'EPILOG', 'Elbow', 'Ellipse', 'Exclusion', 'FadeIn', 'FadeOut', 'FadeToColor', 'FadeTransform', 'FadeTransformPieces', 'Flash', 'FocusOn', 'FullScreenRectangle', 'FunctionGraph', 'GOLD', 'GOLD_A', 'GOLD_B', 'GOLD_C', 'GOLD_D', 'GOLD_E', 'GRAY', 'GRAY_A', 'GRAY_B', 'GRAY_BROWN', 'GRAY_C', 'GRAY_D', 'GRAY_E', 'GREEN', 'GREEN_A', 'GREEN_B', 'GREEN_C', 'GREEN_D', 'GREEN_E', 'GREY', 'GREY_A', 'GREY_B', 'GREY_BROWN', 'GREY_C', 'GREY_D', 'GREY_E', 'Graph', 'Group', 'GrowArrow', 'GrowFromCenter', 'GrowFromEdge', 'GrowFromPoint', 'HEAVY', 'Homotopy', 'IN', 'INVALID_NUMBER_MESSAGE', 'ITALIC', 'ImageMobject', 'ImageMobjectFromCamera', 'ImplicitFunction', 'Indicate', 'Integer', 'IntegerMatrix', 'IntegerTable', 'Intersection', 'LARGE_BUFF', 'LEFT', 'LIGHT', 'LIGHTER_GRAY', 'LIGHTER_GREY', 'LIGHT_BROWN', 'LIGHT_GRAY', 'LIGHT_GREY', 'LIGHT_PINK', 'LOGO_BLACK', 'LOGO_BLUE', 'LOGO_GREEN', 'LOGO_RED', 'LOGO_WHITE', 'Label', 'LabeledArrow', 'LabeledDot', 'LabeledLine', 'LabeledPolygram', 'LaggedStart', 'LaggedStartMap', 'Line', 'LineJointType', 'LinearBase', 'LinearTransformationScene', 'LogBase', 'MAROON', 'MAROON_A', 'MAROON_B', 'MAROON_C', 'MAROON_D', 'MAROON_E', 'MEDIUM', 'MED_LARGE_BUFF', 'MED_SMALL_BUFF', 'MaintainPositionRelativeTo', 'ManimBanner', 'ManimColor', 'MappingCamera', 'MarkupText', 'MathTable', 'MathTex', 'Matrix', 'Mobject', 'Mobject1D', 'Mobject2D', 'MobjectMatrix', 'MobjectTable', 'MoveAlongPath', 'MoveToTarget', 'MovingCamera', 'MovingCameraScene', 'MultiCamera', 'NORMAL', 'NO_SCENE_MESSAGE', 'NumberLine', 'NumberPlane', 'OBLIQUE', 'ORANGE', 'ORIGIN', 'OUT', 'OldMultiCamera', 'PGroup', 'PI', 'PINK', 'PMobject', 'PURE_BLUE', 'PURE_GREEN', 'PURE_RED', 'PURPLE', 'PURPLE_A', 'PURPLE_B', 'PURPLE_C', 'PURPLE_D', 'PURPLE_E', 'Paragraph', 'ParametricFunction', 'PhaseFlow', 'Point', 'PointCloudDot', 'PolarPlane', 'Polygon', 'Polygram', 'QUALITIES', 'R3_to_complex', 'RED', 'RED_A', 'RED_B', 'RED_C', 'RED_D', 'RED_E', 'RESAMPLING_ALGORITHMS', 'RIGHT', 'Rectangle', 'RegularPolygon', 'RegularPolygram', 'RemoveTextLetterByLetter', 'RendererType', 'ReplacementTransform', 'Restore', 'RightAngle', 'Rotate', 'Rotating', 'RoundedRectangle', 'SCALE_FACTOR_PER_FONT_POINT', 'SCENE_NOT_FOUND_MESSAGE', 'SEMIBOLD', 'SEMILIGHT', 'SHIFT_VALUE', 'SMALL_BUFF', 'START_X', 'START_Y', 'SVGMobject', 'SVGNAMES', 'SampleSpace', 'ScaleInPlace', 'Scene', 'SceneFileWriter', 'ScreenRectangle', 'Section', 'Sector', 'ShowIncreasingSubsets', 'ShowPartial', 'ShowPassingFlash', 'ShowPassingFlashWithThinningStrokeWidth', 'ShowSubmobjectsOneByOne', 'ShrinkToCenter', 'SingleStringMathTex', 'SmoothedVectorizedHomotopy', 'SpinInFromNothing', 'SpiralIn', 'SplitScreenCamera', 'Square', 'Star', 'StealthTip', 'StreamLines', 'Succession', 'SurroundingRectangle', 'Swap', 'TAU', 'TEAL', 'TEAL_A', 'TEAL_B', 'TEAL_C', 'TEAL_D', 'TEAL_E', 'THIN', 'Table', 'TangentLine', 'TangentialArc', 'Tex', 'TexFontTemplates', 'TexTemplate', 'TexTemplateLibrary', 'Text', 'TipableVMobject', 'Title', 'TracedPath', 'Transform', 'TransformAnimations', 'TransformFromCopy', 'TransformMatchingShapes', 'TransformMatchingTex', 'Triangle', 'TypeWithCursor', 'UL', 'ULTRABOLD', 'ULTRAHEAVY', 'ULTRALIGHT', 'UP', 'UR', 'Uncreate', 'Underline', 'Union', 'unit', 'UnitInterval', 'UntypeWithCursor', 'Unwrite', 'UpdateFromAlphaFunc', 'UpdateFromFunc', 'VDict', 'VGroup', 'VMobject', 'VMobjectFromSVGPath', 'ValueTracker', 'Variable', 'Vector', 'VectorField', 'VectorScene', 'VectorizedPoint', 'WHITE', 'Wait', 'Wiggle', 'Write', 'X11', 'XKCD', 'X_AXIS', 'YELLOW', 'YELLOW_A', 'YELLOW_B', 'YELLOW_C', 'YELLOW_D', 'YELLOW_E', 'Y_AXIS', 'Z_AXIS', 'ZoomedScene', 'add_extension_if_not_present', 'adjacent_n_tuples', 'adjacent_pairs', 'all_elements_are_instances', 'always', 'always_redraw', 'always_rotate', 'always_shift', 'angle_axis_from_quaternion', 'angle_between_vectors', 'angle_of_vector', 'assert_is_mobject_method', 'bezier', 'bezier_remap', 'binary_search', 'cartesian_to_spherical', 'center_of_mass', 'change_to_rgba_array', 'choose', 'clip', 'clockwise_path', 'compass_directions', 'complex_func_to_R3_func', 'complex_to_R3', 'concatenate_lists', 'counterclockwise_path', 'cross2d', 'cycle_animation', 'double_smooth', 'drag_pixels', 'earclip_triangulation', 'ensure_executable', 'exponential_decay', 'f_always', 'find_intersection', 'get_cached_wav_file_path', 'get_det_text', 'get_full_raster_image_path', 'get_full_sound_file_path', 'get_smooth_cubic_bezier_handle_points', 'get_unit_normal', 'get_winding_number', 'guarantee_empty_existence', 'guarantee_existence', 'index_labels', 'integer_interpolate', 'interpolate', 'inverse_interpolate', 'invert_image', 'is_closed', 'is_gif_format', 'is_mov_format', 'is_mp4_format', 'is_png_format', 'is_webm_format', 'line_intersection', 'linear', 'lingering', 'list_difference_update', 'list_update', 'listify', 'make_even', 'make_even_by_cycling', 'match_interpolate', 'matrix_to_mobject', 'matrix_to_tex_string', 'merge_dicts_recursively', 'mid', 'midpoint', 'modify_atime', 'normalize', 'not_quite_there', 'np', 'open_file', 'override_animate', 'override_animation', 'partial_bezier_points', 'path_along_arc', 'perpendicular_bisector', 'point_lies_on_bezier', 'print_family', 'proportions_along_bezier_curve_for_point', 'quaternion_conjugate', 'quaternion_from_angle_axis', 'quaternion_mult', 'rate_functions', 'register_font', 'regular_vertices', 'remove_list_redundancies', 'remove_nones', 'rotate_vector', 'rotation_about_z', 'rotation_matrix', 'running_start', 'rush_from', 'rush_into', 'seek_full_path_from_defaults', 'shoelace', 'shoelace_direction', 'sigmoid', 'slow_into', 'smooth', 'smoothererstep', 'smootherstep', 'smoothstep', 'spherical_to_cartesian', 'split_bezier', 'squish_rate_func', 'straight_path', 'stretch_array_to_length', 'subdivide_bezier', 'there_and_back', 'there_and_back_with_pause', 'thick_diagonal', 'tuplify', 'turn_animation_into_updater', 'update_dict_recursively', 'wiggle', 'write_to_movie', 'z_to_vector']


def __getattr__(name: str):
    """Lazily load submodule symbols when first accessed."""
    _LAZY_MODULES = {
        "AbstractImageMobject": "manim.mobject.types.image_mobject",
        "Add": "manim.animation.animation",
        "AddTextLetterByLetter": "manim.animation.creation",
        "AddTextWordByWord": "manim.animation.creation",
        "Angle": "manim.mobject.geometry.line",
        "AnimatedBoundary": "manim.animation.changing",
        "Animation": "manim.animation.animation",
        "AnimationGroup": "manim.animation.composition",
        "AnnotationDot": "manim.mobject.geometry.arc",
        "AnnularSector": "manim.mobject.geometry.arc",
        "Annulus": "manim.mobject.geometry.arc",
        "ApplyComplexFunction": "manim.animation.transform",
        "ApplyFunction": "manim.animation.transform",
        "ApplyMatrix": "manim.animation.transform",
        "ApplyMethod": "manim.animation.transform",
        "ApplyPointwiseFunction": "manim.animation.transform",
        "ApplyPointwiseFunctionToCenter": "manim.animation.transform",
        "ApplyWave": "manim.animation.indication",
        "Arc": "manim.mobject.geometry.arc",
        "ArcBetweenPoints": "manim.mobject.geometry.arc",
        "ArcBrace": "manim.mobject.svg.brace",
        "ArcPolygon": "manim.mobject.geometry.arc",
        "ArcPolygonFromArcs": "manim.mobject.geometry.arc",
        "Arrow": "manim.mobject.geometry.line",
        "ArrowCircleFilledTip": "manim.mobject.geometry.tips",
        "ArrowCircleTip": "manim.mobject.geometry.tips",
        "ArrowSquareFilledTip": "manim.mobject.geometry.tips",
        "ArrowSquareTip": "manim.mobject.geometry.tips",
        "ArrowTip": "manim.mobject.geometry.tips",
        "ArrowTriangleFilledTip": "manim.mobject.geometry.tips",
        "ArrowTriangleTip": "manim.mobject.geometry.tips",
        "ArrowVectorField": "manim.mobject.vector_field",
        "Axes": "manim.mobject.graphing.coordinate_systems",
        "BOLD": "manim.constants",
        "BOOK": "manim.constants",
        "BackgroundColoredVMobjectDisplayer": "manim.camera.camera",
        "BackgroundRectangle": "manim.mobject.geometry.shape_matchers",
        "BarChart": "manim.mobject.graphing.probability",
        "Blink": "manim.animation.indication",
        "Brace": "manim.mobject.svg.brace",
        "BraceBetweenPoints": "manim.mobject.svg.brace",
        "BraceLabel": "manim.mobject.svg.brace",
        "BraceText": "manim.mobject.svg.brace",
        "Broadcast": "manim.animation.specialized",
        "BulletedList": "manim.mobject.text.tex_mobject",
        "CHOOSE_NUMBER_MESSAGE": "manim.constants",
        "CONTEXT_SETTINGS": "manim.constants",
        "CTRL_VALUE": "manim.constants",
        "CairoRenderer": "manim.renderer.cairo_renderer",
        "Camera": "manim.camera.camera",
        "CapStyleType": "manim.constants",
        "ChangeDecimalToValue": "manim.animation.numbers",
        "ChangeSpeed": "manim.animation.speedmodifier",
        "ChangingDecimal": "manim.animation.numbers",
        "Circle": "manim.mobject.geometry.arc",
        "Circumscribe": "manim.animation.indication",
        "ClockwiseTransform": "manim.animation.transform",
        "Code": "manim.mobject.text.code_mobject",
        "ComplexHomotopy": "manim.animation.movement",
        "ComplexPlane": "manim.mobject.graphing.coordinate_systems",
        "ComplexValueTracker": "manim.mobject.value_tracker",
        "ConvexHull": "manim.mobject.geometry.polygram",
        "CoordinateSystem": "manim.mobject.graphing.coordinate_systems",
        "CounterclockwiseTransform": "manim.animation.transform",
        "Create": "manim.animation.creation",
        "Cross": "manim.mobject.geometry.shape_matchers",
        "CubicBezier": "manim.mobject.geometry.arc",
        "CurvedArrow": "manim.mobject.geometry.arc",
        "CurvedDoubleArrow": "manim.mobject.geometry.arc",
        "CurvesAsSubmobjects": "manim.mobject.types.vectorized_mobject",
        "Cutout": "manim.mobject.geometry.polygram",
        "CyclicReplace": "manim.animation.transform",
        "DEFAULT_ARROW_TIP_LENGTH": "manim.constants",
        "DEFAULT_DASH_LENGTH": "manim.constants",
        "DEFAULT_DOT_RADIUS": "manim.constants",
        "DEFAULT_FONT_SIZE": "manim.constants",
        "DEFAULT_MOBJECT_TO_EDGE_BUFFER": "manim.constants",
        "DEFAULT_MOBJECT_TO_MOBJECT_BUFFER": "manim.constants",
        "DEFAULT_POINTWISE_FUNCTION_RUN_TIME": "manim.constants",
        "DEFAULT_POINT_DENSITY_1D": "manim.constants",
        "DEFAULT_POINT_DENSITY_2D": "manim.constants",
        "DEFAULT_QUALITY": "manim.constants",
        "DEFAULT_SMALL_DOT_RADIUS": "manim.constants",
        "DEFAULT_STROKE_WIDTH": "manim.constants",
        "DEFAULT_WAIT_TIME": "manim.constants",
        "DEGREES": "manim.constants",
        "DL": "manim.constants",
        "DOWN": "manim.constants",
        "DR": "manim.constants",
        "DashedLine": "manim.mobject.geometry.line",
        "DashedVMobject": "manim.mobject.types.vectorized_mobject",
        "DecimalMatrix": "manim.mobject.matrix",
        "DecimalNumber": "manim.mobject.text.numbers",
        "DecimalTable": "manim.mobject.table",
        "DefaultSectionType": "manim.scene.section",
        "DiGraph": "manim.mobject.graph",
        "DictAsObject": "manim.utils.config_ops",
        "Difference": "manim.mobject.geometry.boolean_ops",
        "Dot": "manim.mobject.geometry.arc",
        "DoubleArrow": "manim.mobject.geometry.line",
        "DrawBorderThenFill": "manim.animation.creation",
        "EPILOG": "manim.constants",
        "Elbow": "manim.mobject.geometry.line",
        "Ellipse": "manim.mobject.geometry.arc",
        "Exclusion": "manim.mobject.geometry.boolean_ops",
        "FadeIn": "manim.animation.fading",
        "FadeOut": "manim.animation.fading",
        "FadeToColor": "manim.animation.transform",
        "FadeTransform": "manim.animation.transform",
        "FadeTransformPieces": "manim.animation.transform",
        "Flash": "manim.animation.indication",
        "FocusOn": "manim.animation.indication",
        "FullScreenRectangle": "manim.mobject.frame",
        "FunctionGraph": "manim.mobject.graphing.functions",
        "Graph": "manim.mobject.graph",
        "Group": "manim.mobject.mobject",
        "GrowArrow": "manim.animation.growing",
        "GrowFromCenter": "manim.animation.growing",
        "GrowFromEdge": "manim.animation.growing",
        "GrowFromPoint": "manim.animation.growing",
        "HEAVY": "manim.constants",
        "Homotopy": "manim.animation.movement",
        "IN": "manim.constants",
        "INVALID_NUMBER_MESSAGE": "manim.constants",
        "ITALIC": "manim.constants",
        "ImageMobject": "manim.mobject.types.image_mobject",
        "ImageMobjectFromCamera": "manim.mobject.types.image_mobject",
        "ImplicitFunction": "manim.mobject.graphing.functions",
        "Indicate": "manim.animation.indication",
        "Integer": "manim.mobject.text.numbers",
        "IntegerMatrix": "manim.mobject.matrix",
        "IntegerTable": "manim.mobject.table",
        "Intersection": "manim.mobject.geometry.boolean_ops",
        "LARGE_BUFF": "manim.constants",
        "LEFT": "manim.constants",
        "LIGHT": "manim.constants",
        "Label": "manim.mobject.geometry.labeled",
        "LabeledArrow": "manim.mobject.geometry.labeled",
        "LabeledDot": "manim.mobject.geometry.arc",
        "LabeledLine": "manim.mobject.geometry.labeled",
        "LabeledPolygram": "manim.mobject.geometry.labeled",
        "LaggedStart": "manim.animation.composition",
        "LaggedStartMap": "manim.animation.composition",
        "Line": "manim.mobject.geometry.line",
        "LineJointType": "manim.constants",
        "LinearBase": "manim.mobject.graphing.scale",
        "LinearTransformationScene": "manim.scene.vector_space_scene",
        "LogBase": "manim.mobject.graphing.scale",
        "MEDIUM": "manim.constants",
        "MED_LARGE_BUFF": "manim.constants",
        "MED_SMALL_BUFF": "manim.constants",
        "MaintainPositionRelativeTo": "manim.animation.updaters.update",
        "ManimBanner": "manim.mobject.logo",
"ManimColor": "manim.utils.color.core",
        "MappingCamera": "manim.camera.mapping_camera",
        "MarkupText": "manim.mobject.text.text_mobject",
        "MathTable": "manim.mobject.table",
        "MathTex": "manim.mobject.text.tex_mobject",
        "Matrix": "manim.mobject.matrix",
        "Mobject": "manim.mobject.mobject",
        "Mobject1D": "manim.mobject.types.point_cloud_mobject",
        "Mobject2D": "manim.mobject.types.point_cloud_mobject",
        "MobjectMatrix": "manim.mobject.matrix",
        "MobjectTable": "manim.mobject.table",
        "MoveAlongPath": "manim.animation.movement",
        "MoveToTarget": "manim.animation.transform",
        "MovingCamera": "manim.camera.moving_camera",
        "MovingCameraScene": "manim.scene.moving_camera_scene",
        "MultiCamera": "manim.camera.multi_camera",
        "NORMAL": "manim.constants",
        "NO_SCENE_MESSAGE": "manim.constants",
        "NumberLine": "manim.mobject.graphing.number_line",
        "NumberPlane": "manim.mobject.graphing.coordinate_systems",
        "OBLIQUE": "manim.constants",
        "ORIGIN": "manim.constants",
        "OUT": "manim.constants",
        "OldMultiCamera": "manim.camera.mapping_camera",
        "PGroup": "manim.mobject.types.point_cloud_mobject",
        "PI": "manim.constants",
        "PMobject": "manim.mobject.types.point_cloud_mobject",
        "Paragraph": "manim.mobject.text.text_mobject",
        "ParametricFunction": "manim.mobject.graphing.functions",
        "PhaseFlow": "manim.animation.movement",
        "Point": "manim.mobject.types.point_cloud_mobject",
        "PointCloudDot": "manim.mobject.types.point_cloud_mobject",
        "PolarPlane": "manim.mobject.graphing.coordinate_systems",
        "Polygon": "manim.mobject.geometry.polygram",
        "Polygram": "manim.mobject.geometry.polygram",
        "QUALITIES": "manim.constants",
        "R3_to_complex": "manim.utils.space_ops",
        "RESAMPLING_ALGORITHMS": "manim.constants",
        "RIGHT": "manim.constants",
        "Rectangle": "manim.mobject.geometry.polygram",
        "RegularPolygon": "manim.mobject.geometry.polygram",
        "RegularPolygram": "manim.mobject.geometry.polygram",
        "RemoveTextLetterByLetter": "manim.animation.creation",
        "RendererType": "manim.constants",
        "ReplacementTransform": "manim.animation.transform",
        "Restore": "manim.animation.transform",
        "RightAngle": "manim.mobject.geometry.line",
        "Rotate": "manim.animation.rotation",
        "Rotating": "manim.animation.rotation",
        "RoundedRectangle": "manim.mobject.geometry.polygram",
        "SCALE_FACTOR_PER_FONT_POINT": "manim.constants",
        "SCENE_NOT_FOUND_MESSAGE": "manim.constants",
        "SEMIBOLD": "manim.constants",
        "SEMILIGHT": "manim.constants",
        "SHIFT_VALUE": "manim.constants",
        "SMALL_BUFF": "manim.constants",
        "START_X": "manim.constants",
        "START_Y": "manim.constants",
        "SVGMobject": "manim.mobject.svg.svg_mobject",
        "SampleSpace": "manim.mobject.graphing.probability",
        "ScaleInPlace": "manim.animation.transform",
        "Scene": "manim.scene.scene",
        "SceneFileWriter": "manim.scene.scene_file_writer",
        "ScreenRectangle": "manim.mobject.frame",
        "Section": "manim.scene.section",
        "Sector": "manim.mobject.geometry.arc",
        "ShowIncreasingSubsets": "manim.animation.creation",
        "ShowPartial": "manim.animation.creation",
        "ShowPassingFlash": "manim.animation.indication",
        "ShowPassingFlashWithThinningStrokeWidth": "manim.animation.indication",
        "ShowSubmobjectsOneByOne": "manim.animation.creation",
        "ShrinkToCenter": "manim.animation.transform",
        "SingleStringMathTex": "manim.mobject.text.tex_mobject",
        "SmoothedVectorizedHomotopy": "manim.animation.movement",
        "SpinInFromNothing": "manim.animation.growing",
        "SpiralIn": "manim.animation.creation",
        "SplitScreenCamera": "manim.camera.mapping_camera",
        "Square": "manim.mobject.geometry.polygram",
        "Star": "manim.mobject.geometry.polygram",
        "StealthTip": "manim.mobject.geometry.tips",
        "StreamLines": "manim.mobject.vector_field",
        "Succession": "manim.animation.composition",
        "SurroundingRectangle": "manim.mobject.geometry.shape_matchers",
        "Swap": "manim.animation.transform",
        "TAU": "manim.constants",
        "THIN": "manim.constants",
        "Table": "manim.mobject.table",
        "TangentLine": "manim.mobject.geometry.line",
        "TangentialArc": "manim.mobject.geometry.arc",
        "Tex": "manim.mobject.text.tex_mobject",
        "TexFontTemplates": "manim.utils.tex_templates",
        "TexTemplate": "manim.utils.tex",
        "TexTemplateLibrary": "manim.utils.tex_templates",
        "Text": "manim.mobject.text.text_mobject",
        "TipableVMobject": "manim.mobject.geometry.arc",
        "Title": "manim.mobject.text.tex_mobject",
        "TracedPath": "manim.animation.changing",
        "Transform": "manim.animation.transform",
        "TransformAnimations": "manim.animation.transform",
        "TransformFromCopy": "manim.animation.transform",
        "TransformMatchingShapes": "manim.animation.transform_matching_parts",
        "TransformMatchingTex": "manim.animation.transform_matching_parts",
        "Triangle": "manim.mobject.geometry.polygram",
        "TypeWithCursor": "manim.animation.creation",
        "UL": "manim.constants",
        "ULTRABOLD": "manim.constants",
        "ULTRAHEAVY": "manim.constants",
        "ULTRALIGHT": "manim.constants",
        "UP": "manim.constants",
        "UR": "manim.constants",
        "Uncreate": "manim.animation.creation",
        "Underline": "manim.mobject.geometry.shape_matchers",
        "Union": "manim.mobject.geometry.boolean_ops",
        "UnitInterval": "manim.mobject.graphing.number_line",
        "UntypeWithCursor": "manim.animation.creation",
        "Unwrite": "manim.animation.creation",
        "UpdateFromAlphaFunc": "manim.animation.updaters.update",
        "UpdateFromFunc": "manim.animation.updaters.update",
        "VDict": "manim.mobject.types.vectorized_mobject",
        "VGroup": "manim.mobject.types.vectorized_mobject",
        "VMobject": "manim.mobject.types.vectorized_mobject",
        "VMobjectFromSVGPath": "manim.mobject.svg.svg_mobject",
        "ValueTracker": "manim.mobject.value_tracker",
        "Variable": "manim.mobject.text.numbers",
        "Vector": "manim.mobject.geometry.line",
        "VectorField": "manim.mobject.vector_field",
        "VectorScene": "manim.scene.vector_space_scene",
        "VectorizedPoint": "manim.mobject.types.vectorized_mobject",
        "Wait": "manim.animation.animation",
        "Wiggle": "manim.animation.indication",
        "Write": "manim.animation.creation",
        "X_AXIS": "manim.constants",
        "Y_AXIS": "manim.constants",
        "Z_AXIS": "manim.constants",
        "ZoomedScene": "manim.scene.zoomed_scene",
        "add_extension_if_not_present": "manim.utils.file_ops",
        "adjacent_n_tuples": "manim.utils.iterables",
        "adjacent_pairs": "manim.utils.iterables",
        "all_elements_are_instances": "manim.utils.iterables",
        "always": "manim.animation.updaters.mobject_update_utils",
        "always_redraw": "manim.animation.updaters.mobject_update_utils",
        "always_rotate": "manim.animation.updaters.mobject_update_utils",
        "always_shift": "manim.animation.updaters.mobject_update_utils",
        # Palette modules — re-exported from manim.utils.color (their __getattr__ handles the lazy load)
        "AS2700": "manim.utils.color",
        "BS381": "manim.utils.color",
        "DVIPSNAMES": "manim.utils.color",
        "SVGNAMES": "manim.utils.color",
        "X11": "manim.utils.color",
        "XKCD": "manim.utils.color",
        "angle_axis_from_quaternion": "manim.utils.space_ops",
        "angle_between_vectors": "manim.utils.space_ops",
        "angle_of_vector": "manim.utils.space_ops",
        "assert_is_mobject_method": "manim.animation.updaters.mobject_update_utils",
        "bezier": "manim.utils.bezier",
        "bezier_remap": "manim.utils.bezier",
        "binary_search": "manim.utils.simple_functions",
        "capture": "manim.utils.commands",
        "cartesian_to_spherical": "manim.utils.space_ops",
        "center_of_mass": "manim.utils.space_ops",
        "change_to_rgba_array": "manim.utils.images",
        "choose": "manim.utils.simple_functions",
        "clip": "manim.utils.simple_functions",
        "clockwise_path": "manim.utils.paths",
        "compass_directions": "manim.utils.space_ops",
        "complex_func_to_R3_func": "manim.utils.space_ops",
        "complex_to_R3": "manim.utils.space_ops",
        "concatenate_lists": "manim.utils.iterables",
        "counterclockwise_path": "manim.utils.paths",
        "cross2d": "manim.utils.space_ops",
        "cycle_animation": "manim.animation.updaters.mobject_update_utils",
        "double_smooth": "manim.utils.rate_functions",
        "drag_pixels": "manim.utils.images",
        "earclip_triangulation": "manim.utils.space_ops",
        "ensure_executable": "manim.utils.file_ops",
        "exponential_decay": "manim.utils.rate_functions",
        "f_always": "manim.animation.updaters.mobject_update_utils",
        "find_intersection": "manim.utils.space_ops",
        "get_cached_wav_file_path": "manim.utils.sounds",
        "get_det_text": "manim.mobject.matrix",
        "get_dir_layout": "manim.utils.commands",
        "get_full_raster_image_path": "manim.utils.images",
        "get_full_sound_file_path": "manim.utils.sounds",
        "get_video_metadata": "manim.utils.commands",
        "get_smooth_cubic_bezier_handle_points": "manim.utils.bezier",
        "get_unit_normal": "manim.utils.space_ops",
        "get_winding_number": "manim.utils.space_ops",
        "guarantee_empty_existence": "manim.utils.file_ops",
        "guarantee_existence": "manim.utils.file_ops",
        "index_labels": "manim.utils.debug",
        "integer_interpolate": "manim.utils.bezier",
        "interpolate": "manim.utils.bezier",
        "inverse_interpolate": "manim.utils.bezier",
        "invert_image": "manim.utils.images",
        "is_closed": "manim.utils.bezier",
        "is_gif_format": "manim.utils.file_ops",
        "is_mov_format": "manim.utils.file_ops",
        "is_mp4_format": "manim.utils.file_ops",
        "is_png_format": "manim.utils.file_ops",
        "is_webm_format": "manim.utils.file_ops",
        "line_intersection": "manim.utils.space_ops",
        "linear": "manim.utils.rate_functions",
        "lingering": "manim.utils.rate_functions",
        "list_difference_update": "manim.utils.iterables",
        "list_update": "manim.utils.iterables",
        "listify": "manim.utils.iterables",
        "make_even": "manim.utils.iterables",
        "make_even_by_cycling": "manim.utils.iterables",
        "match_interpolate": "manim.utils.bezier",
        "matrix_to_mobject": "manim.mobject.matrix",
        "matrix_to_tex_string": "manim.mobject.matrix",
        "merge_dicts_recursively": "manim.utils.config_ops",
        "mid": "manim.utils.bezier",
        "midpoint": "manim.utils.space_ops",
        "modify_atime": "manim.utils.file_ops",
        "normalize": "manim.utils.space_ops",
        "not_quite_there": "manim.utils.rate_functions",
        "open_file": "manim.utils.file_ops",
        "override_animate": "manim.mobject.mobject",
        "override_animation": "manim.animation.animation",
        "partial_bezier_points": "manim.utils.bezier",
        "path_along_arc": "manim.utils.paths",
        "perpendicular_bisector": "manim.utils.space_ops",
        "point_lies_on_bezier": "manim.utils.bezier",
        "print_family": "manim.utils.debug",
        "proportions_along_bezier_curve_for_point": "manim.utils.bezier",
        "quaternion_conjugate": "manim.utils.space_ops",
        "quaternion_from_angle_axis": "manim.utils.space_ops",
        "quaternion_mult": "manim.utils.space_ops",
        "register_font": "manim.mobject.text.text_mobject",
        "regular_vertices": "manim.utils.space_ops",
        "remove_list_redundancies": "manim.utils.iterables",
        "remove_nones": "manim.utils.iterables",
        "rotate_vector": "manim.utils.space_ops",
        "rotation_about_z": "manim.utils.space_ops",
        "rotation_matrix": "manim.utils.space_ops",
        "running_start": "manim.utils.rate_functions",
        "rush_from": "manim.utils.rate_functions",
        "rush_into": "manim.utils.rate_functions",
        "seek_full_path_from_defaults": "manim.utils.file_ops",
        "shoelace": "manim.utils.space_ops",
        "shoelace_direction": "manim.utils.space_ops",
        "sigmoid": "manim.utils.simple_functions",
        "slow_into": "manim.utils.rate_functions",
        "smooth": "manim.utils.rate_functions",
        "smoothererstep": "manim.utils.rate_functions",
        "smootherstep": "manim.utils.rate_functions",
        "smoothstep": "manim.utils.rate_functions",
        "spherical_to_cartesian": "manim.utils.space_ops",
        "split_bezier": "manim.utils.bezier",
        "squish_rate_func": "manim.utils.rate_functions",
        "straight_path": "manim.utils.paths",
        "stretch_array_to_length": "manim.utils.iterables",
        "subdivide_bezier": "manim.utils.bezier",
        "there_and_back": "manim.utils.rate_functions",
        "there_and_back_with_pause": "manim.utils.rate_functions",
        "thick_diagonal": "manim.utils.space_ops",
        "tuplify": "manim.utils.iterables",
        "turn_animation_into_updater": "manim.animation.updaters.mobject_update_utils",
        "update_dict_recursively": "manim.utils.config_ops",
        "wiggle": "manim.utils.rate_functions",
        "write_to_movie": "manim.utils.file_ops",
        "z_to_vector": "manim.utils.space_ops",
    }

    # Lazy-load __version__ via importlib.metadata (~266ms deferred)
    global _VERSION_LOADED
    if name == "__version__":
        if not _VERSION_LOADED:
            _VERSION_LOADED = True
            try:
                from importlib.metadata import version as _pkg_version
                ver = _pkg_version(__name__)
            except Exception:
                ver = "0.0.0+unknown"
            globals()["__version__"] = ver
            return ver
        return globals().get("__version__", "0.0.0+unknown")

    if name in _LAZY_MODULES:
        import importlib
        mod_path = _LAZY_MODULES[name]
        mod = importlib.import_module(mod_path)
        attr = getattr(mod, name)
        # Cache for subsequent fast access
        globals()[name] = attr
        return attr

    # Lazy-load numpy as `np`
    if name == "np":
        import numpy
        globals()["np"] = numpy
        return numpy

    # Lazy-load the entire `color`, `rate_functions`, and `unit` submodules
    if name in ("color", "rate_functions", "unit"):
        import importlib
        mod = importlib.import_module(f"manim.utils.{name}")
        globals()[name] = mod
        return mod

    # Lazy-load cli_ctx_settings from _config (avoids pulling cloup → rich at import time)
    if name == "cli_ctx_settings":
        from ._config import _ensure_cli_ctx
        val = _ensure_cli_ctx()
        globals()["cli_ctx_settings"] = val
        return val

    # Lazy-load logger/console/error_console from _config (avoids pulling rich at import time)
    if name in ("logger", "console", "error_console"):
        from ._config import _ensure_logger
        _logger, _console, _error_console = _ensure_logger()
        globals()["logger"] = _logger
        globals()["console"] = _console
        globals()["error_console"] = _error_console
        return globals()[name]

    # Lazy-load config and frame from _config (avoids pulling _config.utils at import time)
    if name in ("config", "frame"):
        from ._config import _ensure_config, _ensure_frame
        _config = _ensure_config()
        _frame = _ensure_frame()
        globals()["config"] = _config
        globals()["frame"] = _frame
        return globals()[name]

    try:
        from .utils.color import _all_color_dict
        if name in _all_color_dict:
            return _all_color_dict[name]
    except ImportError:
        pass

    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return __all__ + sorted(globals().keys())


try:
    from IPython import get_ipython

    from .utils.ipython_magic import ManimMagic
except ImportError:
    pass
else:
    ipy = get_ipython()
    if ipy is not None:
        ipy.register_magics(ManimMagic)
