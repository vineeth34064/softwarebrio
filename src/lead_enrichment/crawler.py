"""Bounded browser navigation with per-page isolation and polite robots handling."""

import asyncio
import ipaddress
import logging
import socket
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from playwright.async_api import Browser, Error, Route
from playwright.async_api import TimeoutError as BrowserTimeout

from .config import Settings
from .content import (
    EMAIL_RE,
    canonical_url,
    extract_html,
    host_key,
    navigation_priority,
    rank_link,
    same_company,
)
from .discovery import discover_sitemap_urls
from .models import PageRecord

LOG = logging.getLogger(__name__)
USER_AGENT = "LeadEnrichmentAgent/1.0"


def normalize_domain(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Domain must be a non-empty string")
    raw = value.strip()
    url = canonical_url(raw if "://" in raw else f"https://{raw}")
    if not url or urlsplit(url).path != "/" or "?" in raw or "#" in raw:
        raise ValueError("Input must be a public company domain, not a page URL")
    host = urlsplit(url).hostname or ""
    if "." not in host or host.endswith((".local", ".localhost", ".internal")):
        raise ValueError("Input must be a public company domain")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        if not address.is_global:
            raise ValueError("Private or local addresses are not supported")
    return url


async def public_host(host: str) -> bool:
    try:
        addresses = await asyncio.wait_for(
            asyncio.to_thread(socket.getaddrinfo, host, None, type=socket.SOCK_STREAM), 5
        )
        return bool(addresses) and all(ipaddress.ip_address(a[4][0]).is_global for a in addresses)
    except (OSError, ValueError, TimeoutError):
        return False


class Crawler:
    def __init__(self, browser: Browser, settings: Settings):
        self.browser, self.settings = browser, settings

    async def crawl(self, domain: str) -> list[PageRecord]:
        home = normalize_domain(domain)
        host = urlsplit(home).hostname or ""
        if not await public_host(host):
            return [
                PageRecord(
                    url=home, status="failed", error="Domain DNS is unavailable or non-public"
                )
            ]
        context = await self.browser.new_context(
            service_workers="block", accept_downloads=False, locale="en-US"
        )
        dns_cache: dict[str, bool] = {}

        async def route_request(route: Route):
            request = route.request
            parsed = urlsplit(request.url)
            if parsed.scheme not in {"http", "https"}:
                await route.abort()
                return
            hostname = parsed.hostname or ""
            if hostname not in dns_cache:
                dns_cache[hostname] = await public_host(hostname)
            if not dns_cache[hostname] or request.resource_type in {"image", "media", "font"}:
                await route.abort()
            elif request.is_navigation_request() and not same_company(request.url, home):
                await route.abort()
            else:
                await route.continue_()

        await context.route("**/*", route_request)
        records: list[PageRecord] = []
        queue = [home]
        visited: set[str] = set()
        robots: dict[str, RobotFileParser | None] = {}
        sitemap_checked = False
        has_contact = False
        try:
            async with httpx.AsyncClient(timeout=10, follow_redirects=False) as client:
                while queue and len(records) < self.settings.max_pages:
                    url = queue.pop(0)
                    if url in visited:
                        continue
                    visited.add(url)
                    LOG.info("Browsing %s", url)
                    allowed = await self._robots_allowed(client, url, robots)
                    if not allowed:
                        records.append(
                            PageRecord(
                                url=url,
                                status="skipped",
                                error="Disallowed by robots.txt or robots unavailable",
                            )
                        )
                        continue
                    page = await context.new_page()
                    try:
                        record = await self._fetch(page, url)
                        records.append(record)
                        visited.add(record.url)
                        if record.status == "ok":
                            has_contact = has_contact or any(
                                email.rsplit("@", 1)[-1].lower() == host_key(home)
                                for email in EMAIL_RE.findall(record.text)
                            )
                            candidates = list(record.links)
                            if not sitemap_checked:
                                sitemap_checked = True
                                parsed_home = urlsplit(record.url)
                                site_home = f"{parsed_home.scheme}://{parsed_home.netloc}/"
                                parser = robots.get(home.rstrip("/"))
                                seeds = parser.site_maps() or [] if parser else []

                                async def allowed_sitemap(candidate: str) -> bool:
                                    hostname = urlsplit(candidate).hostname or ""
                                    return await public_host(
                                        hostname
                                    ) and await self._robots_allowed(client, candidate, robots)

                                candidates.extend(
                                    await discover_sitemap_urls(
                                        client, site_home, seeds, allowed_sitemap
                                    )
                                )
                            for candidate in candidates:
                                link = canonical_url(candidate, record.url)
                                if (
                                    link
                                    and same_company(link, home)
                                    and rank_link(link)
                                    and link not in visited
                                    and link not in queue
                                ):
                                    queue.append(link)
                            queue.sort(
                                key=lambda candidate: navigation_priority(candidate, has_contact),
                                reverse=True,
                            )
                            queue = queue[:50]
                    finally:
                        await page.close()
                    await asyncio.sleep(self.settings.delay_seconds)
        finally:
            await context.close()
        return records

    async def _robots_allowed(self, client, url, cache) -> bool:
        parsed = urlsplit(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in cache:
            parser = RobotFileParser()
            try:
                response = await client.get(
                    f"{origin}/robots.txt", headers={"User-Agent": USER_AGENT}
                )
                if response.status_code in {404, 410}:
                    parser.parse([])
                elif response.status_code == 200:
                    parser.parse(response.text.splitlines())
                elif response.is_redirect:
                    # Only follow public same-company redirects; avoid unconstrained requests.
                    target = canonical_url(response.headers.get("location", ""), origin)
                    if not target or host_key(target) != host_key(url):
                        cache[origin] = None
                        return False
                    if not await public_host(urlsplit(target).hostname or ""):
                        cache[origin] = None
                        return False
                    redirected = await client.get(target, headers={"User-Agent": USER_AGENT})
                    if redirected.status_code != 200:
                        cache[origin] = None
                        return False
                    parser.parse(redirected.text.splitlines())
                else:
                    cache[origin] = None
                    return False
                cache[origin] = parser
            except httpx.HTTPError:
                cache[origin] = None
        parser = cache[origin]
        return parser is not None and parser.can_fetch(USER_AGENT, url)

    async def _fetch(self, page, url: str) -> PageRecord:
        for attempt in range(2):
            try:
                response = await page.goto(
                    url, wait_until="domcontentloaded", timeout=self.settings.page_timeout * 1000
                )
                status = response.status if response else None
                if status in {401, 403, 429}:
                    return PageRecord(
                        url=url,
                        status="blocked",
                        http_status=status,
                        error="Access denied or rate limited; no bypass attempted",
                    )
                if status and status >= 500 and attempt == 0:
                    await asyncio.sleep(2)
                    continue
                if status and status >= 400:
                    return PageRecord(
                        url=url, status="failed", http_status=status, error=f"HTTP {status}"
                    )
                await page.wait_for_selector("body", timeout=5000)
                # Bounded hydration wait. Analytics can prevent networkidle indefinitely.
                try:
                    await page.wait_for_load_state("networkidle", timeout=3500)
                except BrowserTimeout:
                    pass
                await page.wait_for_timeout(1200)
                record = extract_html(await page.content(), canonical_url(page.url) or url)
                record.http_status = status
                title = record.title.lower()
                if any(
                    marker in title
                    for marker in (
                        "just a moment",
                        "access denied",
                        "verify you are human",
                        "security checkpoint",
                    )
                ):
                    record.status, record.error = (
                        "blocked",
                        "Bot challenge detected; no bypass attempted",
                    )
                elif len(record.text.strip()) < 60:
                    record.status, record.error = "failed", "Insufficient readable content"
                return record
            except (Error, OSError):
                if attempt == 0:
                    await asyncio.sleep(1)
                else:
                    return PageRecord(
                        url=url, status="failed", error="Browser navigation failed or timed out"
                    )
        return PageRecord(url=url, status="failed", error="Page retries exhausted")
