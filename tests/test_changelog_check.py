"""tools/changelog_check.py: the version history pages follow their format and match the git tags."""

import subprocess
from pathlib import Path

import pytest

from tools import changelog_check
from tools.changelog_check import ChangelogError, check, main, read_tags

ROOT = Path(__file__).resolve().parent.parent

GOOD_EN = """---
title: Changelog
description: What each version brings.
order: 6
---

Newest first, with `<inline>` code.

## Unreleased {#unreleased}

### New {#unreleased-new}

- Coming.

## 1.1.0 - 2026-12-11 {#v1-1-0}

### Breaking {#v1-1-0-breaking}

- Do this.

### New {#v1-1-0-new}

- A thing.

```text
## not a heading inside a fence
# nor an h1
<b>nor HTML</b>
```

## 1.0.0 - 2026-12-01 {#v1-0-0}

### Fixed {#v1-0-0-fixed}

- A fix.
"""


def to_fr(text: str) -> str:
    """The same page with the French titles."""
    return (
        text.replace("title: Changelog", "title: Journal des versions")
        .replace("## Unreleased {", "## Pas encore publié {")
        .replace("### Breaking", "### Changements incompatibles")
        .replace("### New", "### Nouveautés")
        .replace("### Fixed", "### Corrections")
    )


GOOD_FR = to_fr(GOOD_EN)


def index(status: str) -> str:
    return f"---\ntitle: App\ndescription: An app.\nstatus: {status}\ngithub: https://example.org\norder: 1\n---\n"


def make_guide(tmp_path: Path, en: str = GOOD_EN, fr: str | None = None, status: str = "Version 1.1.0") -> Path:
    pages = {"en": en, "fr": GOOD_FR if fr is None else fr}
    for language, text in pages.items():
        folder = tmp_path / language
        folder.mkdir(parents=True)
        (folder / "changelog.md").write_text(text, encoding="utf-8")
        (folder / "index.md").write_text(index(status), encoding="utf-8")
    return tmp_path


def both(guide_text: str, tmp_path: Path, tags: list[str], status: str = "Version 1.1.0") -> list[str]:
    """Check the same English text in both languages, French titles swapped in."""
    return check(make_guide(tmp_path, guide_text, to_fr(guide_text), status), tags)


TAGS = ["v1.0.0", "v1.1.0"]


def test_a_good_page_passes(tmp_path):
    assert check(make_guide(tmp_path), ["v1.0.0", "v1.1.0", "not-a-release"]) == []


def test_sections_older_than_the_oldest_tag_are_exempt(tmp_path):
    assert check(make_guide(tmp_path), ["v1.1.0"]) == []


def test_the_real_guide_is_well_formed():
    # The real tags are checked by `just changelog-check`; here, every dated section is taken as tagged
    sections, errors = changelog_check.parse(ROOT / "wiki" / "guide" / "en" / "changelog.md", "en")
    assert errors == []
    tags = [f"v{changelog_check.show(section.version)}" for section in sections if section.version]
    assert check(ROOT / "wiki" / "guide", tags) == []


def test_languages_must_share_sections_and_groups(tmp_path):
    fr = GOOD_FR.replace("### Corrections {#v1-0-0-fixed}", "### Nouveautés {#v1-0-0-new}")
    errors = check(make_guide(tmp_path, fr=fr), ["v1.0.0", "v1.1.0"])
    assert any("does not hold the same sections" in error for error in errors)


def test_a_section_missing_in_one_language_fails(tmp_path):
    fr = GOOD_FR.replace("## Pas encore publié {#unreleased}\n\n### Nouveautés {#unreleased-new}\n\n- Coming.\n", "")
    errors = check(make_guide(tmp_path, fr=fr), ["v1.0.0", "v1.1.0"])
    assert any("does not hold the same sections" in error for error in errors)


def test_unreleased_must_come_first(tmp_path):
    unreleased = "## Unreleased {#unreleased}\n\n### New {#unreleased-new}\n\n- Coming.\n"
    text = GOOD_EN.replace(unreleased, "").replace("## 1.0.0 - 2026-12-01", unreleased + "\n## 1.0.0 - 2026-12-01")
    assert any("Unreleased must be the first" in error for error in both(text, tmp_path, ["v1.0.0", "v1.1.0"]))


