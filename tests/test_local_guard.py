"""The local server refuses foreign Host headers (DNS rebinding) and writes sent by another site's page."""
from fastapi.testclient import TestClient

from axis7 import server
from axis7.local_guard import host_name

client = TestClient(server.app)


def test_host_name_parsing():
    assert host_name('127.0.0.1:8000') == '127.0.0.1'
    assert host_name('[::1]:8000') == '::1'
    assert host_name('LocalHost') == 'localhost'
    assert host_name('evil.example:80') == 'evil.example'


def test_loopback_hosts_are_served_and_others_refused():
    for host in ('127.0.0.1:8000', 'localhost:8000', '[::1]:8000'):
        assert client.get('/api/learn/catalog', headers={'host': host}).status_code == 200, host
    r = client.get('/api/learn/catalog', headers={'host': 'rebind.attacker.example'})
    assert r.status_code == 421 and 'Hôte refusé' in r.json()['detail']


def test_writes_from_another_site_are_refused_before_reaching_the_data():
    for origin in ('https://attacker.example', 'null'):
        r = client.post('/api/learn/learners', json={'name': 'x', 'instrument': 'aucun'}, headers={'origin': origin})
        assert r.status_code == 403, origin
        assert client.post('/api/reset/s1', headers={'origin': origin}).status_code == 403


def test_writes_from_declic_pages_and_tools_without_origin_still_work(monkeypatch, tmp_path):
    monkeypatch.setenv('DECLIC_LEARNING_DB', str(tmp_path / 'guard.sqlite'))
    r = client.post('/api/learn/learners', json={'name': 'Guard', 'instrument': 'aucun'}, headers={'origin': 'http://127.0.0.1:8000'})
    assert r.status_code == 200, r.text
    assert client.post('/api/learn/learners', json={'name': 'Guard2', 'instrument': 'aucun'}).status_code == 200


def test_extra_hosts_can_be_allowed_explicitly(monkeypatch):
    monkeypatch.setenv('DECLIC_ALLOWED_HOSTS', 'pupitre.lan')
    assert client.get('/api/learn/catalog', headers={'host': 'pupitre.lan:8000'}).status_code == 200
