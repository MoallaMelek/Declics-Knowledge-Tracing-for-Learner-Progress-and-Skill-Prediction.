"""Shared indicators keep one definition, and a past session summary never changes afterwards."""
import re
from pathlib import Path

from axis7 import learning
from axis7 import learning_catalog as cat

WEB = Path(__file__).resolve().parents[1] / 'web' / 'ds'
EX = next(e for e in cat.EXERCISES if e['mastery_window'])
WINDOW, LEVEL = EX['mastery_window'], EX['levels'][0]['level']


def answers(session, results):
    return [{'session': session, 'exercise': EX['id'], 'level': LEVEL, 'correct': r} for r in results]


def test_summary_ignores_levels_crossed_after_the_session():
    first = answers('a', [False] * WINDOW)
    later = answers('b', [True] * WINDOW)
    assert learning.newly_mastered(first, 'a') == []
    assert learning.newly_mastered(first + later, 'a') == []
    assert learning.newly_mastered(first + later, 'b') == [(EX['id'], LEVEL)]


def test_summary_keeps_its_level_even_if_lost_later():
    good = answers('a', [True] * WINDOW)
    slump = answers('b', [False] * WINDOW)
    assert learning.newly_mastered(good, 'a') == [(EX['id'], LEVEL)]
    assert learning.newly_mastered(good + slump, 'a') == [(EX['id'], LEVEL)]
    assert learning.newly_mastered(good + slump, 'b') == []


def test_level_already_held_is_not_announced_again():
    history = answers('a', [True] * WINDOW) + answers('b', [True] * 3)
    assert learning.newly_mastered(history, 'b') == []
    assert learning.newly_mastered(history, 'unknown') == []


def test_pages_count_practised_days_with_the_same_function():
    pages = {p.name: p.read_text(encoding='utf-8') for p in (WEB / 'pages').glob('*.js')}
    for name, source in pages.items():
        # the server `days` field groups by UTC date: not the learner's calendar day
        assert not re.search(r'bp.daysb', source), name
    for name in ('today.js', 'progress.js', 'profile.js'):
        assert 'practiceDays(' in pages[name], name


def test_comparison_needs_two_disjoint_packs_of_eight():
    source = (WEB / 'viz.js').read_text(encoding='utf-8')
    assert 'COMPARE_MIN = 8' in source and 'Math.floor(list.length / 2)' in source
