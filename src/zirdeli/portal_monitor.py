"""Per-run portal safeguards and local observations. Never sends probe traffic."""

import asyncio
from collections import Counter, deque
from time import monotonic

import aiohttp
import psutil

MAX_PORTAL_RPS = 5
MAX_PORTAL_CONNECTIONS = 2


def _network():
    try:
        return psutil.net_io_counters(nowrap=False)
    except (OSError, psutil.Error, NotImplementedError):
        return None


class PortalMonitor:
    """Track logical completions separately from HTTP dispatches (including redirects)."""

    def __init__(self, seconds: int, rate: int):
        self.rate = min(MAX_PORTAL_RPS, max(1, rate))
        self.connections = min(MAX_PORTAL_CONNECTIONS, self.rate)
        self.started = self._previous_time = monotonic()
        self.deadline = self.started + seconds
        self.reason = ""
        self.interrupt = None
        self._window = deque()
        self._dispatch_lock = asyncio.Lock()
        self.sent_headers = 0
        self.responses = 0
        self.codes = Counter()
        self.failures = Counter()
        self._previous = _network()
        self._drops = {"dropin": 0, "dropout": 0}
        self._samples = {}
        self.last_write = self.started
        try:
            self.process = psutil.Process()
            self.process.cpu_percent()
        except (OSError, psutil.Error):
            self.process = None

    def stop(self, reason="user"):
        if not self.reason:
            self.reason = reason
            if self.interrupt:
                self.interrupt()

    def trace(self):
        trace = aiohttp.TraceConfig()
        trace.on_request_headers_sent.append(self._before_headers)
        return trace

    async def _before_headers(self, _session, _context, _params):
        # Recheck the budget for every header write, including internal retries.
        async with self._dispatch_lock:
            while True:
                now = monotonic()
                if self.reason or now >= self.deadline:
                    raise asyncio.CancelledError
                while self._window and now - self._window[0] >= 1:
                    self._window.popleft()
                if len(self._window) < self.rate:
                    self._window.append(now)
                    self.sent_headers += 1
                    return
                await asyncio.sleep(min(self.deadline, self._window[0] + 1) - now)

    def completed(self, status):
        self.responses += 1
        self.codes[str(status)] += 1

    def _sample(self, now):
        elapsed = now - self._previous_time
        net = _network()
        for key in ("bytes_sent", "bytes_recv", "dropin", "dropout"):
            current = getattr(net, key, None)
            previous = getattr(self._previous, key, None)
            valid = previous is not None and current is not None and current >= previous >= 0
            if key in self._drops:
                if not valid:
                    self._drops[key] = None
                elif self._drops[key] is not None:
                    self._drops[key] += current - previous
                self._samples[key] = self._drops[key]
            elif elapsed >= 0.1:
                self._samples[key + "_per_sec"] = (
                    round((current - previous) / elapsed, 2) if valid else None
                )
        self._previous, self._previous_time = net, now
        if self.process:
            try:
                if elapsed >= 0.1:
                    self._samples["cpu_percent"] = self.process.cpu_percent()
                self._samples["rss_bytes"] = self.process.memory_info().rss
            except (OSError, psutil.Error):
                self.process = None
                self._samples["cpu_percent"] = self._samples["rss_bytes"] = None
        for key in ("cpu_percent", "rss_bytes", "bytes_sent_per_sec", "bytes_recv_per_sec"):
            value = self._samples.get(key)
            if value is not None:
                peak = "peak_" + key
                self._samples[peak] = max(value, self._samples.get(peak, 0))

    def snapshot(self, *, final=False):
        now = monotonic()
        # Skip tiny tail intervals that would turn a short burst into a misleading peak.
        if final or now - self._previous_time >= 0.8:
            self._sample(now)
        return {
            **self._samples,
            "max_rps": self.rate,
            "max_connections": self.connections,
            "sent_headers": self.sent_headers,
            "completed": self.responses,
            "status_codes": dict(self.codes),
            "failures": dict(self.failures),
        }
