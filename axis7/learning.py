"""DÉCLIC learner loop: profile → initial assessment → sessions → scored items → progress.

Additive module (Phase 10). It does not touch the trained O08 networks, their targets, their
evaluation protocol or any existing API contract. Everything is stored locally in SQLite
(runtime/learning.sqlite, or DECLIC_LEARNING_DB). Answers are scored on the server; the
reference-model prediction for an item is written BEFORE the item is shown and never edited.

Vocabulary (also shown in the interface):
  Compétence  what you learn (9 skills, e.g. intervals);
  Exercice    an activity with ordered levels that trains or measures one skill;
  Évaluation  the scoring of one answer, and the initial placement assessment;
  Séance      a sitting of ~15 items chosen from your results, resumable;
  Parcours    your progression map: every exercise level with its mastery status.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
import logging
import math
import os
from pathlib import Path
import random
import sqlite3
import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import dl_shadow
from . import coaching
from . import multimodal_predictor as mmp
from . import learning_catalog as cat
from . import learning_model as lm
from .data import ROOT

router = APIRouter(prefix='/api/learn', tags=['learner loop'])
SCHEMA = 'declic-learning-v1'

PREREQUISITES = {
    'intervalles': [('hauteur-comparaison', 2)],
    'accords': [('intervalles', 1)],
    'echo': [('melodies', 1)],
    'rythme-echo': [('rythmes', 1), ('pulsation', 1)],
    'degres': [('intervalles', 2)],
    'cadences': [('accords', 1), ('degres', 1)],
}
ASSESSMENT = [('hauteur-seuil', 1, 12, 'Mesure de votre seuil de hauteur'),
              ('melodies', 1, 4, 'Mémoire mélodique, niveau de départ'),
              ('intervalles', 1, 4, 'Intervalles, niveau de départ'),
              ('rythmes', 1, 4, 'Perception du rythme, niveau de départ'),
              ('pulsation', 1, 1, 'Régularité du tempo'),
              ('lecture', 1, 4, 'Lecture de notes, niveau de départ'),
              ('echo', 1, 1, 'Reproduction au clavier')]
SLOW = {'echo', 'pulsation', 'rythme-echo'}


def _now():
    return datetime.now(timezone.utc)


def _iso(dt):
    # Fixed-width UTC timestamps so that text order is time order in SQLite.
    return dt.astimezone(timezone.utc).isoformat(timespec='microseconds')


def db_path():
    return Path(os.environ.get('DECLIC_LEARNING_DB', ROOT / 'runtime/learning.sqlite'))


@contextmanager
def connect(write=False):
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    conn.executescript('''
      CREATE TABLE IF NOT EXISTS learners(id TEXT PRIMARY KEY, name TEXT NOT NULL, instrument TEXT NOT NULL,
        created_at TEXT NOT NULL, schema TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, learner TEXT NOT NULL REFERENCES learners(id) ON DELETE CASCADE,
        kind TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, finished_at TEXT, plan TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, session TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
        learner TEXT NOT NULL REFERENCES learners(id) ON DELETE CASCADE, seq INTEGER NOT NULL, block INTEGER NOT NULL,
        exercise TEXT NOT NULL, level INTEGER NOT NULL, skill TEXT NOT NULL, created_at TEXT NOT NULL,
        served TEXT NOT NULL, answer TEXT NOT NULL, prediction TEXT NOT NULL, answered_at TEXT, response TEXT,
        correct INTEGER, score REAL, result TEXT, response_ms INTEGER, replays INTEGER, invalid_attempts INTEGER NOT NULL DEFAULT 0,
        UNIQUE(session, seq));
      CREATE INDEX IF NOT EXISTS items_learner ON items(learner, answered_at);
      CREATE TABLE IF NOT EXISTS dl_predictions(item_id TEXT PRIMARY KEY REFERENCES items(id) ON DELETE CASCADE,
        learner TEXT NOT NULL, computed_at TEXT NOT NULL, model TEXT NOT NULL, status TEXT NOT NULL, reason TEXT,
        item_key TEXT, p REAL, p_min REAL, p_max REAL, members TEXT, history_n INTEGER NOT NULL);
      CREATE INDEX IF NOT EXISTS dl_predictions_learner ON dl_predictions(learner);
      CREATE TABLE IF NOT EXISTS coordination_analyses(id TEXT PRIMARY KEY,
        learner TEXT NOT NULL REFERENCES learners(id) ON DELETE CASCADE, created_at TEXT NOT NULL, instrument TEXT NOT NULL,
        piece TEXT NOT NULL, attempt INTEGER NOT NULL, reference_sha256 TEXT NOT NULL, reference TEXT NOT NULL,
        audio TEXT NOT NULL, notes TEXT NOT NULL, summary TEXT NOT NULL, model_sha256 TEXT NOT NULL, schema TEXT NOT NULL);
      CREATE INDEX IF NOT EXISTS coordination_learner ON coordination_analyses(learner, created_at);
      CREATE TABLE IF NOT EXISTS fusion_reports(analysis_id TEXT PRIMARY KEY REFERENCES coordination_analyses(id) ON DELETE CASCADE,
        learner TEXT NOT NULL, computed_at TEXT NOT NULL, cutoff TEXT NOT NULL, version TEXT NOT NULL, report TEXT NOT NULL);
    ''')
    # Whether the neural estimate was on screen before the answer (exposed vs unexposed observations).
    conn.execute('''CREATE TABLE IF NOT EXISTS mm_predictions(item_id TEXT PRIMARY KEY REFERENCES items(id) ON DELETE CASCADE,
        learner TEXT NOT NULL, computed_at TEXT NOT NULL, model TEXT NOT NULL, status TEXT NOT NULL, reason TEXT, p REAL,
        members TEXT, modalities TEXT, latency_ms REAL, history_n INTEGER NOT NULL, shown_before INTEGER)''')
    if 'shown_before' not in {r[1] for r in conn.execute('PRAGMA table_info(dl_predictions)')}:
        conn.execute('ALTER TABLE dl_predictions ADD COLUMN shown_before INTEGER')
        conn.commit()
    try:
        if write:
            conn.execute('BEGIN IMMEDIATE')
        yield conn
        if write:
            conn.commit()
    except Exception:
        if write:
            conn.rollback()
        raise
    finally:
        conn.close()


# ---------------------------------------------------------------- request bodies
class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid')


class NewLearner(Strict):
    name: str = Field(min_length=1, max_length=40)

    @field_validator('name')
    @classmethod
    def visible(cls, v):
        v = v.strip()
        if not v:
            raise ValueError('Le nom ne peut pas être vide.')
        return v
    instrument: Literal['aucun', 'piano', 'voix', 'guitare', 'autre'] = 'aucun'


class NewSession(Strict):
    kind: Literal['auto', 'evaluation', 'seance', 'ciblee'] = 'auto'
    exercise: str | None = Field(default=None, max_length=60)
    level: int | None = Field(default=None, ge=1, le=9)


class Answer(Strict):
    response: dict
    response_ms: int | None = Field(default=None, ge=0, le=3_600_000)
    replays: int = Field(default=0, ge=0, le=50)
    estimate_shown: bool | None = None


# ---------------------------------------------------------------- helpers
def _learner(conn, learner_id):
    row = conn.execute('SELECT * FROM learners WHERE id=?', (learner_id,)).fetchone()
    if not row:
        raise HTTPException(404, 'Profil inconnu sur cet ordinateur.')
    return dict(row)


def _session(conn, session_id):
    row = conn.execute('SELECT * FROM sessions WHERE id=?', (session_id,)).fetchone()
    if not row:
        raise HTTPException(404, 'Séance inconnue.')
    s = dict(row)
    s['plan'] = json.loads(s['plan'])
    return s


def _history(conn, learner_id, before=None):
    rows = conn.execute('SELECT * FROM items WHERE learner=? AND answered_at IS NOT NULL ORDER BY answered_at, seq', (learner_id,)).fetchall()
    out = []
    for r in rows:
        if before is not None and r['answered_at'] >= before:
            continue
        served = json.loads(r['served'])
        out.append({'id': r['id'], 'session': r['session'], 'exercise': r['exercise'], 'level': r['level'], 'skill': r['skill'],
                    'correct': bool(r['correct']), 'score': r['score'], 'answered_at': r['answered_at'], 'created_at': r['created_at'],
                    'cents': (served.get('detail') or {}).get('cents'), 'result': json.loads(r['result']) if r['result'] else None,
                    'prediction': json.loads(r['prediction']), 'response_ms': r['response_ms'], 'served': served})
    return out


def _binomial_tail(k, n, p):
    if p <= 0:
        return 0.0 if k > 0 else 1.0
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))


def _meets(items, window, chance_level):
    k = sum(h['correct'] for h in items)
    return len(items) == window and k / window >= 0.8 and _binomial_tail(k, window, chance_level) < 0.05


def mastery(history):
    """Per (exercise, level), Bloom-style criterion on the LAST W answers at that level.

    'maitrise'    the last W answers meet the criterion now;
    'a_consolider' the criterion was met once (mastered_at) but the last W answers no longer meet it;
    'en_cours'    started, criterion never met."""
    out = {}
    for ex in cat.EXERCISES:
        window = ex['mastery_window']
        for lv in ex['levels']:
            items = [h for h in history if h['exercise'] == ex['id'] and h['level'] == lv['level']]
            entry = {'exercise': ex['id'], 'level': lv['level'], 'attempts': len(items),
                     'successes': sum(h['correct'] for h in items), 'window': window, 'status': 'non_commence', 'mastered_at': None}
            if window is None:
                entry['status'] = 'mesure'
            elif items:
                c = cat.chance(ex['id'], lv['level'])
                entry['required'] = cat.mastery_min(window, c)   # correct answers needed out of W (9/10 with 2 choices)
                first = next((items[i - 1]['answered_at'] for i in range(window, len(items) + 1) if _meets(items[i - window:i], window, c)), None)
                entry['mastered_at'] = first
                entry['status'] = 'maitrise' if _meets(items[-window:], window, c) else 'a_consolider' if first else 'en_cours'
                recent = items[-window:]
                entry['recent'] = {'count': len(recent), 'successes': sum(h['correct'] for h in recent)}
            out[(ex['id'], lv['level'])] = entry
        # Levels are ordered by difficulty: mastering a level validates every easier level of the
        # same exercise, even one never practised (you do not have to go back and redo it).
        top = max((lv['level'] for lv in ex['levels'] if out[(ex['id'], lv['level'])]['status'] == 'maitrise'), default=None)
        for lv in ex['levels']:
            e = out[(ex['id'], lv['level'])]
            e['covered_by'] = top if top is not None and lv['level'] < top and e['status'] != 'maitrise' else None
    return out


def _mastered(m, exercise, level):
    # Prerequisites count a level mastered once (a later slump sends you back to consolidate it,
    # it does not re-lock what was unlocked).
    return any(m[(exercise, l)]['mastered_at'] for l in range(level, 10) if (exercise, l) in m)


def pitch_threshold(history):
    """Threshold of the LATEST measurement session only (a staircase is never pooled across sessions)."""
    sessions = [h['session'] for h in history if h['exercise'] == 'hauteur-seuil' and h['cents']]
    if not sessions:
        return None
    latest = sessions[-1]
    trials = [(h['cents'], h['correct']) for h in history if h['exercise'] == 'hauteur-seuil' and h['cents'] and h['session'] == latest]
    out = cat.staircase_threshold(trials)
    out['session'] = latest
    out['measured_at'] = next(h['answered_at'] for h in reversed(history) if h['session'] == latest and h['exercise'] == 'hauteur-seuil')
    # Placement only from a reliable estimate (>= 4 reversals), or from a run without any error
    # (then the threshold is below the smallest gap tested; the lowest correct gap is a safe bound).
    if out['reversals'] >= 4:
        out['placement_cents'] = out['threshold_cents']
    elif out['trials'] >= 8 and all(ok for _, ok in trials):
        out['placement_cents'] = out['lowest_correct_cents']
    else:
        out['placement_cents'] = None
    return out


def frontier(history, m=None):
    """Lowest level of each exercise not mastered yet (the step the parcours proposes)."""
    m = m or mastery(history)
    out = {}
    threshold = pitch_threshold(history)
    for ex in cat.EXERCISES:
        if ex['mastery_window'] is None:
            continue
        levels = [lv['level'] for lv in ex['levels']]
        level = next((l for l in levels if m[(ex['id'], l)]['status'] != 'maitrise' and not m[(ex['id'], l)].get('covered_by')), None)
        placed = None
        reference = threshold and threshold['placement_cents']
        if ex['id'] == 'hauteur-comparaison' and reference:
            fitting = [lv['level'] for lv in ex['levels'] if lv['params']['cents'] >= 1.5 * reference]
            placed = max(fitting) if fitting else 1
            if level is not None:
                level = max(level, placed)
        out[ex['id']] = {'level': level, 'placed_by_threshold': placed}
    placed = out.get('hauteur-comparaison', {}).get('placed_by_threshold') or 0

    def met(e, l):
        # A level below the one the threshold measurement placed you at counts as validated.
        return _mastered(m, e, l) or (e == 'hauteur-comparaison' and placed > l)
    for ex_id, info in out.items():
        prereq = PREREQUISITES.get(ex_id, [])
        info['available'] = all(met(e, l) for e, l in prereq)
        info['prerequisites'] = [{'exercise': e, 'title': cat.EXERCISE_BY_ID[e]['title'], 'level': l, 'met': met(e, l)} for e, l in prereq]
    return out


def plan_session(history, kind, exercise=None, level=None, now=None):
    now = now or _now()
    if kind == 'evaluation':
        return [{'exercise': e, 'level': l, 'count': n, 'reason': r} for e, l, n, r in ASSESSMENT]
    if kind == 'ciblee':
        try:
            cat.level_spec(exercise, level)
        except KeyError:
            raise HTTPException(422, 'Exercice ou niveau inconnu.')
        if exercise == 'hauteur-seuil':
            return [{'exercise': exercise, 'level': 1, 'count': 12, 'reason': 'Mesure choisie dans la bibliothèque'}]
        # One chosen session holds exactly the answers the mastery rule looks at: a perfect session
        # can validate the level by itself.
        return [{'exercise': exercise, 'level': level, 'count': cat.EXERCISE_BY_ID[exercise]['mastery_window'],
                 'reason': 'Exercice choisi dans la bibliothèque'}]
    m = mastery(history)
    f = frontier(history, m)
    last_seen = {}
    for h in history:
        last_seen[h['skill']] = h['answered_at']
    candidates = []
    for ex in cat.EXERCISES:
        info = f.get(ex['id'])
        if not info or info['level'] is None or not info['available']:
            continue
        lvl = info['level']
        at = [h for h in history if h['exercise'] == ex['id'] and h['level'] == lvl][-10:]
        rate = (sum(h['correct'] for h in at) + 1) / (len(at) + 2)
        reason = f"Niveau {lvl} en cours : {sum(h['correct'] for h in at)}/{len(at)} réussis récemment." if at else f'Prochaine étape du parcours : niveau {lvl}.'
        use_level = lvl
        if len(at) >= 6 and sum(h['correct'] for h in at[-6:]) / 6 < 0.5 and lvl > 1:
            use_level = lvl - 1
            reason = f"Consolidation : moins de 50 % de réussite au niveau {lvl} sur les 6 derniers essais, retour au niveau {lvl - 1}."
        seen = last_seen.get(ex['skill'])
        days = (now - datetime.fromisoformat(seen)).total_seconds() / 86400 if seen else None
        started = any(h['exercise'] == ex['id'] for h in history)
        # In-progress steps first (the weaker, the sooner), then discovery of a new exercise;
        # a skill left aside for days gains priority (spaced practice).
        priority = ((1 - rate) + 0.2 if started else 0.6) + (min(days, 7) / 7 * 0.3 if days is not None else 0.15)
        candidates.append({'exercise': ex['id'], 'level': use_level, 'skill': ex['skill'], 'priority': priority, 'reason': reason, 'started': started})
    candidates.sort(key=lambda c: -c['priority'])
    blocks, skills = [], set()
    for c in candidates:
        if c['skill'] in skills:
            continue
        skills.add(c['skill'])
        blocks.append({'exercise': c['exercise'], 'level': c['level'], 'count': 2 if c['exercise'] in SLOW else 4,
                       'reason': c['reason'] + ('' if c['started'] else ' Nouvel exercice débloqué.')})
        if len(blocks) == 3:
            break
    review = []
    for (e, l), entry in m.items():
        if entry['status'] == 'maitrise':
            done = [h for h in history if h['exercise'] == e and h['level'] == l]
            age = (now - datetime.fromisoformat(done[-1]['answered_at'])).total_seconds() / 86400
            if age >= 1 and e not in [b['exercise'] for b in blocks]:
                review.append((age, e, l))
    if review:
        age, e, l = max(review)
        blocks.append({'exercise': e, 'level': l, 'count': 2 if e in SLOW else 3,
                       'reason': f'Révision espacée : niveau maîtrisé, pas retravaillé depuis {int(age)} jour(s).'})
    if not blocks:
        blocks = [{'exercise': 'melodies', 'level': 1, 'count': 4, 'reason': 'Point de départ.'}]
    return blocks


ASSESSMENT_MIN_ANSWERS = sum(n for _, _, n, _ in ASSESSMENT) // 2


def _assessment_done(conn, learner_id):
    # An initial assessment stopped before half of its questions does not count as done.
    return conn.execute("""SELECT COUNT(*) FROM sessions s WHERE s.learner=? AND s.kind='evaluation' AND
        (SELECT COUNT(*) FROM items i WHERE i.session=s.id AND i.answered_at IS NOT NULL) >= ?""", (learner_id, ASSESSMENT_MIN_ANSWERS)).fetchone()[0] > 0


def _block_of(plan, seq):
    total = 0
    for i, b in enumerate(plan):
        if seq < total + b['count']:
            return i, b, seq - total
        total += b['count']
    return None, None, None


def _item_public(row, include_result=False):
    served = json.loads(row['served'])
    pred = json.loads(row['prediction'])
    out = {'id': row['id'], 'seq': row['seq'], 'exercise': row['exercise'], 'level': row['level'], 'skill': row['skill'],
           'title': cat.EXERCISE_BY_ID[row['exercise']]['title'], 'response_type': cat.EXERCISE_BY_ID[row['exercise']]['response'],
           'served': served, 'prediction': pred, 'answered': row['answered_at'] is not None}
    if include_result and row['answered_at']:
        out['result'] = json.loads(row['result'])
    return out


def _neural_before(conn, item_id):
    """The stored pre-answer estimate of one item and the sentence shown above the question."""
    row = conn.execute('SELECT * FROM dl_predictions WHERE item_id=?', (item_id,)).fetchone()
    if row is None:
        return {'status': 'missing', 'before': coaching.before_text(None, 0, dl_shadow.MIN_HISTORY)}
    out = dl_shadow.public(row)
    out['history_n'] = row['history_n']
    out['computed_at'] = row['computed_at']
    out['before'] = coaching.before_text(out, row['history_n'], dl_shadow.MIN_HISTORY)
    return out


# ---------------------------------------------------------------- primary experimental estimate (MultimodalGRU, Elo fallback)
DECISION_POLICY = {
    'decisions': 'règles pédagogiques (prérequis, frontière, maîtrise) ; estimations de référence : formule Elo',
    'multimodal_decisions': False,
    'reason': ('MultimodalGRU est la prédiction principale affichée, mais il ne pilote pas les décisions : sur l’historique réel '
               'disponible (365 réponses communes), sa perte logarithmique est 0,639 contre 0,514 pour Elo (IC 95 % de la '
               'différence [+0,047 ; +0,207]) et il surestime fortement certains exercices. Voir artifacts/multimodal-gru/replay-real-history.json.'),
    'switch': 'DECLIC_DECISION_ENGINE=multimodal est refusé tant que cette évaluation n’est pas favorable ; rien à annuler pour revenir à Elo.',
}


def mm_analyses(conn, learner_id):
    """The learner's OWN GraphNet results: individual analyses, and only their own track in collective ones."""
    out = [{'id': r['id'], 'at': r['created_at'], 'offsets': [n['offset_ms'] for n in json.loads(r['notes'])], 'source': 'individuelle'}
           for r in conn.execute('SELECT id, created_at, notes FROM coordination_analyses WHERE learner=?', (learner_id,))]
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='ensemble_analyses'").fetchone():
        for r in conn.execute('SELECT id, created_at, members FROM ensemble_analyses'):
            for m in json.loads(r['members']):
                if m.get('learner') == learner_id:
                    out.append({'id': f"{r['id']}:{m['key']}", 'at': r['created_at'], 'offsets': [n['offset_ms'] for n in m['notes']],
                                'source': 'collective (ta piste seulement)'})
    return out


