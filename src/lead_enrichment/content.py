"""Turn rendered HTML into compact text while retaining public contact links."""

import json
import re
from functools import lru_cache
from urllib.parse import unquote, urljoin, urlsplit, urlunsplit

import tiktoken
from bs4 import BeautifulSoup

from .models import PageRecord

EMAIL_RE = re.compile(r"(?<![\w.+-])[\w.+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(?![\w.-])")
RELEVANCE = {
    "about": 100,
    "team": 95,
    "leadership": 95,
    "company": 85,
    "contact": 104,
    "pricing": 70,
    "customers": 55,
    "solutions": 50,
    "support": 110,
    "help": 105,
    "speakers": 98,
    "founders": 105,
    "careers": 82,
    "sales": 80,
    "privacy": 60,
    "terms": 58,
}


def canonical_url(url: str, base: str = "") -> str | None:
    try:
        parsed = urlsplit(urljoin(base, url))
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return None
        if parsed.username or parsed.password or parsed.port not in {None, 80, 443}:
            return None
        host = parsed.hostname.lower().encode("idna").decode()
        path = re.sub(r"/{2,}", "/", parsed.path or "/")
        return urlunsplit((parsed.scheme, host, path.rstrip("/") or "/", "", ""))
    except (ValueError, UnicodeError):
        return None


def host_key(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def same_company(url: str, home: str) -> bool:
    """Limit navigation to the supplied domain and public documentation/support hosts."""
    root = host_key(home)
    host = host_key(url)
    return host == root or host in {
        f"{prefix}.{root}" for prefix in ("docs", "help", "support", "developers")
    }


def rank_link(url: str) -> int:
    path = urlsplit(url).path.lower()
    segments = path.strip("/").split("/")
    if {"dashboard", "login", "signin", "sign-in", "register", "signup", "auth"} & set(segments):
        return 0
    # Avoid translated mirrors that can also change the browser's language cookie.
    if re.fullmatch(r"[a-z]{2}(?:-[a-z]{2})?", segments[0]) and segments[0] != "en":
        return 0
    parts = re.split(r"[/_-]", path)
    if segments[0] in {"blog", "news", "press", "library"} and len(segments) > 1:
        # Company news is useful; arbitrary articles mentioning customer support are not.
        if {"ceo", "cto", "cfo", "cofounder", "founder", "founders", "svp", "vp"} & set(parts):
            return 100
        if re.search(r"(?:^|[-/])series-[abc](?:$|-)", path):
            return 90
        return 0
    # Match route segments, not words embedded in product/use-case slugs.
    # /custom-agents/customer-support-agent is not a company contact page.
    score = max((RELEVANCE.get(segment, 0) for segment in segments), default=0)
    for segment in segments:
        for prefix in ("about-", "contact-", "terms-"):
            if segment.startswith(prefix):
                score = max(score, RELEVANCE[prefix[:-1]])
    if not score:
        return 0
    # Prefer a representative customer/solution overview to many case studies.
    return max(1, score - 12 * (len(segments) - 1))


def navigation_priority(url: str, has_contact: bool) -> int:
    """Once contact evidence exists, spend remaining slots on other research needs."""
    segments = urlsplit(url).path.lower().strip("/").split("/")
    contact_route = any(
        segment.split("-")[0] in {"contact", "support", "help", "sales", "privacy", "terms"}
        for segment in segments
    )
    return rank_link(url) - (60 if has_contact and contact_route else 0)


def extract_html(html: str, url: str) -> PageRecord:
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    links: list[str] = []
    contact_lines: list[str] = []
    for anchor in soup.find_all("a", href=True):
        href = str(anchor["href"])
        label = anchor.get_text(" ", strip=True)
        if href.lower().startswith("mailto:"):
            for email in EMAIL_RE.findall(unquote(href.split("?", 1)[0])):
                contact_lines.append(f"Public email: {email}")
        normalized = canonical_url(href, url)
        if normalized:
            links.append(normalized)
            parsed = urlsplit(normalized)
            if parsed.hostname in {"linkedin.com", "www.linkedin.com"}:
                contact_lines.append(f"{label or 'LinkedIn'}: {normalized}")
    for node in soup.select(
        "script,style,svg,noscript,nav,header,iframe,canvas,form,button,"
        "[hidden],[aria-hidden='true'],[role='navigation'],[role='dialog']"
    ):
        node.decompose()
    # Preserve footer text: it can contain useful contact information.
    lines = [re.sub(r"\s+", " ", line).strip() for line in soup.get_text("\n").splitlines()]
    # Only remove consecutive duplicates. Global deduplication can detach repeated
    # job titles from the people they belong to and corrupt the source evidence.
    cleaned: list[str] = []
    for line in lines:
        if line and (not cleaned or line != cleaned[-1]):
            cleaned.append(line)
    text = "\n".join([*dict.fromkeys(contact_lines), *cleaned])
    return PageRecord(
        url=url,
        title=title,
        text=text[:120000],
        links=list(dict.fromkeys(links))[:1000],
        raw_html_chars=len(html),
    )


@lru_cache(maxsize=1)
def encoding():
    # This is a repeatable budget proxy for Gemini/Ollama, not their billing tokenizer.
    return tiktoken.get_encoding("cl100k_base")


def build_context(pages: list[PageRecord], budget: int) -> tuple[str, int]:
    good = [page for page in pages if page.status == "ok" and page.text.strip()]
    enc = encoding()
    if not good:
        return "[]", 1
    per_page = max(1, (budget - 150 * len(good)) // len(good))
    payload = []
    seen: set[str] = set()
    for page in good:
        # Deduplicate within a page in extract_html, but retain shared lines across pages
        # so a source attribution always matches the actual context for that source.
        if page.url in seen:
            continue
        seen.add(page.url)
        tokens = enc.encode(page.text, disallowed_special=())
        payload.append(
            {"url": page.url, "title": page.title, "text": enc.decode(tokens[:per_page])}
        )
    context = json.dumps(payload, ensure_ascii=False)
    # Account for JSON escaping and metadata exactly rather than estimating by characters.
    while len(enc.encode(context, disallowed_special=())) > budget:
        longest = max(payload, key=lambda item: len(item["text"]))
        if not longest["text"]:
            payload.remove(longest)
        else:
            longest["text"] = longest["text"][: int(len(longest["text"]) * 0.85)]
        context = json.dumps(payload, ensure_ascii=False)
    return context, len(enc.encode(context, disallowed_special=()))
