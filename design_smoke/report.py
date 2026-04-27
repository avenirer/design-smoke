from __future__ import annotations

from typing import Any


def summarize_report(report: dict[str, Any]) -> dict[str, int]:
    return {
        "new": len(report.get("new", [])),
        "removed": len(report.get("removed", [])),
        "changed": len(report.get("changed", [])),
        "unchanged": len(report.get("unchanged", [])),
        "failed": len(report.get("failed", [])),
    }


def build_markdown_report(
    domain_name: str,
    run_id: str,
    previous_run_id: str | None,
    report: dict[str, Any],
) -> str:
    counts = summarize_report(report)
    lines = [
        f"# Scan Report: {domain_name}",
        "",
        f"- Run ID: `{run_id}`",
        f"- Previous Run: `{previous_run_id or 'none'}`",
        f"- New pages: **{counts['new']}**",
        f"- Removed pages: **{counts['removed']}**",
        f"- Changed pages: **{counts['changed']}**",
        f"- Unchanged pages: **{counts['unchanged']}**",
        f"- Failed pages: **{counts['failed']}**",
        "",
    ]

    if report.get("changed"):
        lines.append("## Changed Pages")
        for item in report["changed"]:
            lines.append(
                f"- {item.get('url')} (`{item.get('overlay_image', 'no overlay')}`)"
            )
        lines.append("")

    if report.get("new"):
        lines.append("## New Pages")
        for item in report["new"]:
            lines.append(f"- {item.get('url')}")
        lines.append("")

    if report.get("removed"):
        lines.append("## Removed Pages")
        for item in report["removed"]:
            lines.append(f"- {item.get('url')}")
        lines.append("")

    if report.get("failed"):
        lines.append("## Failed Pages")
        for item in report["failed"]:
            lines.append(f"- {item.get('url')}: {item.get('error')}")
        lines.append("")

    return "\n".join(lines).strip() + "\n"

