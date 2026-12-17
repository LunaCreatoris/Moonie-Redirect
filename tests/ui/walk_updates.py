"""The update check (D43): the first-run question after the sign-in, the card of Settings > Security with its switch on
and off, each result of Check now, and the shell's line once a newer version is known.

GitHub is a fake fetcher: the release it answers is set before each press, so two runs write the same bytes. The newer
release is the next minor of the running version, which every golden already shows in the sidebar."""

import json

from kit import Live, dialog, running, state
from playwright.sync_api import expect

import app as redirect

PAGE = "/admin/settings"
MAJOR, MINOR, _PATCH = redirect.release_version(redirect.VERSION)
NEWER = f"{MAJOR}.{MINOR + 1}.0"
RELEASE_PAGE = f"{redirect.UPDATE_RELEASES}tag/v{NEWER}"


class GitHub:
    """Answers the release set last: a newer one, the running one, or a refusal of the rate limit."""

    def __init__(self) -> None:
        self.answer = (404, b"")
        self.calls = 0

    def release(self, tag: str) -> None:
        self.answer = (200, json.dumps({"tag_name": tag, "html_url": f"{redirect.UPDATE_RELEASES}tag/{tag}"}).encode())

    def rate_limited(self) -> None:
        self.answer = (403, b'{"message": "API rate limit exceeded"}')

    def __call__(self, url, headers, timeout, limit):
        assert url == redirect.UPDATE_API
        self.calls += 1
        return self.answer


def question(live: Live) -> None:
    page, store = live.page, live.app.extensions["store"]
    live.log_in()
    box = dialog(page)
    expect(box.locator(".card-title")).to_have_text("Check for updates automatically?")
    # The answer proposed is the default, and has the focus
    expect(box.locator(".btn-accent")).to_have_text("Check automatically")
    expect(box.locator(".btn-accent")).to_be_focused()
    live.shot("question", full_page=False)

    # Closed without an answer: Do not check, never asked again
    page.keyboard.press("Escape")
    expect(dialog(page)).to_have_count(0)
    expect(page.locator("#page")).to_have_attribute("data-state", "loaded")
    for _ in range(200):
        if store.setting(redirect.UPDATE_ENABLED) is not None:
            break
        page.wait_for_timeout(25)
    assert store.setting(redirect.UPDATE_ASKED) == "1"
    assert store.setting(redirect.UPDATE_ENABLED) == "0"
    live.open("/admin/nanourls")
    page.wait_for_timeout(100)
    expect(dialog(page)).to_have_count(0)

    # Asked again only when the answer is gone; this time, Check automatically
    store.drop_setting(redirect.UPDATE_ASKED)
    live.open("/admin/links")
    dialog(page).locator(".btn-accent").click()
    expect(dialog(page)).to_have_count(0)
    for _ in range(200):
        if store.setting(redirect.UPDATE_ENABLED) == "1":
            break
        page.wait_for_timeout(25)
    assert store.setting(redirect.UPDATE_ASKED) == "1"
    assert store.setting(redirect.UPDATE_ENABLED) == "1"


def settings(live: Live, github: GitHub) -> None:
    page = live.page
    live.open(PAGE)
    switch = page.locator("#page .updates-switch")
    expect(switch).to_have_attribute("aria-pressed", "true")
    expect(switch).to_have_attribute("aria-label", "Check for updates automatically")
    expect(page.locator("#update")).to_be_hidden()
    live.shot("settings-on")

    switch.click()
    expect(switch).to_have_attribute("aria-pressed", "false")
    assert live.app.extensions["store"].setting(redirect.UPDATE_ENABLED) == "0"
    live.shot("settings-off")

    check = page.locator("#page .updates-check")
    result = page.locator("#page .updates-result")
    github.release(f"v{redirect.VERSION}")
    check.click()
    expect(result).to_have_text("This is the latest version.")
    expect(check).to_be_enabled()
    live.shot("check-latest")

    github.rate_limited()
    check.click()
    expect(result).to_have_text("The check failed. Try again later.")
    expect(page.locator("#update")).to_be_hidden()
    live.shot("check-failed")

    github.release(f"v{NEWER}")
    check.click()
    expect(result.locator("span")).to_have_text(f"A new version, {NEWER}, is available.")
    link = result.locator(".updates-release")
    expect(link).to_have_text("Show the release")
    expect(link).to_have_attribute("href", RELEASE_PAGE)
    expect(link).to_have_attribute("target", "_blank")
    expect(link).to_have_attribute("rel", "noopener noreferrer")
    # The shell's line follows at once
    expect(page.locator("#update")).to_have_text(f"Version {NEWER} is available")
    live.shot("check-update")
    assert github.calls == 3


def shell_line(live: Live) -> None:
    page = live.page
    live.open("/admin/links")
    state(page, "loaded")
    line = page.locator("#update")
    expect(line).to_have_text(f"Version {NEWER} is available")
    expect(line).to_have_attribute("href", RELEASE_PAGE)
    expect(line).to_have_attribute("target", "_blank")
    expect(line).to_have_attribute("rel", "noopener noreferrer")
    live.shot("shell-line")


def walk(live: Live) -> None:
    # The run of the walk has its question answered, as every other walk's: this one opens a run that asks it
    github = GitHub()
    with running(
        live.browser, live.playwright, live.run, live.walk, update_asked=False, app_options={"update_fetcher": github}
    ) as fresh:
        question(fresh)
        settings(fresh, github)
        shell_line(fresh)