def test_versions_must_go_newest_first(tmp_path):
    text = GOOD_EN.replace("1.1.0 - 2026-12-11 {#v1-1-0}", "0.9.0 - 2026-12-11 {#v0-9-0}").replace("v1-1-0-", "v0-9-0-")
    errors = both(text, tmp_path, ["v0.9.0", "v1.0.0"], status="Version 1.0.0")
    assert any("versions go newest first" in error for error in errors)


def test_dates_must_go_newest_first(tmp_path):
    text = GOOD_EN.replace("1.1.0 - 2026-12-11", "1.1.0 - 2026-11-30")
    assert any("dates go newest first" in error for error in both(text, tmp_path, ["v1.0.0", "v1.1.0"]))


def test_two_releases_may_share_a_day(tmp_path):
    text = GOOD_EN.replace("1.1.0 - 2026-12-11", "1.1.0 - 2026-12-01")
    assert both(text, tmp_path, ["v1.0.0", "v1.1.0"]) == []


def test_a_date_must_be_real(tmp_path):
    text = GOOD_EN.replace("2026-12-11", "2026-02-30")
    assert any("not a real date" in error for error in both(text, tmp_path, ["v1.0.0", "v1.1.0"]))


def test_the_anchor_must_match_the_version(tmp_path):
    text = GOOD_EN.replace("{#v1-0-0}", "{#first}").replace("v1-0-0-fixed", "first-fixed")
    assert any("needs the anchor {#v1-0-0}" in error for error in both(text, tmp_path, ["v1.0.0", "v1.1.0"]))


def test_a_section_title_must_be_a_version_and_date(tmp_path):
    text = GOOD_EN.replace("## 1.0.0 - 2026-12-01 {#v1-0-0}", "## Old times {#v1-0-0}")
    assert any("not 'Old times'" in error for error in both(text, tmp_path, ["v1.1.0"]))


def test_only_breaking_new_and_fixed_groups(tmp_path):
    text = GOOD_EN.replace("### Fixed {#v1-0-0-fixed}", "### Changed {#v1-0-0-changed}")
    assert any("is not one of" in error for error in both(text, tmp_path, ["v1.0.0", "v1.1.0"]))


def test_a_group_takes_its_language_title(tmp_path):
    fr = GOOD_FR.replace("### Corrections", "### Fixed")
    errors = check(make_guide(tmp_path, fr=fr), ["v1.0.0", "v1.1.0"])
    assert any("titled 'Corrections' in fr" in error for error in errors)


def test_a_group_appears_once_per_section(tmp_path):
    text = GOOD_EN.replace("### New {#v1-1-0-new}", "### Breaking {#v1-1-0-breaking}")
    assert any("appears twice" in error for error in both(text, tmp_path, ["v1.0.0", "v1.1.0"]))


def test_a_group_needs_a_section(tmp_path):
    text = GOOD_EN.replace("Newest first, with `<inline>` code.", "### New {#new}")
    assert any("outside a version section" in error for error in both(text, tmp_path, ["v1.0.0", "v1.1.0"]))


@pytest.mark.parametrize("line", ["## Notes", "#### Deep {#deep}", "# Title {#title}"])
def test_other_headings_fail(tmp_path, line):
    text = GOOD_EN.replace("- A fix.", f"- A fix.\n\n{line}")
    assert both(text, tmp_path, ["v1.0.0", "v1.1.0"])


def test_every_tag_has_a_section(tmp_path):
    errors = check(make_guide(tmp_path), ["v1.0.0", "v1.1.0", "v1.2.0"])
    assert "tag v1.2.0 has no section in fr/changelog.md" in errors


def test_every_section_from_the_oldest_tag_has_its_tag(tmp_path):
    errors = check(make_guide(tmp_path), ["v1.0.0"])
    assert "section 1.1.0 has no tag v1.1.0" in errors


def test_the_index_status_names_the_latest_tag(tmp_path):
    errors = check(make_guide(tmp_path, status="Version 1.0.0"), ["v1.0.0", "v1.1.0"])
    assert "en/index.md: status is 'Version 1.0.0', expected 'Version 1.1.0'" in errors
    assert "fr/index.md: status is 'Version 1.0.0', expected 'Version 1.1.0'" in errors


NO_RELEASE = """---
title: Changelog
description: What each version brings.
order: 6
---

## Unreleased {#unreleased}

### New {#unreleased-new}

- A thing.
"""


def test_no_tag_allows_only_unreleased(tmp_path):
    assert both(NO_RELEASE, tmp_path, [], status="Unreleased") == []


