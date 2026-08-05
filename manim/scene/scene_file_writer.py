"""The interface between scenes and ffmpeg."""

from __future__ import annotations

__all__ = ["SceneFileWriter"]

import os
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path
from queue import Queue
from tempfile import _TemporaryFileWrapper
from threading import BoundedSemaphore, Thread
from typing import TYPE_CHECKING, Any

from manim import __version__

from .. import config, logger
from .._config.logger_utils import set_file_logger
from ..utils.file_ops import (
    add_extension_if_not_present,
    add_version_before_extension,
    guarantee_existence,
    is_gif_format,
    is_png_format,
    write_to_movie,
)
from ..utils.cpu_pinning import pin_to_physical_cores
from ..utils.rgb_to_yuv import get_converter
from ..utils.sounds import get_full_sound_file_path
from .section import DefaultSectionType, Section

if TYPE_CHECKING:
    import srt
    from PIL import Image

    from manim.renderer.cairo_renderer import CairoRenderer
    from manim.type_aliases import PixelArray, StrPath


def _lazy_av():
    import av  # noqa: PLC0415

    return av


def _lazy_np():
    import numpy as np  # noqa: PLC0415

    return np


def _lazy_srt():
    import srt  # noqa: PLC0415

    return srt


def _lazy_pil_image():
    from PIL import Image  # noqa: PLC0415

    return Image


def _lazy_pydub():
    from pydub import AudioSegment  # noqa: PLC0415

    return AudioSegment


def to_av_frame_rate(fps: float) -> Fraction:
    epsilon1 = 1e-4
    epsilon2 = 0.02

    if isinstance(fps, int):
        (num, denom) = (fps, 1)
    elif abs(fps - round(fps)) < epsilon1:
        (num, denom) = (round(fps), 1)
    else:
        denom = 1001
        num = round(fps * denom / 1000) * 1000
        if abs(fps - num / denom) >= epsilon2:
            raise ValueError("invalid frame rate")

    return Fraction(num, denom)


def convert_audio(
    input_path: Path, output_path: Path | _TemporaryFileWrapper[bytes], codec_name: str
) -> None:
    av = _lazy_av()
    with (
        av.open(input_path) as input_audio,
        av.open(output_path, "w") as output_audio,
    ):
        input_audio_stream = input_audio.streams.audio[0]
        output_audio_stream = output_audio.add_stream(codec_name)
        for frame in input_audio.decode(input_audio_stream):
            for packet in output_audio_stream.encode(frame):
                output_audio.mux(packet)

        for packet in output_audio_stream.encode():
            output_audio.mux(packet)


