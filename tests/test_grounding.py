import json

import pytest

from lead_enrichment.grounding import ground
from lead_enrichment.models import Intelligence


def sample():
    evidence = {"source_url": "https://acme.com/", "quote": "Acme builds APIs for developers."}
    return {
        "company_overview": "Acme builds APIs. Its tools serve developers.",
        "target_audience": "Developers",
        "contact_points": [],
        "key_people": [],
        "overview_evidence": [evidence],
        "audience_evidence": [evidence],
        "data_confidence_score": 0.99,
    }


def test_hallucinated_contacts_people_and_quotes_are_removed():
    data = sample()
    data["contact_points"] = [
        {"email": "invented@acme.com", "evidence": data["overview_evidence"][0]}
    ]
    data["key_people"] = [
        {
            "name": "Nobody",
            "role": "CEO",
            "linkedin_url": None,
            "evidence": data["overview_evidence"][0],
        }
    ]
    context = json.dumps([{"url": "https://acme.com/", "text": "Acme builds APIs for developers."}])
    result, warnings = ground(Intelligence.model_validate(data), context)
    assert not result.contact_points and not result.key_people
    assert len(warnings) == 2 and result.data_confidence_score < 0.7


def test_missing_source_clears_overview():
    result, warnings = ground(Intelligence.model_validate(sample()), "[]")
    assert result.company_overview is None
    assert result.target_audience is None
    assert result.data_confidence_score == 0
    assert warnings


def test_genuine_person_retained_but_guessed_linkedin_removed():
    data = sample()
    data["key_people"] = [
        {
            "name": "Alex Doe",
            "role": "CEO",
            "linkedin_url": "https://www.linkedin.com/in/guessed",
            "evidence": {"source_url": "https://acme.com/", "quote": "Alex Doe CEO of Acme"},
        }
    ]
    context = json.dumps(
        [
            {
                "url": "https://acme.com/",
                "text": "Acme builds APIs for developers. Alex Doe CEO of Acme",
            }
        ]
    )
    result, _ = ground(Intelligence.model_validate(data), context)
    assert result.key_people[0].name == "Alex Doe"
    assert result.key_people[0].linkedin_url is None


def test_public_contacts_are_deduplicated():
    data = sample()
    contact = {
        "email": "sales@acme.com",
        "evidence": {"source_url": "https://acme.com/", "quote": "Email sales@acme.com"},
    }
    data["contact_points"] = [contact, contact]
    context = json.dumps(
        [
            {
                "url": "https://acme.com/",
                "text": "Acme builds APIs for developers. Email sales@acme.com",
            }
        ]
    )
    result, _ = ground(Intelligence.model_validate(data), context)
    assert len(result.contact_points) == 1


def test_customer_testimonial_is_not_company_leadership():
    data = sample()
    data["key_people"] = [
        {
            "name": "Customer Name",
            "role": "CEO",
            "linkedin_url": None,
            "evidence": {
                "source_url": "https://acme.com/",
                "quote": "Customer Name, CEO, OtherCompany",
            },
        }
    ]
    context = json.dumps([{"url": "https://acme.com/", "text": "Customer Name, CEO, OtherCompany"}])
    result, warnings = ground(Intelligence.model_validate(data), context)
    assert not result.key_people
    assert any("affiliation" in warning for warning in warnings)


@pytest.mark.parametrize(
    ("name", "role", "quote", "expected"),
    [
        ("Alex Doe", "Founder & CEO", "Alex Doe\nFounder & CEO @ Acme", True),
        ("Guest Name", "CEO", "Guest Name\nCEO @ OtherCompany", False),
        ("Alex Doe", "CFO", "Meet Alex Doe, Acme's New CFO", True),
        (
            "Alex Doe",
            "SVP of Engineering",
            "Acme is excited to welcome Alex Doe as its SVP of Engineering.",
            True,
        ),
    ],
)
def test_speaker_and_appointment_affiliation(name, role, quote, expected):
    data = sample()
    data["key_people"] = [
        {
            "name": name,
            "role": role,
            "linkedin_url": None,
            "evidence": {"source_url": "https://acme.com/event", "quote": quote},
        }
    ]
    context = json.dumps([{"url": "https://acme.com/event", "text": quote}])
    result, _ = ground(Intelligence.model_validate(data), context)
    assert bool(result.key_people) is expected


def test_explicit_founder_entries_are_recovered_without_guest_speakers():
    context = json.dumps(
        [
            {
                "url": "https://acme.com/conference",
                "text": "Alex Doe\nFounder & CEO @ Acme\n"
                "Guest Person\nFounder & CTO @ OtherCompany\n"
                "Pat Smith\nFounder & CTO @ Acme",
            }
        ]
    )
    result, _ = ground(Intelligence.model_validate(sample()), context)
    assert [p.name for p in result.key_people] == ["Alex Doe", "Pat Smith"]
    assert all(p.linkedin_url is None for p in result.key_people)
