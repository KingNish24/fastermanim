"""Sound-related utility functions."""

from __future__ import annotations

import hashlib
from pathlib import Path
from tempfile import NamedTemporaryFile

__all__ = [
    "get_full_sound_file_path",
    "get_cached_wav_file_path",
]

from typing import TYPE_CHECKING

from .. import config
from ..utils.file_ops import seek_full_path_from_defaults

if TYPE_CHECKING:
    from pathlib import Path

    from manim.type_aliases import StrPath


# Still in use by add_sound() function in scene_file_writer.py
def get_full_sound_file_path(sound_file_name: StrPath) -> Path:
    return seek_full_path_from_defaults(
        sound_file_name,
        default_dir=config.get_dir("assets_dir"),
        extensions=[".wav", ".mp3"],
    )


def _wav_cache_dir() -> Path:
    cache_dir = config.get_dir("media_dir") / "audio_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir


def _wav_cache_key(sound_file_path: Path) -> str:
    file_stat = sound_file_path.stat()
    key_data = (
        sound_file_path.resolve(),
        file_stat.st_size,
        file_stat.st_mtime_ns,
    )
    hasher = hashlib.sha256()
    hasher.update(str(key_data).encode())
    return hasher.hexdigest()[:24]


def get_cached_wav_file_path(sound_file_path: Path) -> Path:
    """Return cached wav path for a sound source file."""
    if sound_file_path.suffix.lower() in {".wav", ".raw"}:
        return sound_file_path

    cache_file = _wav_cache_key(sound_file_path)
    cached_wav = _wav_cache_dir() / f"{cache_file}_{sound_file_path.stem}.wav"
    if cached_wav.exists():
        return cached_wav

    # Avoid importing this module at top-level to prevent circular imports.
    from ..scene.scene_file_writer import convert_audio

    # The wav extension is always used for the cache output.
    cache_dir = _wav_cache_dir()
    wav_file_path = Path(".")
    with NamedTemporaryFile(
        suffix=".wav",
        dir=str(cache_dir),
        delete=False,
    ) as wav_file:
        wav_file_path = Path(wav_file.name)

    try:
        convert_audio(sound_file_path, wav_file_path, "pcm_s16le")
        # Another process or thread can try to write the same cache file;
        # replace is atomic on the same filesystem.
        wav_file_path.replace(cached_wav)
    except Exception:
        if wav_file_path.exists():
            wav_file_path.unlink()
        raise
    else:
        if wav_file_path.exists():
            wav_file_path.unlink()

    return cached_wav
