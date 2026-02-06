"""
CPU, RAM, and network monitoring via psutil.
Used by stress engine to adjust concurrency.
"""

import time
from typing import Optional

import psutil
import structlog

from zirdeli.stress.models import ResourceSnapshot

logger = structlog.get_logger(__name__)

_net_io_initial: Optional[tuple] = None


def _get_net_io() -> tuple[float, float]:
    """Return (bytes_sent, bytes_recv) since process start (or first call)."""
    global _net_io_initial
    try:
        net = psutil.net_io_counters()
        if net is None:
            return 0.0, 0.0
        if _net_io_initial is None:
            _net_io_initial = (net.bytes_sent, net.bytes_recv)
        return float(net.bytes_sent), float(net.bytes_recv)
    except Exception as e:
        logger.debug("net_io_failed", error=str(e))
        return 0.0, 0.0


def take_snapshot(timestamp_sec: float) -> ResourceSnapshot:
    """Take a single resource snapshot: CPU, RAM, network."""
    try:
        cpu = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory()
        ram = mem.percent
        sent, recv = _get_net_io()
    except Exception as e:
        logger.debug("snapshot_failed", error=str(e))
        return ResourceSnapshot(timestamp_sec=timestamp_sec)
    return ResourceSnapshot(
        timestamp_sec=timestamp_sec,
        cpu_percent=cpu,
        ram_percent=ram,
        network_bytes_sent=sent,
        network_bytes_recv=recv,
    )


def should_increase_concurrency(cpu_percent: float, ram_percent: float, threshold_cpu: float = 60.0) -> bool:
    """CPU < threshold → allow increasing concurrency."""
    return cpu_percent < threshold_cpu and ram_percent < 75.0


def should_decrease_concurrency(ram_percent: float, threshold_ram: float = 75.0) -> bool:
    """RAM > threshold → decrease concurrency."""
    return ram_percent > threshold_ram