def _record_mm(item_id, learner_id, exercise, level, skill, created, served):
    try:
        with connect() as conn:
            history = _history(conn, learner_id, before=created)
            analyses = mm_analyses(conn, learner_id)
        e = mmp.estimate(history, {'exercise': exercise, 'level': level, 'skill': skill, 'created_at': created, 'served': served}, analyses)
        with connect(write=True) as conn:
            conn.execute('INSERT OR IGNORE INTO mm_predictions(item_id,learner,computed_at,model,status,reason,p,members,modalities,latency_ms,history_n) '
                         'VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                         (item_id, learner_id, _iso(_now()), e['model'], e['status'], e['reason'], e['p'],
                          json.dumps(e['members']) if e['members'] else None, json.dumps(e['modalities'], ensure_ascii=False) if e['modalities'] else None,
                          e['latency_ms'], e['history_n']))
    except Exception:
        logging.getLogger(__name__).warning('Estimation MultimodalGRU non enregistrée', exc_info=True)


def _primary(conn, item_row):
    """What is shown before the answer: MultimodalGRU when it answered, else the Elo formula (explicit fallback)."""
    mm = conn.execute('SELECT * FROM mm_predictions WHERE item_id=?', (item_row['id'],)).fetchone()
    if mm and mm['status'] == 'ok':
        mods = json.loads(mm['modalities']) if mm['modalities'] else None
        return {'status': 'ok', 'p': mm['p'], 'source': 'multimodal', 'model': mm['model'], 'members': json.loads(mm['members']),
                'modalities': mods, 'latency_ms': mm['latency_ms'], 'history_n': mm['history_n'],
                'before': {'state': 'ok', 'title': 'Probabilité de réussite — MultimodalGRU', 'text': f"Chance estimée de réussite : {coaching.pct(mm['p'])}", 'p': mm['p']}}
    elo = json.loads(item_row['prediction'])
    why = mmp.REASONS.get(mm['reason']) if mm else 'Estimation du réseau non enregistrée.'
    if elo.get('status') == 'ok':
        return {'status': 'ok', 'p': elo['p'], 'source': 'elo', 'model': elo.get('model'), 'fallback_reason': why,
                'before': {'state': 'ok', 'title': 'Probabilité de réussite — formule Elo (repli)', 'text': f"Chance estimée de réussite : {coaching.pct(elo['p'])}",
                           'p': elo['p'], 'detail': f'Le réseau ne répond pas ici : {why}'}}
    return {'status': 'abstained', 'p': None, 'source': None, 'fallback_reason': why,
            'before': {'state': 'building', 'text': 'Ton profil d’apprentissage se construit.', 'detail': 'Aucun modèle ne peut encore estimer cette question.'}}


