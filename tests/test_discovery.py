from unittest.mock import AsyncMock

import httpx
import pytest

from lead_enrichment.content import navigation_priority, rank_link, same_company
from lead_enrichment.discovery import MAX_SITEMAP_BYTES, discover_sitemap_urls, parse_sitemap


def test_sitemap_index_and_namespaced_urls():
    index, urls = parse_sitemap(
        b'<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><sitemap><loc>https://acme.com/pages.xml</loc></sitemap></sitemapindex>'
    )
    assert index and urls == ["https://acme.com/pages.xml"]


@pytest.mark.parametrize(
    "body", [b"not XML", b"<html/>", b"<!DOCTYPE x><urlset/>", b"X" * (MAX_SITEMAP_BYTES + 1)]
)
def test_sitemap_rejects_unsafe_or_invalid_input(body):
    assert parse_sitemap(body) == (False, [])


def test_scope_and_new_priorities():
    assert same_company("https://docs.acme.com/support", "https://acme.com/")
    assert not same_company("https://dashboard.acme.com/login", "https://acme.com/")
    assert not same_company("https://acme.com.evil.example/support", "https://acme.com/")
    assert rank_link("https://acme.com/blog/meet-our-new-cfo") > rank_link(
        "https://acme.com/customers/foo"
    )
    assert rank_link("https://acme.com/blog/how-to-automate-customer-support") == 0
    assert rank_link("https://acme.com/custom-agents/customer-support-agent") == 0
    assert rank_link("https://acme.com/dashboard/support/new") == 0
    assert rank_link("https://acme.com/login/contact") == 0


def test_contact_discovery_balances_remaining_navigation_budget():
    support = "https://acme.com/support"
    leadership = "https://acme.com/blog/new-cfo"
    assert navigation_priority(support, False) > navigation_priority(leadership, False)
    assert navigation_priority(support, True) < navigation_priority(leadership, True)
    assert rank_link("https://acme.com/contact-us") > rank_link(leadership)


async def test_nested_sitemap_and_foreign_url_filter():
    def handler(request):
        if request.url.path == "/sitemap.xml":
            return httpx.Response(
                200,
                text="<sitemapindex><sitemap><loc>https://acme.com/pages.xml</loc></sitemap></sitemapindex>",
            )
        return httpx.Response(
            200,
            text="<urlset><url><loc>https://acme.com/team</loc></url><url><loc>https://docs.acme.com/support</loc></url><url><loc>https://evil.example/about</loc></url></urlset>",
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        urls = await discover_sitemap_urls(
            client, "https://acme.com/", [], AsyncMock(return_value=True)
        )
    assert set(urls) == {"https://acme.com/team", "https://docs.acme.com/support"}


async def test_robots_denial_prevents_sitemap_request():
    def handler(_):
        pytest.fail("Disallowed sitemap must not be fetched")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        assert (
            await discover_sitemap_urls(
                client, "https://acme.com/", [], AsyncMock(return_value=False)
            )
            == []
        )
