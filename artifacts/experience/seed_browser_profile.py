"""Seed a TEST profile on the port-8010 test instance (temporary database) for the browser walkthrough."""
import json, sqlite3, sys, urllib.request
sys.path.insert(0, 'tests'); sys.path.insert(0, '.')
from test_learning import response_for

BASE = 'http://127.0.0.1:8010/api/learn'
DB = sys.argv[1]


def call(path, body=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body or {}).encode(), method='POST' if body is not None else 'GET',
                                 headers={'Content-Type': 'application/json', 'Host': '127.0.0.1:8010'})
    return json.loads(urllib.request.urlopen(req).read())


learner = call('/learners', {'name': 'Profil essai navigateur'})['id']
sid = call(f'/learners/{learner}/sessions', {'kind': 'ciblee', 'exercise': 'intervalles', 'level': 1})['session']['id']
for ok in [True, True, False, True, True, True]:
    item = call(f'/sessions/{sid}/next', {})['item']
    call(f'/items/{item["id"]}/answer', {'response': response_for(DB, item, ok), 'response_ms': 1500, 'estimate_shown': True})
print(json.dumps({'learner': learner, 'session': sid}))
