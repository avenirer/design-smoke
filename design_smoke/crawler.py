from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass, field
from typing import Callable
from urllib.parse import urljoin, urlsplit, urlunsplit

from design_smoke.config import DomainConfig


@dataclass
class CrawlVisitResult:
    requested_url: str
    url: str
    depth: int
    status: str
    links: list[str] = field(default_factory=list)
    slug: str | None = None
    image_path: str | None = None
    error: str | None = None

    def to_record(self) -> dict[str, object]:
        return {
            "requested_url": self.requested_url,
            "url": self.url,
            "depth": self.depth,
            "status": self.status,
            "slug": self.slug,
            "image_path": self.image_path,
            "error": self.error,
        }


def canonicalize_url(url: str) -> str:
    split = urlsplit(url.strip())
    if not split.scheme or not split.netloc:
        return ""

    netloc = split.netloc.lower()
    if split.port == 80 and split.scheme == "http":
        netloc = split.hostname or netloc
    if split.port == 443 and split.scheme == "https":
        netloc = split.hostname or netloc

    path = split.path or "/"
    return urlunsplit((split.scheme.lower(), netloc, path, split.query, ""))


class BFSCrawler:
    def __init__(self, domain: DomainConfig):
        self.domain = domain
        self.root_host = urlsplit(domain.base_url).hostname
        if not self.root_host:
            raise ValueError(f"Domain {domain.name} has invalid base_url: {domain.base_url}")

        try:
            self.include_patterns = [re.compile(p) for p in domain.include_url_patterns]
            self.exclude_patterns = [re.compile(p) for p in domain.exclude_url_patterns]
        except re.error as exc:
            raise ValueError(f"Invalid regex in domain '{domain.name}': {exc}") from exc

    def run(
        self, visit_fn: Callable[[str, int], CrawlVisitResult]
    ) -> list[CrawlVisitResult]:
        seed_urls = self.domain.start_urls or [self.domain.base_url]

        queue: deque[tuple[str, int]] = deque()
        queued: set[str] = set()
        visited: set[str] = set()
        results: list[CrawlVisitResult] = []

        for seed in seed_urls:
            canonical = canonicalize_url(seed)
            if canonical and self._is_allowed_url(canonical):
                queue.append((canonical, 0))
                queued.add(canonical)

        while queue and len(results) < self.domain.max_pages:
            url, depth = queue.popleft()
            queued.discard(url)

            if url in visited:
                continue
            if not self._is_allowed_url(url):
                continue

            visited.add(url)
            try:
                outcome = visit_fn(url, depth)
            except Exception as exc:  # defensive: crawler should continue on page errors
                outcome = CrawlVisitResult(
                    requested_url=url,
                    url=url,
                    depth=depth,
                    status="failed",
                    error=str(exc),
                )

            results.append(outcome)

            final_url = canonicalize_url(outcome.url or "")
            if final_url:
                visited.add(final_url)

            if outcome.status != "success":
                continue
            if depth >= self.domain.max_depth:
                continue

            base_for_join = final_url or url
            for href in outcome.links:
                absolute = canonicalize_url(urljoin(base_for_join, href))
                if not absolute:
                    continue
                if absolute in visited or absolute in queued:
                    continue
                if not self._is_allowed_url(absolute):
                    continue
                queue.append((absolute, depth + 1))
                queued.add(absolute)

        return results

    def _is_allowed_url(self, url: str) -> bool:
        split = urlsplit(url)
        if split.hostname != self.root_host:
            return False

        if self.include_patterns and not any(p.search(url) for p in self.include_patterns):
            return False

        if any(p.search(url) for p in self.exclude_patterns):
            return False

        return True
