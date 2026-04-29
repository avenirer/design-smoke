# Design Smoke

Python + Selenium tool for design smoke tests: crawl one configured domain per project, capture full-page screenshots, and diff each run against the previous run.

## Project Layout

Each scan project lives under `projects/`:

```text
projects/
  my-project/
    config.yaml
    .env            # optional
    runs/
      <timestamp>/
        screenshots/
        diff/changed/
        pages.json
        run_meta.json
        report.json
        report.md
```

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

If `python -m pip install -r requirements.txt` reports `externally-managed-environment`
after activation, your shell is not using this project's virtualenv Python. Check:

```bash
echo "$VIRTUAL_ENV"
which python
python -c "import sys; print(sys.executable)"
```

All three should point inside this project's `.venv` folder. If they point somewhere
else, recreate the virtualenv from this project folder:

```bash
deactivate 2>/dev/null || true
rm -rf .venv
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Run (Interactive)

```bash
python -m design_smoke
```

Menu options:
1. Create a new project (you provide project name + base URL)
2. Run a project (you pick from existing projects)
3. Exit

You can also customize project root:

```bash
python -m design_smoke --projects-dir projects
```

## Project Config (`projects/<name>/config.yaml`)

```yaml
global:
  output_root: runs
  viewport_width: 1366
  viewport_height: 768
  page_load_timeout_s: 45
  network_idle_wait_ms: 1200
  screenshot_format: png
  diff_threshold: 25
  min_diff_area: 100
  min_diff_percent: 0.05
  nav_retries: 2
  scroll_before_capture: true
  scroll_step_px: 700
  scroll_step_wait_ms: 120
  scroll_settle_ms: 500
  headless: true
  chrome_binary:
  log_level: INFO

domain:
  name: my-project
  base_url: https://example.com
  exclude_url_patterns: []
  include_url_patterns: []
  max_depth: 2
  max_pages: 50
  start_urls: []
  mask_selectors: []
  wait_after_load_ms: 0
```

`output_root` is resolved relative to the project folder, so `runs` becomes `projects/<name>/runs`.

New projects are created with comments in `config.yaml`. Lines beginning with `#` are explanations only; changing or deleting them does not affect the scan.

### Config Settings

#### Global Settings

These settings control how Design Smoke opens pages, takes screenshots, and decides whether two screenshots are different.

- `output_root`: Folder where run results are saved. If this is `runs`, results go into `projects/<name>/runs`.
- `viewport_width`: Browser window width in pixels. Use this to test a desktop, tablet, or mobile-sized layout.
- `viewport_height`: Browser window height in pixels. This is the visible browser height before full-page capture.
- `page_load_timeout_s`: Maximum seconds to wait for a page to load before treating it as failed.
- `network_idle_wait_ms`: Extra wait after the browser says the page is loaded. Increase this for sites that load content after the first page load.
- `screenshot_format`: Image type for screenshots. Use `png` for best diff quality, or `jpeg` for smaller files.
- `diff_threshold`: How different a pixel must be before it counts as changed. Higher values ignore subtle color or anti-aliasing differences.
- `min_diff_area`: Smallest changed region, in pixels, that should count. Increase this to ignore tiny dots or rendering noise.
- `min_diff_percent`: Minimum percentage of the page that must change before the page is reported as changed. For example, `0.05` means 0.05% of the screenshot.
- `nav_retries`: Number of times to retry a page if loading or screenshot capture fails.
- `scroll_before_capture`: When `true`, Design Smoke scrolls down the page before taking the screenshot. This helps load lazy images, icons, and scroll animations.
- `scroll_step_px`: How far to scroll each time during the pre-capture scroll.
- `scroll_step_wait_ms`: How long to wait after each scroll step. Increase this for slow lazy-loaded content.
- `scroll_settle_ms`: How long to wait after reaching the bottom and again after returning to the top.
- `headless`: When `true`, Chrome runs in the background without opening a visible browser window.
- `chrome_binary`: Optional path to a specific Chrome app. Leave blank unless Chrome is installed somewhere unusual.
- `log_level`: How much logging to show. Common values are `INFO`, `WARNING`, and `DEBUG`.

#### Domain Settings

These settings control what site and pages are scanned.

- `name`: Human-readable project/domain name. This appears in reports.
- `base_url`: Main website URL to scan. Crawling is limited to this domain.
- `exclude_url_patterns`: List of URL patterns to skip. Useful for blogs, search pages, tracking URLs, or pages that change too often.
- `include_url_patterns`: Optional list of URL patterns to allow. When this is empty, all same-domain URLs are allowed unless excluded.
- `max_depth`: How many link levels to crawl from the starting page. `0` means only the starting page, `1` means the starting page plus links found on it.
- `max_pages`: Maximum number of pages to capture in one run.
- `start_urls`: Optional list of URLs to start from instead of only `base_url`.
- `mask_selectors`: CSS selectors for areas to hide before screenshots, such as cookie banners, timestamps, chat widgets, or rotating ads.
- `wait_after_load_ms`: Extra wait for each page after masking and pre-scroll. Increase this for pages with slow animations or late layout changes.

## Environment Overrides

Supported keys (global-level overrides):
- `DS_OUTPUT_ROOT`
- `DS_PAGE_LOAD_TIMEOUT_S`
- `DS_NETWORK_IDLE_WAIT_MS`
- `DS_SCREENSHOT_FORMAT` (`png` or `jpeg`)
- `DS_DIFF_THRESHOLD` (`0..255`)
- `DS_MIN_DIFF_AREA`
- `DS_MIN_DIFF_PERCENT` (`0..100`)
- `DS_VIEWPORT_WIDTH`
- `DS_VIEWPORT_HEIGHT`
- `DS_NAV_RETRIES`
- `DS_SCROLL_BEFORE_CAPTURE` (`true/false`)
- `DS_SCROLL_STEP_PX`
- `DS_SCROLL_STEP_WAIT_MS`
- `DS_SCROLL_SETTLE_MS`
- `DS_LOG_LEVEL`
- `DS_HEADLESS` (`true/false`)
- `DS_CHROME_BINARY`

Legacy `WVS_` environment variables are still supported for compatibility.

## TODO / Known Limitations

- Screenshot diffs are currently pixel-based and position-sensitive. If a section moves down because of an added gap, lazy-loaded content, or a layout shift, unchanged text below that point can be highlighted as changed because it appears at different pixel coordinates.
- Future improvement: detect large vertical layout shifts and summarize them as movement, or compare matched page sections so unchanged content that moved is not reported as many separate text changes.

## Tests

```bash
pytest -q tests -m "not integration"
```

Integration tests (local browser required):

```bash
DS_RUN_INTEGRATION=1 pytest -q tests/integration -m integration
```
