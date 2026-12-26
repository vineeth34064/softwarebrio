"""Command-line entry point and input validation."""

import argparse
import asyncio
import json
import logging
from pathlib import Path

from .config import Settings
from .models import RunOutput
from .pipeline import run
from .report import write_report


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Autonomous public-company lead enrichment")
    result.add_argument("domains", nargs="*", help="Company domains, e.g. postman.com supabase.com")
    result.add_argument("--input", type=Path, help="JSON array of domain strings")
    result.add_argument("--output", type=Path, default=Path("output.json"))
    result.add_argument("--report", type=Path, default=Path("report.html"))
    result.add_argument("--max-pages", type=int, help="Page budget per domain, 1–20")
    result.add_argument(
        "--crawl-only", action="store_true", help="Retrieve pages without calling an LLM"
    )
    result.add_argument(
        "--from-crawl", type=Path, help="Re-extract saved pages without browsing again"
    )
    return result


def read_domains(args) -> tuple[list[str], RunOutput | None]:
    domains = list(args.domains)
    if args.input:
        value = json.loads(args.input.read_text(encoding="utf-8-sig"))
        if not isinstance(value, list) or any(not isinstance(x, str) for x in value):
            raise ValueError("Input JSON must be an array of domain strings")
        domains.extend(value)
    cached = (
        RunOutput.model_validate_json(args.from_crawl.read_text(encoding="utf-8-sig"))
        if args.from_crawl
        else None
    )
    if not domains and cached:
        domains = [r.domain for r in cached.results]
    domains = list(dict.fromkeys(d.strip().lower() for d in domains if d.strip()))
    if not domains:
        raise ValueError("Provide domains or --input domains.json")
    return domains, cached


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S"
    )
    # Third-party HTTP debug logs can contain sensitive request metadata.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    try:
        settings = Settings.from_env()
        if args.max_pages is not None:
            settings.max_pages = args.max_pages
        settings.validate(require_key=not args.crawl_only)
        domains, cached = read_domains(args)
        protected = {Path(".env").resolve(), Path(".env.example").resolve()}
        if args.input:
            protected.add(args.input.resolve())
        if args.from_crawl:
            protected.add(args.from_crawl.resolve())
        if args.output.resolve() in protected or args.report.resolve() in protected:
            raise ValueError("Output paths must not overwrite configuration or input files")
        if args.output.resolve() == args.report.resolve():
            raise ValueError("JSON output and HTML report must use different paths")
        output = asyncio.run(run(domains, settings, args.output, args.crawl_only, cached))
        write_report(output, args.report)
    except KeyboardInterrupt:
        logging.error("Interrupted. Completed domains remain in the JSON checkpoint.")
        return 130
    except (ValueError, OSError) as exc:
        logging.error(
            "Configuration or file error (%s). Check input, .env and output paths.",
            type(exc).__name__,
        )
        return 2
    except Exception as exc:
        logging.error(
            "Startup failed (%s). Ensure Chromium is installed: "
            "python -m playwright install chromium",
            type(exc).__name__,
        )
        return 2
    for item in output.results:
        print(
            f"{item.domain}: {item.status} | {len(item.pages)} pages | "
            f"{item.usage.input_tokens + item.usage.output_tokens} LLM tokens"
        )
        for warning in item.warnings:
            print(f"  Note: {warning}")
    print(f"JSON: {args.output.resolve()}\nReport: {args.report.resolve()}")
    return 1 if any(item.status == "failed" for item in output.results) else 0
