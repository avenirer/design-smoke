from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit


class ProjectRunStorage:
    def __init__(self, runs_root: Path, started_at: datetime):
        self.runs_root = runs_root
        self.run_id = started_at.strftime("%Y-%m-%d_%H-%M-%S")
        self.run_dir = self.runs_root / self.run_id
        self.screenshots_dir = self.run_dir / "screenshots"
        self.diff_changed_dir = self.run_dir / "diff" / "changed"
        self.latest_pointer_path = self.runs_root / "latest.json"

    def prepare(self) -> None:
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        self.diff_changed_dir.mkdir(parents=True, exist_ok=True)

    def get_previous_run_dir(self) -> Path | None:
        if not self.latest_pointer_path.exists():
            return None
        try:
            data = json.loads(self.latest_pointer_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None

        run_id = data.get("run_id")
        if not isinstance(run_id, str):
            return None
        previous = self.runs_root / run_id
        if previous.exists() and previous != self.run_dir:
            return previous
        return None

    def update_latest_pointer(self) -> None:
        self.runs_root.mkdir(parents=True, exist_ok=True)
        payload = {
            "run_id": self.run_id,
            "run_dir": str(self.run_dir),
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }
        self.latest_pointer_path.write_text(
            json.dumps(payload, indent=2), encoding="utf-8"
        )

    def save_screenshot(self, slug: str, image_bytes: bytes, extension: str) -> str:
        path = self.screenshots_dir / f"{slug}.{extension}"
        path.write_bytes(image_bytes)
        return str(path.relative_to(self.run_dir))

    def save_pages(self, pages: list[dict[str, object]]) -> None:
        path = self.run_dir / "pages.json"
        path.write_text(json.dumps(pages, indent=2), encoding="utf-8")

    def save_run_meta(self, payload: dict[str, object]) -> None:
        path = self.run_dir / "run_meta.json"
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def save_report_json(self, payload: dict[str, object]) -> None:
        path = self.run_dir / "report.json"
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def save_report_markdown(self, content: str) -> None:
        path = self.run_dir / "report.md"
        path.write_text(content, encoding="utf-8")

    @staticmethod
    def load_pages(run_dir: Path) -> list[dict[str, object]]:
        path = run_dir / "pages.json"
        if not path.exists():
            return []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []
        if not isinstance(data, list):
            return []
        return [item for item in data if isinstance(item, dict)]

    @staticmethod
    def slug_for_url(url: str) -> str:
        split = urlsplit(url)
        path = split.path.strip("/") or "root"
        query = split.query.strip()

        base = path
        if query:
            base = f"{base}_{query}"

        base = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("_")
        base = base[:100] if base else "page"
        digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:10]
        return f"{base}_{digest}"
