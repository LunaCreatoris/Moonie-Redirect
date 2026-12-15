"""Check the guide's version history (wiki/guide/<language>/changelog.md) against the git tags.

The languages are the folders of the guide that hold an index.md; each one needs its changelog.md. The rules:

- the front matter opens on the first line, holds one-line `key: value` entries with the keys title, description
  and order only, and the title is the language's (`Journal des versions`, `Changelog`); a language with no known
  titles fails;
- no h1 and no raw HTML tag outside code;
- an optional `## <Unreleased title> {#unreleased}` comes first, then `## X.Y.Z - YYYY-MM-DD {#vX-Y-Z}` sections,
  newest first: versions strictly descending, dates never going up (two releases may share a day);
- inside a section, the only groups are Breaking, New and Fixed (`### <title> {#<section anchor>-breaking}`, and so
  on), each at most once, in that order, with the title of the page's language; a section with no group fails;
- every language holds the same sections (anchor and date) and the same groups as the reference language;
- every `vX.Y.Z` tag has its section, and every dated section at or above the oldest tag has its tag (older
  sections predate the tags and are exempt);
- with no tag at all, only Unreleased may be there, and the index status is `Unreleased`; otherwise the index status
  of every language is `Version <latest tag>`.

The tags come from `git tag --list`, or from the CHANGELOG_TAGS variable (tags separated by white space) when it is
set, even empty: the recipe reads them on the host and runs this check in the pinned Python image, which has no git.
Standard library only.
"""

import argparse
import datetime
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GUIDE = ROOT / "wiki" / "guide"
PAGE = "changelog.md"
INDEX = "index.md"
# The language the others are compared with, when the guide has it; else the first one found
REFERENCE = "fr"
FRONT_MATTER_KEYS = ("title", "description", "order")
TITLES = {
    "fr": {
        "page": "Journal des versions",
        "unreleased": "Pas encore publié",
        "breaking": "Changements incompatibles",
        "new": "Nouveautés",
        "fixed": "Corrections",
    },
    "en": {
        "page": "Changelog",
        "unreleased": "Unreleased",
        "breaking": "Breaking",
        "new": "New",
        "fixed": "Fixed",
    },
}
# The groups, in the order they must appear inside a section
GROUPS = ("breaking", "new", "fixed")
UNRELEASED = "unreleased"
TAGS_ENV = "CHANGELOG_TAGS"

ANY_HEADING = re.compile(r"^#{1,6}(\s|$)")
HEADING = re.compile(r"^(#{1,6}) (.*?)(?: \{#([a-z0-9]+(?:-[a-z0-9]+)*)\})?$")
VERSION_TITLE = re.compile(r"(\d+)\.(\d+)\.(\d+) - (\d{4}-\d{2}-\d{2})")
TAG = re.compile(r"v(\d+)\.(\d+)\.(\d+)")
FENCE = re.compile(r"^\s*(```|~~~)")
FRONT_MATTER_ENTRY = re.compile(r"([a-z_]+): (\S.*)")
INLINE_CODE = re.compile(r"(`+).+?\1")
RAW_HTML = re.compile(r"<[A-Za-z/]")

Version = tuple[int, int, int]


class ChangelogError(Exception):
    """The check cannot run (no git, unreadable tags)."""


@dataclass
class Section:
    anchor: str
    version: Version | None = None
    date: datetime.date | None = None
    groups: list[str] = field(default_factory=list)


def show(version: Version) -> str:
    return ".".join(str(part) for part in version)


def languages_of(guide: Path) -> list[str]:
    """The guide's languages: every folder holding an index.md, the reference first."""
    found = sorted(path.name for path in guide.iterdir() if (path / INDEX).is_file()) if guide.is_dir() else []
    if REFERENCE in found:
        found.remove(REFERENCE)
        found.insert(0, REFERENCE)
    return found


def split_front_matter(lines: list[str]) -> tuple[list[str] | None, int]:
    """The front matter's lines (None when the page has no closed one) and the index of the first body line."""
    if not lines or lines[0] != "---":
        return None, 0
    if "---" not in lines[1:]:
        return None, len(lines)
    end = lines.index("---", 1)
    return lines[1:end], end + 1


def check_front_matter(name: str, language: str, lines: list[str]) -> list[str]:
    if not lines or lines[0] != "---":
        return [f"{name}: the front matter must start on the first line with ---"]
    entries, _ = split_front_matter(lines)
    if entries is None:
        return [f"{name}: the front matter is not closed with ---"]
    errors: list[str] = []
    meta: dict[str, str] = {}
    for number, line in enumerate(entries, start=2):
        match = FRONT_MATTER_ENTRY.fullmatch(line)
        if not match:
            errors.append(f"{name}:{number}: not a one-line 'key: value' entry: {line!r}")
            continue
        key, value = match.group(1), match.group(2)
        if key not in FRONT_MATTER_KEYS:
            allowed = ", ".join(FRONT_MATTER_KEYS)
            errors.append(f"{name}:{number}: unknown front matter key {key!r} (allowed: {allowed})")
        if key in meta:
            errors.append(f"{name}:{number}: front matter key {key!r} appears twice")
        meta[key] = value
    titles = TITLES.get(language)
    if titles is not None and meta.get("title") != titles["page"]:
        errors.append(f"{name}: the title is {titles['page']!r} in {language}, not {meta.get('title')!r}")
    return errors


