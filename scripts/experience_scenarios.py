"""Controlled scenarios for the learner experience, on a throw-away database (never the real one).

For each scenario the real API is driven: question served with its stored neural estimate, answer
given, coaching message returned. Output: one CSV row per question with the estimate shown before
the answer, the Elo estimate, the answer, the message, and the history length the network saw.

Usage: python -X utf8 scripts/experience_scenarios.py OUT_DIR
"""
from __future__ import annotations

import csv
import json
import os
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else 'experience-scenarios')
OUT.mkdir(parents=True, exist_ok=True)
os.environ['DECLIC_LEARNING_DB'] = str(Path(tempfile.mkdtemp()) / 'scenarios.sqlite')

from fastapi.testclient import TestClient  # noqa: E402

from axis7 import dl_shadow, learning  # noqa: E402
from axis7.server import app  # noqa: E402
from test_learning import response_for  # noqa: E402

t0 = [datetime(2026, 12, 9, 6, 0, tzinfo=timezone.utc)]


def clock():
    t0[0] += timedelta(seconds=3)
    return t0[0]


learning._now = clock
client = TestClient(app)
db = Path(os.environ['DECLIC_LEARNING_DB'])
assert dl_shadow.load()['status'] == 'ready', dl_shadow.load()

SCENARIOS = {
    'reussites_successives': ('intervalles', 1, [True] * 14),
    'echecs_successifs': ('intervalles', 1, [False] * 14),
    'historique_mixte': ('intervalles', 1, [True, False, True, True, False, True, False, False, True, True, True, False, True, True]),
    'autre_competence_rythme': ('rythmes', 1, [True, True, False, True, True, False, True, True, True, False, True, True]),
    'difficulte_superieure': ('intervalles', 2, [True, False, True, False, True, True, False, True, True, False, True, True]),
    # identical start (6 answers), then opposite answers: compare the forecasts that follow
    'jumeau_reussit': ('intervalles', 1, [True, False, True, True, False, True] + [True] * 6),
    'jumeau_echoue': ('intervalles', 1, [True, False, True, True, False, True] + [False] * 6),
}

rows = []
for name, (exercise, level, answers) in SCENARIOS.items():
    learner = client.post('/api/learn/learners', json={'name': f'scenario {name}'[:40]}).json()['id']
    sid = client.post(f'/api/learn/learners/{learner}/sessions', json={'kind': 'ciblee', 'exercise': exercise, 'level': level}).json()['session']['id']
    k = 0
    while k < len(answers):
        nxt = client.post(f'/api/learn/sessions/{sid}/next').json()
        if nxt['status'] == 'complete':  # a targeted session is short: continue in a new one, same learner
            sid = client.post(f'/api/learn/learners/{learner}/sessions', json={'kind': 'ciblee', 'exercise': exercise, 'level': level}).json()['session']['id']
            continue
        item = nxt['item']
        reload_p = client.post(f'/api/learn/sessions/{sid}/next').json()['item']['neural'].get('p')  # simulated reload
        r = client.post(f"/api/learn/items/{item['id']}/answer",
                        json={'response': response_for(db, item, answers[k]), 'response_ms': 1500, 'estimate_shown': True}).json()
        n, c = item['neural'], r['result']['coach']
        elo = item['prediction']
        rows.append({'scenario': name, 'question': k + 1, 'exercise': item['exercise'], 'level': item['level'], 'skill': item['skill'],
                     'history_n_seen_by_network': n.get('history_n'), 'gru_status': n.get('status'), 'gru_reason': n.get('reason') or '',
                     'gru_p_before': '' if n.get('p') is None else f"{n['p']:.6f}",
                     'gru_p_after_reload': '' if reload_p is None else f'{reload_p:.6f}',
                     'gru_members_min': '' if n.get('p_min') is None else f"{n['p_min']:.6f}",
                     'gru_members_max': '' if n.get('p_max') is None else f"{n['p_max']:.6f}",
                     'elo_p_before': '' if elo.get('p') is None else f"{elo['p']:.6f}", 'elo_status': elo.get('status'),
                     'text_before': n['before']['text'], 'correct': int(r['result']['correct']),
                     'message': c['text'], 'message_context': c.get('context') or '', 'message_key': c['key'], 'context_key': c.get('context_key') or ''})
        k += 1

with sqlite3.connect(db) as conn:
    flags = conn.execute('SELECT COUNT(*), SUM(shown_before) FROM dl_predictions').fetchone()
fields = list(rows[0])
with open(OUT / 'predictions-scenarios.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)

# Summary: frozen on reload, twin divergence, sensitivity per scenario.
frozen = all(r['gru_p_before'] == r['gru_p_after_reload'] for r in rows)
by = {}
for r in rows:
    if r['gru_p_before']:
        by.setdefault(r['scenario'], []).append(float(r['gru_p_before']))
twin_a = [float(r['gru_p_before']) for r in rows if r['scenario'] == 'jumeau_reussit' and r['gru_p_before']]
twin_b = [float(r['gru_p_before']) for r in rows if r['scenario'] == 'jumeau_echoue' and r['gru_p_before']]
summary = {'database': 'temporary, deleted after the run (never the real learner database)',
           'model': dl_shadow.load()['version'], 'rows': len(rows), 'frozen_on_reload': frozen,
           'stored_predictions': flags[0], 'shown_before_answer': flags[1],
           'per_scenario': {s: {'n_forecasts': len(v), 'first': v[0], 'last': v[-1], 'min': min(v), 'max': max(v)} for s, v in by.items()},
           'twins': {'identical_until_question': 7,
                     'pairs': [{'question': 7 + i, 'success_twin': a, 'failure_twin': b, 'difference': a - b} for i, (a, b) in enumerate(zip(twin_a[1:], twin_b[1:]))]}}
(OUT / 'scenarios-summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding='utf-8')
print(json.dumps(summary, indent=2, ensure_ascii=False))