def _progress_of(conn, session):
    total = sum(b['count'] for b in session['plan'])
    answered = conn.execute('SELECT COUNT(*) FROM items WHERE session=? AND answered_at IS NOT NULL', (session['id'],)).fetchone()[0]
    correct = conn.execute('SELECT COUNT(*) FROM items WHERE session=? AND correct=1', (session['id'],)).fetchone()[0]
    return {'total': total, 'answered': answered, 'correct': correct}


def _session_public(conn, s):
    current = conn.execute('SELECT * FROM items WHERE session=? AND answered_at IS NULL ORDER BY seq LIMIT 1', (s['id'],)).fetchone()
    blocks = [dict(b, title=cat.EXERCISE_BY_ID[b['exercise']]['title'], skill=cat.EXERCISE_BY_ID[b['exercise']]['skill']) for b in s['plan']]
    return {'id': s['id'], 'learner': s['learner'], 'kind': s['kind'], 'status': s['status'], 'created_at': s['created_at'],
            'finished_at': s['finished_at'], 'plan': blocks, 'progress': _progress_of(conn, s),
            'current_item': (_item_public(current) | {'neural': _neural_before(conn, current['id']), 'primary': _primary(conn, current)}) if current else None}


# ---------------------------------------------------------------- endpoints
@router.get('/catalog')
def catalog():
    return {'schema': SCHEMA, 'skills': cat.SKILLS, 'exercises': [cat.card(e) for e in cat.EXERCISES],
            'references': cat.REFERENCES, 'prerequisites': {k: [{'exercise': e, 'level': l} for e, l in v] for k, v in PREREQUISITES.items()},
            'mastery_rule': "Un niveau est maîtrisé quand, sur les W dernières réponses à ce niveau, au moins 80 % sont justes ET ce score est très improbable au hasard (test binomial, p < 0,05). W = 10 pour les exercices à choix, 6 pour clavier et tapotement ; une séance choisie dans la bibliothèque compte exactement W questions. Maîtriser un niveau valide aussi les niveaux plus faciles du même exercice.",
            'teacher_approved': False}