def body_lines(lines: list[str]) -> list[tuple[int, str]]:
    """The numbered lines after the front matter, outside code fences."""
    _, start = split_front_matter(lines)
    out, fence = [], None
    for number, line in enumerate(lines[start:], start=start + 1):
        match = FENCE.match(line)
        if match and (fence is None or match.group(1) == fence):
            fence = match.group(1) if fence is None else None
        elif fence is None:
            out.append((number, line))
    return out


def front_matter(path: Path) -> dict[str, str]:
    entries, _ = split_front_matter(path.read_text(encoding="utf-8").split("\n"))
    meta: dict[str, str] = {}
    for line in entries or []:
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    return meta


def parse(path: Path, language: str) -> tuple[list[Section], list[str]]:
    """The page's sections in order, and the errors found while reading it."""
    sections: list[Section] = []
    name = f"{language}/{path.name}"
    lines = path.read_text(encoding="utf-8").split("\n")
    errors = check_front_matter(name, language, lines)
    titles = TITLES.get(language)
    if titles is None:
        errors.append(f"{name}: no titles known for {language}")
    for number, line in body_lines(lines):
        where = f"{name}:{number}"
        if RAW_HTML.search(INLINE_CODE.sub("", line)):
            errors.append(f"{where}: raw HTML outside code: {line}")
        if not ANY_HEADING.match(line):
            continue
        if line.startswith("# ") or line == "#":
            errors.append(f"{where}: no h1 on the page, the title comes from the front matter: {line}")
            continue
        match = HEADING.match(line)
        if not match or not match.group(3):
            errors.append(f"{where}: heading without an explicit anchor: {line}")
            continue
        level, title, anchor = len(match.group(1)), match.group(2), match.group(3)
        if level == 2:
            sections.append(parse_section(where, language, titles, title, anchor, errors))
        elif level == 3:
            if not sections:
                errors.append(f"{where}: group {title!r} outside a version section")
                continue
            parse_group(where, language, titles, sections[-1], title, anchor, errors)
        else:
            errors.append(f"{where}: only ## sections and ### groups are allowed: {line}")
    for section in sections:
        if not section.groups:
            label = show(section.version) if section.version else section.anchor
            errors.append(f"{name}: section {label} has no group (Breaking, New or Fixed)")
    return sections, errors


def parse_section(
    where: str, language: str, titles: dict[str, str] | None, title: str, anchor: str, errors: list[str]
) -> Section:
    if anchor == UNRELEASED:
        if titles is not None and title != titles["unreleased"]:
            errors.append(f"{where}: Unreleased is titled {titles['unreleased']!r} in {language}, not {title!r}")
        return Section(anchor)
    match = VERSION_TITLE.fullmatch(title)
    if not match:
        errors.append(f"{where}: a section is Unreleased {{#unreleased}} or 'X.Y.Z - YYYY-MM-DD', not {title!r}")
        return Section(anchor)
    version = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
    expected = "v" + "-".join(str(part) for part in version)
    if anchor != expected:
        errors.append(f"{where}: section {show(version)} needs the anchor {{#{expected}}}, not {{#{anchor}}}")
    try:
        date = datetime.date.fromisoformat(match.group(4))
    except ValueError:
        errors.append(f"{where}: {match.group(4)} is not a real date")
        date = None
    return Section(anchor, version, date)


def parse_group(
    where: str,
    language: str,
    titles: dict[str, str] | None,
    section: Section,
    title: str,
    anchor: str,
    errors: list[str],
) -> None:
    kind = anchor.removeprefix(f"{section.anchor}-") if anchor.startswith(f"{section.anchor}-") else None
    if kind not in GROUPS:
        allowed = ", ".join(f"{{#{section.anchor}-{name}}}" for name in GROUPS)
        errors.append(f"{where}: group anchor {{#{anchor}}} is not one of {allowed}")
        return
    if titles is not None and title != titles[kind]:
        errors.append(f"{where}: the {kind} group is titled {titles[kind]!r} in {language}, not {title!r}")
    if kind in section.groups:
        errors.append(f"{where}: group {kind} appears twice in {section.anchor}")
    elif section.groups and GROUPS.index(kind) < GROUPS.index(section.groups[-1]):
        errors.append(f"{where}: {kind} comes after {section.groups[-1]}: groups go breaking, new, fixed")
    section.groups.append(kind)


