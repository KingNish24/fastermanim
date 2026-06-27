"""Benchmarks for manim import time.

These are the MOST CRITICAL benchmarks for one-shot usage.
Every animation invocation starts with a fresh `import manim`.
"""
from __future__ import annotations

import subprocess
import sys


def test_import_manim_cold_start(benchmark):
    """Measure cold-start import of manim in a fresh subprocess.

    This is the TRUE one-shot cost — no pre-cached modules.
    Uses -X importtime for precise per-module breakdown.
    """
    code = "import manim"
    cmd = [sys.executable, "-X", "importtime", "-c", code]

    def _run():
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30,
        )
        last_line = proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else ""
        if last_line:
            parts = last_line.split("|")
            if len(parts) >= 2:
                total_us = int(parts[1].strip())
                return total_us / 1_000_000
        return None

    result = benchmark(_run)
    print(f"\nCold-start import manim: {result:.4f}s")


def test_import_time_breakdown(benchmark):
    """Get detailed import time breakdown for heaviest modules."""
    code = "import manim"
    cmd = [sys.executable, "-X", "importtime", "-c", code]

    def _run():
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30,
        )
        lines = proc.stderr.strip().splitlines()
        heavy_modules = {}
        for line in lines:
            if "manim" in line or "networkx" in line or "PIL" in line or "numpy" in line:
                parts = [p.strip() for p in line.split("|")]
                if len(parts) >= 3:
                    cum_us = int(parts[1])
                    mod = parts[2]
                    if cum_us > 50_000:
                        heavy_modules[mod] = cum_us / 1_000_000
        return heavy_modules

    result = benchmark(_run)
    print("\nHeavy imports (>50ms):")
    for mod, secs in sorted(result.items(), key=lambda x: -x[1]):
        print(f"  {secs:.3f}s  {mod}")


def test_self_import_cached(benchmark):
    """Measure ''import manim'' time in the current process (near zero since cached)."""
    def _import():
        import manim  # noqa: F401
    benchmark(_import)
