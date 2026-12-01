import re
from pathlib import Path

import pytest

from ldeo_ix_octave import cli

ROOT = Path(__file__).resolve().parents[1]
DOCS = [ROOT / "README.md", *(ROOT / "docs" / n for n in ("quickstart.md", "adapters.md", "products.md", "vessel-data-preparation.md")),
        *sorted((ROOT / "docs" / "sops").glob("*.md"))]
SOPS = sorted((ROOT / "docs" / "sops").glob("*.md"))
HEADINGS = ["## Who does this", "## When", "## What done looks like", "## Before you start", "## Steps", "## If something goes wrong", "## Related"]


def test_every_ldeo_ix_command_in_the_docs_exists():
    for doc in DOCS:
        for match in re.finditer(r"`ldeo-ix (\w[\w-]*)", doc.read_text(encoding="utf-8")):
            assert match.group(1) in cli.COMMANDS, f"{doc.name}: unknown command ldeo-ix {match.group(1)}"


def test_every_documented_flag_exists():
    parser_text = " ".join(a for p in cli._parser()._subparsers._group_actions[0].choices.values() for act in p._actions for a in act.option_strings)
    for doc in DOCS:
        for flag in re.findall(r"`ldeo-ix [^`]*?(--[a-z][a-z-]+)", doc.read_text(encoding="utf-8")):
            assert flag in parser_text, f"{doc.name}: unknown flag {flag}"


@pytest.mark.xfail(strict=False, reason="SOPs are written in Tasks 13 and 14")
def test_each_sop_has_the_standard_headings_in_order():
    assert len(SOPS) >= 13, "the index (README.md) and twelve SOPs"
    for sop in SOPS:
        text = sop.read_text(encoding="utf-8")
        if sop.name == "README.md":
            continue
        positions = [text.find(h) for h in HEADINGS]
        assert all(p >= 0 for p in positions), f"{sop.name} is missing a heading"
        assert positions == sorted(positions), f"{sop.name}: headings out of order"


def test_relative_links_resolve():
    for doc in DOCS:
        for target in re.findall(r"\]\((?!https?:|#|mailto:)([^)#\s]+)", doc.read_text(encoding="utf-8")):
            assert (doc.parent / target).resolve().exists(), f"{doc.relative_to(ROOT)} links to missing {target}"


def test_no_placeholder_text_is_left():
    for doc in DOCS:
        text = doc.read_text(encoding="utf-8")
        for bad in ("TODO", "TBD", "to be set by Peter", "lorem"):
            assert bad not in text, f"{doc.relative_to(ROOT)} contains {bad!r}"