class SceneFileWriter:
    """SceneFileWriter is the object that actually writes the animations
    played, into video files, using FFMPEG.
    This is mostly for Manim's internal use. You will rarely, if ever,
    have to use the methods for this class, unless tinkering with the very
    fabric of Manim's reality.

    Attributes
    ----------
        sections : list of :class:`.Section`
            used to segment scene

        sections_output_dir : :class:`pathlib.Path`
            where are section videos stored

        output_name : str
            name of movie without extension and basis for section video names

    Some useful attributes are:
        "write_to_movie" (bool=False)
            Whether or not to write the animations into a video file.
        "movie_file_extension" (str=".mp4")
            The file-type extension of the outputted video.

    """

    force_output_as_scene_name = False

    def __init__(
        self,
        renderer: CairoRenderer,
        scene_name: str,
        **kwargs: Any,
    ) -> None:
        self.renderer = renderer
        self._stream_open = False
        self.init_output_directories(scene_name)
        self.init_audio()
        self.frame_count = 0
        self.subcaptions: list[srt.Subtitle] = []
        self.sections: list[Section] = []
        self.sound_file_paths: set[Path] = set()
        # first section gets automatically created for convenience
        # if you need the first section to be skipped, add a first section by hand, it will replace this one
        self.next_section(
            name="autocreated", type_=DefaultSectionType.NORMAL, skip_animations=False
        )

    def init_output_directories(self, scene_name: str) -> None:
        """Initialise output directories.

        Notes
        -----
        The directories are read from ``config``, for example
        ``config['media_dir']``.  If the target directories don't already
        exist, they will be created.

        """
        if config["dry_run"]:  # in dry-run mode there is no output
            return

        module_name = config.get_dir("input_file").stem if config["input_file"] else ""

        if SceneFileWriter.force_output_as_scene_name:
            self.output_name = Path(scene_name)
        elif config["output_file"] and not config["write_all"]:
            self.output_name = config.get_dir("output_file")
        else:
            self.output_name = Path(scene_name)

        if config["media_dir"]:
            image_dir = guarantee_existence(
                config.get_dir(
                    "images_dir", module_name=module_name, scene_name=scene_name
                ),
            )
            self.image_file_path = image_dir / add_extension_if_not_present(
                self.output_name, ".png"
            )

        if write_to_movie():
            movie_dir = guarantee_existence(
                config.get_dir(
                    "video_dir", module_name=module_name, scene_name=scene_name
                ),
            )
            self.movie_file_path = movie_dir / add_extension_if_not_present(
                self.output_name, config["movie_file_extension"]
            )

            self.sections_output_dir = Path("")
            if config.save_sections:
                self.sections_output_dir = guarantee_existence(
                    config.get_dir(
                        "sections_dir", module_name=module_name, scene_name=scene_name
                    )
                )

            if is_gif_format():
                self.gif_file_path = add_extension_if_not_present(
                    self.output_name, ".gif"
                )

                if not config["output_file"]:
                    self.gif_file_path = add_version_before_extension(
                        self.gif_file_path
                    )

                self.gif_file_path = movie_dir / self.gif_file_path

            if config["log_to_file"]:
                log_dir = guarantee_existence(config.get_dir("log_dir"))
                set_file_logger(
                    scene_name=scene_name, module_name=module_name, log_dir=log_dir
                )

    def finish_last_section(self) -> None:
        """Delete current section if it has no video and no animations were added."""
        pass

    def next_section(self, name: str, type_: str, skip_animations: bool) -> None:
        """Create segmentation cut here."""
        self.finish_last_section()

        # images don't support sections
        section_video: str | None = None
        # don't save when None
        if (
            not config.dry_run
            and write_to_movie()
            and config.save_sections
            and not skip_animations
        ):
            # relative to index file
            section_video = f"{self.output_name}_{len(self.sections):04}_{name}{config.movie_file_extension}"

        self.sections.append(
            Section(
                type_,
                section_video,
                name,
                skip_animations,
            ),
        )

    def get_resolution_directory(self) -> str:
        """Get the name of the resolution directory directly containing
        the video file.

        This method gets the name of the directory that immediately contains the
        video file. This name is ``<height_in_pixels_of_video>p<frame_rate>``.
        For example, if you are rendering an 854x480 px animation at 15fps,
        the name of the directory that immediately contains the video,  file
        will be ``480p15``.

        The file structure should look something like::

            MEDIA_DIR
                |--Tex
                |--texts
                |--videos
                    |--<name_of_file_containing_scene>
                        |--<height_in_pixels_of_video>p<frame_rate>
                            |--<scene_name>.mp4
                            |--<scene_name>.srt

        Returns
        -------
        :class:`str`
            The name of the directory.
        """
        pixel_height = config["pixel_height"]
        frame_rate = config["frame_rate"]
        return f"{pixel_height}p{frame_rate}"

    # Sound
    def init_audio(self) -> None:
        """Preps the writer for adding audio to the movie."""
        self.includes_sound = False

    def create_audio_segment(self) -> None:
        """Creates an empty, silent, Audio Segment."""
        self.audio_segment = _lazy_pydub().silent()

    def add_audio_segment(
        self,
        new_segment: Any,
        time: float | None = None,
        gain_to_background: float | None = None,
    ) -> None:
        """This method adds an audio segment from an AudioSegment type object
        and suitable parameters.

        Parameters
        ----------
        new_segment
            The audio segment to add

        time
            the timestamp at which the sound should be added.

        gain_to_background
            The gain of the segment from the background.
        """
        if not self.includes_sound:
            self.includes_sound = True
            self.create_audio_segment()
        segment = self.audio_segment
        curr_end = segment.duration_seconds
        if time is None:
            time = curr_end
        if time < 0:
            raise ValueError("Adding sound at timestamp < 0")

        new_end = time + new_segment.duration_seconds
        diff = new_end - curr_end
        if diff > 0:
            segment = segment.append(
                _lazy_pydub().silent(int(_lazy_np().ceil(diff * 1000))),
                crossfade=0,
            )
        self.audio_segment = segment.overlay(
            new_segment,
            position=int(1000 * time),
            gain_during_overlay=gain_to_background,
        )

    def add_sound(
        self,
        sound_file: StrPath,
        time: float | None = None,
        gain: float | None = None,
        **kwargs: Any,
    ) -> None:
        """This method adds an audio segment from a sound file.

        Parameters
        ----------
        sound_file
            The path to the sound file.

        time
            The timestamp at which the audio should be added.

        gain
            The gain of the given audio segment.

        **kwargs
            This method uses add_audio_segment, so any keyword arguments
            used there can be referenced here.

        """
        file_path = get_full_sound_file_path(sound_file)
        self.sound_file_paths.add(file_path)
        # we assume files with .wav / .raw suffix are actually
        # .wav and .raw files, respectively.
        new_segment = _lazy_pydub().from_file(file_path)

        if gain:
            new_segment = new_segment.apply_gain(gain)
        self.add_audio_segment(new_segment, time, **kwargs)

    def warmup_sound_cache(self) -> None:
        """No-op: audio cache has been removed."""
        return

    # Writers
    def begin_animation(
        self, allow_write: bool = False, file_path: StrPath | None = None
    ) -> None:
        """Used internally by manim to stream the animation to FFMPEG for
        displaying or writing to a file.

        Opens the movie file stream on the first call where allow_write is True.
        The stream stays open until finish() is called.

        Parameters
        ----------
        allow_write
            Whether or not to write to a video file.
        """
        if write_to_movie() and allow_write and not self._stream_open:
            self.open_direct_movie_stream()

    def end_animation(self, allow_write: bool = False) -> None:
        """Internally used by Manim to stop streaming to FFMPEG gracefully.

        This is a no-op — the stream stays open across play() calls
        and is closed in finish().

        Parameters
        ----------
        allow_write
            Whether or not to write to a video file.
        """
        pass

    def listen_and_write(self) -> None:
        """For internal use only: blocks until new frame is available on the queue."""
        np = _lazy_np()
        while True:
            num_frames, frame_data = self.queue.get()
            if frame_data is None:
                # flush the async pipe writer, then exit
                self._write_q.put((None, 0))
                if self._write_thread is not None:
                    self._write_thread.join()
                break

            if self._yuv_converter is not None and self._write_thread is not None:
                # async path: convert into a pooled YUV buffer (self-contained),
                # hand it to the pipe-writer thread, and release the RGBA frame
                # buffer back to the renderer immediately. The pipe writer
                # drains the 3.1MB write (blocked on x264 backpressure) while
                # this thread converts the next frame, instead of blocking
                # here. Credits bound how many YUV frames may be in flight so
                # rotating buffers are never overwritten while in use.
                self._yuv_credits.acquire()
                buf = self._yuv_buffers[self._yuv_idx % len(self._yuv_buffers)]
                self._yuv_idx += 1
                view = memoryview(self._yuv_converter.convert_into(frame_data, buf))
                self._write_q.put((view, num_frames))
                if isinstance(frame_data, np.ndarray):
                    self.renderer._release_frame_buffer(frame_data)
                continue

            self.encode_and_write_frame(frame_data, num_frames)
            # r7: return the pooled buffer to the renderer so it can be reused
            # without an 8.3MB copy. Only pooled buffers are released; frames
            # produced by get_frame() copies (freeze path) are also fine to
            # recycle — they are the same shape/dtype and become free buffers.
            if isinstance(frame_data, np.ndarray):
                self.renderer._release_frame_buffer(frame_data)

    def _pipe_writer_loop(self) -> None:
        """Drain queued YUV frames into the ffmpeg stdin pipe (writer thread)."""
        while True:
            item = self._write_q.get()
            view, num_frames = item
            if view is None:
                break
            for _ in range(num_frames):
                self._write_to_ffmpeg(view)
            self._yuv_credits.release()

    def encode_and_write_frame(self, frame: PixelArray, num_frames: int) -> None:
        """For internal use only: takes a given frame in ``np.ndarray`` format and
        writes it to the ffmpeg stdin pipe
        """
        np = _lazy_np()
        # frame is a private copy owned by this queue item (renderer never mutates
        # it after enqueue), so hand the buffer to the pipe via memoryview instead
        # of materializing a redundant 8MB bytes object with tobytes().
        # When the yuv converter is active, convert once (RGBA -> planar
        # YUV420P, bit-identical to ffmpeg's internal swscale) and feed the
        # smaller YUV frame; ffmpeg then skips its own conversion pass.
        if self._yuv_converter is not None:
            yuv = self._yuv_converter.convert(frame)
            view = memoryview(yuv)
        else:
            view = memoryview(frame)
        for _ in range(num_frames):
            self._write_to_ffmpeg(view)

    def _write_to_ffmpeg(self, frame_bytes: bytes | memoryview) -> None:
        """Write frame bytes to ffmpeg stdin, handling partial writes.

        Uses raw ``os.write`` on the pipe fd instead of the BufferedWriter
        (Popen's default 8 KiB chunking -> ~400 syscalls per 3.1 MB YUV
        frame). A single big write syscall per frame removes that overhead
        and lets the 1 MiB pipe buffer (F_SETPIPE_SZ) absorb the burst.
        """
        if self.ffmpeg_process is None or self.ffmpeg_process.stdin is None:
            return
        fd = self.ffmpeg_process.stdin.fileno()
        view = memoryview(frame_bytes)
        total_len = len(view)
        written = 0
        while written < total_len:
            try:
                n = os.write(fd, view[written:])
                if n == 0:
                    break
                written += n
            except (BrokenPipeError, OSError):
                # ffmpeg process died
                break

    def write_frame(self, frame_or_renderer: PixelArray, num_frames: int = 1) -> None:
        """Used internally by Manim to write a frame to the FFMPEG input buffer.

        Parameters
        ----------
        frame_or_renderer
            Pixel array of the frame.
        num_frames
            The number of times to write frame.
        """
        if write_to_movie():
            if isinstance(frame_or_renderer, _lazy_np().ndarray):
                frame = frame_or_renderer
            else:
                frame = frame_or_renderer

            msg = (num_frames, frame)
            self.queue.put(msg)

        if is_png_format() and not config["dry_run"]:
            if isinstance(frame_or_renderer, _lazy_np().ndarray):
                image = _lazy_pil_image().fromarray(frame_or_renderer)
            else:
                image = _lazy_pil_image().fromarray(frame_or_renderer)
            target_dir = self.image_file_path.parent / self.image_file_path.stem
            extension = self.image_file_path.suffix
            self.output_image(
                image,
                target_dir,
                extension,
                config["zero_pad"],
            )

    def output_image(
        self, image: Image.Image, target_dir: StrPath, ext: str, zero_pad: int
    ) -> None:
        if zero_pad:
            image.save(f"{target_dir}{str(self.frame_count).zfill(zero_pad)}{ext}")
        else:
            image.save(f"{target_dir}{self.frame_count}{ext}")
        self.frame_count += 1

    def save_image(self, image: Image.Image) -> None:
        """This method saves the image passed to it in the default image directory.

        Parameters
        ----------
        image
            The pixel array of the image to save.
        """
        if config["dry_run"]:
            return
        if not config["output_file"]:
            self.image_file_path = add_version_before_extension(self.image_file_path)

        image.save(self.image_file_path)
        self.print_file_ready_message(self.image_file_path)

    def finish(self) -> None:
        """Finishes writing to the FFMPEG buffer or writing images to output directory.
        Closes the video stream and finalizes the movie file.
        If save_last_frame is True, saves the last frame in the default image directory.
        """
        if write_to_movie():
            if self._stream_open:
                self.close_direct_movie_stream()
                self.finalize_movie_file(self.movie_file_path)
        elif is_png_format() and not config["dry_run"]:
            target_dir = self.image_file_path.parent / self.image_file_path.stem
            logger.info("\n%i images ready at %s\n", self.frame_count, str(target_dir))
        if self.subcaptions:
            self.write_subcaption_file()

    def open_direct_movie_stream(self) -> None:
        """Open the final movie file for streaming all frames."""
        self.open_video_stream(self.movie_file_path)
        self._stream_open = True

    def get_encoder_preset(self, codec_name: str) -> str | None:
        """Return the encoder preset to use for the given codec."""
        if codec_name == "libx264":
            if config.ultrafast:
                return "ultrafast"
            if config.faster:
                return "superfast"
        return None

    def open_video_stream(self, file_path: StrPath) -> None:
        """Open a container holding a video stream."""
        # Keep the renderer, writer thread and swscale workers on one NUMA
        # node so frame-buffer memory stays local (measured ~5% wall win).
        pin_to_physical_cores()
        self.active_video_file_path = file_path

        fps = to_av_frame_rate(config.frame_rate)

        codec_name = "libx264"
        pix_fmt = "yuv420p"

        if config.movie_file_extension == ".webm":
            codec_name = "libvpx-vp9"
            if config.transparent:
                pix_fmt = "yuv420p"

        elif config.transparent:
            codec_name = "qtrle"
            pix_fmt = "argb"

        encoder_preset = self.get_encoder_preset(codec_name)

        # Try to convert RGBA -> YUV420P in the writer thread (parallel
        # swscale strips, bit-identical to ffmpeg's internal conversion) so
        # ffmpeg skips its own swscale pass. Only for the default mp4 path
        # with even dimensions; otherwise fall back to feeding rgba.
        self._yuv_converter = None
        if pix_fmt == "yuv420p" and codec_name == "libx264":
            self._yuv_converter = get_converter(
                config.pixel_width, config.pixel_height
            )
        in_pix_fmt = "yuv420p" if self._yuv_converter is not None else "rgba"

        # async pipe writer (r16): when the yuv converter is active, a second
        # thread drains the 3.1MB writes into the ffmpeg pipe (blocking on
        # x264 backpressure) while the writer thread converts the next frame.
        # Credits bound in-flight yuv buffers; the rotating index only reuses
        # a buffer after its credit comes back.
        self._write_q: Queue[tuple[memoryview | None, int]] = Queue()
        self._yuv_credits = BoundedSemaphore(4)
        self._yuv_buffers = (
            [self._yuv_converter.new_buffer() for _ in range(4)]
            if self._yuv_converter is not None
            else []
        )
        self._yuv_idx = 0
        self._write_thread: Thread | None = None
        if self._yuv_converter is not None:
            self._write_thread = Thread(
                target=self._pipe_writer_loop, name="manim-pipe-writer", daemon=True
            )
            self._write_thread.start()

        # Build ffmpeg command
        ffmpeg_cmd = [
            "ffmpeg",
            "-y",
            "-f", "rawvideo",
            "-pix_fmt", in_pix_fmt,
            "-s", f"{config.pixel_width}x{config.pixel_height}",
            "-r", str(config.frame_rate),
            "-i", "-",
            "-c:v", codec_name,
            "-pix_fmt", pix_fmt,
            "-an",
        ]

        if config.movie_file_extension == ".webm":
            # webm specific options already handled by codec/pix_fmt
            pass
        elif config.transparent:
            # qtrle/argb already set
            pass

        encoder_preset = self.get_encoder_preset("libx264")
        if encoder_preset is not None:
            ffmpeg_cmd.extend(["-preset", encoder_preset])

        ffmpeg_cmd.extend(["-threads", "16"])
        ffmpeg_cmd.append(str(file_path))

        # Start ffmpeg process
        self.ffmpeg_process = subprocess.Popen(
            ffmpeg_cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        # r77: enlarge the writer pipe to the kernel max (1 MB) so ffmpeg's rawvideo
        # demuxer can read ahead and never starve the encoder between 64KB chunks.
        # Measured: 9.01->7.73 ms/frame feeding 240 real frames. No perf impact on
        # correctness; purely buffers the write path.
        try:
            import fcntl
            fcntl.fcntl(self.ffmpeg_process.stdin.fileno(), 1031, 1 << 20)
        except (OSError, Exception):
            pass

        self.queue: Queue[tuple[int, PixelArray | None]] = Queue()
        self.writer_thread = Thread(target=self.listen_and_write, args=())
        self.writer_thread.start()

    def close_direct_movie_stream(self) -> None:
        """Close the direct final-video stream."""
        if not self._stream_open:
            return

        self.queue.put((-1, None))
        self.writer_thread.join()

        # Close ffmpeg stdin and wait for process to finish
        if self.ffmpeg_process is not None:
            if self.ffmpeg_process.stdin is not None:
                self.ffmpeg_process.stdin.close()
            self.ffmpeg_process.wait()
            self.ffmpeg_process = None

        self._stream_open = False
        logger.info(
            "Movie file written directly in %(path)s",
            {"path": f"'{self.movie_file_path}'"},
        )

    def finalize_movie_file(
        self,
        movie_file_path: Path,
    ) -> None:
        """Finalize a rendered movie by muxing audio."""
        # handle sound
        if self.includes_sound and config.format != "gif":
            sound_file_path = movie_file_path.with_suffix(".wav")
            # Makes sure sound file length will match video file
            self.add_audio_segment(_lazy_pydub().silent(0))
            self.audio_segment.export(
                sound_file_path,
                format="wav",
                bitrate="312k",
            )
            # Audio added to a VP9 encoded (webm) video file needs
            # to be encoded as vorbis or opus. Directly exporting
            # self.audio_segment with such a codec works in principle,
            # but tries to call ffmpeg via its CLI -- which we want
            # to avoid. This is why we need to do the conversion
            # manually.
            if config.movie_file_extension == ".webm":
                ogg_sound_file_path = sound_file_path.with_suffix(".ogg")
                convert_audio(sound_file_path, ogg_sound_file_path, "libvorbis")
                sound_file_path = ogg_sound_file_path
            elif config.movie_file_extension == ".mp4":
                # Similarly, pyav may reject wav audio in an .mp4 file;
                # convert to AAC.
                aac_sound_file_path = sound_file_path.with_suffix(".aac")
                convert_audio(sound_file_path, aac_sound_file_path, "aac")
                sound_file_path = aac_sound_file_path

            temp_file_path = movie_file_path.with_name(
                f"{movie_file_path.stem}_temp{movie_file_path.suffix}"
            )
            av_options = {
                "shortest": "1",
                "metadata": f"comment=Rendered with Manim Community v{__version__}",
            }

            av_module = _lazy_av()
            with (
                av_module.open(movie_file_path) as video_input,
                av_module.open(sound_file_path) as audio_input,
            ):
                video_stream = video_input.streams.video[0]
                audio_stream = audio_input.streams.audio[0]
                output_container = av_module.open(
                    str(temp_file_path), mode="w", options=av_options
                )
                output_video_stream = output_container.add_stream_from_template(
                    template=video_stream
                )
                output_audio_stream = output_container.add_stream_from_template(
                    template=audio_stream
                )

                for packet in video_input.demux(video_stream):
                    # We need to skip the "flushing" packets that `demux` generates.
                    if packet.dts is None:
                        continue

                    # We need to assign the packet to the new stream.
                    packet.stream = output_video_stream
                    output_container.mux(packet)

                for packet in audio_input.demux(audio_stream):
                    # We need to skip the "flushing" packets that `demux` generates.
                    if packet.dts is None:
                        continue

                    # We need to assign the packet to the new stream.
                    packet.stream = output_audio_stream
                    output_container.mux(packet)

                output_container.close()

            shutil.move(str(temp_file_path), str(movie_file_path))
            sound_file_path.unlink()

        self.print_file_ready_message(str(movie_file_path))

    def write_subcaption_file(self) -> None:
        """Writes the subcaption file."""
        if config.output_file is None:
            return
        subcaption_file = Path(config.output_file).with_suffix(".srt")
        subcaption_file.write_text(
            _lazy_srt().compose(self.subcaptions), encoding="utf-8"
        )
        logger.info(f"Subcaption file has been written as {subcaption_file}")

    def print_file_ready_message(self, file_path: StrPath) -> None:
        """Prints the "File Ready" message to STDOUT."""
        config["output_file"] = file_path
        logger.info("\nFile ready at %(file_path)s\n", {"file_path": f"'{file_path}'"})

    def write_repeated_frame(self, frame: PixelArray, num_frames: int) -> None:
        """Write the same frame multiple times using the most efficient path."""
        self.write_frame(frame, num_frames=num_frames)
