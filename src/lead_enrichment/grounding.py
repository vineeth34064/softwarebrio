"""Conservatively discard unsupported model assertions before publishing."""

import json
import re
from urllib.parse import urlsplit

from .content import EMAIL_RE, host_key
from .models import Evidence, Intelligence, Leader


def explicit_leaders(sources: dict[str, str]) -> list[Leader]:
    """Recover unambiguous name/newline/title-at-company entries omitted by the LLM.

    This is narrow structured-text extraction, not inference from a person's name.
    Guest speakers with other affiliations never match the target company suffix.
    """
    leaders = []
    for url, text in sources.items():
        brand = host_key(url).split(".")[0]
        lines = text.splitlines()
        for index, line in enumerate(lines[1:], start=1):
            match = re.fullmatch(r"(.{2,80}?)\s+@\s*" + re.escape(brand), line.strip(), re.I)
            if not match:
                continue
            role = match.group(1).strip()
            if not re.search(r"\b(?:CEO|CTO|CFO|COO|founder|president)\b", role, re.I):
                continue
            name = lines[index - 1].strip()
            if not re.fullmatch(r"[A-Z][\w'’.-]+(?: [A-Z][\w'’.-]+){1,4}", name):
                continue
            leaders.append(
                Leader(
                    name=name,
                    role=role,
                    linkedin_url=None,
                    evidence=Evidence(source_url=url, quote=lines[index - 1] + "\n" + line),
                )
            )
    return leaders


def normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def ground(data: Intelligence, context: str) -> tuple[Intelligence, list[str]]:
    sources = {row["url"]: row["text"] for row in json.loads(context)}
    result = data.model_copy(deep=True)
    warnings: list[str] = []

    def supported(evidence: Evidence) -> bool:
        quote = normalized(evidence.quote)
        return len(quote) >= 8 and quote in normalized(sources.get(evidence.source_url, ""))

    result.overview_evidence = [e for e in result.overview_evidence if supported(e)]
    result.audience_evidence = [e for e in result.audience_evidence if supported(e)]
    if result.company_overview and not result.overview_evidence:
        result.company_overview = None
        warnings.append("Removed overview without a verified source quote")
    if result.target_audience and not result.audience_evidence:
        result.target_audience = None
        warnings.append("Removed audience without a verified source quote")
    contacts = []
    seen: set[str] = set()
    for contact in result.contact_points:
        email = contact.email.strip().lower()
        if (
            EMAIL_RE.fullmatch(email)
            and supported(contact.evidence)
            and email in {e.lower() for e in EMAIL_RE.findall(contact.evidence.quote)}
        ):
            if email not in seen:
                contacts.append(contact.model_copy(update={"email": email}))
                seen.add(email)
        else:
            warnings.append("Removed an email without matching source evidence")
    result.contact_points = contacts
    people = []
    seen.clear()
    # Supplemental candidates pass the same source and affiliation checks as LLM output.
    for person in [*result.key_people, *explicit_leaders(sources)]:
        quote = normalized(person.evidence.quote)
        if (
            not supported(person.evidence)
            or not person.name.strip()
            or not person.role.strip()
            or normalized(person.name) not in quote
            or normalized(person.role) not in quote
        ):
            warnings.append("Removed a person without a verified name and role in the source quote")
            continue
        path_parts = re.split(r"[/_-]", urlsplit(person.evidence.source_url).path.lower())
        company_page = bool({"about", "team", "leadership", "company"} & set(path_parts))
        brand = host_key(person.evidence.source_url).split(".")[0]
        explicit_affiliation = re.search(
            re.escape(normalized(person.role))
            + r"\s*(?:at|of|,|\||—|-|@)\s*(?:the\s+)?"
            + re.escape(brand)
            + r"\b",
            quote,
        )
        role = re.escape(normalized(person.role))
        name = re.escape(normalized(person.name))
        # Also recognize common appointment announcements and possessive titles.
        explicit_affiliation = (
            explicit_affiliation
            or re.search(re.escape(brand) + r"['’]s\s+(?:new\s+)?" + role + r"\b", quote)
            or re.search(
                re.escape(brand)
                + r"\s+(?:is\s+\w+\s+to\s+)?(?:welcomes?|appoints?|names?)\s+"
                + name
                + r"\s+as\s+(?:its|our|the)\s+"
                + role
                + r"\b",
                quote,
            )
        )
        if "customers" in path_parts or "case-studies" in urlsplit(person.evidence.source_url).path:
            company_page = False
            explicit_affiliation = None
        if not company_page and not explicit_affiliation:
            warnings.append("Removed a person without explicit target-company affiliation")
            continue
        if person.linkedin_url:
            parsed = urlsplit(person.linkedin_url)
            source = sources.get(person.evidence.source_url, "")
            if (
                parsed.scheme != "https"
                or parsed.hostname not in {"linkedin.com", "www.linkedin.com"}
                or not parsed.path.startswith("/in/")
                or person.linkedin_url not in source
            ):
                person.linkedin_url = None
                warnings.append("Removed an unverified personal LinkedIn URL")
        key = normalized(person.name)
        if key not in seen:
            people.append(person)
            seen.add(key)
    result.key_people = people
    # This is a completeness heuristic, not a calibrated probability of truth.
    coverage = (
        sum(
            (
                bool(result.company_overview),
                bool(result.target_audience),
                bool(contacts),
                bool(people),
            )
        )
        / 4
    )
    cap = 0.35 + 0.60 * coverage if coverage else 0
    if warnings:
        cap = max(0, cap - 0.10)
    result.data_confidence_score = round(min(result.data_confidence_score, cap), 3)
    return result, list(dict.fromkeys(warnings))
