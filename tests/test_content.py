import json

import pytest

from lead_enrichment.content import build_context, canonical_url, extract_html, rank_link
from lead_enrichment.crawler import normalize_domain
from lead_enrichment.models import PageRecord


def test_cleaning_preserves_contact_links_without_navigation_noise():
    html = """<title>Acme</title><script>evil()</script><style>.hidden{}</style>
    <nav>Navigation noise <a href="/about?utm_source=test">About</a></nav>
    <main><h1>Acme builds software.</h1><p>For developers.</p></main>
    <footer><a href="mailto:sales@acme.com?subject=Hello">Email us</a>
    <a href="https://www.linkedin.com/in/alex/">Alex</a></footer>"""
    record = extract_html(html, "https://acme.com/")
    assert "evil" not in record.text and "Navigation noise" not in record.text
    assert "sales@acme.com" in record.text
    assert "https://www.linkedin.com/in/alex" in record.text
    assert "https://acme.com/about" in record.links


def test_context_is_json_and_enforces_budget_even_with_escaping():
    pages = [
        PageRecord(url=f"https://acme.com/{i}", text=('\\" multilingual 数据 ' * 5000))
        for i in range(7)
    ]
    context, count = build_context(pages, 1000)
    assert count <= 1000
    assert len(json.loads(context)) == 7


def test_failed_page_is_not_used_as_context():
    text, _ = build_context(
        [PageRecord(url="https://acme.com", status="blocked", text="challenge")], 1000
    )
    assert json.loads(text) == []


@pytest.mark.parametrize(
    "domain",
    [
        "localhost",
        "127.0.0.1",
        "169.254.169.254",
        "example.com/about",
        "https://user:pass@example.com",
        "file:///etc/passwd",
        "example.com:8443",
        "",
    ],
)
def test_invalid_domains(domain):
    with pytest.raises(ValueError):
        normalize_domain(domain)


def test_urls_and_discovery():
    assert normalize_domain("Postman.com") == "https://postman.com/"
    assert canonical_url("/about?a=1#team", "https://example.com") == "https://example.com/about"
    assert canonical_url("javascript:alert(1)") is None
    assert rank_link("https://example.com/company/about-us") > rank_link("https://example.com/blog")
    assert rank_link("https://example.com/jp/company/about") == 0
    assert rank_link("https://example.com/customers") > rank_link(
        "https://example.com/customers/acme"
    )


def test_repeated_roles_are_not_detached_from_people():
    record = extract_html(
        "<main><p>Alice</p><p>Co-founder</p><p>Bob</p><p>Co-founder</p></main>",
        "https://example.com/team",
    )
    assert record.text.count("Co-founder") == 2
