"""Design Smoke package."""

from __future__ import annotations

import warnings


warnings.filterwarnings(
    "ignore",
    message=r"urllib3 v2 only supports OpenSSL 1\.1\.1\+.*",
)
