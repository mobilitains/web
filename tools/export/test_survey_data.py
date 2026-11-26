"""Validate data/surveys/*.yaml (plan: "lets CI validate survey files").

The files outlive the exporter (municipales-2026 is already hand-kept),
so the shape is checked here rather than trusted.
"""

import re
from datetime import date
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
FILES = sorted((ROOT / "data" / "surveys").glob("*.yaml"))
ID = r"^[a-z0-9]+(-[a-z0-9]+)*$"


@pytest.fixture(params=FILES, ids=[f.stem for f in FILES])
def survey(request):
    return request.param.stem, yaml.safe_load(request.param.read_text())


def unique(ids):
    return len(ids) == len(set(ids))


def test_there_are_surveys():
    assert FILES


def test_top_level(survey):
    stem, s = survey
    assert s["slug"] == stem
    assert s["title"].strip()
    date.fromisoformat(s["election_date"])
    assert s["status"] in ("archived", "open", "draft")
    assert s.get("answers_format", "text") in ("text", "markdown")
    assert set(s) <= {
        "slug", "title", "election_date", "status", "description", "image",
        "answers_format", "legacy", "sections", "questions", "constituencies",
        "responders",
    }  # fmt: skip
    if "image" in s:
        assert (ROOT / "assets" / s["image"]).is_file()


def test_ids_and_references(survey):
    _, s = survey
    sections = [x["id"] for x in s.get("sections", [])]
    questions = [q["id"] for q in s["questions"]]
    places = [c["id"] for c in s.get("constituencies", [])]
    for ids in (sections, questions, places):
        assert unique(ids)
        assert all(re.match(ID, i) for i in ids)
    assert "q" not in places  # /<survey>/q/ holds the question pages
    for q in s["questions"]:
        assert q["title"].strip() and str(q["number"]).strip()
        assert q.get("section", "") in ("", *sections)
    seen = set()
    for r in s.get("responders", []):
        assert re.match(ID, r["id"])
        assert r["constituency"] in places
        key = (r["constituency"], r["id"])
        assert key not in seen, key  # pages look responders up by this pair
        seen.add(key)
        assert r["list_name"].strip()
        assert set(r.get("answers", {})) <= set(questions)
        assert set(r.get("links", {})) <= {
            "web", "twitter_list", "twitter_candidate", "facebook",
        }  # fmt: skip


def test_no_email_addresses_except_the_associations(survey):
    _, s = survey
    text = yaml.safe_dump(s, allow_unicode=True)
    found = set(re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", text))
    assert found <= {"contact@mobilitains.fr"}
