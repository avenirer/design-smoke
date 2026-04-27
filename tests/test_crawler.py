from design_smoke.config import DomainConfig
from design_smoke.crawler import BFSCrawler, CrawlVisitResult, canonicalize_url


def test_canonicalize_removes_fragment_and_keeps_query():
    url = "https://example.com/path?a=1#hero"
    assert canonicalize_url(url) == "https://example.com/path?a=1"


def test_canonicalize_defaults_path_and_lower_host():
    url = "https://EXAMPLE.com"
    assert canonicalize_url(url) == "https://example.com/"


def test_bfs_respects_include_exclude_and_depth():
    domain = DomainConfig(
        name="example",
        base_url="https://example.com",
        include_url_patterns=["example.com"],
        exclude_url_patterns=["/skip"],
        max_depth=1,
        max_pages=10,
    )
    crawler = BFSCrawler(domain)

    graph = {
        "https://example.com/": [
            "/keep",
            "/skip",
            "https://external.com/path",
        ],
        "https://example.com/keep": ["/keep/deeper"],
    }

    def visit(url: str, depth: int) -> CrawlVisitResult:
        return CrawlVisitResult(
            requested_url=url,
            url=url,
            depth=depth,
            status="success",
            links=graph.get(url, []),
            slug="slug",
            image_path="screenshots/slug.png",
        )

    results = crawler.run(visit)
    urls = [result.url for result in results]
    assert "https://example.com/" in urls
    assert "https://example.com/keep" in urls
    assert "https://example.com/skip" not in urls
    assert "https://example.com/keep/deeper" not in urls