@router.post('/learners')
def create_learner(body: NewLearner):
    learner_id = 'apprenant-' + uuid.uuid4().hex[:16]
    with connect(write=True) as conn:
        conn.execute('INSERT INTO learners VALUES(?,?,?,?,?)', (learner_id, body.name.strip(), body.instrument, _iso(_now()), SCHEMA))
    return {'id': learner_id, 'name': body.name.strip(), 'instrument': body.instrument}


@router.get('/learners')
def list_learners():
    with connect() as conn:
        rows = conn.execute('SELECT * FROM learners ORDER BY created_at').fetchall()
        out = []
        for r in rows:
            last = conn.execute('SELECT MAX(answered_at) FROM items WHERE learner=?', (r['id'],)).fetchone()[0]
            n = conn.execute('SELECT COUNT(*) FROM items WHERE learner=? AND answered_at IS NOT NULL', (r['id'],)).fetchone()[0]
            out.append({'id': r['id'], 'name': r['name'], 'created_at': r['created_at'], 'last_activity': last, 'answers': n})
    return {'learners': out}


@router.get('/learners/{learner_id}')
def get_learner(learner_id: str):
    with connect() as conn:
        learner = _learner(conn, learner_id)
        active = conn.execute("SELECT * FROM sessions WHERE learner=? AND status='active' ORDER BY created_at DESC LIMIT 1", (learner_id,)).fetchone()
        evaluated = _assessment_done(conn, learner_id)
        last = conn.execute('SELECT MAX(answered_at) FROM items WHERE learner=?', (learner_id,)).fetchone()[0]
        active_public = None
        if active:
            s = dict(active); s['plan'] = json.loads(s['plan'])
            active_public = {'id': s['id'], 'kind': s['kind'], 'created_at': s['created_at'], 'progress': _progress_of(conn, s)}
    return {**learner, 'active_session': active_public, 'initial_assessment_done': evaluated > 0, 'last_activity': last}


@router.delete('/learners/{learner_id}')
def delete_learner(learner_id: str):
    with connect(write=True) as conn:
        _learner(conn, learner_id)
        conn.execute('DELETE FROM learners WHERE id=?', (learner_id,))
    return {'status': 'deleted'}


@router.post('/learners/{learner_id}/sessions')
def start_session(learner_id: str, body: NewSession):
    dl_shadow.warm(); mmp.warm()  # background load: the first question never waits for PyTorch
    with connect(write=True) as conn:
        _learner(conn, learner_id)
        active = conn.execute("SELECT * FROM sessions WHERE learner=? AND status='active' ORDER BY created_at DESC", (learner_id,)).fetchall()
        if body.kind == 'auto' and active:
            s = dict(active[0]); s['plan'] = json.loads(s['plan'])
            return {'resumed': True, 'session': _session_public(conn, s)}
        kind = body.kind
        if kind == 'auto':
            kind = 'seance' if _assessment_done(conn, learner_id) else 'evaluation'
        if kind == 'ciblee' and (body.exercise is None or body.level is None):
            raise HTTPException(422, 'Choisissez un exercice et un niveau.')
        plan = plan_session(_history(conn, learner_id), kind, body.exercise, body.level)
        for a in active:
            conn.execute("UPDATE sessions SET status='interrompue', finished_at=? WHERE id=?", (_iso(_now()), a['id']))
        sid = 'seance-' + uuid.uuid4().hex[:16]
        conn.execute('INSERT INTO sessions VALUES(?,?,?,?,?,?,?)', (sid, learner_id, kind, 'active', _iso(_now()), None, json.dumps(plan, ensure_ascii=False)))
        s = _session(conn, sid)
        return {'resumed': False, 'interrupted': [a['id'] for a in active], 'session': _session_public(conn, s)}


@router.get('/sessions/{session_id}')
def get_session(session_id: str):
    with connect() as conn:
        return _session_public(conn, _session(conn, session_id))


class _Raced(Exception):
    pass


