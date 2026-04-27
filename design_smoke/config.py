from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Literal, Optional

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class GlobalConfig(BaseModel):
    output_root: Path = Path("runs")
    viewport_width: int = 1366
    viewport_height: int = 768
    page_load_timeout_s: int = 45
    network_idle_wait_ms: int = 1200
    screenshot_format: Literal["png", "jpeg"] = "png"
    diff_threshold: int = 25
    min_diff_area: int = 100
    min_diff_percent: float = 0.05
    nav_retries: int = 2
    scroll_before_capture: bool = True
    scroll_step_px: int = 700
    scroll_step_wait_ms: int = 120
    scroll_settle_ms: int = 500
    headless: bool = True
    chrome_binary: Optional[str] = None
    log_level: str = "INFO"

    @field_validator(
        "viewport_width",
        "viewport_height",
        "page_load_timeout_s",
        "min_diff_area",
        "nav_retries",
        "scroll_step_px",
    )
    @classmethod
    def must_be_positive(cls, value: int) -> int:
        if value < 1:
            raise ValueError("value must be >= 1")
        return value

    @field_validator("network_idle_wait_ms", "diff_threshold", "scroll_step_wait_ms", "scroll_settle_ms")
    @classmethod
    def must_be_non_negative(cls, value: int) -> int:
        if value < 0:
            raise ValueError("value must be >= 0")
        return value

    @field_validator("diff_threshold")
    @classmethod
    def diff_threshold_range(cls, value: int) -> int:
        if value > 255:
            raise ValueError("diff_threshold must be <= 255")
        return value

    @field_validator("min_diff_percent")
    @classmethod
    def min_diff_percent_range(cls, value: float) -> float:
        if value < 0:
            raise ValueError("min_diff_percent must be >= 0")
        if value > 100:
            raise ValueError("min_diff_percent must be <= 100")
        return value


class DomainConfig(BaseModel):
    name: str
    base_url: str
    exclude_url_patterns: list[str] = Field(default_factory=list)
    include_url_patterns: list[str] = Field(default_factory=list)
    max_depth: int = 2
    max_pages: int = 50
    start_urls: list[str] = Field(default_factory=list)
    mask_selectors: list[str] = Field(default_factory=list)
    wait_after_load_ms: int = 0

    @field_validator("name")
    @classmethod
    def non_empty_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("domain name cannot be empty")
        return value

    @field_validator("base_url")
    @classmethod
    def require_http_url(cls, value: str) -> str:
        if not value.startswith(("http://", "https://")):
            raise ValueError("base_url must start with http:// or https://")
        return value.rstrip("/")

    @field_validator("max_depth", "max_pages")
    @classmethod
    def must_be_non_negative(cls, value: int) -> int:
        if value < 0:
            raise ValueError("value must be >= 0")
        return value

    @field_validator("wait_after_load_ms")
    @classmethod
    def wait_must_be_non_negative(cls, value: int) -> int:
        if value < 0:
            raise ValueError("wait_after_load_ms must be >= 0")
        return value


class LegacyScannerConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    global_config: GlobalConfig = Field(alias="global")
    domains: list[DomainConfig]

    @model_validator(mode="after")
    def require_domains(self) -> "LegacyScannerConfig":
        if not self.domains:
            raise ValueError("at least one domain must be configured")
        return self


class ProjectConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    global_config: GlobalConfig = Field(alias="global")
    domain: DomainConfig


def _parse_bool(raw: str) -> bool:
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_override_value(env_name: str, caster: Any) -> Any:
    raw = os.getenv(env_name)
    if raw is None:
        return None
    if caster is bool:
        return _parse_bool(raw)
    if caster is Path:
        return Path(raw)
    return caster(raw)


