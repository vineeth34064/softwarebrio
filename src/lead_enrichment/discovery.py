"""Bounded sitemap discovery; URLs are candidates, never evidence themselves."""

import logging
from collections.abc import Awaitable, Callable
from xml.etree import ElementTree

import httpx

from .content import canonical_url, host_key, rank_link, same_company

LOG = logging.getLogger(__name__)
MAX_SITEMAP_BYTES = 2_000_000
MAX_SITEMAPS = 3
MAX_URLS = 5000


def parse_sitemap(xml: bytes) -> tuple[bool, list[str]]:
    if len(xml) > MAX_SITEMAP_BYTES or b"<!doctype" in xml.lower() or b"<!entity" in xml.lower():
        return False, []
    try:
        root = ElementTree.fromstring(xml)
    except ElementTree.ParseError:
        return False, []
    kind = root.tag.rsplit("}", 1)[-1]
    if kind not in {"sitemapindex", "urlset"}:
        return False, []
    urls = [
        node.text.strip()
        for node in root.iter()
        if node.tag.rsplit("}", 1)[-1] == "loc" and node.text
    ]
    return kind == "sitemapindex", urls[:MAX_URLS]


async def discover_sitemap_urls(
    client: httpx.AsyncClient,
    home: str,
    seeds: list[str],
    allowed: Callable[[str], Awaitable[bool]],
) -> list[str]:
    queue = list(dict.fromkeys([*seeds, home.rstrip("/") + "/sitemap.xml"]))
    visited: set[str] = set()
    found: set[str] = set()
    requests = 0
    while queue and requests < MAX_SITEMAPS:
        url = canonical_url(queue.pop(0))
        if not url or url in visited or host_key(url) != host_key(home):
            continue
        visited.add(url)
        if not await allowed(url):
            continue
        requests += 1
        LOG.info("Discovering sitemap %s", url)
        try:
            async with client.stream("GET", url) as response:
                if response.is_redirect:
                    target = canonical_url(response.headers.get("location", ""), url)
                    if target and host_key(target) == host_key(home):
                        queue.insert(0, target)
                    continue
                if response.status_code != 200:
                    continue
                chunks = bytearray()
                async for chunk in response.aiter_bytes():
                    chunks.extend(chunk)
                    if len(chunks) > MAX_SITEMAP_BYTES:
                        break
                index, urls = parse_sitemap(bytes(chunks))
        except httpx.HTTPError:
            continue
        if index:
            # Try likely company pages before generic product/docs sitemap partitions.
            queue.extend(sorted(urls, key=rank_link, reverse=True))
            queue = queue[:MAX_URLS]
        else:
            for candidate in urls:
                link = canonical_url(candidate)
                if link and same_company(link, home) and rank_link(link):
                    found.add(link)
    return sorted(found, key=lambda url: (-rank_link(url), url))[:200]
