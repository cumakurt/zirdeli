"""Amplification analysis: ratio = bytes_received / bytes_sent per URL."""

from zirdeli.amplification.analyzer import AmplificationAnalyzer
from zirdeli.amplification.models import URLAmplification

__all__ = ["AmplificationAnalyzer", "URLAmplification"]
