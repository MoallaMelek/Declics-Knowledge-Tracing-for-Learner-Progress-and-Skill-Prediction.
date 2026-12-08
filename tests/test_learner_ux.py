"""Non-regression of the learner-space redesign: routes, shells, script integrity and honesty/accessibility invariants."""
import re,shutil,subprocess
import pytest
from fastapi.testclient import TestClient
from axis7 import server
from axis7.data import ROOT

WEB=ROOT/'web'
NEW=['aujourdhui','pratiquer','competences','progression','historique','profil','seance','coordination']
LEGACY=['index','parcours','exercices','guide','labo','o08','multimodal']
PAGES={'coordination':'coordination','aujourdhui':'today','pratiquer':'practice','competences':'skills','progression':'progress','historique':'history','profil':'profile'}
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
    # The reference formula is never called neural; the only network named is the shadow one, always 'expérimental'.
    for m in re.finditer('réseau de neurones',t):
        before,after=t[max(0,m.start()-7):m.start()],t[m.end():m.end()+13]
        assert before=='pas un ' or before.endswith('sans ') or after==' expérimental',t[m.start()-40:m.end()+20]
    assert 'modèle de référence' in t

def test_legacy_technical_pages_point_back_to_learner_space():
    for n in ('parcours','exercices'):assert '/web/ds/lab-note.js' in (WEB/f'{n}.html').read_text(encoding='utf8')
    assert '/web/aujourdhui.html' in (WEB/'ds/lab-note.js').read_text(encoding='utf8')

def test_reduced_motion_and_focus_are_handled_in_css():
    css=(WEB/'ds/declic-ds.css').read_text(encoding='utf8')
    assert 'prefers-reduced-motion' in css and ':focus-visible' in css and 'min-height' in css


# ---------------------------------------------------------------- Art direction V2: themes and measurement safety
def read(rel):return (WEB/rel).read_text(encoding='utf8')

def function_body(src,name):
    """Source of one function declared at the top level of a page script (two-space indent)."""
    start=re.search(rf'\n  (?:async )?function {name}\(',src).start()
    after=re.compile(r'\n  (?:async )?function \w+\(').search(src,start+10)
    return src[start:after.start() if after else len(src)]

@pytest.mark.parametrize('name',NEW+['index'])
def test_theme_is_applied_by_a_blocking_script_before_the_stylesheet(name):
    head=read(f'{name}.html').split('</head>')[0]
    script=re.search(r'<script src="/web/ds/theme\.js[^"]*"></script>',head)
    assert script,'theme.js must load synchronously in <head>, without defer or async'
    css=head.find('declic-ds.css')
    assert css<0 or script.start()<css

def test_themes_follow_the_system_by_default_and_are_remembered():
    js=read('ds/theme.js');css=read('ds/declic-ds.css')
    assert "'declic-theme'" in js and 'prefers-color-scheme: dark' in js and "addEventListener('storage'" in js
    assert ":root[data-theme='dark']" in css and ":root[data-theme='light']" in css

def test_question_and_correction_screens_carry_no_emblem():
    s=read('ds/pages/session.js')
    for name in ('itemScreen','feedbackScreen','measureScreen','bar'):assert 'motif(' not in function_body(s,name),name
    assert 'motif(' in function_body(s,'startScreen')

def test_session_progress_never_shows_right_or_wrong():
    body=function_body(read('ds/pages/session.js'),'bar')
    assert "'done'" in body and "'now'" in body
    for leak in ("'ok'","'ko'",'correct)','.correct'):assert leak not in body,leak

def test_nothing_moves_while_the_stimulus_plays():
    css=read('ds/declic-ds.css')
    rules=[(sel.strip(),body) for sel,body in re.findall(r'([^{}]+)\{([^{}]*)\}',css) if re.search(r'\.(?:scene|player|phases)\b',sel)]
    assert any('is-playing' in sel for sel,_ in rules)
    for sel,body in rules:
        assert 'animation' not in body,sel
        if 'is-playing' in sel:assert 'transition' not in body,sel

def test_every_chart_call_uses_an_existing_visualisation():
    t=ds_text()
    exported={n.strip() for n in re.search(r'DS\.viz = \{([^}]*)\}',t).group(1).split(',')}
    assert set(re.findall(r'DS\.viz\.(\w+)',t))<=exported