@router.post('/sessions/{session_id}/next')
def next_item(session_id: str):
    with connect(write=True) as conn:
        s = _session(conn, session_id)
        if s['status'] == 'terminee':
            return {'status': 'complete', 'progress': _progress_of(conn, s)}
        if s['status'] != 'active':
            raise HTTPException(409, 'Cette séance a été interrompue ; commencez-en une nouvelle.')
        open_item = conn.execute('SELECT * FROM items WHERE session=? AND answered_at IS NULL ORDER BY seq LIMIT 1', (session_id,)).fetchone()
        if open_item:
            pending = None
            if not conn.execute('SELECT 1 FROM dl_predictions WHERE item_id=?', (open_item['id'],)).fetchone():
                # Estimate never stored (crash between the two steps): compute it now from the same strictly earlier answers.
                cents_open = (json.loads(open_item['served']).get('detail') or {}).get('cents')
                pending = (open_item['id'], s['learner'], _history(conn, s['learner'], before=open_item['created_at']), open_item['exercise'],
                           open_item['level'], open_item['skill'], cents_open, open_item['created_at'])
            response = {'status': 'item', 'item': _item_public(open_item), 'progress': _progress_of(conn, s)}
            iid = open_item['id']
    if open_item:
        if pending:
            _record_neural(*pending)
        with connect() as conn:
            has_mm = conn.execute('SELECT 1 FROM mm_predictions WHERE item_id=?', (iid,)).fetchone()
        if not has_mm:
            _record_mm(iid, s['learner'], open_item['exercise'], open_item['level'], open_item['skill'], open_item['created_at'],
                       json.loads(open_item['served']))
        with connect() as conn:
            response['item']['neural'] = _neural_before(conn, iid)
            response['item']['primary'] = _primary(conn, conn.execute('SELECT * FROM items WHERE id=?', (iid,)).fetchone())
        return response
    try:
        with connect(write=True) as conn:
            s = _session(conn, session_id)
            if s['status'] != 'active' or conn.execute('SELECT 1 FROM items WHERE session=? AND answered_at IS NULL', (session_id,)).fetchone():
                raise _Raced  # another request changed the session between the two transactions
            seq = conn.execute('SELECT COUNT(*) FROM items WHERE session=?', (session_id,)).fetchone()[0]
            index, block, _ = _block_of(s['plan'], seq)
            if block is None:
                return {'status': 'complete', 'progress': _progress_of(conn, s)}
            exercise, level = block['exercise'], block['level']
            ex = cat.EXERCISE_BY_ID[exercise]
            cents = None
            if exercise == 'hauteur-seuil':
                prior = conn.execute('SELECT served, correct FROM items WHERE session=? AND exercise=? AND answered_at IS NOT NULL ORDER BY seq',
                                     (session_id, exercise)).fetchall()
                trials = [(json.loads(r['served'])['detail']['cents'], bool(r['correct'])) for r in prior]
                cents = cat.staircase_threshold(trials)['next_cents'] if trials else 200.0
            seed = random.SystemRandom().randrange(2 ** 31)
            served, answer = cat.generate(exercise, level, random.Random(seed), cents=cents)
            created = _iso(_now())
            history = _history(conn, s['learner'])
            try:
                prediction = lm.predict(history, ex['skill'], exercise, level, cents)
            except Exception as exc:  # the item stays usable; the failure is recorded, never replaced by a value
                prediction = {'status': 'error', 'reason': 'reference_model_error', 'detail': type(exc).__name__, 'model': lm.MODEL_ID}
            prediction['created_at'] = created
            served = {**served, 'block': index, 'block_reason': block['reason']}
            iid = 'item-' + uuid.uuid4().hex[:16]
            conn.execute('INSERT INTO items(id,session,learner,seq,block,exercise,level,skill,created_at,served,answer,prediction) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                         (iid, session_id, s['learner'], seq, index, exercise, level, ex['skill'], created,
                          json.dumps(served, ensure_ascii=False), json.dumps(answer), json.dumps(prediction)))
            row = conn.execute('SELECT * FROM items WHERE id=?', (iid,)).fetchone()
            response = {'status': 'item', 'item': _item_public(row), 'progress': _progress_of(conn, s)}
    except _Raced:
        return next_item(session_id)
    # Experimental neural estimate, outside the transaction: it can never block or change the question.
    # It is stored once (INSERT OR IGNORE on the item id) and then only read: a reload shows the same figure.
    _record_neural(iid, s['learner'], history, exercise, level, ex['skill'], cents, created)
    _record_mm(iid, s['learner'], exercise, level, ex['skill'], created, served)
    with connect() as conn:
        response['item']['neural'] = _neural_before(conn, iid)
        response['item']['primary'] = _primary(conn, conn.execute('SELECT * FROM items WHERE id=?', (iid,)).fetchone())
    return response


def _record_neural(item_id, learner_id, history, exercise, level, skill, cents, created):
    try:
        e = dl_shadow.estimate(history, exercise, level, skill, cents, created, wait=True)
        with connect(write=True) as conn:
            conn.execute('INSERT OR IGNORE INTO dl_predictions(item_id,learner,computed_at,model,status,reason,item_key,'
                         'p,p_min,p_max,members,history_n) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                         (item_id, learner_id, _iso(_now()), e['model'], e['status'], e['reason'], e['item_key'],
                          e['p'], e['p_min'], e['p_max'], json.dumps(e['members']) if e['members'] else None,
                          e['history_n']))
    except Exception:
        logging.getLogger(__name__).warning('Estimation neuronale non enregistrée', exc_info=True)


def _neural_of(conn, item_id):
    return dl_shadow.public(conn.execute('SELECT * FROM dl_predictions WHERE item_id=?', (item_id,)).fetchone())


@router.post('/items/{item_id}/answer')
def answer_item(item_id: str, body: Answer):
    with connect(write=True) as conn:
        row = conn.execute('SELECT * FROM items WHERE id=?', (item_id,)).fetchone()
        if not row:
            raise HTTPException(404, 'Exercice inconnu.')
        s = _session(conn, row['session'])
        stored_response = json.dumps(body.response, sort_keys=True)
        if row['answered_at']:
            if row['response'] == stored_response:
                return {'idempotent': True, 'item': _item_public(row, include_result=True), 'result': json.loads(row['result']), 'progress': _progress_of(conn, s),
                        'neural': _neural_of(conn, item_id)}
            raise HTTPException(409, 'Cette question a déjà reçu une réponse ; elle ne peut pas être modifiée.')
        if s['status'] != 'active':
            raise HTTPException(409, 'Cette séance est terminée ou a été interrompue.')
        served, answer = json.loads(row['served']), json.loads(row['answer'])
        try:
            result = cat.evaluate(row['exercise'], row['level'], served, answer, body.response)
        except cat.InvalidResponse as exc:
            conn.execute('UPDATE items SET invalid_attempts=invalid_attempts+1 WHERE id=?', (item_id,))
            conn.commit()
            raise HTTPException(422, str(exc))
        answered = _now()
        created = datetime.fromisoformat(row['created_at'])
        if answered <= created:  # a prediction must strictly precede its outcome
            answered = created + timedelta(microseconds=1)
        primary = _primary(conn, row)
        shown = bool(body.estimate_shown) and primary['status'] == 'ok'
        # The EnhancedGRU estimate is no longer displayed: recorded as unexposed. The displayed one (MultimodalGRU) carries the flag.
        conn.execute('UPDATE dl_predictions SET shown_before=0 WHERE item_id=? AND shown_before IS NULL', (item_id,))
        conn.execute('UPDATE mm_predictions SET shown_before=? WHERE item_id=? AND shown_before IS NULL', (int(shown and primary['source'] == 'multimodal'), item_id))
        same = [h['correct'] for h in _history(conn, row['learner']) if h['exercise'] == row['exercise']]
        result['coach'] = coaching.message(item_id, result['correct'], primary, shown, same)
        result['coach']['source'] = primary['source']
        prediction = json.loads(row['prediction'])
        result['prediction'] = {'status': prediction['status'], 'p': prediction.get('p'), 'baseline': prediction.get('baseline'),
                                'n_skill': prediction.get('n_skill'), 'needed': prediction.get('needed')}
        conn.execute('UPDATE items SET answered_at=?, response=?, correct=?, score=?, result=?, response_ms=?, replays=? WHERE id=?',
                     (_iso(answered), stored_response, int(result['correct']), result['score'], json.dumps(result, ensure_ascii=False),
                      body.response_ms, min(body.replays, served.get('replays', 0)), item_id))
        row = conn.execute('SELECT * FROM items WHERE id=?', (item_id,)).fetchone()
        progress = _progress_of(conn, s)
        if progress['answered'] >= progress['total']:
            conn.execute("UPDATE sessions SET status='terminee', finished_at=? WHERE id=?", (_iso(answered), s['id']))
            progress['complete'] = True
        return {'idempotent': False, 'item': _item_public(row, include_result=True), 'result': result, 'progress': progress,
                'neural': _neural_of(conn, item_id), 'primary': _primary(conn, row)}