def _apply_env_overrides(config: ProjectConfig) -> ProjectConfig:
    overrides: dict[str, Any] = {}
    env_map: dict[str, tuple[str, Any]] = {
        "WVS_OUTPUT_ROOT": ("output_root", Path),
        "WVS_PAGE_LOAD_TIMEOUT_S": ("page_load_timeout_s", int),
        "WVS_NETWORK_IDLE_WAIT_MS": ("network_idle_wait_ms", int),
        "WVS_SCREENSHOT_FORMAT": ("screenshot_format", str),
        "WVS_DIFF_THRESHOLD": ("diff_threshold", int),
        "WVS_MIN_DIFF_AREA": ("min_diff_area", int),
        "WVS_MIN_DIFF_PERCENT": ("min_diff_percent", float),
        "WVS_VIEWPORT_WIDTH": ("viewport_width", int),
        "WVS_VIEWPORT_HEIGHT": ("viewport_height", int),
        "WVS_NAV_RETRIES": ("nav_retries", int),
        "WVS_SCROLL_BEFORE_CAPTURE": ("scroll_before_capture", bool),
        "WVS_SCROLL_STEP_PX": ("scroll_step_px", int),
        "WVS_SCROLL_STEP_WAIT_MS": ("scroll_step_wait_ms", int),
        "WVS_SCROLL_SETTLE_MS": ("scroll_settle_ms", int),
        "WVS_LOG_LEVEL": ("log_level", str),
        "WVS_HEADLESS": ("headless", bool),
        "WVS_CHROME_BINARY": ("chrome_binary", str),
        "DS_OUTPUT_ROOT": ("output_root", Path),
        "DS_PAGE_LOAD_TIMEOUT_S": ("page_load_timeout_s", int),
        "DS_NETWORK_IDLE_WAIT_MS": ("network_idle_wait_ms", int),
        "DS_SCREENSHOT_FORMAT": ("screenshot_format", str),
        "DS_DIFF_THRESHOLD": ("diff_threshold", int),
        "DS_MIN_DIFF_AREA": ("min_diff_area", int),
        "DS_MIN_DIFF_PERCENT": ("min_diff_percent", float),
        "DS_VIEWPORT_WIDTH": ("viewport_width", int),
        "DS_VIEWPORT_HEIGHT": ("viewport_height", int),
        "DS_NAV_RETRIES": ("nav_retries", int),
        "DS_SCROLL_BEFORE_CAPTURE": ("scroll_before_capture", bool),
        "DS_SCROLL_STEP_PX": ("scroll_step_px", int),
        "DS_SCROLL_STEP_WAIT_MS": ("scroll_step_wait_ms", int),
        "DS_SCROLL_SETTLE_MS": ("scroll_settle_ms", int),
        "DS_LOG_LEVEL": ("log_level", str),
        "DS_HEADLESS": ("headless", bool),
        "DS_CHROME_BINARY": ("chrome_binary", str),
    }

    for env_name, (field_name, caster) in env_map.items():
        value = _env_override_value(env_name, caster)
        if value is not None:
            overrides[field_name] = value

    if not overrides:
        return config

    updated_global = config.global_config.model_copy(update=overrides)
    return config.model_copy(update={"global_config": updated_global})


def load_scanner_config(config_path: Path, env_file: Path | None = None) -> ProjectConfig:
    return load_project_config(config_path=config_path, env_file=env_file)


def load_project_config(config_path: Path, env_file: Path | None = None) -> ProjectConfig:
    if env_file is None:
        load_dotenv(override=False)
    elif env_file.exists():
        load_dotenv(env_file, override=False)

    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    raw_data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(raw_data, dict):
        raise ValueError("config file must contain a top-level mapping")

    if "domain" in raw_data:
        config = ProjectConfig.model_validate(raw_data)
    elif "domains" in raw_data:
        legacy = LegacyScannerConfig.model_validate(raw_data)
        config = ProjectConfig.model_validate(
            {
                "global": legacy.global_config.model_dump(mode="json"),
                "domain": legacy.domains[0].model_dump(mode="json"),
            }
        )
    else:
        raise ValueError("config file must contain either 'domain' or 'domains'")

    return _apply_env_overrides(config)


