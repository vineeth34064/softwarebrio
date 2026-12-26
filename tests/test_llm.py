import json

import httpx
import pytest

from lead_enrichment.config import Settings
from lead_enrichment.llm import ExtractionError, Extractor
from lead_enrichment.models import Usage

DATA = {
    "company_overview": None,
    "target_audience": None,
    "contact_points": [],
    "key_people": [],
    "overview_evidence": [],
    "audience_evidence": [],
    "data_confidence_score": 0.0,
}


def gemini_reply(data):
    return {
        "candidates": [
            {"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(data)}]}}
        ],
        "usageMetadata": {
            "promptTokenCount": 100,
            "candidatesTokenCount": 20,
            "thoughtsTokenCount": 10,
        },
    }


async def test_gemini_schema_and_usage():
    def handler(request):
        body = json.loads(request.content)
        assert body["generationConfig"]["responseJsonSchema"]["additionalProperties"] is False
        assert request.headers["x-goog-api-key"] == "test-key"
        return httpx.Response(200, json=gemini_reply(DATA))

    settings = Settings(api_key="test-key", input_price=0.3, output_price=2.5)
    usage = Usage()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await Extractor(settings, client).extract("[]", usage)
    assert result.data_confidence_score == 0
    assert usage.input_tokens == 100 and usage.output_tokens == 30
    assert usage.estimated_cost_usd == 0.000105


async def test_invalid_json_retries_and_counts_both_responses(monkeypatch):
    async def no_sleep(_):
        pass

    monkeypatch.setattr("lead_enrichment.llm.asyncio.sleep", no_sleep)
    replies = [gemini_reply({"bad": True}), gemini_reply(DATA)]
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=replies.pop(0)))
    ) as client:
        usage = Usage()
        await Extractor(Settings(api_key="test"), client).extract("[]", usage)
    assert usage.requests == 2 and usage.input_tokens == 200


async def test_auth_error_is_not_retried_or_leaked():
    usage = Usage()
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(401, text="SECRET"))
    ) as client:
        with pytest.raises(ExtractionError, match="HTTP 401") as error:
            await Extractor(Settings(api_key="SECRET"), client).extract("[]", usage)
    assert "SECRET" not in str(error.value)
    assert usage.requests == 1


async def test_rate_limit_bounded_retries(monkeypatch):
    async def no_sleep(_):
        pass

    monkeypatch.setattr("lead_enrichment.llm.asyncio.sleep", no_sleep)
    usage = Usage()
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(429))
    ) as client:
        with pytest.raises(ExtractionError, match="429"):
            await Extractor(Settings(api_key="test"), client).extract("[]", usage)
    assert usage.requests == 3


@pytest.mark.parametrize("provider", ["openai", "ollama"])
async def test_other_provider_contracts(provider):
    def handler(request):
        body = json.loads(request.content)
        if provider == "ollama":
            assert body["format"]["type"] == "object"
            response = {
                "message": {"content": json.dumps(DATA)},
                "prompt_eval_count": 5,
                "eval_count": 6,
                "done_reason": "stop",
            }
        else:
            assert body["response_format"]["json_schema"]["strict"] is True
            response = {
                "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(DATA)}}],
                "usage": {"prompt_tokens": 5, "completion_tokens": 6},
            }
        return httpx.Response(200, json=response)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        usage = Usage()
        await Extractor(Settings(provider=provider), client).extract("[]", usage)
    assert usage.input_tokens == 5 and usage.output_tokens == 6
