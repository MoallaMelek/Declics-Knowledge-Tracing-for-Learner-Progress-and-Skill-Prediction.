"""The illustrated corrections (web/ds/review.js) rely on how stimuli are laid out. These checks pin that contract on
many generated questions, so a change in the catalogue cannot silently make a drawing wrong."""
import random
from pathlib import Path

import pytest

from axis7 import learning_catalog as cat

WEB = Path(__file__).resolve().parents[1] / 'web'


def questions(exercise, n=150):
    levels = [l['level'] for l in cat.EXERCISE_BY_ID[exercise]['levels']]
    for level in levels:
        rng = random.Random(1000 + level)
        for _ in range(n // len(levels) + 1):
            yield cat.generate(exercise, level, rng)


def test_interval_stimulus_has_the_two_notes_of_the_answer():
    for served, answer in questions('intervalles'):
        a, b = served['audio'][:2]
        assert abs(b['midi'] - a['midi']) == int(answer['value'])


def test_melodies_are_two_halves_that_differ_exactly_when_the_answer_says_so():
    for served, answer in questions('melodies'):
        notes = [e['midi'] for e in served['audio']]
        assert len(notes) % 2 == 0
        first, second = notes[:len(notes) // 2], notes[len(notes) // 2:]
        aligned = [m - answer.get('shift', 0) for m in second]
        assert (answer['value'] == 'same') == (aligned == first)


def test_rhythm_pair_splits_at_the_largest_silence():
    for served, answer in questions('rythmes'):
        t = [e['t'] for e in served['audio']]
        cut = max(range(1, len(t)), key=lambda i: t[i] - t[i - 1])
        a = [x - t[0] for x in t[:cut]]
        b = [x - t[cut] for x in t[cut:]]
        same = len(a) == len(b) and all(abs(x - y) <= 0.02 for x, y in zip(a, b))
        assert (answer['value'] == 'same') == same


def test_rhythm_echo_pattern_follows_the_four_count_in_clicks():
    for served, answer in questions('rythme-echo'):
        drawn = [e['t'] for e in served['audio'][4:]]
        onsets = answer['onsets']
        assert len(drawn) == len(onsets) == served['tap']['expected']
        for x, o in zip(drawn, onsets):
            assert abs((x - drawn[0]) - (o - onsets[0]) * (drawn[-1] - drawn[0]) / (onsets[-1] - onsets[0])) < 0.01


@pytest.mark.parametrize('exercise', ['degres'])
def test_degree_answers_are_between_one_and_seven(exercise):
    for _, answer in questions(exercise):
        assert 1 <= int(answer['value']) <= 7


def test_illustrations_are_loaded_and_reserved_for_practice():
    assert 'ds/review.js' in (WEB / 'seance.html').read_text(encoding='utf-8')
    session = (WEB / 'ds' / 'pages' / 'session.js').read_text(encoding='utf-8')
    assert "session.kind !== 'evaluation' && DS.review" in session
    # Le résultat d'une mesure sort avant toute illustration.
    assert session.index("item.exercise === 'hauteur-seuil') return measureScreen") < session.index('DS.review(item, res, response)')
