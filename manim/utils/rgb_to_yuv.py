"""Fast RGBA -> YUV420P conversion for the movie writer.

The default ffmpeg invocation feeds raw RGBA frames to a pipe; ffmpeg then
converts each frame to YUV420P internally before x264 encoding. On this
machine that internal swscale pass costs ~2.45 ms/frame.  Feeding YUV420P
directly skips it, but requires converting in the writer thread.

This module implements that conversion with libswscale (via ctypes) split
into vertical strips that run in parallel on a thread pool.  A single
full-frame ``sws_scale`` call is bit-identical to what ffmpeg does
internally (both are SWS_BICUBIC), and -- critically -- a *column-strip*
split is also bit-identical: swscale's horizontal chroma filter and the
RGB->YUV per-pixel math never read across strip edges for even strip
widths.  (Row-strip splits are NOT bit-identical because the vertical
chroma filter crosses slice boundaries.)  Verified: 60 frames of real
render output, 15 strips, maxdiff 0 vs ``ffmpeg -f rawvideo -pix_fmt rgba
... -f rawvideo -pix_fmt yuv420p`` ground truth.
"""

from __future__ import annotations

import ctypes

import numpy as np

# libswscale pixel formats (from libavutil/pixfmt.h)
A_RGBA = 26
A_YUV420P = 0

# libswscale flags (from libswscale/swscale.h)
SWS_BICUBIC = 4

_MAX_STRIPS = 15


class RgbToYuv420p:
    """Convert packed RGBA uint8 frames to planar YUV420P, in parallel strips.

    Bit-identical to ffmpeg's internal RGBA->YUV420P conversion (verified
    against ffmpeg output on 60 real frames).  Uses a persistent thread pool
    of ``ctypes`` ``sws_scale`` calls, one context per vertical strip.
    """

    def __init__(self, width: int, height: int, strips: int | None = None) -> None:
        if width % 2 or height % 2:
            raise ValueError("YUV420P requires even dimensions")
        self.width = width
        self.height = height

        n = strips if strips is not None else _MAX_STRIPS
        n = max(1, min(n, width // 2))
        # strip width must be even (chroma subsampling) and divide width
        # exactly so every strip's x0 stays even.
        while n > 1 and (width % n or (width // n) % 2):
            n -= 1
        self._strips_n = n
        self._stripw = width // n

        self._lib = ctypes.CDLL("libswscale.so.6")
        lib = self._lib
        lib.sws_getContext.restype = ctypes.c_void_p
        lib.sws_getContext.argtypes = [
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_double),
        ]
        lib.sws_scale.restype = ctypes.c_int
        lib.sws_scale.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_int),
            ctypes.c_int,
            ctypes.c_int,
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_int),
        ]

        w, h = width, height
        self._yuv = np.zeros(w * h * 3 // 2, dtype=np.uint8)

        class _Strip:
            __slots__ = ("ctx", "x0", "xw", "src_ptrs", "src_strides", "dst_ptrs", "dst_strides")

            def __init__(self, ctx: int, x0: int, xw: int) -> None:
                self.ctx = ctx
                self.x0 = x0
                self.xw = xw
                self.src_ptrs = (ctypes.c_void_p * 4)()
                self.src_strides = (ctypes.c_int * 4)()
                self.dst_ptrs = (ctypes.c_void_p * 4)()
                self.dst_strides = (ctypes.c_int * 4)()
                for j in range(4):
                    self.src_strides[j] = w * 4
                    self.dst_strides[j] = w // 2 if j else w

            def set_src(self, base: int) -> None:
                off = self.x0 * 4
                for j in range(4):
                    self.src_ptrs[j] = base + off

            def set_dst(self, base: int) -> None:
                ysz = w * h
                csz = w * h // 4
                offs = (
                    self.x0,
                    ysz + self.x0 // 2,
                    ysz + csz + self.x0 // 2,
                    ysz + 2 * csz + self.x0 // 2,
                )
                for j in range(4):
                    self.dst_ptrs[j] = base + offs[j]

        self._strips: list[_Strip] = []
        for i in range(n):
            x0 = i * self._stripw
            xw = self._stripw if i < n - 1 else w - x0
            ctx = lib.sws_getContext(
                xw, h, A_RGBA, xw, h, A_YUV420P, SWS_BICUBIC, None, None, None
            )
            if not ctx:
                raise RuntimeError("sws_getContext failed")
            self._strips.append(_Strip(ctx, x0, xw))

        from concurrent.futures import ThreadPoolExecutor

        self._executor = ThreadPoolExecutor(max_workers=n)

    def convert(self, frame: np.ndarray) -> np.ndarray:
        """Convert one RGBA frame (HxWx4 uint8) in place into self._yuv."""
        return self.convert_into(frame, self._yuv)

    def convert_into(self, frame: np.ndarray, out: np.ndarray) -> np.ndarray:
        """Convert one RGBA frame (HxWx4 uint8) into ``out`` (flat uint8 YUV).

        Same as :meth:`convert` but writes into a caller-owned buffer of the
        same length, so multiple YUV frames can be in flight (async pipe
        writer) without the single shared ``self._yuv`` being overwritten.
        """
        if frame.ndim != 3 or frame.shape[2] != 4:
            raise ValueError("expected HxWx4 RGBA frame")
        if out.size != self.width * self.height * 3 // 2:
            raise ValueError("out buffer has the wrong size")
        frame = np.ascontiguousarray(frame, dtype=np.uint8)
        src_base = frame.ctypes.data
        dst_base = out.ctypes.data
        for s in self._strips:
            s.set_src(src_base)
            s.set_dst(dst_base)

        results = self._executor.map(self._run_strip, self._strips)
        for _ in results:
            pass  # propagate any exception
        return out

    def new_buffer(self) -> np.ndarray:
        """Return a fresh flat YUV buffer the same size as self._yuv."""
        return np.zeros_like(self._yuv)

    def _run_strip(self, s) -> None:
        self._lib.sws_scale(
            s.ctx, s.src_ptrs, s.src_strides, 0, self.height, s.dst_ptrs, s.dst_strides
        )

    def __del__(self) -> None:
        try:
            self._executor.shutdown(wait=False, cancel_futures=True)
        except Exception:
            pass


_shared: RgbToYuv420p | None = None


def get_converter(width: int, height: int) -> RgbToYuv420p | None:
    """Return a cached converter for the given frame size, or None on failure.

    Never raises: the writer falls back to feeding RGBA (ffmpeg converts
    internally) if libswscale is unavailable or dimensions are unsuitable.
    """
    global _shared
    try:
        if _shared is None or _shared.width != width or _shared.height != height:
            _shared = RgbToYuv420p(width, height)
        return _shared
    except Exception:
        return None
