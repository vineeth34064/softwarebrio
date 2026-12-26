from unittest.mock import AsyncMock

import pytest
from playwright.async_api import TimeoutError as BrowserTimeout

from lead_enrichment.config import Settings
from lead_enrichment.crawler import Crawler
from lead_enrichment.models import PageRecord


async def test_discovery_obeys_budget_same_company_and_priority(monkeypatch):
    monkeypatch.setattr("lead_enrichment.crawler.public_host", AsyncMock(return_value=True))
    monkeypatch.setattr("lead_enrichment.crawler.discover_sitemap_urls", AsyncMock(return_value=[]))
    context = AsyncMock()
    context.new_page.return_value = AsyncMock()
    browser = AsyncMock()
    browser.new_context.return_value = context
    crawler = Crawler(browser, Settings(max_pages=3, delay_seconds=0))
    monkeypatch.setattr(crawler, "_robots_allowed", AsyncMock(return_value=True))

    async def fetch(page, url):
        return PageRecord(
            url=url,
            text="Useful company content",
            links=[
                "https://example.com/pricing",
                "https://example.com/about",
                "https://example.com/team",
                "https://other.example/about",
                "https://example.com/jp/about",
                "https://example.com/about#duplicate",
            ]
            if url.endswith("/")
            else [],
        )

    monkeypatch.setattr(crawler, "_fetch", fetch)
    pages = await crawler.crawl("example.com")
    assert [p.url for p in pages] == [
        "https://example.com/",
        "https://example.com/about",
        "https://example.com/team",
    ]
    context.close.assert_awaited_once()


async def test_timeout_stops_after_two_attempts(monkeypatch):
    async def no_sleep(_):
        pass

    monkeypatch.setattr("lead_enrichment.crawler.asyncio.sleep", no_sleep)
    page = AsyncMock()
    page.goto.side_effect = BrowserTimeout("test timeout")
    result = await Crawler(None, Settings())._fetch(page, "https://example.com/")
    assert result.status == "failed"
    assert page.goto.await_count == 2


@pytest.mark.parametrize("status", [401, 403, 429])
async def test_access_denial_is_not_retried(status):
    page = AsyncMock()
    page.goto.return_value.status = status
    result = await Crawler(None, Settings())._fetch(page, "https://example.com/")
    assert result.status == "blocked"
    assert page.goto.await_count == 1
