from __future__ import annotations

import argparse
import logging
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from design_smoke.capture import SeleniumPageCapturer
from design_smoke.config import (
    DomainConfig,
    GlobalConfig,
    build_default_project_config,
    dump_project_config,
    load_project_config,
)
from design_smoke.crawler import BFSCrawler, CrawlVisitResult, canonicalize_url
from design_smoke.diff import build_domain_diff_report
from design_smoke.report import build_markdown_report, summarize_report
from design_smoke.storage import ProjectRunStorage


logger = logging.getLogger("design_smoke")
PROJECT_CONFIG_FILENAME = "config.yaml"


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )


def _sanitize_project_name(name: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", name.strip()).strip("_")
    return safe


def _resolve_output_root(global_config: GlobalConfig, project_dir: Path) -> GlobalConfig:
    output_root = global_config.output_root
    if output_root.is_absolute():
        resolved = output_root
    else:
        resolved = project_dir / output_root
    return global_config.model_copy(update={"output_root": resolved})


def _scan_single_project(
    project_name: str,
    domain: DomainConfig,
    global_config: GlobalConfig,
) -> dict[str, Any]:
    started_at = datetime.now(timezone.utc)
    storage = ProjectRunStorage(global_config.output_root, started_at)
    previous_run_dir = storage.get_previous_run_dir()
    previous_pages = ProjectRunStorage.load_pages(previous_run_dir) if previous_run_dir else []
    storage.prepare()

    logger.info("Starting project scan: %s", project_name)
    crawler = BFSCrawler(domain)
    extension = "jpg" if global_config.screenshot_format == "jpeg" else "png"

    with SeleniumPageCapturer(global_config) as capturer:

        def visit(url: str, depth: int) -> CrawlVisitResult:
            capture_result = capturer.capture_page(
                url=url,
                mask_selectors=domain.mask_selectors,
                wait_after_load_ms=domain.wait_after_load_ms,
            )
            if not capture_result.success:
                logger.warning("Capture failed: %s (%s)", url, capture_result.error)
                return CrawlVisitResult(
                    requested_url=url,
                    url=url,
                    depth=depth,
                    status="failed",
                    error=capture_result.error or "capture failed",
                )

            final_url = canonicalize_url(capture_result.final_url or url) or url
            slug = storage.slug_for_url(final_url)
            image_path = storage.save_screenshot(
                slug=slug,
                image_bytes=capture_result.screenshot_bytes or b"",
                extension=extension,
            )
            logger.info("Captured: %s", final_url)
            return CrawlVisitResult(
                requested_url=url,
                url=final_url,
                depth=depth,
                status="success",
                links=capture_result.links,
                slug=slug,
                image_path=image_path,
            )

        crawl_results = crawler.run(visit)

    pages = [result.to_record() for result in crawl_results]
    storage.save_pages(pages)

    diff_report = build_domain_diff_report(
        current_run_dir=storage.run_dir,
        current_pages=pages,
        previous_run_dir=previous_run_dir,
        previous_pages=previous_pages,
        diff_threshold=global_config.diff_threshold,
        min_diff_area=global_config.min_diff_area,
        min_diff_percent=global_config.min_diff_percent,
    )
    counts = summarize_report(diff_report)

    run_meta = {
        "project_name": project_name,
        "domain_name": domain.name,
        "domain_url": domain.base_url,
        "started_at": started_at.isoformat(),
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "run_id": storage.run_id,
        "run_dir": str(storage.run_dir),
        "previous_run_dir": str(previous_run_dir) if previous_run_dir else None,
        "counts": counts,
        "config_snapshot": {
            "global": global_config.model_dump(mode="json"),
            "domain": domain.model_dump(mode="json"),
        },
    }
    storage.save_run_meta(run_meta)
    storage.save_report_json(diff_report)
    storage.save_report_markdown(
        build_markdown_report(
            domain_name=domain.name,
            run_id=storage.run_id,
            previous_run_id=previous_run_dir.name if previous_run_dir else None,
            report=diff_report,
        )
    )
    storage.update_latest_pointer()

    logger.info(
        "Completed project %s (new=%s, changed=%s, removed=%s, unchanged=%s, failed=%s)",
        project_name,
        counts["new"],
        counts["changed"],
        counts["removed"],
        counts["unchanged"],
        counts["failed"],
    )
    return {
        "project": project_name,
        "run_dir": str(storage.run_dir),
        "counts": counts,
    }


def _project_config_path(project_dir: Path) -> Path:
    return project_dir / PROJECT_CONFIG_FILENAME


def _load_project_runtime_config(project_dir: Path) -> tuple[DomainConfig, GlobalConfig]:
    config_path = _project_config_path(project_dir)
    env_path = project_dir / ".env"
    config = load_project_config(config_path=config_path, env_file=env_path)
    global_config = _resolve_output_root(config.global_config, project_dir)
    return config.domain, global_config


def _list_project_dirs(projects_root: Path) -> list[Path]:
    if not projects_root.exists():
        return []
    projects = []
    for entry in projects_root.iterdir():
        if entry.is_dir() and _project_config_path(entry).exists():
            projects.append(entry)
    return sorted(projects, key=lambda p: p.name.lower())


def create_project(projects_root: Path, project_name: str, base_url: str) -> Path:
    safe_name = _sanitize_project_name(project_name)
    if not safe_name:
        raise ValueError("project name must contain letters, numbers, dash, underscore, or dot")

    project_dir = projects_root / safe_name
    if project_dir.exists():
        raise FileExistsError(f"project already exists: {project_dir.name}")

    project_dir.mkdir(parents=True, exist_ok=False)
    config = build_default_project_config(project_name=safe_name, base_url=base_url)
    config_path = _project_config_path(project_dir)
    config_path.write_text(dump_project_config(config), encoding="utf-8")
    (project_dir / "runs").mkdir(parents=True, exist_ok=True)
    return project_dir


def run_project(project_dir: Path) -> int:
    if not project_dir.exists():
        raise FileNotFoundError(f"project directory not found: {project_dir}")

    domain, global_config = _load_project_runtime_config(project_dir)
    configure_logging(global_config.log_level)
    _scan_single_project(project_dir.name, domain, global_config)
    return 0


def _choose_project_interactive(projects_root: Path) -> Optional[Path]:
    projects = _list_project_dirs(projects_root)
    if not projects:
        print("No projects found. Create one first.")
        return None

    print("\nAvailable projects:")
    for index, project in enumerate(projects, start=1):
        print(f"{index}. {project.name}")

    choice = input("Choose project number: ").strip()
    if not choice.isdigit():
        print("Invalid selection.")
        return None

    idx = int(choice)
    if idx < 1 or idx > len(projects):
        print("Invalid selection.")
        return None
    return projects[idx - 1]


def _create_project_interactive(projects_root: Path) -> None:
    project_name = input("Enter project name: ").strip()
    if not project_name:
        print("Project name is required.")
        return

    base_url = input("Enter base URL [https://example.com]: ").strip() or "https://example.com"
    try:
        project_dir = create_project(
            projects_root=projects_root,
            project_name=project_name,
            base_url=base_url,
        )
    except Exception as exc:
        print(f"Failed to create project: {exc}")
        return

    print(f"Project created: {project_dir}")
    print(f"Config file: {project_dir / PROJECT_CONFIG_FILENAME}")


def _run_project_interactive(projects_root: Path) -> None:
    selected = _choose_project_interactive(projects_root)
    if selected is None:
        return
    try:
        run_project(selected)
    except Exception as exc:
        print(f"Project run failed: {exc}")
        return
    print(f"Project run completed: {selected.name}")


def interactive_menu(projects_root: Path) -> int:
    projects_root.mkdir(parents=True, exist_ok=True)
    while True:
        print("\nDesign Smoke")
        print("1. Create a new project")
        print("2. Run a project")
        print("3. Exit")
        choice = input("Select option [1-3]: ").strip()

        if choice == "1":
            _create_project_interactive(projects_root)
            continue
        if choice == "2":
            _run_project_interactive(projects_root)
            continue
        if choice in {"3", "q", "quit", "exit"}:
            return 0
        print("Invalid option.")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="design-smoke",
        description="Manage and run design smoke test projects.",
    )
    parser.add_argument(
        "--projects-dir",
        default="projects",
        help="Directory that stores project folders.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    projects_root = Path(args.projects_dir).resolve()
    try:
        return interactive_menu(projects_root)
    except (KeyboardInterrupt, EOFError):
        print("\nExiting.")
        return 0
    except Exception:
        logger.exception("Design Smoke execution failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
