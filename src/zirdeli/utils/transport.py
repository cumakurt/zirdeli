"""Classify HTTP client exceptions without inferring missing packets."""

import errno
import socket

import aiohttp


def failure_kind(exc: BaseException) -> str:
    if isinstance(exc, TimeoutError):
        return "timeout"
    if isinstance(exc, aiohttp.ClientSSLError):
        return "tls"
    cause = getattr(exc, "os_error", None) or exc
    if isinstance(cause, socket.gaierror):
        return "dns"
    if getattr(cause, "errno", None) == errno.ECONNREFUSED:
        return "connection_refused"
    if isinstance(cause, ConnectionResetError) or getattr(cause, "errno", None) == errno.ECONNRESET:
        return "connection_reset"
    if isinstance(exc, aiohttp.ServerDisconnectedError):
        return "disconnected"
    if isinstance(exc, aiohttp.ClientPayloadError):
        return "payload"
    if isinstance(exc, aiohttp.ClientConnectionError):
        return "connection"
    return "other"
