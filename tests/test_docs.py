import re
from pathlib import Path

import pytest

from ldeo_ix_octave import cli

ROOT = Path(__file__).resolve().parents[1]
DOCS = [ROOT / "README.md", *(ROOT / "docs" / n for n in ("quickstart.md", "adapters.md", "products.md", "vessel-data-preparation.md")),
        *sorted((ROOT / "docs" / "sops").glob("*.md"))]
SOPS = sorted((ROOT / "docs" / "sops").glob("*.md"))
HEADINGS = ["## Who does this", "## When", "## What done looks like", "## Before you start", "## Steps", "## If something goes wrong", "## Related"]


# `ldeo-ix <command> ...` anywhere in a document, inline or in a fenced block: the command, and the rest of the same line up to a closing backtick.
COMMAND = re.compile(r"ldeo-ix ([\w-]+)([^\n`]*)")
FLAG = re.compile(r"(?<![\w-])(--?[A-Za-z][\w-]*)")


def _subparsers():
    return cli._parser()._subparsers._group_actions[0].choices


def test_every_ldeo_ix_command_in_the_docs_exists():
    for doc in DOCS:
        for match in COMMAND.finditer(doc.read_text(encoding="utf-8")):
            assert match.group(1) in cli.COMMANDS, f"{doc.name}: unknown command ldeo-ix {match.group(1)}"


def test_every_documented_flag_exists_in_that_subcommand():
    subs = _subparsers()
    for doc in DOCS:
        for match in COMMAND.finditer(doc.read_text(encoding="utf-8")):
            command, rest = match.group(1), match.group(2)
            options = {o for act in subs[command]._actions for o in act.option_strings}
            for flag in FLAG.findall(rest):
                assert flag in options, f"{doc.name}: ldeo-ix {command} has no flag {flag}"


@pytest.mark.xfail(strict=True, reason="SOPs are written in Tasks 13 and 14; Task 14 removes this marker")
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
