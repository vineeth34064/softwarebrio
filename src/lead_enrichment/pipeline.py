"""Per-company failure boundaries with durable checkpoints after every company."""

import asyncio
import logging
import time
from pathlib import Path

from playwright.async_api import async_playwright

from .config import Settings
from .content import build_context
from .crawler import Crawler
from .grounding import ground
from .llm import ExtractionError, Extractor
from .models import DomainResult, RunOutput

LOG = logging.getLogger(__name__)


def save_output(output: RunOutput, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(output.model_dump_json(indent=2), encoding="utf-8")
    temp.replace(path)


async def enrich_domain(
    domain: str, crawler, extractor, settings, crawl_only=False
) -> DomainResult:
    started = time.monotonic()
    result = DomainResult(domain=domain, status="failed")
    try:
        # Includes the full bounded crawl, DNS checks, robots requests and retries.
        async with asyncio.timeout(settings.max_pages * (settings.page_timeout * 2 + 35)):
            result.pages = await crawler.crawl(domain)
        context, result.context_tokens = build_context(result.pages, settings.context_tokens)
        if not any(page.status == "ok" for page in result.pages):
            result.warnings.append("No usable public pages were retrieved")
        elif crawl_only:
            result.status = "crawled"
        else:
            extracted = await extractor.extract(context, result.usage)
            result.intelligence, warnings = ground(extracted, context)
            result.warnings.extend(warnings)
            intel = result.intelligence
            if not any(
                (
                    intel.company_overview,
                    intel.target_audience,
                    intel.contact_points,
                    intel.key_people,
                )
            ):
                result.warnings.append("No extracted fields passed evidence validation")
                result.status = "failed"
            elif (
                warnings
                or any(p.status != "ok" for p in result.pages)
                or not all(
                    (
                        intel.company_overview,
                        intel.target_audience,
                        intel.contact_points,
                        intel.key_people,
                    )
                )
            ):
                result.status = "partial"
            else:
                result.status = "success"
    except (ValueError, ExtractionError) as exc:
        result.warnings.append(str(exc))
    except TimeoutError:
        result.warnings.append("Company research exceeded its time budget")
    except Exception as exc:
        # A domain must never terminate the batch. Do not leak provider payloads in logs.
        result.warnings.append(
            f"Company processing failed ({type(exc).__name__}); remaining domains continue"
        )
    result.duration_seconds = round(time.monotonic() - started, 2)
    return result


async def run(
    domains: list[str],
    settings: Settings,
    output_path: Path,
    crawl_only: bool = False,
    cached: RunOutput | None = None,
) -> RunOutput:
    output = RunOutput(
        provider=settings.provider, model=settings.model, mode="crawl" if crawl_only else "enrich"
    )
    extractor = Extractor(settings)
    if cached:

        class CachedCrawler:
            async def crawl(self, domain):
                for result in cached.results:
                    if result.domain == domain:
                        return result.pages
                raise ValueError("Domain not found in saved crawl")

        for domain in domains:
            result = await enrich_domain(domain, CachedCrawler(), extractor, settings, crawl_only)
            output.results.append(result)
            save_output(output, output_path)
            LOG.info("%s: %s (%ss)", domain, result.status, result.duration_seconds)
        return output
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        try:
            crawler = Crawler(browser, settings)
            for domain in domains:
                result = await enrich_domain(domain, crawler, extractor, settings, crawl_only)
                output.results.append(result)
                save_output(output, output_path)
                LOG.info("%s: %s (%ss)", domain, result.status, result.duration_seconds)
        finally:
            await browser.close()
    return output
