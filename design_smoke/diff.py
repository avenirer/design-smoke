from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np


def _pad_to_same_size(
    previous: np.ndarray, current: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    height = max(previous.shape[0], current.shape[0])
    width = max(previous.shape[1], current.shape[1])

    prev_canvas = np.full((height, width, 3), 255, dtype=np.uint8)
    curr_canvas = np.full((height, width, 3), 255, dtype=np.uint8)

    prev_canvas[: previous.shape[0], : previous.shape[1]] = previous
    curr_canvas[: current.shape[0], : current.shape[1]] = current
    return prev_canvas, curr_canvas


def compare_image_pair(
    previous_image: Path,
    current_image: Path,
    diff_output_path: Path,
    overlay_output_path: Path,
    threshold: int,
    min_diff_area: int,
    min_diff_percent: float,
) -> tuple[bool, dict[str, Any]]:
    prev = cv2.imread(str(previous_image))
    curr = cv2.imread(str(current_image))
    if prev is None or curr is None:
        return True, {"reason": "missing or unreadable image", "boxes": []}

    prev_aligned, curr_aligned = _pad_to_same_size(prev, curr)
    diff = cv2.absdiff(prev_aligned, curr_aligned)
    gray = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, threshold, 255, cv2.THRESH_BINARY)

    kernel = np.ones((5, 5), dtype=np.uint8)
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel, iterations=2)

    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes: list[dict[str, int]] = []
    overlay = curr_aligned.copy()
    filtered_binary = np.zeros_like(binary)

    for contour in contours:
        area = cv2.contourArea(contour)
        if area < min_diff_area:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        boxes.append({"x": int(x), "y": int(y), "width": int(w), "height": int(h)})
        cv2.drawContours(filtered_binary, [contour], -1, 255, thickness=cv2.FILLED)
        cv2.rectangle(overlay, (x, y), (x + w, y + h), (0, 0, 255), 2)

    heatmap = cv2.cvtColor(filtered_binary, cv2.COLOR_GRAY2BGR)
    for box in boxes:
        x = box["x"]
        y = box["y"]
        w = box["width"]
        h = box["height"]
        cv2.rectangle(heatmap, (x, y), (x + w, y + h), (0, 255, 255), 2)

    changed_pixels = int(np.count_nonzero(filtered_binary))
    total_pixels = int(binary.size) if binary.size else 1
    changed_percent = (changed_pixels / total_pixels) * 100
    changed = len(boxes) > 0 and changed_percent >= min_diff_percent
    if changed:
        diff_output_path.parent.mkdir(parents=True, exist_ok=True)
        overlay_output_path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(diff_output_path), heatmap)
        cv2.imwrite(str(overlay_output_path), overlay)

    return changed, {
        "boxes": boxes,
        "changed_pixels": changed_pixels,
        "total_pixels": total_pixels,
        "changed_percent": changed_percent,
        "min_diff_percent": min_diff_percent,
    }


def build_domain_diff_report(
    current_run_dir: Path,
    current_pages: list[dict[str, Any]],
    previous_run_dir: Path | None,
    previous_pages: list[dict[str, Any]],
    diff_threshold: int,
    min_diff_area: int,
    min_diff_percent: float,
) -> dict[str, Any]:
    report: dict[str, Any] = {
        "new": [],
        "removed": [],
        "changed": [],
        "unchanged": [],
        "failed": [],
    }

    current_success = {
        str(page.get("url")): page
        for page in current_pages
        if page.get("status") == "success" and page.get("url")
    }
    previous_success = {
        str(page.get("url")): page
        for page in previous_pages
        if page.get("status") == "success" and page.get("url")
    }

    for page in current_pages:
        if page.get("status") == "failed":
            report["failed"].append(
                {
                    "url": page.get("url"),
                    "requested_url": page.get("requested_url"),
                    "error": page.get("error"),
                }
            )

    if previous_run_dir is None:
        for url, page in current_success.items():
            report["new"].append({"url": url, "slug": page.get("slug")})
        return report

    current_urls = set(current_success.keys())
    previous_urls = set(previous_success.keys())

    for url in sorted(current_urls - previous_urls):
        report["new"].append({"url": url, "slug": current_success[url].get("slug")})

    for url in sorted(previous_urls - current_urls):
        report["removed"].append({"url": url, "slug": previous_success[url].get("slug")})

    for url in sorted(current_urls & previous_urls):
        current_page = current_success[url]
        previous_page = previous_success[url]

        current_image_rel = current_page.get("image_path")
        previous_image_rel = previous_page.get("image_path")
        if not isinstance(current_image_rel, str) or not isinstance(previous_image_rel, str):
            report["changed"].append(
                {"url": url, "reason": "missing image path", "slug": current_page.get("slug")}
            )
            continue

        current_image_path = current_run_dir / current_image_rel
        previous_image_path = previous_run_dir / previous_image_rel
        slug = str(current_page.get("slug") or "page")
        diff_path = current_run_dir / "diff" / "changed" / f"{slug}_diff.png"
        overlay_path = current_run_dir / "diff" / "changed" / f"{slug}_overlay.png"

        changed, details = compare_image_pair(
            previous_image_path,
            current_image_path,
            diff_path,
            overlay_path,
            threshold=diff_threshold,
            min_diff_area=min_diff_area,
            min_diff_percent=min_diff_percent,
        )
        if changed:
            report["changed"].append(
                {
                    "url": url,
                    "slug": slug,
                    "diff_image": str(diff_path.relative_to(current_run_dir)),
                    "overlay_image": str(overlay_path.relative_to(current_run_dir)),
                    "details": details,
                }
            )
        else:
            report["unchanged"].append({"url": url, "slug": slug})

    return report
