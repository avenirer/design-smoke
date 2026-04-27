## Design Smoke (Python + Selenium) - Stepwise Development Plan

### Summary
- Build a local, self-contained Python project for design smoke tests that crawls configured domains, captures full-page screenshots, and compares each run against the previous run.
- v1 decisions locked: BFS crawling with limits, Chrome headless local, pixel-diff output with highlighted change regions, full URL identity (including query string), and configurable CSS masking for dynamic elements.
- Development will be done in small milestones so each step is runnable and testable before moving on.

### Implementation Changes
- **Project scaffold and runtime**
  - Create a Python package with `venv` setup, `requirements.txt`, and a CLI entrypoint (`python -m ...`).
  - Add modules: `config`, `crawler`, `capture`, `storage`, `diff`, `report`, `cli`.
  - Dependencies: `selenium`, `python-dotenv`, `pydantic` (or equivalent config validation), `Pillow`, `opencv-python-headless`, `beautifulsoup4` (optional for robust link extraction).
- **Configuration interfaces (public contract)**
  - `.env` for runtime switches: browser mode, timeouts, output root, default limits.
  - `config/domains.yaml` for scan targets.
  - Proposed schema:
    - `domains[]`: `name`, `base_url`, `exclude_url_patterns[]`, `include_url_patterns[]` (optional), `max_depth`, `max_pages`, `start_urls[]` (optional), `mask_selectors[]`, `wait_after_load_ms`.
    - global: `viewport`, `page_load_timeout_s`, `network_idle_wait_ms`, `screenshot_format`, `diff_threshold`.
- **Crawler and capture behavior**
  - BFS queue seeded from `base_url` (or `start_urls`), restricted to same domain.
  - Skip URLs matching `exclude_url_patterns`; maintain visited set by canonical full URL (fragment removed, query kept).
  - For each page: load URL, wait for ready state + configurable settle delay, inject CSS to hide `mask_selectors`, capture full-page single image (Chrome CDP full-page capture), persist metadata.
- **Storage and run model**
  - Output layout: `runs/<domain>/<YYYY-MM-DD_HH-mm-ss>/`.
  - Save:
    - `screenshots/<url_slug>.png`
    - `pages.json` mapping `{url, slug, image_path, status, error}`
    - `run_meta.json` with timestamps, config snapshot, counts.
  - Maintain a `latest` pointer (or index file) per domain to locate previous run.
- **Diff and reporting**
  - Match current vs previous pages by canonical URL.
  - Generate:
    - `diff/changed/<slug>_diff.png` (highlighted changed regions)
    - `diff/changed/<slug>_overlay.png` (optional annotated current image)
    - `report.json` + `report.md` with `new`, `removed`, `changed`, `unchanged`, `failed`.
  - Pixel-diff flow: absolute image difference -> threshold -> contour/region merge -> bounding box drawing.
- **Step-by-step milestones**
  1. Scaffold repo, config loading/validation, and CLI skeleton.
  2. Implement single-page full screenshot capture with masking and storage.
  3. Implement BFS crawler with include/exclude rules and dedupe.
  4. Implement full run persistence and per-domain latest/previous run lookup.
  5. Implement image diff generation and change reports.
  6. Add logging, error handling, retries, and final polish.

### Test Plan
- Unit tests:
  - URL normalization and dedupe behavior (query preserved, fragment ignored).
  - Include/exclude regex matching.
  - Config parsing/validation with valid and invalid domain definitions.
  - Diff engine on synthetic images (no change, small change, large change).
- Integration tests (local fixtures):
  - Crawl a small test site with 5-10 linked pages and excluded paths.
  - Verify full-page screenshot dimensions exceed viewport for long pages.
  - Verify previous-run comparison identifies changed pages and creates diff images.
- Acceptance scenarios:
  - First run creates baseline artifacts for each configured domain.
  - Second run on modified pages outputs changed list and annotated diffs.
  - Re-running does not re-capture already visited URLs within same run.
  - Failed pages are logged and do not stop the domain scan.

### Assumptions and Defaults
- Python 3.9+ is acceptable for v1.
- Chrome headless local is required; if not installed, setup docs will include install steps and Selenium Manager behavior.
- v1 is unauthenticated crawling only (no login/session flow).
- v1 executes sequentially (no parallel crawl) to keep behavior deterministic.
- Query strings are part of page identity by default; selectors for masking are user-configured per domain.
