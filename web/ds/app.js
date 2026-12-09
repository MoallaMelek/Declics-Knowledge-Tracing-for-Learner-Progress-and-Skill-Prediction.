'use strict';
/* DÉCLIC · noyau de l'espace apprenant : DOM sûr, API, profil actif, coque de navigation, libellés.
   Une seule source pour toutes les pages apprenant. Aucune donnée n'est jamais injectée en HTML brut. */
(function (root) {
  const DS = root.DS = root.DS || {};

  // ---------------------------------------------------------------- DOM
  function h(tag, attrs, ...children) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k === 'text') el.textContent = v;
      else if (k === 'class') el.className = v;
      else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? '' : v);
    }
    for (const c of children.flat(Infinity)) {
      if (c == null || c === false) continue;
      el.append(c instanceof Node ? c : document.createTextNode(String(c)));
    }
    return el;
  }
  const NS = 'http://www.w3.org/2000/svg';
  function svg(tag, attrs, ...kids) {
    const n = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) if (v != null && v !== false) n.setAttribute(k, v);
    n.append(...kids.flat().filter(Boolean));
    return n;
  }
  const svgText = (x, y, t, attrs = {}) => { const n = svg('text', {x, y, ...attrs}); n.textContent = t; return n; };

  // Icônes dessinées (trait 1,75, bouts ronds) : pas d'emoji ni de glyphe Unicode en guise d'icône.
  const ICONS = {
    today: ['pad:3.5,3.5,7,7', 'rect:13.5,3.5,7,7', 'rect:3.5,13.5,7,7', 'rect:13.5,13.5,7,7'],
    practice: ['circle:12,12,9', 'M10 8.4v7.2l6-3.6z'],
    skills: ['M6 4v16M12 4v16M18 4v16', 'pad:3.5,13,5,3.5', 'pad:9.5,7,5,3.5', 'pad:15.5,10,5,3.5'],
    progress: ['pad:3,15,3.6,6', 'pad:8,12,3.6,9', 'pad:13,8,3.6,13', 'pad:18,3,3.6,18'],
    history: ['circle:12,12,9', 'M12 7v5.2l3.4 2'],
    user: ['circle:12,8,4', 'M4 21c0-4.2 3.6-6.5 8-6.5s8 2.3 8 6.5'],
    lab: ['M9 3h6M10 3v6.2L4.8 18a2 2 0 0 0 1.7 3h11a2 2 0 0 0 1.7-3L14 9.200V3'],
    play: ['M7 4.5l12 7.500-12 7.500z'],
    replay: ['M3.5 12a8.500 8.500 0 1 0 2.800-6.300', 'M3.500 4v5h5'],
    check: ['M5 12.500l4.500 4.500L19 7.500'],
    close: ['M6 6l12 12M18 6L6 18'],
    down: ['M6 9l6 6 6-6'],
    next: ['M5 12h14M13 6l6 6-6 6'],
    search: ['circle:11,11,6.500', 'M20 20l-4.200-4.200'],
    plus: ['M12 5v14M5 12h14'],
    download: ['M12 4v11M7 11l5 5 5-5M5 20h14'],
    ear: ['M7 9.500a5 5 0 0 1 10 0c0 3.200-3 3.600-3 6.800a2.600 2.600 0 0 1-5.200 0', 'M10 9.500a2 2 0 0 1 4 0'],
    keys: ['rect:3,6,18,12', 'M8 12v6M12 12v6M16 12v6', 'M7 6v6h2V6M11 6v6h2V6M15 6v6h2V6'],
    staff: ['M3 7h18M3 10.500h18M3 14h18M3 17.500h18', 'ellipse:13,12.250,2.600,1.900'],
    tap: ['circle:12,12,2.500', 'M7 12a5 5 0 0 1 10 0M4 12a8 8 0 0 1 16 0'],
    rhythm: ['M4 14v4M8 9v9M12 12v6M16 5v13M20 10v8'],
    flag: ['M6 21V4M6 5h11l-2 4 2 4H6'],
    sun: ['circle:12,12,4', 'M12 2.8v2.4M12 18.8v2.4M2.8 12h2.4M18.8 12h2.4M5.5 5.5l1.7 1.7M16.8 16.8l1.7 1.7M5.5 18.5l1.7-1.7M16.8 7.2l1.7-1.7'],
    moon: ['M20 14.4A8.4 8.4 0 0 1 9.6 4a8.4 8.4 0 1 0 10.4 10.4z'],
    auto: ['circle:12,12,8.5', 'solid:M12 3.5a8.5 8.5 0 0 1 0 17z'],
    solo: ['circle:12,7.5,3.5', 'M5.5 21c0-3.9 2.9-6.5 6.5-6.5s6.5 2.6 6.5 6.5'],
    group: ['circle:8,8,3', 'circle:16.5,9,2.5', 'M2.5 20c0-3.3 2.4-5.6 5.5-5.6s5.5 2.3 5.5 5.6', 'M14 14.6c.8-.4 1.6-.6 2.5-.6 2.8 0 5 2 5 5'],
  };
  function icon(name, label) {
    const s = svg('svg', {viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '1.75', 'stroke-linecap': 'round', 'stroke-linejoin': 'round',
      class: 'ico', 'aria-hidden': label ? null : 'true', role: label ? 'img' : null, 'aria-label': label || null});
    for (const part of ICONS[name] || []) {
      if (part.startsWith('circle:')) { const [cx, cy, r] = part.slice(7).split(','); s.append(svg('circle', {cx, cy, r})); }
      else if (part.startsWith('rect:')) { const [x, y, w, hh] = part.slice(5).split(','); s.append(svg('rect', {x, y, width: w, height: hh, rx: '1.500'})); }
      else if (part.startsWith('ellipse:')) { const [cx, cy, rx, ry] = part.slice(8).split(','); s.append(svg('ellipse', {cx, cy, rx, ry, fill: 'currentColor'})); }
      else if (part.startsWith('pad:')) { const [x, y, w, hh] = part.slice(4).split(','); s.append(svg('rect', {x, y, width: w, height: hh, rx: '1.2', fill: 'currentColor'})); }
      else if (part.startsWith('solid:')) s.append(svg('path', {d: part.slice(6), fill: 'currentColor'}));
      else s.append(svg('path', {d: part}));
    }
    return s;
  }

  // ---------------------------------------------------------------- API
  class ApiError extends Error { constructor(message, status, kind) { super(message); this.status = status; this.kind = kind; } }
  const inflight = new Set();
  async function call(path, {method = 'GET', body, timeout = 15000} = {}) {
    const guard = new AbortController(), timer = setTimeout(() => guard.abort('timeout'), timeout);
    const readOnly = method === 'GET';
    if (readOnly) inflight.add(guard);
    let response;
    try {
      response = await fetch(path, {method, signal: guard.signal, cache: 'no-store',
        headers: body ? {'content-type': 'application/json'} : undefined, body: body ? JSON.stringify(body) : undefined});
    } catch (e) {
      if (guard.signal.reason === 'stale') { const s = new ApiError('stale', 0, 'stale'); throw s; }
      throw new ApiError(guard.signal.aborted
        ? 'DÉCLIC met trop de temps à répondre. Vérifie qu’il est toujours ouvert, puis réessaie.'
        : 'DÉCLIC ne répond pas. Relance « Lancer VERSION FINALE » (dans le dossier de DÉCLIC), puis réessaie : tes résultats déjà enregistrés sont conservés.', 0, 'network');
    } finally { clearTimeout(timer); inflight.delete(guard); }
    const data = await response.json().catch(() => null);
    if (!response.ok) {
      let detail = data && data.detail, code = null;
      if (Array.isArray(detail)) detail = 'Requête refusée : ' + detail.map(d => d.msg).join(' ; ');
      else if (detail && typeof detail === 'object') { code = detail.code || null; detail = detail.detail || 'Requête refusée.'; }
      const error = new ApiError(detail || `DÉCLIC a rencontré un problème (erreur ${response.status}). Réessaie dans un instant.`, response.status, response.status >= 500 ? 'server' : 'request');
      error.code = code;
      throw error;
    }
    return data;
  }
  const enc = encodeURIComponent;
  const api = {
    catalog: () => call('/api/learn/catalog'),
    learners: () => call('/api/learn/learners'),
    learner: id => call(`/api/learn/learners/${enc(id)}`),
    createLearner: name => call('/api/learn/learners', {method: 'POST', body: {name, instrument: 'aucun'}}),
    deleteLearner: id => call(`/api/learn/learners/${enc(id)}`, {method: 'DELETE'}),
    startSession: (id, body) => call(`/api/learn/learners/${enc(id)}/sessions`, {method: 'POST', body}),
    session: sid => call(`/api/learn/sessions/${enc(sid)}`),
    next: sid => call(`/api/learn/sessions/${enc(sid)}/next`, {method: 'POST'}),
    answer: (iid, body) => call(`/api/learn/items/${enc(iid)}/answer`, {method: 'POST', body}),
    finish: sid => call(`/api/learn/sessions/${enc(sid)}/finish`, {method: 'POST'}),
    summary: sid => call(`/api/learn/sessions/${enc(sid)}/summary`),
    progress: id => call(`/api/learn/learners/${enc(id)}/progress`),
    timeline: id => call(`/api/learn/learners/${enc(id)}/timeline`),
    neural: id => call(`/api/learn/learners/${enc(id)}/neural`),
    exportUrl: id => `/api/learn/learners/${enc(id)}/export`,
    coordinationStatus: () => call('/api/coordination/status'),
    takes: id => call(`/api/coordination/learners/${enc(id)}/analyses`),
    take: (id, aid) => call(`/api/coordination/learners/${enc(id)}/analyses/${enc(aid)}`),
    readScore: body => call('/api/coordination/reference', {method: 'POST', body, timeout: 30000}),
    analyseTake: body => call('/api/coordination/analyses', {method: 'POST', body, timeout: 180000}),
    deleteTake: (id, aid) => call(`/api/coordination/learners/${enc(id)}/analyses/${enc(aid)}`, {method: 'DELETE'}),
  };

  // ---------------------------------------------------------------- Formats (tutoiement partout)
  const num = (v, d = 1) => v == null ? '—' : Number(v).toLocaleString('fr-FR', {maximumFractionDigits: d});
  const pct = v => v == null ? '—' : `${Math.round(v * 100)} %`;
  function ago(iso) {
    if (!iso) return 'jamais';
    const then = new Date(iso), now = new Date(), hours = (now - then) / 3600000;
    // Jours comptés au calendrier local, comme partout dans l’interface : « hier » désigne la veille.
    const noon = d => new Date(d.getFullYear(), d.getMonth(), d.getDate(), 12);
    const days = Math.round((noon(now) - noon(then)) / 86400000);
    if (hours < 1) return 'il y a quelques minutes';
    if (days < 1) return `il y a ${Math.max(1, Math.round(hours))} h`;
    if (days === 1) return 'hier';
    if (days < 60) return `il y a ${days} jours`;
    return `il y a ${Math.round(days / 30)} mois`;
  }
  const date = iso => iso ? new Date(iso).toLocaleDateString('fr-FR', {day: 'numeric', month: 'long', year: 'numeric'}) : '—';
  const dateShort = iso => iso ? new Date(iso).toLocaleDateString('fr-FR', {day: 'numeric', month: 'short'}) : '—';
  const dateTime = iso => iso ? new Date(iso).toLocaleString('fr-FR', {weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit'}) : '—';
  const KIND = {evaluation: 'Évaluation initiale', seance: 'Séance', ciblee: 'Séance ciblée'};
  const STATUS = {active: 'en cours', terminee: 'terminée', interrompue: 'interrompue'};
  const plural = (n, one, many) => `${n} ${n > 1 ? many : one}`;
  const SKILL = {hauteur: 'Hauteur', intervalles: 'Intervalles', accords: 'Accords', memoire: 'Mémoire mélodique', reproduction: 'Reproduction au clavier',
    pulsation: 'Pulsation', rythme: 'Rythme', lecture: 'Lecture de notes', tonalite: 'Fonctions tonales'};
  // Pictogramme par type d'interaction réelle de l'exercice.
  const GLYPH = {'hauteur-comparaison': 'ear', 'hauteur-seuil': 'ear', intervalles: 'ear', accords: 'ear', melodies: 'ear', echo: 'keys', pulsation: 'tap',
    rythmes: 'rhythm', 'rythme-echo': 'tap', lecture: 'staff', degres: 'ear', cadences: 'ear'};
  // Phrases d'accroche pour la bibliothèque (le catalogue serveur donne l'objectif détaillé).
  const TITLES = {'hauteur-comparaison': 'Plus aigu ou plus grave ?', 'hauteur-seuil': 'Mesure du seuil de hauteur', intervalles: 'Reconnaître un intervalle', accords: 'Couleur des accords',
    melodies: 'Mélodies pareilles ou différentes ?', echo: 'Écho au clavier', pulsation: 'Garder la pulsation', rythmes: 'Rythmes pareils ou différents ?',
    'rythme-echo': 'Reproduire un rythme', lecture: 'Lire une note', degres: 'Degré dans la tonalité', cadences: 'Fins de phrase (cadences)'};
  const titleOf = id => TITLES[id] || id;
  const MASTERY_LABEL = {maitrise: 'acquis', a_consolider: 'à consolider', en_cours: 'en cours', non_commence: 'à venir', mesure: 'mesure'};

  // Raison d'un bloc de séance, reformulée pour l'apprenant (les règles du serveur ne changent pas).
  function reasonFr(block) {
    const r = block.reason || '';
    let m;
    if ((m = r.match(/^Niveau (\d+) en cours : (\d+)\/(\d+) réussis récemment/))) return `Tu travailles le niveau ${m[1]} : ${m[2]} réussite${+m[2] > 1 ? 's' : ''} sur ${+m[3] > 1 ? `tes ${m[3]} dernières réponses` : 'ta dernière réponse'}.`;
    if ((m = r.match(/^Prochaine étape du parcours : niveau (\d+)/))) return `C’est ta prochaine étape (niveau ${m[1]}).` + (/Nouvel exercice/.test(r) ? ' Nouvel exercice débloqué.' : '');
    if ((m = r.match(/^Consolidation .* retour au niveau (\d+)/))) return `Retour au niveau ${m[1]} pour consolider avant de remonter.`;
    if ((m = r.match(/pas retravaillé depuis (\d+) jour/))) return `Révision espacée : niveau acquis, pas revu depuis ${m[1]} jour${+m[1] > 1 ? 's' : ''}.`;
    if (/^Mesure choisie/.test(r) || /^Exercice choisi/.test(r)) return 'Exercice choisi par toi dans la bibliothèque.';
    if (/^Point de départ/.test(r)) return 'Point de départ.';
    if (block.exercise === 'hauteur-seuil') return 'Mesure de ta sensibilité à la hauteur.';
    const START = {melodies: 'Mémoire mélodique, niveau de départ.', intervalles: 'Intervalles, niveau de départ.', rythmes: 'Perception du rythme, niveau de départ.',
      pulsation: 'Régularité du tempo.', lecture: 'Lecture de notes, niveau de départ.', echo: 'Reproduction au clavier.'};
    return START[block.exercise] || r.replace(/vous/g, 'tu').replace(/votre/g, 'ton');
  }
  // Tutoiement des rares textes produits par le serveur (consignes, retours, erreurs). L'affichage seul change : les clés
  // stockées (par ex. « tempo trop rapide (vous pressez) ») ne sont jamais modifiées.
  const TU = [[/Écoutez/g,'Écoute'],[/écoutez/g,'écoute'],[/Tapez/g,'Tape'],[/tapez/g,'tape'],[/Rejouez-la/g,'Rejoue-la'],[/Rejouez/g,'Rejoue'],[/Jouez/g,'Joue'],[/Essayez/g,'Essaie'],[/validez/g,'valide'],[/recommencez/g,'recommence'],[/continuez/g,'continue'],[/comparez/g,'compare'],[/associez/g,'associe'],[/commencez-vous/g,'commences-tu'],[/vous pressez/g, 'tu presses'], [/vous ralentissez/g, 'tu ralentis'], [/entendez-vous/g, 'entends-tu'], [/Cliquez/g, 'Clique'], [/cliquez/g, 'clique'], [/Choisissez/g, 'Choisis'],
    [/vous percevez/g, 'tu perçois'], [/votre réponse/g, 'ta réponse'], [/Votre réponse/g, 'Ta réponse'], [/vos réponses/g, 'tes réponses'], [/vos frappes/g, 'tes frappes'], [/Vos frappes/g, 'Tes frappes'],
    [/votre seuil/g, 'ton seuil'], [/Votre seuil/g, 'Ton seuil'], [/votre niveau/g, 'ton niveau'], [/vous/g, 'tu'], [/Vous/g, 'Tu'], [/votre/g, 'ton'], [/vos/g, 'tes'], [/Votre/g, 'Ton']];
  const tu = str => TU.reduce((a, [re, to]) => a.replace(re, to), str == null ? '' : String(str));
  // Explications produites par le serveur pour les analyses de coordination, reformulées pour l'apprenant
  // (affichage seul : le serveur, ses rapports stockés et le Laboratoire gardent leurs termes techniques).
  const PLAIN = [[/Le réseau n’a jamais entendu cet instrument/g, 'Cet instrument n’est pas pris en charge'],
    [/l’erreur du réseau/g, 'la marge d’erreur de la mesure'], [/marge d’erreur du réseau/g, 'marge d’erreur de la mesure'],
    [/(analyses?|réseau) GraphNet( du collègue)?/g, 'analyse de coordination'], [/du réseau/g, 'de l’analyse'], [/Le réseau/g, 'L’analyse'], [/le réseau/g, 'l’analyse'],
    [/ de la contribution OMR/g, ''], [/\s*\((MusicXML\/MIDI)\)/g, '']];
  const plain = str => PLAIN.reduce((a, [re, to]) => a.replace(re, to), tu(str));
  const minutes = plan => Math.max(3, Math.round(plan.reduce((a, b) => a + (b.count || 0), 0) * 0.7 / 5) * 5 || 5);

  // ---------------------------------------------------------------- Profil actif
  const KEY = 'declic-learner';
  const state = {id: null, list: [], gen: 0, learner: null};
  const store = {
    get() { try { return localStorage.getItem(KEY); } catch (e) { return null; } },
    set(id) { try { localStorage.setItem(KEY, id); } catch (e) { /* mode privé : la liste du serveur reste utilisable */ } },
    clear() { try { localStorage.removeItem(KEY); } catch (e) { /* ignore */ } },
  };
  // Profils de test/démonstration reconnus à leur nom (heuristique affichée comme telle) : séparés, jamais supprimés.
  const activity = l => l.last_activity ? `${plural(l.answers, 'réponse', 'réponses')} · dernière activité ${ago(l.last_activity)}` : 'Pas encore d’activité';
  const isTest = l => /(^|[\s_\-\[(])(test|tests|e2e|simul\w*|tmp|jetable)([\s_\-\])\d]|$)/i.test(l.name || '');
  async function resolveProfile() {
    const list = (await api.learners()).learners;
    const real = list.filter(l => !isTest(l));
    const remembered = store.get();
    if (remembered && list.some(l => l.id === remembered)) return {id: remembered, list};
    if (remembered) store.clear();
    if (real.length === 1) { store.set(real[0].id); return {id: real[0].id, list}; }
    return {id: null, list};
  }

  // ---------------------------------------------------------------- Dialogues, toasts, problèmes
  function toast(message) {
    document.querySelectorAll('.toast').forEach(t => t.remove());
    const t = h('div', {class: 'toast', role: 'status', text: message}); document.body.append(t);
    setTimeout(() => t.remove(), 4200);
  }
  function confirmDialog({title, body, confirm = 'Confirmer', cancel = 'Annuler', danger = false, typed = null}) {
    return new Promise(resolve => {
      const input = typed ? h('input', {class: 'input', type: 'text', id: 'typed', autocomplete: 'off', 'aria-describedby': 'typed-help'}) : null;
      const ok = h('button', {type: 'button', class: `btn ${danger ? 'btn-danger' : 'btn-primary'}`, text: confirm, disabled: typed ? true : null});
      const dlg = h('dialog', {class: 'dlg', 'aria-labelledby': 'dlg-title'},
        h('h2', {id: 'dlg-title', text: title}), ...[].concat(body).map(b => typeof b === 'string' ? h('p', {text: b}) : b),
        typed ? h('div', {class: 'field', style: 'margin-top:16px'}, h('label', {for: 'typed', text: `Pour confirmer, écris « ${typed} »`}), input, h('p', {class: 'hint', id: 'typed-help', text: 'Cette action est définitive.'})) : null,
        h('div', {class: 'actions'}, h('button', {type: 'button', class: 'btn btn-quiet', text: cancel, onclick: () => close(false)}), ok));
      function close(v) { dlg.close(); dlg.remove(); resolve(v); }
      ok.addEventListener('click', () => close(true));
      if (input) input.addEventListener('input', () => { ok.disabled = input.value.trim() !== typed; });
      dlg.addEventListener('cancel', e => { e.preventDefault(); close(false); });
      document.body.append(dlg); dlg.showModal();
      (input || dlg.querySelector('.btn-quiet')).focus();
    });
  }
  function problem(container, error, retry) {
    container.replaceChildren(h('div', {class: 'problem', role: 'alert'},
      h('h2', {text: error.kind === 'network' ? 'DÉCLIC ne répond pas' : 'Action impossible'}),
      h('p', {text: error.message}),
      retry ? h('button', {type: 'button', class: 'btn btn-primary', onclick: retry, text: 'Réessayer'}) : null));
  }
  const skeleton = () => h('div', {class: 'skeleton', role: 'status', 'aria-label': 'Chargement'}, h('i'), h('i'), h('i'));

  // ---------------------------------------------------------------- Thème (posé par theme.js avant le premier rendu)
  const THEMES = [['system', 'Système', 'auto'], ['light', 'Clair', 'sun'], ['dark', 'Sombre', 'moon']];
  function themeChoice() {
    const T = root.DSTheme;
    if (!T) return null;
    return h('div', {class: 'theme-choice', role: 'group', 'aria-label': 'Apparence'},
      THEMES.map(([value, label, ic]) => h('button', {type: 'button', 'data-theme-value': value, 'aria-pressed': String(T.pref() === value), onclick: () => T.set(value)}, icon(ic), label)));
  }
  function syncThemeControls() {
    const T = root.DSTheme;
    for (const b of document.querySelectorAll('[data-theme-value]')) b.setAttribute('aria-pressed', String(b.getAttribute('data-theme-value') === T.pref()));
    const quick = document.getElementById('theme-btn');
    if (!quick) return;
    const dark = T.current() === 'dark', label = dark ? 'Passer au thème clair' : 'Passer au thème sombre';
    quick.replaceChildren(icon(dark ? 'sun' : 'moon'));
    quick.setAttribute('aria-label', label);
    quick.setAttribute('title', label);
  }
  if (root.DSTheme) root.DSTheme.subscribe(syncThemeControls);

  // ---------------------------------------------------------------- Coque : barre, navigation, profil
  const NAV = [['today', 'Aujourd’hui', '/web/aujourdhui.html', 'today'], ['practice', 'Pratiquer', '/web/pratiquer.html', 'practice'], ['skills', 'Compétences', '/web/competences.html', 'skills'],
    ['progress', 'Progression', '/web/progression.html', 'progress'], ['score', 'Partition', '/web/partition.html', 'staff'], ['history', 'Historique', '/web/historique.html', 'history']];
  let main = null, cfg = null, menuOpen = null;

  function buildBar(page, immersive) {
    const nav = h('nav', {class: 'main-nav', 'aria-label': 'Navigation principale'},
      NAV.map(([key, label, href, ic]) => h('a', {href, 'aria-current': key === page ? 'page' : null}, icon(ic), label)));
    const profileBtn = h('button', {type: 'button', class: 'profile-btn', id: 'profile-btn', 'aria-haspopup': 'dialog', 'aria-expanded': 'false', 'aria-label': 'Profil et paramètres', onclick: toggleMenu},
      h('span', {class: 'avatar', id: 'avatar', text: '?'}), h('span', {class: 'pname', id: 'pname', text: 'Profil'}), icon('down'));
    const bar = h('header', {class: 'app-bar'}, h('div', {class: 'app-bar-in', style: 'position:relative'},
      h('a', {class: 'wordmark', href: '/web/aujourdhui.html', 'aria-label': 'DÉCLIC, aujourd’hui'}, DS.wordmark ? DS.wordmark() : 'DÉCLIC'),
      immersive ? null : nav,
      h('div', {class: 'bar-end', style: 'position:relative'}, immersive ? null : h('a', {class: 'lab-link', href: '/web/labo.html'}, icon('lab'), 'Laboratoire'),
        root.DSTheme ? h('button', {type: 'button', class: 'icon-btn', id: 'theme-btn', onclick: () => root.DSTheme.set(root.DSTheme.current() === 'dark' ? 'light' : 'dark')}) : null, profileBtn)));
    const bottom = h('nav', {class: 'bottom-nav', 'aria-label': 'Navigation principale (mobile)'},
      NAV.map(([key, label, href, ic]) => h('a', {href, 'aria-current': key === page ? 'page' : null}, icon(ic), label)));
    return {bar, bottom};
  }
  function updateProfileButton() {
    const cur = state.list.find(l => l.id === state.id);
    const name = cur ? cur.name : null;
    const av = document.getElementById('avatar'), pn = document.getElementById('pname');
    if (av) av.textContent = name ? name.trim().charAt(0).toUpperCase() : '?';
    if (pn) pn.textContent = name || 'Choisir un profil';
    const btn = document.getElementById('profile-btn');
    if (btn) btn.setAttribute('aria-label', name ? `Profil actif : ${name}. Changer de profil, paramètres` : 'Aucun profil actif. Choisir ou créer un profil');
  }
  function closeMenu(returnFocus = true) {
    if (!menuOpen) return;
    menuOpen.pop.remove(); menuOpen.back.remove(); document.removeEventListener('keydown', menuOpen.onKey);
    const btn = document.getElementById('profile-btn'); btn.setAttribute('aria-expanded', 'false'); if (returnFocus) btn.focus();
    menuOpen = null;
  }
  function toggleMenu() { if (menuOpen) return closeMenu(); openMenu(); }
  function openMenu() {
    const btn = document.getElementById('profile-btn'); btn.setAttribute('aria-expanded', 'true');
    const cur = state.list.find(l => l.id === state.id);
    const real = state.list.filter(l => !isTest(l)), tests = state.list.filter(isTest);
    const item = l => h('button', {type: 'button', class: 'menu-item', 'aria-current': String(l.id === state.id), onclick: () => { closeMenu(false); switchProfile(l.id); }},
      h('span', {class: 'avatar', text: l.name.trim().charAt(0).toUpperCase()}), h('span', {}, l.name, h('small', {text: activity(l)})));
    const pop = h('div', {class: 'popover', role: 'dialog', 'aria-label': 'Profil et paramètres'},
      cur ? h('div', {}, h('h3', {text: 'Profil actif'}), item(cur)) : h('p', {class: 'hint', style: 'padding:12px'}, 'Aucun profil actif pour l’instant.'),
      real.filter(l => l.id !== state.id).length ? h('div', {}, h('h3', {text: 'Changer de profil'}), real.filter(l => l.id !== state.id).map(item)) : null,
      tests.length ? h('details', {class: 'more', style: 'padding:0 12px'}, h('summary', {text: `Profils de test (${tests.length})`}),
        h('div', {class: 'more-body'}, h('p', {class: 'hint', text: 'Classés ainsi d’après leur nom. Ils ne sont pas supprimés.'}), tests.map(item))) : null,
      h('div', {class: 'menu-sep'}),
      h('button', {type: 'button', class: 'menu-item', onclick: () => { closeMenu(false); newProfileDialog(); }}, icon('plus'), 'Créer un profil'),
      h('a', {class: 'menu-item', href: '/web/profil.html'}, icon('user'), h('span', {}, 'Paramètres et données', h('small', {text: 'Exporter, supprimer ce profil'}))),
      h('a', {class: 'menu-item', href: '/web/labo.html'}, icon('lab'), h('span', {}, 'Laboratoire scientifique', h('small', {text: 'Modèles, expériences, résultats'}))),
      root.DSTheme ? h('div', {}, h('h3', {text: 'Apparence'}), themeChoice()) : null);
    const back = h('div', {class: 'backdrop', onclick: () => closeMenu()});
    const onKey = e => {
      if (e.key === 'Escape') { e.preventDefault(); closeMenu(); }
      else if (e.key === 'Tab') { // piège de focus simple
        const f = [...pop.querySelectorAll('button, a[href], summary')].filter(x => !x.closest('details:not([open])') || x.tagName === 'SUMMARY');
        if (!f.length) return; const first = f[0], last = f[f.length - 1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); } else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    };
    document.addEventListener('keydown', onKey);
    document.body.append(back); btn.parentElement.append(pop);
    menuOpen = {pop, back, onKey};
    (pop.querySelector('.menu-item') || pop).focus();
  }

  function newProfileDialog() {
    const input = h('input', {class: 'input', type: 'text', id: 'np-name', maxlength: '40', autocomplete: 'nickname', required: true});
    const error = h('p', {class: 'form-error', role: 'alert'});
    const dlg = h('dialog', {class: 'dlg', 'aria-labelledby': 'np-title'},
      h('form', {method: 'dialog', onsubmit: async e => {
        e.preventDefault();
        const name = input.value.trim();
        if (!name) { error.textContent = 'Indique un prénom ou un pseudonyme.'; input.focus(); return; }
        try { const created = await api.createLearner(name); dlg.close(); dlg.remove(); await activate(created.id, true); toast(`Profil « ${name} » créé.`); }
        catch (err) { error.textContent = err.message; }
      }},
        h('h2', {id: 'np-title', text: 'Créer un profil'}),
        h('div', {class: 'field'}, h('label', {for: 'np-name', text: 'Ton prénom ou un pseudonyme'}), input,
          h('p', {class: 'hint', text: 'Pas de compte ni de mot de passe : le profil reste sur cet ordinateur. Il sépare tes résultats de ceux des autres personnes qui l’utilisent ; ce n’est pas une protection par authentification.'})),
        error,
        h('div', {class: 'actions'}, h('button', {type: 'button', class: 'btn btn-quiet', text: 'Annuler', onclick: () => { dlg.close(); dlg.remove(); }}), h('button', {type: 'submit', class: 'btn btn-primary', text: 'Créer et commencer'}))));
    document.body.append(dlg); dlg.showModal(); input.focus();
  }

  // Changement de profil : l'écran est vidé AVANT toute requête, les requêtes en lecture en cours sont annulées,
  // et chaque réponse tardive est ignorée (compteur de génération).
  async function activate(id, isNew) {
    store.set(id);
    for (const c of inflight) c.abort('stale');
    state.gen++;
    if (isNew && cfg && cfg.page !== 'today') { location.assign('/web/aujourdhui.html'); return; }
    await run();
  }
  async function switchProfile(id) {
    if (id === state.id) return;
    await activate(id, false);
    const cur = state.list.find(l => l.id === id);
    toast(`Profil actif : ${cur ? cur.name : '…'}`);
  }

  function noProfileView(list) {
    const real = list.filter(l => !isTest(l)), tests = list.filter(isTest);
    return h('div', {class: 'page page-narrow'}, h('section', {class: 'stack'},
      h('h1', {text: list.length ? 'Choisis ton profil' : 'Crée ton profil'}),
      h('p', {text: 'Ton profil garde tes réponses, tes niveaux et tes séances pour suivre ta progression d’un jour à l’autre.'}),
      real.length ? h('div', {class: 'panel divide'}, real.map(l => h('div', {class: 'row'}, h('div', {class: 'row-main'}, h('h3', {text: l.name}), h('p', {text: activity(l)})),
        h('button', {type: 'button', class: 'btn btn-primary', text: 'Ouvrir', onclick: () => activate(l.id, false)})))) : null,
      h('div', {}, h('button', {type: 'button', class: 'btn btn-secondary', onclick: newProfileDialog}, icon('plus'), 'Créer un profil')),
      tests.length ? h('details', {class: 'more'}, h('summary', {text: `Profils de test (${tests.length})`}), h('div', {class: 'more-body'}, tests.map(l => h('button', {type: 'button', class: 'btn btn-quiet', text: l.name, onclick: () => activate(l.id, false)})))) : null));
  }

  // ---------------------------------------------------------------- Cycle de page
  async function run() {
    const gen = ++state.gen;
    closeMenu(false);
    main.replaceChildren(skeleton());               // jamais d'anciennes données sous un nouveau contexte
    try {
      const {id, list} = await resolveProfile();
      if (gen !== state.gen) return;
      state.id = id; state.list = list; updateProfileButton();
      const ctx = {id, list, gen, stale: () => gen !== state.gen, learner: id ? list.find(l => l.id === id) : null};
      if (!id && cfg.needsProfile) { main.replaceChildren(noProfileView(list)); return; }
      const out = await cfg.load(ctx);
      if (ctx.stale()) return;
      main.replaceChildren(...[].concat(out).filter(Boolean));
      document.title = `${cfg.title} · DÉCLIC`;
      if (cfg.afterRender) cfg.afterRender(ctx);
    } catch (e) {
      if (e.kind === 'stale' || gen !== state.gen) return;
      problem(main, e, run);
    }
    DS.booted = true;
  }

  function boot(config) {
    cfg = config;
    document.body.dataset.page = cfg.page;
    if (cfg.immersive) document.body.classList.add('is-session');
    const {bar, bottom} = buildBar(cfg.page, cfg.immersive);
    main = h('main', {id: 'main', tabindex: '-1', class: cfg.wide ? '' : ''});
    document.body.prepend(h('a', {class: 'skip', href: '#main', text: 'Aller au contenu'}), bar);
    document.body.append(main);
    if (cfg.footer !== false) document.body.append(h('footer', {class: 'foot'}, h('div', {class: 'foot-in'},
      h('p', {text: 'DÉCLIC · apprendre la musique à l’oreille, sans instrument.'}),
      h('nav', {class: 'cluster', 'aria-label': 'Liens utiles'}, h('a', {href: '/web/guide.html', text: 'Guide'}), h('a', {href: '/web/labo.html', text: 'Laboratoire scientifique'})))));
    document.body.append(bottom);
    if (root.DSTheme) syncThemeControls();
    // Autre onglet : le profil actif a changé → on recharge sous la bonne identité (jamais de mélange).
    window.addEventListener('storage', e => {
      if (e.key !== KEY) return;
      if (cfg.immersive) { if (cfg.onForeignProfile) cfg.onForeignProfile(); return; }
      for (const c of inflight) c.abort('stale');
      run();
    });
    run();
  }

  // Modalités réellement transmises à MultimodalGRU pour une estimation (rapport du serveur, jamais déduit ici).
  function modalityChips(m) {
    if (!m) return null;
    const item = (label, ok, title) => h('li', {class: `mm-chip${ok ? ' is-on' : ''}`, title: title || ''}, h('span', {'aria-hidden': 'true', text: ok ? '●' : '○'}), ` ${label}`,
      h('span', {class: 'sr-only', text: ok ? ' : utilisé' : ' : indisponible'}));
    const c = m.coordination || {}, s = m.score || {};
    // Infobulles en langage courant : les raisons techniques du serveur sont reformulées, pas inventées.
    const coordWhy = r => /aucune analyse/i.test(r || '') ? 'Pas encore d’analyse de ta coordination'
      : /plage/i.test(r || '') ? 'Ta dernière analyse de coordination sort du cadre habituel : elle n’est pas prise en compte' : 'Indisponible';
    const days = Math.round(Number(c.age_days) || 0);
    return h('ul', {class: 'mm-chips', 'aria-label': 'Ce que l’estimation prend en compte'},
      item('Historique', true, `Tes ${m.history} réponses précédentes`), item('Temps', !!m.time, 'Le temps écoulé entre tes réponses'),
      item('Stimulus', !!s.available, s.available ? 'Le son de cette question' : 'Indisponible : question pas encore tirée'),
      item('Coordination', !!c.available, c.available ? `Ta dernière analyse de coordination (${days < 1 ? 'aujourd’hui' : `il y a ${days} j`})` : coordWhy(c.reason)));
  }
  DS.modalityChips = modalityChips;
  Object.assign(DS, {plain, h, svg, svgText, icon, api, call, ApiError, fmt: {num, pct, ago, date, dateShort, dateTime, KIND, STATUS, plural}, SKILL, GLYPH, TITLES, titleOf, MASTERY_LABEL,
    reasonFr, tu, minutes, store, isTest, boot, reload: () => run(), activate, toast, confirmDialog, problem, skeleton, newProfileDialog,
    state, noProfileView, resolveProfile, updateProfileButton, themeChoice});
})(window);
