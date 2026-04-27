from design_smoke.storage import ProjectRunStorage


def test_slug_for_url_uses_path_without_domain():
    slug = ProjectRunStorage.slug_for_url("https://www.example.com/whatever/page")

    assert slug.startswith("whatever_page_")
    assert "www.example.com" not in slug


def test_slug_for_root_url_uses_root_label():
    slug = ProjectRunStorage.slug_for_url("https://www.example.com/")

    assert slug.startswith("root_")


def test_slug_for_url_keeps_query_identity_without_domain():
    slug = ProjectRunStorage.slug_for_url(
        "https://www.example.com/2022/02/?post_type=news"
    )

    assert slug.startswith("2022_02_post_type_news_")
    assert "www.example.com" not in slug
