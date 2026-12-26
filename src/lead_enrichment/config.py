"""Environment configuration; secret values never appear in repr or reports."""

import math
import os
from dataclasses import dataclass, field

from dotenv import load_dotenv


@dataclass
class Settings:
    provider: str = "gemini"
    model: str = "gemini-3.5-flash-lite"
    api_key: str = field(default="", repr=False)
    base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    max_pages: int = 7
    context_tokens: int = 12000
    page_timeout: float = 30
    llm_timeout: float = 120
    delay_seconds: float = 1
    attempts: int = 3
    input_price: float | None = None
    output_price: float | None = None

    def validate(self, require_key: bool = True) -> None:
        if self.provider not in {"gemini", "openai", "ollama"}:
            raise ValueError("LLM_PROVIDER must be gemini, openai, or ollama")
        if require_key and self.provider != "ollama" and not self.api_key.strip():
            raise ValueError(f"Set {self.provider.upper()}_API_KEY in .env first")
        if not 1 <= self.max_pages <= 20:
            raise ValueError("MAX_PAGES must be between 1 and 20")
        if not 1000 <= self.context_tokens <= 60000:
            raise ValueError("CONTEXT_TOKENS must be between 1000 and 60000")
        if not 1 <= self.page_timeout <= 180 or not 1 <= self.llm_timeout <= 600:
            raise ValueError("Timeouts must be positive and at most 180s (page) / 600s (LLM)")
        for price in (self.input_price, self.output_price):
            if price is not None and (price < 0 or not math.isfinite(price)):
                raise ValueError("Token prices must be finite, nonnegative numbers")

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv(encoding="utf-8-sig")
        provider = os.getenv("LLM_PROVIDER", "gemini").lower()
        defaults = {
            "gemini": ("gemini-3.5-flash-lite", "https://generativelanguage.googleapis.com/v1beta"),
            "openai": ("gpt-4o-mini", os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")),
            "ollama": ("qwen2.5:7b", os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")),
        }
        model, base = defaults.get(provider, defaults["gemini"])
        return cls(
            provider=provider,
            model=os.getenv("LLM_MODEL") or model,
            api_key=os.getenv(f"{provider.upper()}_API_KEY", ""),
            base_url=base.rstrip("/"),
            max_pages=int(os.getenv("MAX_PAGES", "7")),
            context_tokens=int(os.getenv("CONTEXT_TOKENS", "12000")),
            page_timeout=float(os.getenv("PAGE_TIMEOUT_SECONDS", "30")),
            llm_timeout=float(os.getenv("LLM_TIMEOUT_SECONDS", "120")),
            input_price=_price("INPUT_USD_PER_MILLION"),
            output_price=_price("OUTPUT_USD_PER_MILLION"),
        )


def _price(name: str) -> float | None:
    value = os.getenv(name, "").strip()
    return float(value) if value else None
