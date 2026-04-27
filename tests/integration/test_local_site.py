import os
import threading
from http.server import SimpleHTTPRequestHandler
from pathlib import Path
from socketserver import TCPServer

import pytest

from design_smoke.capture import SeleniumPageCapturer
from design_smoke.config import GlobalConfig


pytestmark = pytest.mark.integration


@pytest.mark.skipif(
    os.getenv("DS_RUN_INTEGRATION") != "1",
    reason="Set DS_RUN_INTEGRATION=1 to run Selenium integration tests.",
)
def test_full_page_capture_height_exceeds_viewport(tmp_path: Path):
    site_dir = tmp_path / "site"
    site_dir.mkdir(parents=True, exist_ok=True)
    page = site_dir / "index.html"
    page.write_text(
        """
<!doctype html>
<html>
<body>
  <div style="height:2500px; background: linear-gradient(#fff, #ccc);">Tall page</div>
</body>
</html>
""",
        encoding="utf-8",
    )

    old_cwd = Path.cwd()
    os.chdir(site_dir)
    try:
        with TCPServer(("127.0.0.1", 0), SimpleHTTPRequestHandler) as server:
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()

            config = GlobalConfig(viewport_width=1200, viewport_height=700)
            with SeleniumPageCapturer(config) as capturer:
                result = capturer.capture_page(
                    f"http://127.0.0.1:{port}/index.html", mask_selectors=[], wait_after_load_ms=0
                )
                assert result.success
                assert result.screenshot_bytes is not None
                # Rough smoke test: very tall page should generate a sizable image.
                assert len(result.screenshot_bytes) > 20_000
    finally:
        os.chdir(old_cwd)