@router.post('/sessions/{session_id}/finish')
def finish_session(session_id: str):
    with connect(write=True) as conn:
        s = _session(conn, session_id)
        if s['status'] == 'active':
            # Served-but-unanswered items stay unanswered: they are not failures.
            conn.execute("UPDATE sessions SET status='terminee', finished_at=? WHERE id=?", (_iso(_now()), session_id))
    return session_summary(session_id)


def newly_mastered(history, session_id):
    """(exercise, level) whose criterion became met through an answer of this session and still held at its last answer.

    Only answers given up to the end of the session are read, so a summary never changes afterwards."""
    mine = [i for i, h in enumerate(history) if h['session'] == session_id]
    if not mine:
        return []
    past = history[:mine[-1] + 1]
    out = []
    for ex in cat.EXERCISES:
        window = ex['mastery_window']
        if window is None:
            continue
        for lv in ex['levels']:
            items = [h for h in past if h['exercise'] == ex['id'] and h['level'] == lv['level']]
            c = cat.chance(ex['id'], lv['level'])
            held = [_meets(items[max(0, i - window):i], window, c) for i in range(len(items) + 1)]
            if held[-1] and any(items[i - 1]['session'] == session_id and held[i] and not held[i - 1]
                                for i in range(1, len(items) + 1)):
                out.append((ex['id'], lv['level']))
    return out


@router.get('/sessions/{session_id}/summary')
def session_summary(session_id: str):
    with connect() as conn:
        s = _session(conn, session_id)
        rows = conn.execute('SELECT * FROM items WHERE session=? ORDER BY seq', (session_id,)).fetchall()
        history_all = _history(conn, s['learner'])
    answered = [r for r in rows if r['answered_at']]
    by_block = []
    for i, b in enumerate(s['plan']):
        mine = [r for r in answered if r['block'] == i]
        by_block.append({'exercise': b['exercise'], 'title': cat.EXERCISE_BY_ID[b['exercise']]['title'], 'level': b['level'],
                         'reason': b['reason'], 'answered': len(mine), 'planned': b['count'], 'correct': sum(r['correct'] for r in mine)})
    newly = [{'exercise': e, 'title': cat.EXERCISE_BY_ID[e]['title'], 'level': l} for e, l in newly_mastered(history_all, session_id)]
    predictions = []
    for r in answered:
        p = json.loads(r['prediction'])
        predictions.append({'seq': r['seq'], 'exercise': r['exercise'], 'level': r['level'], 'status': p['status'],
                            'p': p.get('p'), 'baseline': p.get('baseline'), 'outcome': bool(r['correct'])})
    threshold = pitch_threshold([h for h in history_all if h['session'] == session_id])
    errors = {}
    for r in answered:
        res = json.loads(r['result'])
        if res.get('error_key') and cat.EXERCISE_BY_ID[r['exercise']]['mastery_window']:
            key = (r['exercise'], res['error_key'])
            errors[key] = errors.get(key, 0) + 1
    return {'session': {'id': s['id'], 'kind': s['kind'], 'status': s['status'], 'created_at': s['created_at'], 'finished_at': s['finished_at']},
            'answered': len(answered), 'planned': sum(b['count'] for b in s['plan']), 'unanswered_served': len(rows) - len(answered),
            'correct': sum(r['correct'] for r in answered), 'blocks': by_block, 'newly_mastered': newly,
            'pitch_threshold': threshold, 'predictions': predictions,
            'errors': [{'exercise': e, 'title': cat.EXERCISE_BY_ID[e]['title'], 'error': k, 'count': n} for (e, k), n in sorted(errors.items(), key=lambda x: -x[1])],
            'next_plan': plan_session(history_all, 'seance')}


STRENGTH_ABOVE_CHANCE = 0.6  # (rate - chance) / (1 - chance): 0 = chance, 1 = perfect
WEAKNESS_ABOVE_CHANCE = 0.4


def _skill_summary(history):
    out = []
    practice = [h for h in history if cat.EXERCISE_BY_ID[h['exercise']]['mastery_window']]  # measures converge on ~71 % by design
    for skill in cat.SKILLS:
        items = [h for h in practice if h['skill'] == skill['id']]
        entry = {'id': skill['id'], 'label': skill['label'], 'attempts': len(items), 'status': 'pas_assez_de_donnees'}
        if items:
            recent = items[-20:]
            chance = sum(lm.item_chance(h['exercise'], h['level']) for h in recent) / len(recent)
            rate = sum(h['correct'] for h in recent) / len(recent)
            entry.update(recent_rate=round(rate, 3), recent_count=len(recent), chance=round(chance, 3),
                         above_chance=round((rate - chance) / (1 - chance), 3) if chance < 1 else None,
                         last_practiced=items[-1]['answered_at'])
            if len(items) >= 10:
                half = len(items) // 2
                first, second = items[:half], items[half:]
                # Compare like with like: success weighted by the level reached.
                entry['trend'] = {'first_rate': round(sum(h['correct'] for h in first) / len(first), 3),
                                  'second_rate': round(sum(h['correct'] for h in second) / len(second), 3),
                                  'first_mean_level': round(sum(h['level'] for h in first) / len(first), 2),
                                  'second_mean_level': round(sum(h['level'] for h in second) / len(second), 2)}
            if len(items) >= 6:
                entry['status'] = 'evalue'
        out.append(entry)
    rated = [s for s in out if s['status'] == 'evalue']
    rated.sort(key=lambda s: (s['above_chance'] if s['above_chance'] is not None else 0))
    # A strength must be clearly above chance, a weakness clearly not; a middle skill is neither.
    # (Ranking alone would call 38 % on a 2-choice task a "strength" when only two skills are rated.)
    strengths = [s['id'] for s in rated[::-1] if (s['above_chance'] or 0) >= STRENGTH_ABOVE_CHANCE][:3]
    weaknesses = [s['id'] for s in rated if (s['above_chance'] or 0) < WEAKNESS_ABOVE_CHANCE][:3]
    return out, strengths, weaknesses


