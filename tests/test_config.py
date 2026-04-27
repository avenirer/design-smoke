from pathlib import Path

import pytest

from design_smoke.config import (
    build_default_project_config,
    dump_project_config,
    load_project_config,
)


def test_load_project_config_and_env_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        """
global:
  output_root: runs
  viewport_width: 1200
  viewport_height: 800
  page_load_timeout_s: 10
  network_idle_wait_ms: 500
  screenshot_format: png
  diff_threshold: 20
  min_diff_area: 80
  min_diff_percent: 0.1
  nav_retries: 1
  headless: true
  chrome_binary:
  log_level: INFO
domain:
  name: site
  base_url: https://example.com
  max_depth: 2
  max_pages: 20
""",
        encoding="utf-8",
    )

    monkeypatch.setenv("DS_OUTPUT_ROOT", "custom-runs")
    cfg = load_project_config(config_path=config_path, env_file=tmp_path / ".env")
    assert cfg.global_config.output_root == Path("custom-runs")
    assert cfg.domain.name == "site"
    assert cfg.domain.max_depth == 2
    assert cfg.global_config.min_diff_percent == 0.1


def test_legacy_domains_config_is_accepted(tmp_path: Path):
    config_path = tmp_path / "domains.yaml"
    config_path.write_text(
        """
global:
  output_root: runs
domains:
  - name: site
    base_url: https://example.com
""",
        encoding="utf-8",
    )

    cfg = load_project_config(config_path=config_path, env_file=tmp_path / ".env")
    assert cfg.domain.name == "site"


def test_dump_project_config_includes_comments_and_loads(tmp_path: Path):
    config = build_default_project_config("site", "https://example.com")
    content = dump_project_config(config)

    assert "# Design Smoke project configuration." in content
    assert "# Browser window size in pixels." in content

    config_path = tmp_path / "config.yaml"
    config_path.write_text(content, encoding="utf-8")
    loaded = load_project_config(config_path=config_path, env_file=tmp_path / ".env")
    assert loaded.domain.name == "site"
    assert loaded.domain.base_url == "https://example.com"


def test_invalid_config_raises(tmp_path: Path):
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        """
global:
  output_root: runs
""",
        encoding="utf-8",
    )
    with pytest.raises(Exception):
        load_project_config(config_path=config_path, env_file=tmp_path / ".env")
