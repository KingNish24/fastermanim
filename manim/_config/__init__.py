"""Set the global config and logger.

Uses lazy singleton initialization to defer expensive config parsing
until first access, reducing cold import time.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

__all__ = [
    "tempconfig",
]

# Lazy singletons - each initialized independently on first access
_UNSET = object()
__parser = None
_parser_initialized = False
__logger = None
_logger_initialized = False
__console = None
__error_console = None
__cli_ctx_settings = None
_cli_ctx_initialized = False
_config_initialized = False
__config = None
__frame = None
_frame_initialized = False


def _ensure_parser():
    """Initialize the config parser (cheap, no heavy deps)."""
    global __parser, _parser_initialized
    if not _parser_initialized:
        from .utils import make_config_parser
        __parser = make_config_parser()
        _parser_initialized = True
    return __parser


def _ensure_config():
    """Initialize ManimConfig (needs parser, but NOT rich/cloup)."""
    global __config, _config_initialized
    if not _config_initialized:
        import logging

        from .utils import ManimConfig
        parser = _ensure_parser()
        # NOTE: parse_cli_ctx is deferred to _ensure_cli_ctx to avoid
        # pulling in cloup → rich during config access
        logging.getLogger("PIL").setLevel(logging.INFO)
        logging.getLogger("matplotlib").setLevel(logging.INFO)
        __config = ManimConfig().digest_parser(parser)
        _config_initialized = True
    return __config


def _ensure_cli_ctx():
    """Initialize cli_ctx_settings (needs parser + cloup → rich)."""
    global __cli_ctx_settings, _cli_ctx_initialized
    if not _cli_ctx_initialized:
        from .cli_colors import parse_cli_ctx
        parser = _ensure_parser()
        __cli_ctx_settings = parse_cli_ctx(parser["CLI_CTX"])
        _cli_ctx_initialized = True
    return __cli_ctx_settings


def _ensure_logger():
    """Initialize logger/console/error_console (needs parser + rich)."""
    global __logger, __console, __error_console, _logger_initialized
    if not _logger_initialized:
        from .logger_utils import make_logger
        parser = _ensure_parser()
        __logger, __console, __error_console = make_logger(
            parser["logger"],
            parser["CLI"]["verbosity"],
        )
        _logger_initialized = True
    return __logger, __console, __error_console


def _ensure_frame():
    """Initialize ManimFrame (needs config)."""
    global __frame, _frame_initialized
    if not _frame_initialized:
        from .utils import ManimFrame
        config = _ensure_config()
        __frame = ManimFrame(config)
        _frame_initialized = True
    return __frame


def __getattr__(name: str):
    """Lazily load config objects when first accessed."""
    if name == "logger":
        return _ensure_logger()[0]
    elif name == "console":
        return _ensure_logger()[1]
    elif name == "error_console":
        return _ensure_logger()[2]
    elif name == "cli_ctx_settings":
        return _ensure_cli_ctx()
    elif name == "config":
        return _ensure_config()
    elif name == "frame":
        return _ensure_frame()

    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


# This has to go here because it needs access to this module's config
@contextmanager
def tempconfig(temp: ManimConfig | dict[str, Any]) -> Generator[None, None, None]:
    """Temporarily modifies the global ``config`` object using a context manager.

    Inside the ``with`` statement, the modified config will be used.  After
    context manager exits, the config will be restored to its original state.

    Parameters
    ----------
    temp
        Object whose keys will be used to temporarily update the global
        ``config``.

    Examples
    --------

    Use ``with tempconfig({...})`` to temporarily change the default values of
    certain config options.

    .. code:: pycon

       >>> config["frame_height"]
       8.0
       >>> with tempconfig({"frame_height": 100.0}):
       ...     print(config["frame_height"])
       100.0
       >>> config["frame_height"]
       8.0

    """
    _ensure_config()

    temp = {k: v for k, v in temp.items() if k in __config}

    # In order to change the config that every module has access to, use
    # update(), DO NOT use assignment.  Assigning config = some_dict will just
    # make the local variable named config point to a new dictionary, it will
    # NOT change the dictionary that every module has a reference to.
    original = __config.copy()
    __config.update(temp)
    try:
        yield
    finally:
        __config.update(original)  # update, not assignment!