@router.get('/learners/{learner_id}/progress')
def progress(learner_id: str):
    with connect() as conn:
        learner = _learner(conn, learner_id)
        history = _history(conn, learner_id)
        sessions = [dict(r) for r in conn.execute('SELECT * FROM sessions WHERE learner=? ORDER BY created_at', (learner_id,)).fetchall()]
        session_rows = []
        for s in sessions:
            plan = json.loads(s['plan'])
            prog = _progress_of(conn, {**s, 'plan': plan})
            session_rows.append({'id': s['id'], 'kind': s['kind'], 'status': s['status'], 'created_at': s['created_at'],
                                 'finished_at': s['finished_at'], **prog})
        active = next((s for s in session_rows if s['status'] == 'active'), None)
    now = _now()
    m = mastery(history)
    f = frontier(history, m)
    skills, strengths, weaknesses = _skill_summary(history)
    recent = history[-40:]
    errors = {}
    for h in recent:
        key = (h['result'] or {}).get('error_key')
        if key and cat.EXERCISE_BY_ID[h['exercise']]['mastery_window']:
            errors.setdefault((h['exercise'], key), []).append(h['answered_at'])
    recurring = [{'exercise': e, 'title': cat.EXERCISE_BY_ID[e]['title'], 'error': k, 'count': len(v), 'last': max(v)}
                 for (e, k), v in errors.items() if len(v) >= 2]
    recurring.sort(key=lambda r: -r['count'])
    days = {}
    for h in history:
        d = h['answered_at'][:10]
        days.setdefault(d, {'date': d, 'answers': 0, 'correct': 0, 'skills': {}})
        days[d]['answers'] += 1; days[d]['correct'] += h['correct']
        sk = days[d]['skills'].setdefault(h['skill'], {'answers': 0, 'correct': 0})
        sk['answers'] += 1; sk['correct'] += h['correct']
    scored, abstained, errored = [], 0, 0
    for h in history:
        p = h['prediction']
        if p['status'] == 'ok':
            scored.append({'p': p['p'], 'baseline': p['baseline'], 'y': 1 if h['correct'] else 0, 'at': h['answered_at'], 'chance': p.get('chance'),
                           'exercise': h['exercise'], 'title': cat.EXERCISE_BY_ID[h['exercise']]['title'], 'level': h['level'], 'skill': h['skill'], 'n_skill': p['n_skill']})
        elif p['status'] == 'abstained':
            abstained += 1
        else:
            errored += 1
    state = lm.replay(history)
    upcoming = []
    for ex in cat.EXERCISES:
        info = f.get(ex['id'])
        if not info or info['level'] is None:
            continue
        pred = lm.predict(history, ex['skill'], ex['id'], info['level'])
        upcoming.append({'exercise': ex['id'], 'title': ex['title'], 'level': info['level'], 'available': info['available'], **pred})
    last = history[-1]['answered_at'] if history else None
    return {
        'learner': {'id': learner['id'], 'name': learner['name'], 'created_at': learner['created_at'], 'instrument': learner['instrument']},
        'last_activity': last, 'days_since_last': round((now - datetime.fromisoformat(last)).total_seconds() / 86400, 2) if last else None,
        'totals': {'answers': len(history), 'correct': sum(h['correct'] for h in history),
                   'sessions_finished': sum(s['status'] == 'terminee' for s in session_rows), 'sessions': len(session_rows)},
        'active_session': active, 'sessions': session_rows,
        'skills': skills, 'strengths': strengths, 'weaknesses': weaknesses,
        'mastery': [dict(v, title=cat.EXERCISE_BY_ID[v['exercise']]['title'], label=next(lv['label'] for lv in cat.EXERCISE_BY_ID[v['exercise']]['levels'] if lv['level'] == v['level'])) for v in m.values()],
        'frontier': f, 'pitch_threshold': pitch_threshold(history),
        'recurring_errors': recurring[:8], 'days': sorted(days.values(), key=lambda d: d['date']),
        'o08': {
            'reference_model': {'id': lm.MODEL_ID, 'min_skill_history': lm.MIN_SKILL_HISTORY,
                                'skills': {k: {'theta': round(v['theta'], 3), 'answers': v['n']} for k, v in state.items()},
                                'formula': 'P = c + (1 − c)·σ(θ − d) ; θ ← θ + U(n)·(résultat − P) ; U(n) = 1/(1 + 0,05·n)'},
            'predictions': scored[-200:], 'abstained': abstained, 'errors': errored,
            'quality': lm.quality(scored), 'upcoming': upcoming,
            'neural_models': neural_compatibility(),
        },
        'next_plan': plan_session(history, 'seance'),
    }


@router.get('/learners/{learner_id}/timeline')
def timeline(learner_id: str):
    """Read-only list of answered items in time order, for the learner's own charts.

    Presentation data only: nothing is computed from it on the server and nothing is written."""
    with connect() as conn:
        _learner(conn, learner_id)
        history = _history(conn, learner_id)
    return {'thresholds': {'strength_above_chance': STRENGTH_ABOVE_CHANCE, 'weakness_above_chance': WEAKNESS_ABOVE_CHANCE},
            'attempts': [{'session': h['session'], 'exercise': h['exercise'], 'level': h['level'],
                          'correct': h['correct'], 'at': h['answered_at']} for h in history]}


def neural_compatibility():
    """Why the trained O08 networks abstain on DÉCLIC learner data (checked against the registry)."""
    try:
        from .musical_registry import entries
        models = entries()
    except Exception:
        models = []
    out = []
    for m in models:
        source = m.get('source')
        out.append({'model_id': m.get('id'), 'source': source, 'instrument': m.get('instrument'),
                    'target': m.get('target'), 'architecture': m.get('model'), 'status': 'abstained',
                    'reason': {'singpad': 'Attend des résultats binaires par note chantée, sur les 270 concepts de la base SingPAD. Les compétences DÉCLIC ne leur correspondent pas.',
                               'yousician': 'Attend un score quotidien de réussite au ukulélé (base Yousician). Un score DÉCLIC a la même forme mais pas le même sens ; le contrat refuse tout autre instrument.',
                               'amme': 'Attend un score de similarité de hauteur par bloc de jeu au clavier (recherche AMME) ; non servi par défaut.'}.get(source, 'Domaine différent.')})
    return out


@router.get('/learners/{learner_id}/neural')
def neural_view(learner_id: str):
    """The experimental network on this learner: what it announced before each answer, and what happened."""
    dl_shadow.warm()
    with connect() as conn:
        _learner(conn, learner_id)
        rows = conn.execute('''SELECT d.*, i.exercise, i.level, i.skill, i.correct, i.answered_at, i.prediction
                                 FROM dl_predictions d JOIN items i ON i.id = d.item_id
                                WHERE d.learner=? ORDER BY d.computed_at''', (learner_id,)).fetchall()
    abstentions, paired, recent = {}, [], []
    for r in rows:
        if r['status'] != 'ok':
            abstentions[r['reason']] = abstentions.get(r['reason'], 0) + 1
            continue
        reference = json.loads(r['prediction'])
        elo = reference.get('p') if reference.get('status') == 'ok' else None
        # Only forecasts written strictly before the answer count.
        answered = r['answered_at'] is not None and r['computed_at'] < r['answered_at']
        entry = {'exercise': r['exercise'], 'level': r['level'], 'skill': r['skill'], 'neural': r['p'], 'reference': elo,
                 'correct': bool(r['correct']) if answered else None, 'at': r['computed_at']}
        recent.append(entry)
        if answered and elo is not None:
            paired.append((int(r['correct']), r['p'], elo))
    comparison = None
    if paired:
        eps = 1e-6
        def log_loss(index):
            return -sum(math.log(max(row[index], eps)) if row[0] else math.log(max(1 - row[index], eps)) for row in paired) / len(paired)
        def brier(index):
            return sum((row[index] - row[0]) ** 2 for row in paired) / len(paired)
        # A loss on a handful of questions is noise: the interface shows it from 30 on.
        comparison = {'n': len(paired), 'minimum': 30, 'observed_success': sum(r[0] for r in paired) / len(paired),
                      'neural': {'log_loss': log_loss(1), 'brier': brier(1)}, 'reference': {'log_loss': log_loss(2), 'brier': brier(2)},
                      'note': 'Un seul apprenant : ces chiffres décrivent son historique, ils ne valident aucun modèle.'}
    return {'model': dl_shadow.model_card(), 'forecasts': sum(r['status'] == 'ok' for r in rows),
            'abstentions': [{'reason': k, 'label': dl_shadow.REASONS.get(k, k), 'count': v} for k, v in sorted(abstentions.items())],
            'comparison': comparison, 'recent': recent[-12:][::-1]}


