from __future__ import annotations

import base64
import math
import time
from dataclasses import dataclass, field

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait

from design_smoke.config import GlobalConfig


@dataclass
class CaptureResult:
    success: bool
    final_url: str | None = None
    links: list[str] = field(default_factory=list)
    screenshot_bytes: bytes | None = None
    error: str | None = None


class SeleniumPageCapturer:
    def __init__(self, global_config: GlobalConfig):
        self.global_config = global_config
        self.driver: webdriver.Chrome | None = None

    def __enter__(self) -> "SeleniumPageCapturer":
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.stop()

    def start(self) -> None:
        if self.driver is not None:
            return

        options = Options()
        if self.global_config.headless:
            options.add_argument("--headless=new")

        options.add_argument("--disable-gpu")
        options.add_argument("--hide-scrollbars")
        options.add_argument("--force-device-scale-factor=1")
        options.add_argument(
            f"--window-size={self.global_config.viewport_width},{self.global_config.viewport_height}"
        )
        if self.global_config.chrome_binary:
            options.binary_location = self.global_config.chrome_binary

        driver = webdriver.Chrome(options=options)
        driver.set_page_load_timeout(self.global_config.page_load_timeout_s)
        self.driver = driver

    def stop(self) -> None:
        if self.driver is None:
            return
        self.driver.quit()
        self.driver = None

    def capture_page(
        self, url: str, mask_selectors: list[str], wait_after_load_ms: int
    ) -> CaptureResult:
        retries = self.global_config.nav_retries
        last_error = "unknown error"

        for _ in range(retries + 1):
            try:
                return self._capture_once(url, mask_selectors, wait_after_load_ms)
            except Exception as exc:  # defensive retry wrapper around Selenium
                last_error = str(exc)
                time.sleep(0.5)

        return CaptureResult(success=False, final_url=url, error=last_error)

    def _capture_once(
        self, url: str, mask_selectors: list[str], wait_after_load_ms: int
    ) -> CaptureResult:
        if self.driver is None:
            raise RuntimeError("Selenium driver is not started")

        self.driver.get(url)
        WebDriverWait(self.driver, self.global_config.page_load_timeout_s).until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )

        if self.global_config.network_idle_wait_ms > 0:
            time.sleep(self.global_config.network_idle_wait_ms / 1000.0)
        if mask_selectors:
            self._apply_css_masks(mask_selectors)
        if self.global_config.scroll_before_capture:
            self._scroll_through_page()
        if wait_after_load_ms > 0:
            time.sleep(wait_after_load_ms / 1000.0)

        links = self._extract_links()
        screenshot_bytes = self._capture_full_page()

        return CaptureResult(
            success=True,
            final_url=self.driver.current_url,
            links=links,
            screenshot_bytes=screenshot_bytes,
        )

    def _apply_css_masks(self, selectors: list[str]) -> None:
        if self.driver is None:
            return
        script = """
            const selectors = arguments[0];
            const styleId = "__wvs_mask_style__";
            let style = document.getElementById(styleId);
            if (!style) {
              style = document.createElement("style");
              style.id = styleId;
              document.head.appendChild(style);
            }
            const rules = selectors.map((selector) => `${selector} { visibility: hidden !important; }`).join("\\n");
            style.textContent = rules;
        """
        self.driver.execute_script(script, selectors)

    def _extract_links(self) -> list[str]:
        if self.driver is None:
            return []
        script = """
            return Array.from(document.querySelectorAll("a[href]"))
              .map((a) => a.getAttribute("href") || "")
              .filter((href) => href && !href.startsWith("javascript:") && !href.startsWith("mailto:"));
        """
        links = self.driver.execute_script(script)
        if not isinstance(links, list):
            return []
        return [str(link) for link in links]

    def _scroll_through_page(self) -> None:
        if self.driver is None:
            return

        viewport_height = max(self.global_config.viewport_height, 1)
        max_scroll = self._max_scroll_y(viewport_height)
        if max_scroll == 0:
            return

        step = self.global_config.scroll_step_px
        wait_s = self.global_config.scroll_step_wait_ms / 1000.0
        y = 0
        max_steps = 200
        steps = 0
        while y <= max_scroll and steps < max_steps:
            self.driver.execute_script("window.scrollTo(0, arguments[0]);", min(y, max_scroll))
            if wait_s > 0:
                time.sleep(wait_s)
            y += step
            max_scroll = max(max_scroll, self._max_scroll_y(viewport_height))
            steps += 1

        settle_s = self.global_config.scroll_settle_ms / 1000.0
        if settle_s > 0:
            time.sleep(settle_s)
        self.driver.execute_script("window.scrollTo(0, 0);")
        if settle_s > 0:
            time.sleep(settle_s)

    def _max_scroll_y(self, viewport_height: int) -> int:
        if self.driver is None:
            return 0
        height = self.driver.execute_script(
            "return Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);"
        )
        if not isinstance(height, (int, float)):
            return 0
        return max(int(height) - viewport_height, 0)

    def _capture_full_page(self) -> bytes:
        if self.driver is None:
            raise RuntimeError("Selenium driver is not started")

        metrics = self.driver.execute_cdp_cmd("Page.getLayoutMetrics", {})
        content_size = metrics.get("contentSize", {})
        width = max(math.ceil(content_size.get("width", 0)), self.global_config.viewport_width)
        height = max(
            math.ceil(content_size.get("height", 0)), self.global_config.viewport_height
        )

        # Chrome has practical limits; for extremely long pages we cap capture size.
        width = min(width, 16000)
        height = min(height, 16000)

        params = {
            "format": self.global_config.screenshot_format,
            "captureBeyondViewport": True,
            "fromSurface": True,
            "clip": {
                "x": 0,
                "y": 0,
                "width": float(width),
                "height": float(height),
                "scale": 1,
            },
        }

        if self.global_config.screenshot_format == "jpeg":
            params["quality"] = 90

        shot = self.driver.execute_cdp_cmd("Page.captureScreenshot", params)
        if not shot or "data" not in shot:
            raise RuntimeError("failed to capture screenshot bytes from browser")
        return base64.b64decode(shot["data"])
