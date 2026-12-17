"""No eyebrow above a heading (ADR-066, Brad 2026-09-24).

The impeccable craft floor bans "a kicker or eyebrow above a heading": the
heading carries its own weight. The CFB and Docket rooms, the Settle the Tab
card and every member email follow it. An eyebrow survives only where no
heading follows it: a label above a value ("Picks Lock / in 3d"), a stamp
("Filed"), a fold's summary, a list or paragraph it heads, a desk letter's
game section.

Two locks:

1. **The rooms' templates.** Every `*-eyebrow` element in a CFB, Docket or Pay Sheet (golf)
   room template, and every `.golf-label` (the Pay Sheet's label, games/golf/DESIGN.md
   §6.8), in those templates, the shared Settle the Tab include, The Wire's
   `/app` (`core/push/templates`, converted 2026-10-08), The Record, and since
   ADR-076 (2026-10-29) the lounge (each game's lounge partials, `core/main`),
   the platform admin and auth, is followed by something
   that is not a heading: not an `<h1>`-`<h6>` and not an element whose class
   names a headline or title. Jinja statements and comments are stripped
   first, so a branch never hides the element that follows. A label set ON a
   heading (`<h2 class="golf-label">The field</h2>` over its list) is that
   heading, not one above it, and passes.
2. **The Club Letter.** `Letter` has no eyebrow, and the rendered email
   (HTML and plain text) and the Tribune page copy open on the headline.
"""
import re
from dataclasses import fields
from pathlib import Path

import pytest

from utils.email_layout import Letter, render_letter, render_letter_page

ROOT = Path(__file__).resolve().parent.parent
# Since ADR-076 (2026-10-29) the lounge is in scope too: each headliner's
# lounge partials (games/<slug>/templates/<slug>/lounge/), the lounge shell
# and the logged-out page (core/main), the platform admin (core/admin) and
# auth (core/auth). A lounge label over a value (a record, the decree
# numeral, the meta row) stays; over the summons line it became the dateline
# under it. The frozen World Cup is never globbed.
ROOM_TEMPLATES = sorted(
    [*(ROOT / 'games/cfb/templates').rglob('*.html'),
     *(ROOT / 'games/docket/templates').rglob('*.html'),
     *(ROOT / 'games/golf/templates').rglob('*.html'),
     *(ROOT / 'games/cfp/templates').rglob('*.html'),
     *(ROOT / 'core/records/templates').rglob('*.html'),
     *(ROOT / 'core/push/templates').rglob('*.html'),
     *(ROOT / 'core/main/templates').rglob('*.html'),
     *(ROOT / 'core/admin/templates').rglob('*.html'),
     *(ROOT / 'core/auth/templates').rglob('*.html'),
     ROOT / 'templates/_settle_tab.html'])

EYEBROW = re.compile(r'class="[^"]*\b(?:[a-z-]*eyebrow|golf-label)\b')
TAG = re.compile(r'<(/?)([a-zA-Z][a-zA-Z0-9]*)\b([^>]*)>')
# `summons-line` is the lounge's 2rem headline-sized line (ADR-076).
HEADING_CLASS = re.compile(
    r'class="[^"]*(?:headline|title|settle-tab-lead|champion-name|summons-line)')


def _strip_jinja(source: str) -> str:
    source = re.sub(r'\{#.*?#\}', '', source, flags=re.S)
    return re.sub(r'\{%.*?%\}', '', source, flags=re.S)


def eyebrows_above_headings(source: str) -> list[str]:
    """Each eyebrow whose next element (after it closes) is a heading."""
    source = _strip_jinja(source)
    tags = list(TAG.finditer(source))
    found = []
    for index, tag in enumerate(tags):
        closing, name, attrs = tag.groups()
        if closing or not EYEBROW.search(tag.group(0)):
            continue
        depth, j = 1, index + 1
        while j < len(tags) and depth:          # walk to the eyebrow's close
            if tags[j].group(2) == name:
                depth += -1 if tags[j].group(1) else 1
            j += 1
        nxt = next((t for t in tags[j:] if not t.group(1)), None)
        if nxt is None:
            continue
        if re.fullmatch(r'h[1-6]', nxt.group(2)) or HEADING_CLASS.search(nxt.group(3)):
            found.append(re.sub(r'\s+', ' ', source[tag.start():tag.start() + 90]))
    return found