def build_default_project_config(project_name: str, base_url: str) -> ProjectConfig:
    return ProjectConfig(
        **{
            "global": GlobalConfig().model_dump(mode="json"),
            "domain": DomainConfig(name=project_name, base_url=base_url).model_dump(
                mode="json"
            ),
        }
    )


def _yaml_value(value: Any) -> str:
    if isinstance(value, Path):
        value = str(value)
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return json.dumps(str(value))


def _yaml_list(values: list[str], indent: int = 2) -> str:
    spaces = " " * indent
    if not values:
        return " []"
    return "\n" + "\n".join(f"{spaces}- {_yaml_value(value)}" for value in values)


def dump_project_config(config: ProjectConfig) -> str:
    global_config = config.global_config
    domain = config.domain
    return f"""# Design Smoke project configuration.
# Edit these values to control what gets scanned and how visual differences are reported.

global:
  # Folder where run results are saved, relative to this project folder when not absolute.
  output_root: {_yaml_value(global_config.output_root)}
  # Browser window size in pixels. Use this to test desktop, tablet, or mobile layouts.
  viewport_width: {_yaml_value(global_config.viewport_width)}
  viewport_height: {_yaml_value(global_config.viewport_height)}
  # Maximum seconds to wait for the initial page load.
  page_load_timeout_s: {_yaml_value(global_config.page_load_timeout_s)}
  # Extra wait after page load for late network/rendering work.
  network_idle_wait_ms: {_yaml_value(global_config.network_idle_wait_ms)}
  # Screenshot image format. Use png for best diff quality.
  screenshot_format: {_yaml_value(global_config.screenshot_format)}
  # Pixel sensitivity. Higher values ignore subtle color/anti-aliasing changes.
  diff_threshold: {_yaml_value(global_config.diff_threshold)}
  # Ignore changed regions smaller than this many pixels.
  min_diff_area: {_yaml_value(global_config.min_diff_area)}
  # Ignore pages unless at least this percentage of the screenshot changed.
  min_diff_percent: {_yaml_value(global_config.min_diff_percent)}
  # Retry failed page loads/captures this many times.
  nav_retries: {_yaml_value(global_config.nav_retries)}
  # Scroll before screenshots to trigger lazy-loaded images, icons, and animations.
  scroll_before_capture: {_yaml_value(global_config.scroll_before_capture)}
  scroll_step_px: {_yaml_value(global_config.scroll_step_px)}
  scroll_step_wait_ms: {_yaml_value(global_config.scroll_step_wait_ms)}
  scroll_settle_ms: {_yaml_value(global_config.scroll_settle_ms)}
  # Run Chrome without opening a visible browser window.
  headless: {_yaml_value(global_config.headless)}
  # Optional path to a specific Chrome binary. Leave null for the default Chrome.
  chrome_binary: {_yaml_value(global_config.chrome_binary)}
  # Logging detail. Common values: INFO, WARNING, DEBUG.
  log_level: {_yaml_value(global_config.log_level)}

domain:
  # Name shown in reports.
  name: {_yaml_value(domain.name)}
  # Main site URL. Crawling stays on this domain.
  base_url: {_yaml_value(domain.base_url)}
  # URL patterns to skip.
  exclude_url_patterns:{_yaml_list(domain.exclude_url_patterns, indent=4)}
  # Optional allow-list of URL patterns. Leave empty to allow all same-domain pages.
  include_url_patterns:{_yaml_list(domain.include_url_patterns, indent=4)}
  # Crawl depth from the starting page. 0 means only the starting page.
  max_depth: {_yaml_value(domain.max_depth)}
  # Maximum pages to capture in one run.
  max_pages: {_yaml_value(domain.max_pages)}
  # Optional starting URLs. Leave empty to start from base_url.
  start_urls:{_yaml_list(domain.start_urls, indent=4)}
  # CSS selectors to hide before screenshots, such as cookie banners or timestamps.
  mask_selectors:{_yaml_list(domain.mask_selectors, indent=4)}
  # Extra per-page wait after masking and pre-scroll.
  wait_after_load_ms: {_yaml_value(domain.wait_after_load_ms)}
"""
