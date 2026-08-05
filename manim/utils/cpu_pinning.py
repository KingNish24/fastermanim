"""NUMA-aware CPU affinity pinning for the render pipeline.

The renderer thread allocates the 1080p frame buffers, the writer thread
consumes them, and the swscale converter spreads 15 worker threads across the
machine. When threads land on a different NUMA node than the buffers, every
8.3MB frame read/write crosses the interconnect (remote-DRAM latency), which
shows up as a ~2-3x inflation on memory-bound phases (fill, yuv_convert).

Pinning the whole process to the physical cores (no hyperthread siblings) of
a single NUMA node removes the cross-node traffic: on the 1878-frame
comprehensive scene this took the wall time from ~12.27s to ~11.69s (~5%),
stable across runs. Including HT siblings on the same node is *worse* than
not pinning at all (shared execution units slow the swscale strips down).

This is a no-op on single-node machines or when affinity cannot be changed;
disable explicitly with MANIM_NO_CPU_PIN=1.
"""

from __future__ import annotations

import os
from typing import Optional, Set


def _parse_cpulist(s: str) -> Set[int]:
    """Parse a kernel cpulist string like "0-23,48-71" into a set of ints."""
    cpus: Set[int] = set()
    for part in s.strip().split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo, hi = part.split("-", 1)
            cpus.update(range(int(lo), int(hi) + 1))
        else:
            cpus.add(int(part))
    return cpus


def _cpu_set_present() -> bool:
    return hasattr(os, "sched_setaffinity")


def _physical_cores_of_node(node: int) -> Optional[Set[int]]:
    """Return the physical (non-HT) cpu ids of one NUMA node, or None.

    Chooses the lowest cpu id per (package, core_id) pair so hyperthread
    siblings of the same physical core are dropped.
    """
    base = f"/sys/devices/system/node/node{node}"
    if not os.path.isdir(base):
        return None
    try:
        with open(f"{base}/cpulist") as f:
            node_cpus = _parse_cpulist(f.read())
    except OSError:
        return None
    if not node_cpus:
        return None
    best_per_core: dict[tuple[int, int], int] = {}
    for cpu in sorted(node_cpus):
        top = f"/sys/devices/system/cpu/cpu{cpu}/topology"
        try:
            with open(f"{top}/core_id") as f:
                core_id = int(f.read().strip())
            with open(f"{top}/physical_package_id") as f:
                pkg = int(f.read().strip())
        except (OSError, ValueError):
            # Topology not exposed; keep all cpus of the node.
            return node_cpus
        key = (pkg, core_id)
        if key not in best_per_core or cpu < best_per_core[key]:
            best_per_core[key] = cpu
    return set(best_per_core.values())


def pin_to_physical_cores() -> None:
    """Pin the calling process to one NUMA node's physical cores.

    Called before the writer thread / converter pool is created so every
    thread inherits the affinity. Never raises; failures leave affinity
    untouched.
    """
    if os.environ.get("MANIM_NO_CPU_PIN") == "1":
        return
    if not _cpu_set_present():
        return
    try:
        nodes_dir = "/sys/devices/system/node"
        if not os.path.isdir(nodes_dir):
            return
        nodes = sorted(
            d for d in os.listdir(nodes_dir) if d.startswith("node")
        )
        if len(nodes) < 2:
            # Single-node machine: nothing to fix.
            return
        cpus = _physical_cores_of_node(0)
        if cpus is None or len(cpus) < 8:
            return
        os.sched_setaffinity(0, sorted(cpus))
    except Exception:
        # Pinning is best-effort only.
        pass
