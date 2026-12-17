"""Room DESIGN.md frontmatter carries the platform type ramp.

`impeccable context --target games/<slug>/...` loads the room's DESIGN.md INSTEAD
of the root one (docs/per-game-design-doc-convention.md), and it does not honor
`extends:`. A room whose frontmatter holds colours only leaves agents and the
detector's font checks with no type ramp inside that room. So each active room
restates the root `typography:` block verbatim, then appends its own roles, and
its `components:` reference only colours the room declares.
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ROOMS = ('docket', 'cfb', 'golf', 'cfp')


def _frontmatter(path):
    return path.read_text(encoding='utf-8').split('---', 2)[1]


def _block(frontmatter, key):
    """The lines of one top-level key, up to the next top-level key or comment."""
    lines = frontmatter.splitlines()
    start = lines.index(f'{key}:')
    out = [lines[start]]
    for line in lines[start + 1:]:
        if line and not line.startswith(' '):
            break
        out.append(line)
    return out


ROOT_TYPOGRAPHY = _block(_frontmatter(ROOT / 'DESIGN.md'), 'typography')


def test_root_ramp_is_present():
    assert '  scale:' in ROOT_TYPOGRAPHY
    assert len(ROOT_TYPOGRAPHY) > 40


@pytest.mark.parametrize('room', ROOMS)
def test_room_restates_the_root_typography_verbatim(room):
    room_block = _block(_frontmatter(ROOT / 'games' / room / 'DESIGN.md'), 'typography')
    assert room_block[:len(ROOT_TYPOGRAPHY)] == ROOT_TYPOGRAPHY


@pytest.mark.parametrize('room', ROOMS)
def test_room_components_reference_room_colours(room):
    fm = _frontmatter(ROOT / 'games' / room / 'DESIGN.md')
    declared = {m.group(1) for m in re.finditer(r'^  ([a-z][a-z0-9-]*):', '\n'.join(_block(fm, 'colors')), re.M)}
    refs = set(re.findall(r'\{colors\.([a-z0-9-]+)\}', '\n'.join(_block(fm, 'components'))))
    assert refs, room
    assert refs <= declared, refs - declared