def check_order(language: str, sections: list[Section]) -> list[str]:
    errors = []
    for position, section in enumerate(sections):
        if section.anchor == UNRELEASED and position != 0:
            errors.append(f"{language}/{PAGE}: Unreleased must be the first section")
    dated = [section for section in sections if section.version is not None]
    for newer, older in zip(dated, dated[1:], strict=False):
        if not newer.version > older.version:
            errors.append(
                f"{language}/{PAGE}: {show(newer.version)} comes before {show(older.version)}: versions go newest first"
            )
        if newer.date and older.date and newer.date < older.date:
            errors.append(
                f"{language}/{PAGE}: {show(newer.version)} is dated {newer.date}, before {show(older.version)} "
                f"({older.date}): dates go newest first"
            )
    return errors


def outline(sections: list[Section]) -> list[str]:
    """What every language must share: each section's anchor and date, then its groups."""
    out = []
    for section in sections:
        out.append(f"{section.anchor} {section.date}" if section.date else section.anchor)
        out += [f"{section.anchor}-{group}" for group in section.groups]
    return out


def parse_tags(tags: list[str]) -> list[Version]:
    found = []
    for tag in tags:
        match = TAG.fullmatch(tag.strip())
        if match:
            found.append((int(match.group(1)), int(match.group(2)), int(match.group(3))))
    return sorted(set(found))


def check(guide: Path, tags: list[str]) -> list[str]:
    """Every rule broken by the guide's version history, given the repository's tags; empty when all hold."""
    languages = languages_of(guide)
    if not languages:
        return [f"no language folder with an {INDEX} in {guide}"]
    errors: list[str] = []
    parsed: dict[str, list[Section]] = {}
    for language in languages:
        path = guide / language / PAGE
        if not path.is_file():
            errors.append(f"{language}/{PAGE} is missing")
            continue
        sections, found = parse(path, language)
        errors += found
        errors += check_order(language, sections)
        parsed[language] = sections

    reference = languages[0]
    for language in languages[1:]:
        if reference in parsed and language in parsed and outline(parsed[language]) != outline(parsed[reference]):
            errors.append(
                f"{language}/{PAGE} does not hold the same sections and groups as {reference}/{PAGE}: "
                f"{outline(parsed[language])} against {outline(parsed[reference])}"
            )

    sections = parsed.get(reference, [])
    dated = {section.version: section for section in sections if section.version is not None}
    versions = parse_tags(tags)
    if not versions:
        if dated:
            listed = ", ".join(show(version) for version in sorted(dated, reverse=True))
            errors.append(
                f"{reference}/{PAGE} has dated sections ({listed}) but no vX.Y.Z tag is visible: tag the release, "
                "or fetch the tags (a shallow checkout has none: `git fetch --tags`, or `fetch-depth: 0` in CI)"
            )
        wanted_status = "Unreleased"
    else:
        for version in versions:
            if version not in dated:
                errors.append(f"tag v{show(version)} has no section in {reference}/{PAGE}")
        oldest = versions[0]
        for version in sorted(dated):
            if version >= oldest and version not in versions:
                errors.append(f"section {show(version)} has no tag v{show(version)}")
        wanted_status = f"Version {show(versions[-1])}"

    for language in languages:
        status = front_matter(guide / language / INDEX).get("status")
        if status != wanted_status:
            errors.append(f"{language}/{INDEX}: status is {status!r}, expected {wanted_status!r}")
    return errors


def read_tags(root: Path = ROOT) -> list[str]:
    """The repository's tags: from CHANGELOG_TAGS when set (even empty), else from `git tag --list`."""
    if TAGS_ENV in os.environ:
        return os.environ[TAGS_ENV].split()
    try:
        result = subprocess.run(["git", "tag", "--list"], cwd=root, capture_output=True, text=True, check=False)
    except FileNotFoundError as error:
        raise ChangelogError(
            f"git is not installed or not on PATH: it is needed to read the tags (or set {TAGS_ENV})"
        ) from error
    if result.returncode != 0:
        raise ChangelogError(f"`git tag` failed: {result.stderr.strip() or result.returncode}")
    return result.stdout.split()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the guide's version history against the git tags.")
    parser.add_argument("--guide", type=Path, default=GUIDE, help="the guide folder holding one folder per language")
    arguments = parser.parse_args(argv)
    try:
        tags = read_tags()
    except ChangelogError as error:
        print(f"changelog-check: {error}", file=sys.stderr)
        return 2
    errors = check(arguments.guide, tags)
    for error in errors:
        print(f"changelog-check: {error}", file=sys.stderr)
    if not errors:
        print(f"changelog-check: the version history matches the tags (release tags: {len(parse_tags(tags))})")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
