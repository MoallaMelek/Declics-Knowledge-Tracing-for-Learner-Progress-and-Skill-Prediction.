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


def test_assessment_shows_no_added_teaching_aid():
    source = (WEB / 'pages' / 'session.js').read_text(encoding='utf-8')
    css = (WEB / 'declic-ds.css').read_text(encoding='utf-8')
    assert "ex === 'hauteur-seuil' || Boolean(session && session.kind === 'evaluation')" in source
    assert 'assessment ? null : frame(ex)' in source and source.count('frame(ex)') == 1
    # every enlarged tap-pad rule excludes the assessment
    assert css.count('.stage[data-type="tap"]') == css.count('.stage[data-type="tap"]:not([data-assessment])') > 0


def test_cadences_can_be_read_back_from_the_notes_played():
    import random
    names = {'0,4,7': 'I', '2,5,9': 'ii', '0,5,9': 'IV', '2,7,11': 'V', '0,4,9': 'vi'}
    for level in next(e for e in cat.EXERCISES if e['id'] == 'cadences')['levels']:
        for seed in range(40):
            served, answer = cat.generate('cadences', level['level'], random.Random(seed))
            chords = {}
            for event in served['audio']:
                chords.setdefault(event['t'], set()).add((event['midi'] - answer['tonic']) % 12)
            read = [names[','.join(map(str, sorted(chords[t])))] for t in sorted(chords)]
            expected = cat.CADENCES[answer['value']][1] if answer['value'] in cat.CADENCES else cat.PROGRESSIONS[answer['value']]
            assert read == expected and answer['tonic'] % 12 in (0, 2, 5, 7)


def test_rhythm_correction_uses_the_server_beat_for_its_tolerance():
    source = (WEB / 'review.js').read_text(encoding='utf-8')
    assert 'const BEAT = 60 / 90' in source and 'd.tolerance_beats * BEAT' in source
    import inspect
    assert 'beat = 60 / 90' in inspect.getsource(cat.generate)
