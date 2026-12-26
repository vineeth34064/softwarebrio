"""Real Chromium, deterministic mocked website; no third-party requests or API key."""

import httpx
from playwright.async_api import async_playwright

from lead_enrichment.config import Settings
from lead_enrichment.crawler import Crawler


async def test_browser_extracts_javascript_and_handles_404_and_challenge():
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        context = await browser.new_context()

        async def respond(route):
            if route.request.url.endswith("/missing"):
                await route.fulfill(status=404, body="Not found")
            elif route.request.url.endswith("/blocked"):
                await route.fulfill(
                    status=200,
                    content_type="text/html",
                    body="<title>Just a moment...</title><body>Verify you are human before you continue to this website.</body>",
                )
            else:
                await route.fulfill(
                    status=200,
                    content_type="text/html",
                    body="""
                    <body><main id="app"></main><script>setTimeout(() => {
                    document.getElementById('app').innerHTML = '<h1>Rendered company</h1><p>We build voice agents for customer service teams worldwide.</p>';
                    }, 100)</script></body>""",
                )

        await context.route("**/*", respond)
        crawler = Crawler(browser, Settings())
        page = await context.new_page()
        rendered = await crawler._fetch(page, "https://example.com/")
        missing = await crawler._fetch(page, "https://example.com/missing")
        blocked = await crawler._fetch(page, "https://example.com/blocked")
        await browser.close()
    assert rendered.status == "ok" and "voice agents" in rendered.text
    assert "setTimeout" not in rendered.text
    assert missing.status == "failed" and missing.http_status == 404
    assert blocked.status == "blocked"


async def test_robots_disallow_and_missing_file():
    crawler = Crawler(None, Settings())
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _: httpx.Response(200, text="User-agent: *\nDisallow: /private")
        )
    ) as client:
        cache = {}
        assert not await crawler._robots_allowed(client, "https://example.com/private", cache)
        assert await crawler._robots_allowed(client, "https://example.com/about", cache)
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(404))
    ) as client:
        assert await crawler._robots_allowed(client, "https://example.com/about", {})
