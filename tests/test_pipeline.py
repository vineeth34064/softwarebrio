from pathlib import Path

import pytest

from lead_enrichment.config import Settings
from lead_enrichment.models import DomainResult, Intelligence, PageRecord, RunOutput
from lead_enrichment.pipeline import enrich_domain, save_output
from lead_enrichment.report import write_report


class FakeCrawler:
    async def crawl(self, domain):
        if domain == "bad.example":
            raise RuntimeError("Browser failure")
        return [
            PageRecord(url="https://good.example/", text="Company builds tools for developers.")
        ]


class FakeExtractor:
    async def extract(self, context, usage):
        evidence = {
            "source_url": "https://good.example/",
            "quote": "Company builds tools for developers.",
        }
        return Intelligence(
            company_overview="Company builds tools. Developers use them.",
            target_audience="Developers",
            contact_points=[],
            key_people=[],
            overview_evidence=[evidence],
            audience_evidence=[evidence],
            data_confidence_score=0.8,
        )


async def test_failed_domain_does_not_stop_next_domain():
    crawler, extractor, settings = FakeCrawler(), FakeExtractor(), Settings()
    results = [
        await enrich_domain(d, crawler, extractor, settings)
        for d in ["bad.example", "good.example"]
    ]
    assert results[0].status == "failed"
    assert results[1].status == "partial"
    assert results[1].intelligence.target_audience == "Developers"


async def test_crawl_only_never_calls_llm():
    result = await enrich_domain("good.example", FakeCrawler(), None, Settings(), crawl_only=True)
    assert result.status == "crawled" and result.intelligence is None


def test_atomic_checkpoint_and_escaped_report(tmp_path: Path):
    output = RunOutput(
        provider="test",
        model="test",
        mode="enrich",
        results=[DomainResult(domain="<script>alert(1)</script>", status="failed")],
    )
    path = tmp_path / "nested" / "output.json"
    save_output(output, path)
    assert RunOutput.model_validate_json(path.read_text()).results[0].status == "failed"
    assert not path.with_suffix(".json.tmp").exists()
    report = tmp_path / "report.html"
    write_report(output, report)
    assert "<script>" not in report.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "kwargs",
    [{"max_pages": 0}, {"context_tokens": 1}, {"input_price": float("nan")}, {"llm_timeout": -1}],
)
def test_invalid_settings(kwargs):
    with pytest.raises(ValueError):
        Settings(**kwargs).validate(require_key=False)
