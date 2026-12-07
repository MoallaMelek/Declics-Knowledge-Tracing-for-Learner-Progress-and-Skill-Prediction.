"""Non-regression of the learner-space redesign: routes, shells, script integrity and honesty/accessibility invariants."""
import re,shutil,subprocess
import pytest
from fastapi.testclient import TestClient
from axis7 import server
from axis7.data import ROOT

WEB=ROOT/'web'
NEW=['aujourdhui','pratiquer','competences','progression','historique','profil','seance']
LEGACY=['index','parcours','exercices','guide','labo','o08','multimodal']
PAGES={'aujourdhui':'today','pratiquer':'practice','competences':'skills','progression':'progress','historique':'history','profil':'profile'}
client=TestClient(server.app)

@pytest.mark.parametrize('name',NEW+LEGACY)
def test_every_learner_and_legacy_route_is_served(name):
    r=client.get(f'/web/{name}.html');assert r.status_code==200 and '<html lang="fr"' in r.text

@pytest.mark.parametrize('name',NEW)
def test_shell_is_accessible_and_loads_existing_scripts(name):
    html=(WEB/f'{name}.html').read_text(encoding='utf8')
    assert '<meta name="viewport"' in html and re.search(r'<title>[^<]+</title>',html) and '<noscript>' in html
    for src in re.findall(r'<script src="(/web/[^"?]+)',html):assert (ROOT/src.lstrip('/')).is_file(),src
    if name in PAGES:assert f'/web/ds/pages/{PAGES[name]}.js' in html

@pytest.mark.skipif(shutil.which('node') is None,reason='Node.js is not installed')
@pytest.mark.parametrize('path',sorted(p.name for p in (WEB/'ds').rglob('*.js')))
def test_design_system_scripts_parse(path):
    f=next((WEB/'ds').rglob(path));run=subprocess.run(['node','--check',str(f)],capture_output=True,text=True,timeout=30);assert run.returncode==0,run.stderr

def ds_text():return '\n'.join(p.read_text(encoding='utf8') for p in (WEB/'ds').rglob('*.js'))

def test_no_raw_html_injection_and_no_emoji():
    t=ds_text();assert 'innerHTML' not in t and 'insertAdjacentHTML' not in t and 'document.write' not in t
    assert not re.search('[\U0001F300-\U0001FAFF☀-➿]',t+(WEB/'ds/declic-ds.css').read_text(encoding='utf8'))

def test_profile_switch_invalidates_stale_state_and_is_not_presented_as_authentication():
    t=ds_text()
    assert 'state.gen++' in t and "addEventListener('storage'" in t and "abort('stale')" in t
    assert 'Ce n’est pas un compte' in t and re.search(r'pas de mot\s+de passe',t)

def test_learner_o08_is_never_called_a_neural_network():
    t=ds_text().lower()
    for bad in ('neural network','deep learning','intelligence artificielle'):assert bad not in t
    for m in re.finditer('réseau de neurones',t):assert t[max(0,m.start()-7):m.start()]=='pas un ','only the negation is allowed'
    assert 'modèle de référence' in t

def test_legacy_technical_pages_point_back_to_learner_space():
    for n in ('parcours','exercices'):assert '/web/ds/lab-note.js' in (WEB/f'{n}.html').read_text(encoding='utf8')
    assert '/web/aujourdhui.html' in (WEB/'ds/lab-note.js').read_text(encoding='utf8')

def test_reduced_motion_and_focus_are_handled_in_css():
    css=(WEB/'ds/declic-ds.css').read_text(encoding='utf8')
    assert 'prefers-reduced-motion' in css and ':focus-visible' in css and 'min-height' in css