def test_no_tag_needs_the_unreleased_status(tmp_path):
    errors = both(NO_RELEASE, tmp_path, [], status="Version 1.0.0")
    assert "en/index.md: status is 'Version 1.0.0', expected 'Unreleased'" in errors


def test_dated_sections_with_no_tag_visible_fail_clearly(tmp_path):
    errors = check(make_guide(tmp_path, status="Unreleased"), [])
    assert len(errors) == 1
    assert "no vX.Y.Z tag is visible" in errors[0] and "fetch-depth: 0" in errors[0]


def test_a_missing_page_fails(tmp_path):
    guide = make_guide(tmp_path)
    (guide / "fr" / "changelog.md").unlink()
    assert "fr/changelog.md is missing" in check(guide, ["v1.0.0", "v1.1.0"])


def test_tags_come_from_the_variable_when_set(monkeypatch):
    monkeypatch.setenv("CHANGELOG_TAGS", "v1.0.0\nv1.1.0 other")
    assert read_tags() == ["v1.0.0", "v1.1.0", "other"]
    monkeypatch.setenv("CHANGELOG_TAGS", "")
    assert read_tags() == []


def test_tags_come_from_git_otherwise(monkeypatch):
    monkeypatch.delenv("CHANGELOG_TAGS", raising=False)
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, stdout="v1.0.0\nv1.1.0\n", stderr="")

    monkeypatch.setattr(changelog_check.subprocess, "run", fake_run)
    assert read_tags() == ["v1.0.0", "v1.1.0"]
    assert calls == [["git", "tag", "--list"]]


def test_a_missing_git_fails_clearly(monkeypatch, capsys):
    monkeypatch.delenv("CHANGELOG_TAGS", raising=False)

    def no_git(command, **kwargs):
        raise FileNotFoundError(command[0])

    monkeypatch.setattr(changelog_check.subprocess, "run", no_git)
    with pytest.raises(ChangelogError, match="git is not installed"):
        read_tags()
    assert main([]) == 2
    assert "git is not installed" in capsys.readouterr().err


def test_a_failing_git_fails_clearly(monkeypatch):
    monkeypatch.delenv("CHANGELOG_TAGS", raising=False)
    monkeypatch.setattr(
        changelog_check.subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(command, 128, stdout="", stderr="not a git repository"),
    )
    with pytest.raises(ChangelogError, match="not a git repository"):
        read_tags()


def test_main_reports_each_error(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CHANGELOG_TAGS", "v1.0.0 v1.1.0")
    assert main(["--guide", str(make_guide(tmp_path))]) == 0
    monkeypatch.setenv("CHANGELOG_TAGS", "v1.0.0 v1.1.0 v1.2.0")
    assert main(["--guide", str(tmp_path)]) == 1
    assert "tag v1.2.0 has no section" in capsys.readouterr().err


# Languages


def test_languages_are_discovered_from_their_index(tmp_path):
    guide = make_guide(tmp_path)
    (guide / "img").mkdir()
    (guide / "de").mkdir()
    (guide / "de" / "index.md").write_text(index("Version 1.1.0"), encoding="utf-8")
    (guide / "de" / "changelog.md").write_text(GOOD_EN, encoding="utf-8")
    errors = check(guide, TAGS)
    assert "de/changelog.md: no titles known for de" in errors
    assert not any(error.startswith("img/") for error in errors)


def test_a_language_with_an_index_needs_its_page(tmp_path):
    guide = make_guide(tmp_path)
    (guide / "es").mkdir()
    (guide / "es" / "index.md").write_text(index("Version 1.1.0"), encoding="utf-8")
    assert "es/changelog.md is missing" in check(guide, TAGS)


def test_main_checks_the_languages_it_finds(tmp_path, monkeypatch, capsys):
    guide = make_guide(tmp_path)
    (guide / "de").mkdir()
    (guide / "de" / "index.md").write_text(index("Version 1.1.0"), encoding="utf-8")
    monkeypatch.setenv("CHANGELOG_TAGS", "v1.0.0 v1.1.0")
    assert main(["--guide", str(guide)]) == 1
    assert "de/changelog.md is missing" in capsys.readouterr().err


# Front matter


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (GOOD_EN.replace("---\ntitle", "\n---\ntitle", 1), "front matter must start on the first line"),
        (GOOD_EN.replace("order: 6\n---\n", "order: 6\n"), "front matter is not closed"),
        (GOOD_EN.replace("order: 6", "order: 6\nstatus: Version 1.1.0"), "unknown front matter key 'status'"),
        (GOOD_EN.replace("order: 6", "order: 6\n  more"), "not a one-line 'key: value' entry"),
        (GOOD_EN.replace("order: 6", "order: 6\norder: 7"), "front matter key 'order' appears twice"),
    ],
    ids=["not-first-line", "not-closed", "unknown-key", "multi-line", "duplicate-key"],
)
def test_the_front_matter_is_checked(tmp_path, text, message):
    assert any(message in error for error in both(text, tmp_path, TAGS))