@router.get('/learners/{learner_id}/multimodal')
def multimodal_view(learner_id: str):
    """The primary experimental estimate on this learner: MultimodalGRU announced before each answer vs Elo, same questions."""
    mmp.warm()
    with connect() as conn:
        _learner(conn, learner_id)
        rows = conn.execute('''SELECT m.*, i.exercise, i.level, i.correct, i.answered_at, i.prediction FROM mm_predictions m
                               JOIN items i ON i.id=m.item_id WHERE m.learner=? ORDER BY m.computed_at''', (learner_id,)).fetchall()
    paired, recent, abst = [], [], {}
    for r in rows:
        if r['status'] != 'ok':
            abst[r['reason']] = abst.get(r['reason'], 0) + 1; continue
        ref = json.loads(r['prediction']); elo = ref.get('p') if ref.get('status') == 'ok' else None
        answered = r['answered_at'] is not None and r['computed_at'] < r['answered_at']
        mods = json.loads(r['modalities']) if r['modalities'] else {}
        recent.append({'exercise': r['exercise'], 'level': r['level'], 'multimodal': r['p'], 'reference': elo,
                       'correct': bool(r['correct']) if answered else None, 'shown': r['shown_before'],
                       'coordination': bool((mods.get('coordination') or {}).get('available')), 'at': r['computed_at']})
        if answered and elo is not None:
            paired.append((int(r['correct']), r['p'], elo))
    eps = 1e-6
    ll = lambda i: -sum(math.log(max(x[i], eps)) if x[0] else math.log(max(1 - x[i], eps)) for x in paired) / len(paired)
    comparison = {'n': len(paired), 'minimum': 30, 'multimodal': {'log_loss': ll(1)}, 'reference': {'log_loss': ll(2)}} if paired else None
    return {'model': mmp.card(), 'policy': DECISION_POLICY, 'forecasts': len(recent), 'comparison': comparison,
            'abstentions': [{'reason': k, 'label': mmp.REASONS.get(k, k), 'count': v} for k, v in abst.items()], 'recent': recent[-12:][::-1]}


@router.get('/models')
def models():
    replay = ROOT / 'artifacts' / 'multimodal-gru' / 'replay-real-history.json'
    repro = ROOT / 'artifacts' / 'multimodal-gru' / 'reproduction.json'
    load = lambda f: json.loads(f.read_text(encoding='utf-8')) if f.is_file() else None
    import csv
    art = ROOT / 'artifacts' / 'multimodal-gru'
    rows = lambda f: list(csv.DictReader(open(art / f, encoding='utf-8'))) if (art / f).is_file() else []
    return {'primary': mmp.card(), 'reference': dl_shadow.model_card(), 'decision_policy': DECISION_POLICY,
            'kaggle_reproduction': load(repro), 'real_history_replay': load(replay),
            'benchmark': {'metrics': load(art / 'metrics.json'), 'paired_bootstrap': rows('paired_bootstrap.csv'),
                          'recent_answer_sensitivity': rows('recent_answer_sensitivity_summary.csv'), 'conclusion': (art / 'conclusion.md').read_text(encoding='utf-8') if (art / 'conclusion.md').is_file() else None,
                          'figures': sorted(f.name for f in (ROOT / 'web' / 'assets' / 'multimodal-gru').glob('*.png'))}}


@router.get('/learners/{learner_id}/export')
def export(learner_id: str):
    with connect() as conn:
        learner = _learner(conn, learner_id)
        history = _history(conn, learner_id)
        multimodal = {r['item_id']: {'model': r['model'], 'status': r['status'], 'reason': r['reason'], 'p': r['p'], 'computed_at': r['computed_at'],
                                     'shown_before': r['shown_before'], 'modalities': json.loads(r['modalities']) if r['modalities'] else None}
                      for r in conn.execute('SELECT * FROM mm_predictions WHERE learner=?', (learner_id,))}
        neural = {r['item_id']: dl_shadow.public(r) | {'item_key': r['item_key'], 'computed_at': r['computed_at']}
                  for r in conn.execute('SELECT * FROM dl_predictions WHERE learner=?', (learner_id,))}
        takes = [{'time': r['created_at'], 'instrument': r['instrument'], 'piece': r['piece'], 'attempt': r['attempt'],
                  'reference_sha256': r['reference_sha256'], 'audio_sha256': json.loads(r['audio'])['sha256'],
                  'features': json.loads(r['summary']), 'model_sha256': r['model_sha256'], 'provenance': r['schema']}
                 for r in conn.execute('SELECT * FROM coordination_analyses WHERE learner=? ORDER BY created_at', (learner_id,))]
        fusion = [json.loads(r['report']) for r in
                  conn.execute('SELECT report FROM fusion_reports WHERE learner=? ORDER BY cutoff', (learner_id,))]
    vocab = [s['id'] for s in cat.SKILLS]
    items = sorted({f"{h['exercise']}@{h['level']}" for h in history})
    rows = [{'learner': learner_id, 'time': h['answered_at'], 'exercise': f"{h['exercise']}@{h['level']}",
             'obs': [[vocab.index(h['skill']), 1.0 if h['correct'] else 0.0, 1.0]]} for h in history]
    check = encode_check(rows, vocab, items)
    return {'schema': 'declic-learner-export-v1', 'learner': {'id': learner_id, 'name': learner['name']},
            'skill_vocabulary': vocab, 'item_vocabulary': items,
            'attempts': [{k: h[k] for k in ('exercise', 'level', 'skill', 'correct', 'score', 'answered_at', 'created_at', 'response_ms')} | {'prediction': h['prediction'], 'neural_shadow': neural.get(h['id']), 'multimodal': multimodal.get(h['id'])} for h in history],
            'o08_prepared_rows': rows, 'encode_check': check, 'neural_model': dl_shadow.model_card(),
            'coordination_features': {'status': 'enregistrées, non utilisées par un modèle de progression : aucune validation longitudinale',
                                      'takes': takes},
            'fusion_reports': {'status': 'bilans croisés par règles explicites (declic-fusion-v1), sans effet sur la maîtrise ni les séances',
                               'reports': fusion},
            'limitations': ["Format compatible avec l’encodeur O08 (cloud_training.encode). Le réseau expérimental n’a appris que sur des apprenants simulés ; il n’influence ni les séances ni les conseils.",
                            'Un seul apprenant ne suffit pas à entraîner ni à valider un réseau : il faut de nombreux apprenants et une partition par apprenant.']}


def encode_check(rows, vocab, items):
    try:
        from .cloud_training import encode
        x, pi, ci, diff, y, w = encode([{'exercise': r['exercise'], 'obs': r['obs']} for r in rows], len(vocab), {k: i + 1 for i, k in enumerate(items)})
        return {'accepted': True, 'groups': len(rows), 'features_shape': list(x.shape), 'targets_shape': list(y.shape),
                'note': 'Chaque réponse est un groupe atomique ; les caractéristiques du pas t ne viennent que des pas précédents.'}
    except Exception as exc:
        return {'accepted': False, 'error': type(exc).__name__}
