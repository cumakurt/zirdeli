"""
Random request headers per request.
Rotates User-Agent and Accept-style headers to mimic various browsers and OS.
"""

import random
from typing import Dict, Any

from zirdeli.constants import USER_AGENTS, ACCEPT_HEADERS


def random_headers() -> Dict[str, str]:
    """
    Build a request headers dict with random User-Agent and Accept-style headers
    (Chrome, Firefox, Safari, Edge, mobile, various OS).
    """
    headers: Dict[str, str] = {
        "User-Agent": random.choice(USER_AGENTS),
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
        "Upgrade-Insecure-Requests": "1",
    }
    accept = random.choice(ACCEPT_HEADERS)
    headers.update(accept)
    # Optional variety
    if random.random() > 0.5:
        headers["Sec-Fetch-Dest"] = "document"
        headers["Sec-Fetch-Mode"] = "navigate"
        headers["Sec-Fetch-Site"] = random.choice(["none", "same-origin", "cross-site"])
    return headers