def test_a_good_front_matter_passes(tmp_path):
    assert check(make_guide(tmp_path), TAGS) == []


def test_the_page_takes_its_language_title(tmp_path):
    errors = check(make_guide(tmp_path, fr=GOOD_FR.replace("title: Journal des versions", "title: Changelog")), TAGS)
    assert "fr/changelog.md: the title is 'Journal des versions' in fr, not 'Changelog'" in errors
    errors = check(make_guide(tmp_path / "b", en=GOOD_EN.replace("title: Changelog", "title: History")), TAGS)
    assert "en/changelog.md: the title is 'Changelog' in en, not 'History'" in errors


def test_the_page_needs_a_title(tmp_path):
    errors = check(make_guide(tmp_path, en=GOOD_EN.replace("title: Changelog\n", "")), TAGS)
    assert "en/changelog.md: the title is 'Changelog' in en, not None" in errors


# Body


def test_an_h1_fails(tmp_path):
    text = GOOD_EN.replace("Newest first,", "# Changelog\n\nNewest first,")
    assert any("no h1" in error for error in both(text, tmp_path, TAGS))


@pytest.mark.parametrize("html", ["<b>bold</b>", "a <br> b", "</div>", "<!-- note -->x<i>"])
def test_raw_html_fails(tmp_path, html):
    text = GOOD_EN.replace("- A fix.", f"- A fix {html}.")
    assert any("raw HTML" in error for error in both(text, tmp_path, TAGS))


@pytest.mark.parametrize("line", ["- a < b and 2<3", "- `<b>` and ``<i> ` x``", "~~~\n<b>\n~~~"])
def test_angle_brackets_in_code_or_not_tags_pass(tmp_path, line):
    text = GOOD_EN.replace("- A fix.", f"- A fix.\n\n{line}")
    assert both(text, tmp_path, TAGS) == []


# Sections and groups


def test_unreleased_takes_its_language_title(tmp_path):
    fr = GOOD_FR.replace("## Pas encore publié {", "## Unreleased {")
    errors = check(make_guide(tmp_path, fr=fr), TAGS)
    assert any("Unreleased is titled 'Pas encore publié' in fr, not 'Unreleased'" in error for error in errors)
    en = GOOD_EN.replace("## Unreleased {", "## Coming soon {")
    errors = check(make_guide(tmp_path / "b", en=en), TAGS)
    assert any("Unreleased is titled 'Unreleased' in en, not 'Coming soon'" in error for error in errors)


def test_groups_go_breaking_new_fixed(tmp_path):
    text = GOOD_EN.replace(
        "### Breaking {#v1-1-0-breaking}\n\n- Do this.\n\n### New {#v1-1-0-new}\n\n- A thing.\n",
        "### New {#v1-1-0-new}\n\n- A thing.\n\n### Breaking {#v1-1-0-breaking}\n\n- Do this.\n",
    )
    assert any("groups go breaking, new, fixed" in error for error in both(text, tmp_path, TAGS))


def test_a_section_needs_a_group(tmp_path):
    text = GOOD_EN.replace("### Fixed {#v1-0-0-fixed}\n\n", "")
    assert any("1.0.0 has no group" in error for error in both(text, tmp_path, TAGS))
    text = GOOD_EN.replace("### New {#unreleased-new}\n\n", "")
    assert any("unreleased has no group" in error for error in both(text, tmp_path / "b", TAGS))


def test_languages_must_share_the_dates(tmp_path):
    fr = GOOD_FR.replace("1.0.0 - 2026-12-01", "1.0.0 - 2026-11-30")
    errors = check(make_guide(tmp_path, fr=fr), TAGS)
    assert any("does not hold the same sections" in error for error in errors)