def test_detector_catches_an_eyebrow_above_a_heading():
    # The lock is only as good as its detector: prove it bites.
    assert eyebrows_above_headings(
        '<span class="cfb-eyebrow">Week 4</span>\n<h1>The Survivors</h1>')
    assert eyebrows_above_headings(
        '<span class="docket-eyebrow">\n  {% if x %}A{% endif %}\n</span>'
        '{% if y %}<h2 class="docket-empty-title">T</h2>{% endif %}')
    assert eyebrows_above_headings(
        '<span class="cfb-eyebrow">A<span class="cfb-you-tag">You</span></span>'
        '<div class="cfb-season-headline">Still Standing</div>')
    # A label above a value, a list, a paragraph: allowed.
    assert not eyebrows_above_headings(
        '<span class="cfb-eyebrow">Picks Lock</span><strong>in 3d</strong>')
    assert not eyebrows_above_headings(
        '<span class="docket-eyebrow">How the sheet works</span><ol></ol>')
    # The Pay Sheet's label is held to the same rule; set on a heading, it is the heading.
    assert eyebrows_above_headings(
        '<span class="golf-label">Week 13 of 32</span><h1 class="golf-title">The Board</h1>')
    assert not eyebrows_above_headings(
        '<h2 class="golf-label" id="f">The field<span data-q></span></h2>'
        '<span class="golf-field-count">71 of 82</span><ul class="golf-field"></ul>')
    # The lounge (ADR-076): a label over the summons line is over a heading;
    # over a record it is over a value; a dateline under the line is fine.
    assert eyebrows_above_headings(
        '<div class="summons-eyebrow">◇ Week 4</div><div class="summons-line">Your sheet is complete.</div>')
    assert not eyebrows_above_headings(
        '<div class="summons-eyebrow">◇ Week 4</div><div class="hl-record">5-3</div>')
    assert not eyebrows_above_headings(
        '<div class="summons-line">Your sheet is complete.</div>'
        '<div class="summons-dateline">◇ Week 4</div><p class="summons-sub">x</p>')


@pytest.mark.parametrize('path', ROOM_TEMPLATES, ids=lambda p: str(p.relative_to(ROOT)))
def test_no_room_eyebrow_sits_above_a_heading(path):
    offenders = eyebrows_above_headings(path.read_text())
    assert not offenders, (
        f'{path.relative_to(ROOT)}: an eyebrow sits above a heading (ADR-066). '
        f'Delete it, or move its fact into the heading or the lead: {offenders}')


def test_the_room_glob_still_finds_the_rooms():
    # An empty glob would skip the parametrized lock instead of failing it.
    assert len(ROOM_TEMPLATES) > 30


def test_letter_has_no_eyebrow():
    assert 'eyebrow' not in {f.name for f in fields(Letter)}


LAYOUT_TAGS = {'table', 'tbody', 'tr', 'td', 'article', 'header'}


def _first_content_tag(html: str) -> str:
    """The first opening tag that is not layout: any element, whatever its
    class, that could carry a kicker above the headline."""
    for tag in TAG.finditer(html):
        closing, name, _attrs = tag.groups()
        if not closing and name.lower() not in LAYOUT_TAGS:
            return name.lower()
    return ''


def test_rendered_letter_opens_on_the_headline(app):
    with app.app_context():
        plain, html = render_letter(Letter(
            subject='Your record: The Docket, Week 3',
            headline='The Docket, Week 3: 5-3', game_slug='docket',
            season=2026, lede=['The Week 3 docket is closed.']))
    assert plain.startswith('The Docket, Week 3: 5-3')
    body = html.split('<!-- The letter -->', 1)[1]
    assert _first_content_tag(body) == 'h1', 'the letter must open on its headline'
    # The game's accent survives as the rule over the letter, not as a label.
    assert 'border-top:4px solid #A63446' in body


def test_tribune_page_opens_on_the_headline(app):
    """The Tribune's page copy (templates/letters/page.j2) of a new issue
    opens on its H1 too; issues filed before ADR-066 keep their frozen
    ``sent_page_html``."""
    with app.app_context():
        html = render_letter_page(Letter(
            subject='A word from the Commish', headline='Week 3 in review',
            game_slug=None, lede=['The boards are graded.']))
    assert _first_content_tag(html) == 'h1', 'the page must open on its headline'
