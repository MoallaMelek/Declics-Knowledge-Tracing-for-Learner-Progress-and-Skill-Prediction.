'use strict';
/* Jouer ensemble. Les pistes séparées d'une même prise (2 à 4 musiciens) et la partition commune sont analysées sur UNE
   horloge commune : même tempo, même origine pour toutes les parties. Le réseau de coordination de la collègue (GraphNet,
   poids vérifiés) mesure chaque piste ; les attaques que la partition écrit au même instant sont ensuite comparées entre
   musiciens (axis7/ensemble_service.py). Tout ce qui est affiché vient de cette analyse ; rien n'est préenregistré. */
(function (DS) {
  const {h, svg, svgText, api, fmt, icon} = DS;
  const NAMES = {violon: 'Violon', alto: 'Alto', violoncelle: 'Violoncelle', contrebasse: 'Contrebasse', flute: 'Flûte', hautbois: 'Hautbois',
    clarinette: 'Clarinette', basson: 'Basson', saxophone: 'Saxophone', trompette: 'Trompette', cor: 'Cor', trombone: 'Trombone', tuba: 'Tuba'};
  const COLORS = ['var(--data-ecoute)', 'var(--data-jeu)', 'var(--data-harmonie)', 'var(--data-rythme)'];
  const signed = v => v == null ? '—' : `${v > 0 ? '+' : v < 0 ? '−' : ''}${fmt.num(Math.abs(v), 0)} ms`;
  const pctTxt = v => v == null ? '—' : `${Math.round(v * 100)} %`;
  const b64 = file => new Promise((resolve, reject) => {
    const r = new FileReader(); r.onload = () => resolve(String(r.result).split(',')[1] || ''); r.onerror = () => reject(r.error); r.readAsDataURL(file);
  });
  const call = (path, opts) => DS.call(path, opts);
  const API = {
    status: () => call('/api/ensemble/status'),
    list: id => call(`/api/ensemble/learners/${encodeURIComponent(id)}/analyses`),
    get: (id, aid) => call(`/api/ensemble/learners/${encodeURIComponent(id)}/analyses/${encodeURIComponent(aid)}`),
    remove: (id, aid) => call(`/api/ensemble/learners/${encodeURIComponent(id)}/analyses/${encodeURIComponent(aid)}`, {method: 'DELETE'}),
    analyse: body => call('/api/ensemble/analyses', {method: 'POST', body, timeout: 600000}),
    demo: () => call('/api/ensemble/demo', {timeout: 60000}),
  };

  let PROFILES = [];
  DS.boot({page: 'score', title: 'Jouer ensemble', needsProfile: true, load});

  async function load(ctx) {
    const [st, past, learners] = await Promise.all([API.status(), API.list(ctx.id), api.learners().catch(() => [])]);
    if (ctx.stale()) return null;
    const profiles = (Array.isArray(learners) ? learners : learners.learners || []);
    PROFILES = profiles;
    const result = h('section', {id: 'resultat', class: 'stack', 'aria-live': 'polite', tabindex: '-1'});
    const list = h('div', {class: 'stack'});
    const state = {items: past.analyses};
    const show = a => {
      result.dataset.id = a.id; result.replaceChildren(...report(a, ctx).filter(Boolean)); result.focus({preventScroll: true});
      result.scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start'});
    };
    const open = async id => { try { show(await API.get(ctx.id, id)); } catch (e) { DS.problem(result, e, () => open(id)); } };
    function drawList() {
      if (!state.items.length) { list.replaceChildren(h('p', {class: 'hint', text: 'Aucune analyse collective pour ce profil pour l’instant.'})); return; }
      list.replaceChildren(h('ul', {class: 'panel divide', style: 'list-style:none'}, state.items.map(a => h('li', {class: 'row'},
        h('div', {class: 'row-main'}, h('h3', {text: `${a.piece} · essai ${a.attempt}`}),
          h('p', {text: `${fmt.dateTime(a.created_at)} · ${a.members.map(m => m.name).join(', ')} · ${a.metrics.common_attacks} attaques communes`})),
        h('div', {class: 'cluster'}, h('button', {type: 'button', class: 'btn btn-secondary', text: 'Voir', 'aria-label': `Voir : ${a.piece}, essai ${a.attempt}`, onclick: () => open(a.id)}),
          h('button', {type: 'button', class: 'btn btn-quiet', text: 'Supprimer', 'aria-label': `Supprimer : ${a.piece}, essai ${a.attempt}`, onclick: async () => {
            const ok = await DS.confirmDialog({title: 'Supprimer cette analyse collective ?', danger: true, confirm: 'Supprimer',
              body: `${a.piece}, essai ${a.attempt}. Les mesures seront effacées ; les séances et niveaux ne changent pas.`});
            if (!ok) return;
            try { await API.remove(ctx.id, a.id); state.items = state.items.filter(x => x.id !== a.id); if (result.dataset.id === a.id) result.replaceChildren(); drawList(); DS.toast('Analyse supprimée.'); }
            catch (e) { DS.toast(e.message); }
          }}))))));
    }
    drawList();
    const wanted = new URLSearchParams(location.search).get('analyse');
    if (wanted && state.items.some(a => a.id === wanted)) open(wanted);
    const available = st.coordination && st.coordination.available;
    return h('div', {class: 'page'},
      h('p', {class: 'fine'}, h('a', {href: '/web/partition.html', text: '← Partition'})),
      h('header', {class: 'page-head'}, h('h1', {text: 'Jouer ensemble'}),
        h('p', {text: 'Importe les différentes parties d’un même morceau pour comprendre comment les musiciens se synchronisent.'})),
      h('p', {class: 'notice', style: 'margin-bottom:24px'}, h('strong', {text: 'Expérimental. '}),
        'Les pistes doivent venir d’une même prise (même départ, même durée) : DÉCLIC les place toutes sur une seule horloge, sans réaligner chaque piste, pour voir à la fois le retard commun sur la partition et les écarts entre musiciens. Cordes frottées, bois et cuivres, une note à la fois.'),
      available ? h('section', {class: 'stack', 'aria-labelledby': 'nouvelle'}, h('h2', {id: 'nouvelle', text: 'Nouvelle analyse'}),
        form(ctx, st, profiles, a => { state.items = [a].concat(state.items); drawList(); show(a); }))
        : h('div', {class: 'empty'}, h('h2', {text: 'Analyse indisponible sur cet ordinateur'}), h('p', {text: 'L’analyse de coordination n’est pas installée sur cet ordinateur. Aucune mesure ne sera inventée.'})),
      result,
      h('section', {class: 'stack', style: 'margin-top:32px', 'aria-labelledby': 'passees'}, h('h2', {id: 'passees', text: 'Tes analyses collectives'}), list),
      method(st));
  }

  // ---------------------------------------------------------------- Formulaire
  function form(ctx, st, profiles, done) {
    const s = {score: null, parts: [], members: [], demo: null};
    const error = h('p', {class: 'form-error', role: 'alert'});
    const status = h('p', {class: 'hint', role: 'status'});
    const field = (id, label, control, hint) => h('div', {class: 'field'}, h('label', {for: id, text: label}), control, hint ? h('p', {class: 'hint', text: hint}) : null);
    const piece = h('input', {class: 'input', id: 'e-piece', maxlength: '80', autocomplete: 'off'});
    const size = h('select', {class: 'input', id: 'e-size', onchange: () => resize(Number(size.value))},
      [2, 3, 4].map(n => h('option', {value: String(n), text: `${n} musiciens (${{2: 'duo', 3: 'trio', 4: 'quatuor'}[n]})`})));
    const scoreInput = h('input', {class: 'input', type: 'file', id: 'e-score', accept: '.musicxml,.xml,.mid,.midi', onchange: async e => {
      const f = e.target.files[0]; if (!f) return; s.demo = null; provenance.hidden = true;
      await loadScore(f.name, await b64(f));
    }});
    const tempo = h('input', {class: 'input', type: 'number', id: 'e-tempo', min: '21', max: '300', step: '0.1', inputmode: 'decimal'});
    const start = h('input', {class: 'input', type: 'number', id: 'e-start', min: '0', max: '60', step: '0.01', value: '0', inputmode: 'decimal'});
    const cards = h('div', {class: 'ens-members'});
    const provenance = h('p', {class: 'notice', hidden: true});
    const confirm = h('input', {type: 'checkbox', id: 'e-confirm'});
    const submit = h('button', {type: 'submit', class: 'btn btn-primary', text: 'Analyser la synchronisation'});

    async function loadScore(name, data) {
      status.textContent = 'Lecture de la partition…'; error.textContent = '';
      try {
        const r = await api.readScore({reference_name: name, reference_b64: data});
        s.score = {name, b64: data}; s.parts = r.parts;
        status.textContent = `Partition lue : ${r.parts.map(p => `${p.id} « ${p.name} » (${fmt.plural(p.notes, 'note', 'notes')})`).join(', ')}.`;
        drawCards();
      } catch (e) { s.score = null; s.parts = []; status.textContent = ''; error.textContent = DS.plain(e.message); drawCards(); }
    }
    function resize(n) {
      while (s.members.length < n) s.members.push({name: '', instrument: '', part: '', audio: null, learner: ''});
      s.members.length = n; drawCards();
    }
    function drawCards() {
      cards.replaceChildren(...s.members.map((m, i) => {
        const id = k => `e-m${i}-${k}`;
        const name = h('input', {class: 'input', id: id('name'), maxlength: '40', value: m.name, oninput: e => { m.name = e.target.value; }});
        const inst = h('select', {class: 'input', id: id('inst'), onchange: e => { m.instrument = e.target.value; }},
          h('option', {value: '', text: 'Choisir'}), st.instruments.map(v => h('option', {value: v, text: NAMES[v] || v, selected: v === m.instrument})));
        const part = h('select', {class: 'input', id: id('part'), disabled: !s.parts.length, onchange: e => { m.part = e.target.value; }},
          h('option', {value: '', text: s.parts.length ? 'Choisir la partie' : 'Charge d’abord la partition'}),
          s.parts.map(p => h('option', {value: p.id, text: `${p.id} · ${p.name} (${p.notes} notes)`, selected: p.id === m.part})));
        const audio = h('input', {class: 'input', type: 'file', id: id('audio'), accept: '.wav,.flac,audio/wav,audio/x-wav,audio/flac', onchange: async e => {
          const f = e.target.files[0]; m.audio = f ? {name: f.name, b64: await b64(f)} : null; if (f && !m.name) { m.name = f.name.replace(/\.[^.]+$/, '').slice(0, 40); name.value = m.name; } }});
        const learner = h('select', {class: 'input', id: id('learner'), onchange: e => { m.learner = e.target.value; }},
          h('option', {value: '', text: 'Aucun (observation générale seulement)'}), profiles.map(p => h('option', {value: p.id, text: p.name, selected: p.id === m.learner})));
        return h('fieldset', {class: 'panel ens-member', style: `--member:${COLORS[i]}`},
          h('legend', {}, h('span', {class: 'ens-dot', 'aria-hidden': 'true'}), `Musicien ${i + 1}`),
          field(id('name'), 'Nom ou identifiant', name), field(id('inst'), 'Instrument', inst), field(id('part'), 'Partie dans la partition', part),
          field(id('audio'), 'Piste audio (WAV ou FLAC)', audio, m.audio ? `Chargée : ${m.audio.name}` : 'Entre 4 et 60 secondes, une seule ligne mélodique.'),
          field(id('learner'), 'Profil Pupitre associé (facultatif)', learner, 'Seul un profil associé reçoit une estimation personnalisée, à partir de son propre historique.'));
      }));
    }
    async function tryExample() {
      error.textContent = ''; status.textContent = 'Chargement de l’exemple…';
      try {
        const d = await API.demo();
        piece.value = d.piece; tempo.value = d.tempo_bpm; start.value = d.start_s; size.value = String(d.members.length);
        s.members = d.members.map(m => ({name: m.name, instrument: m.instrument, part: m.part, audio: {name: m.audio_name, b64: m.audio_b64}, learner: ''}));
        await loadScore(d.reference_name, d.reference_b64);
        s.demo = d; provenance.hidden = false;
        provenance.replaceChildren(h('strong', {text: 'Exemple chargé : '}), 'un trio enregistré par de vrais musiciens (pistes séparées, partition originale).', ' L’analyse sera refaite maintenant ; vérifie les champs puis lance-la.');
      } catch (e) { status.textContent = ''; error.textContent = e.status === 404 ? 'Aucun exemple installé sur cet ordinateur.' : DS.plain(e.message); }
    }
    async function send(e) {
      e.preventDefault(); error.textContent = '';
      try {
        if (!piece.value.trim()) throw new Error('Indique le nom du morceau.');
        if (!s.score) throw new Error('Charge la partition commune.');
        s.members.forEach((m, i) => {
          if (!m.name.trim() || !m.instrument || !m.part || !m.audio) throw new Error(`Musicien ${i + 1} : nom, instrument, partie et piste audio sont nécessaires.`);
        });
        if (!confirm.checked) throw new Error('Confirme que les pistes correspondent au même morceau et à une référence temporelle commune.');
        submit.disabled = true; status.textContent = `Analyse de ${s.members.length} pistes en cours… (environ 10 secondes par piste)`;
        const a = await API.analyse({owner: ctx.id, piece: piece.value.trim(), reference_name: s.score.name, reference_b64: s.score.b64,
          tempo_bpm: tempo.value ? Number(tempo.value) : null, start_s: Number(start.value || 0), confirmed: true,
          members: s.members.map(m => ({name: m.name.trim(), instrument: m.instrument, part: m.part, audio_b64: m.audio.b64, learner: m.learner || null}))});
        status.textContent = 'Analyse terminée.'; done(a);
      } catch (err) { status.textContent = ''; error.textContent = DS.plain(err.message); }
      finally { submit.disabled = false; }
    }
    resize(2);
    return h('form', {class: 'panel stack ens-form', novalidate: true, onsubmit: send},
      st.demo_available ? h('div', {class: 'cluster'}, h('button', {type: 'button', class: 'btn btn-secondary', onclick: tryExample}, icon('play'), 'Essayer avec un exemple'),
        h('span', {class: 'hint', text: 'Un vrai trio enregistré piste par piste, avec sa partition.'})) : null,
      provenance,
      h('fieldset', {class: 'stack'}, h('legend', {text: 'Informations générales'}),
        h('div', {class: 'ens-grid'}, field('e-piece', 'Nom du morceau', piece), field('e-size', 'Nombre de musiciens', size)),
        field('e-score', 'Partition de référence (MusicXML ou MIDI, une partie par musicien)', scoreInput),
        h('div', {class: 'ens-grid'}, field('e-tempo', 'Tempo commun (noires par minute)', tempo, 'Vide : tempo écrit dans la partition.'),
          field('e-start', 'Instant de la première note du morceau (s)', start, 'Référence temporelle commune : la même pour toutes les pistes.'))),
      h('fieldset', {class: 'stack'}, h('legend', {text: 'Membres de l’ensemble'}), cards),
      h('label', {class: 'check'}, confirm, 'Je confirme que les pistes correspondent au même morceau et à une référence temporelle commune.'),
      h('p', {class: 'hint', text: 'DÉCLIC vérifie aussi ce qu’il peut : formats, durées identiques, doublons, parties distinctes, tessiture, alignement de chaque piste.'}),
      error, status, h('div', {}, submit));
  }

  // ---------------------------------------------------------------- Rapport
  function report(a, ctx) {
    const m = a.metrics, members = a.members, keyIdx = Object.fromEntries(members.map((x, i) => [x.key, i]));
    const label = k => members[keyIdx[k]] ? members[keyIdx[k]].name : k;
    const kind = {2: 'Duo', 3: 'Trio', 4: 'Quatuor'}[a.size] || `${a.size} musiciens`;
    const refused = a.report.refused || [];
    const head = h('div', {class: 'panel ens-summary'},
      h('p', {class: 'fine', text: `Analyse collective · ${fmt.dateTime(a.created_at)} · essai ${a.attempt}`}),
      h('h2', {text: 'Bilan de coordination collective'}), h('p', {class: 'lead', text: `${a.piece} · ${kind}`}),
      m.abstention ? h('p', {class: 'notice', text: m.abstention}) : h('div', {class: 'ens-kpis'},
        kpi(`${members.length}/${a.size}`, 'musiciens analysés'),
        kpi(m.coverage != null ? pctTxt(m.coverage) : `${m.common_attacks}`, m.coverage != null ? `des ${m.common_attacks_expected} attaques communes analysées` : 'attaques communes'),
        kpi(`${fmt.num(m.spread_median_ms, 0)} ms`, 'écart typique entre musiciens (étendue médiane)'),
        kpi(signed(m.group_offset_ms), 'décalage commun sur la partition')),
      h('p', {class: 'ens-conclusion', text: DS.plain(a.conclusion.text)}),
      refused.length ? h('p', {class: 'form-error', text: 'Pistes écartées : ' + refused.map(r => `${r.name} (${DS.plain(r.detail)})`).join(' ; ')}) : null);
    if (m.abstention) return [head];
    return [head, attackViewer(a, label), heatmap(a, label), memberCards(a), collectiveBilan(a, ctx), details(a)];
  }
  const kpi = (v, l) => h('div', {class: 'ens-kpi'}, h('strong', {text: v}), h('span', {text: l}));

  // Bloc 2 : une attaque commune à la fois, axe horizontal, ligne verticale = instant attendu
  function attackViewer(a, label) {
    const ev = a.events;
    const widest = ev.reduce((best, e, k) => e.spread_ms > ev[best].spread_ms ? k : best, 0);
    const median = [...ev].map(e => e.spread_ms).sort((x, y) => x - y)[Math.floor(ev.length / 2)];
    let i = ev.reduce((best, e, k) => Math.abs(e.spread_ms - median) < Math.abs(ev[best].spread_ms - median) ? k : best, 0);
    const box = h('div', {class: 'ens-attack'});
    const caption = h('p', {class: 'ens-attack-cap', 'aria-live': 'polite'});
    const W = 640, L = 140, R = 24, rowH = 44, SPAN = 300;
    const x = v => L + (Math.max(-SPAN, Math.min(SPAN, v)) + SPAN) / (2 * SPAN) * (W - L - R);
    function draw() {
      const e = ev[i], keys = Object.keys(e.offsets);
      const H = 40 + keys.length * rowH;
      const s = svg('svg', {viewBox: `0 0 ${W} ${H}`, class: 'ens-attack-svg', role: 'img', 'aria-label': `Attaque ${i + 1} sur ${ev.length}, mesure ${e.measure} : ` + keys.map(k => `${label(k)} ${signed(e.offsets[k])}`).join(', ')});
      [-SPAN, -150, 0, 150, SPAN].forEach(v => {
        s.append(svg('line', {x1: x(v), x2: x(v), y1: 18, y2: H - 6, class: v === 0 ? 'ens-axis-zero' : 'ens-axis'}));
        s.append(svgText(x(v), 12, v === 0 ? 'attendu' : `${v > 0 ? '+' : '−'}${Math.abs(v)}`, {class: 'ens-tick', 'text-anchor': 'middle'}));
      });
      keys.forEach((k, r) => {
        const y = 40 + r * rowH, v = e.offsets[k], color = COLORS[a.members.findIndex(m => m.key === k)] || 'var(--text)';
        s.append(svgText(8, y + 4, label(k), {class: 'ens-row-label'}));
        s.append(svg('line', {x1: x(0), x2: x(v), y1: y, y2: y, stroke: color, 'stroke-width': 3, 'stroke-linecap': 'round'}));
        s.append(svg('circle', {cx: x(v), cy: y, r: 8, fill: color}));
        s.append(svgText(x(v) + (v >= 0 ? 14 : -14), y + 4, signed(v), {class: 'ens-val', 'text-anchor': v >= 0 ? 'start' : 'end'}));
      });
      box.replaceChildren(s);
      caption.textContent = `Attaque ${i + 1} / ${ev.length} · mesure ${e.measure} · à ${fmt.num(e.expected_s, 2)} s · étendue entre musiciens : ${fmt.num(e.spread_ms, 0)} ms`;
      sel.value = String(i);
    }
    const sel = h('select', {class: 'input ens-attack-select', 'aria-label': 'Choisir une attaque commune', onchange: e => { i = Number(e.target.value); draw(); }},
      ev.map((e, k) => h('option', {value: String(k), text: `#${k + 1} · mesure ${e.measure} · ${fmt.num(e.spread_ms, 0)} ms`})));
    const prev = h('button', {type: 'button', class: 'btn btn-secondary', text: '← Précédente', onclick: () => { i = Math.max(0, i - 1); draw(); }});
    const next = h('button', {type: 'button', class: 'btn btn-secondary', text: 'Suivante →', onclick: () => { i = Math.min(ev.length - 1, i + 1); draw(); }});
    draw();
    return h('section', {class: 'panel stack', 'aria-labelledby': 'attaques'}, h('h2', {id: 'attaques', text: 'Attaques communes, une par une'}),
      h('p', {class: 'hint', text: 'Les notes que la partition fait jouer au même instant par plusieurs musiciens. À gauche : en avance ; à droite : en retard. L’attaque affichée au départ est une attaque typique (étendue proche de la médiane). Une très grande étendue isolée peut venir d’une erreur de mesure sur une seule piste.'}),
      caption, box, h('div', {class: 'cluster'}, prev, sel, next, h('button', {type: 'button', class: 'btn btn-quiet', text: 'Aller à la plus éloignée', onclick: () => { i = widest; draw(); }})));
  }

  // Bloc 3 : heatmap musiciens × attaques communes
  function heatmap(a, label) {
    const ev = a.events, members = a.members;
    const cell = v => {
      if (v == null) return h('span', {class: 'ens-cell is-na', title: 'non analysée', text: ''});
      const t = Math.min(1, Math.abs(v) / 200), base = v < 0 ? 'var(--data-ecoute)' : 'var(--data-rythme)';
      return h('span', {class: 'ens-cell', title: signed(v), style: Math.abs(v) <= 20 ? '' : `background:color-mix(in srgb, ${base} ${Math.round(25 + 75 * t)}%, var(--surface))`});
    };
    const grid = h('div', {class: 'ens-heat', role: 'table', 'aria-label': 'Décalage de chaque musicien sur chaque attaque commune', style: `--cols:${ev.length}`},
      h('div', {class: 'ens-heat-row', role: 'row'}, h('span', {class: 'ens-heat-label', role: 'columnheader', text: 'Mesure'}),
        ev.map((e, k) => h('span', {class: 'ens-heat-head', role: 'columnheader', text: k === 0 || ev[k - 1].measure !== e.measure ? e.measure : ''}))),
      members.map(m => h('div', {class: 'ens-heat-row', role: 'row'}, h('span', {class: 'ens-heat-label', role: 'rowheader', text: m.name}),
        ev.map(e => cell(e.offsets[m.key])))));
    return h('section', {class: 'panel stack', 'aria-labelledby': 'carte'}, h('h2', {id: 'carte', text: 'Carte des décalages'}),
      h('div', {class: 'ens-heat-scroll'}, grid),
      h('ul', {class: 'ens-legend', 'aria-label': 'Légende'},
        h('li', {}, h('span', {class: 'ens-cell', style: 'background:var(--data-ecoute)'}), 'en avance'),
        h('li', {}, h('span', {class: 'ens-cell'}), 'à ±20 ms de l’instant attendu'),
        h('li', {}, h('span', {class: 'ens-cell', style: 'background:var(--data-rythme)'}), 'en retard'),
        h('li', {}, h('span', {class: 'ens-cell is-na'}), 'non analysée (jamais comptée comme synchronisée)')));
  }

  // Bloc 4 : une carte par musicien
  function memberCards(a) {
    const ev = a.events;
    return h('section', {class: 'stack', 'aria-labelledby': 'membres'}, h('h2', {id: 'membres', text: 'Chaque musicien'}),
      h('div', {class: 'ens-cards'}, a.members.map((m, i) => {
        const s = m.summary, rel = m.relative || {};
        const common = ev.filter(e => m.key in e.offsets).length;
        const byMeasure = {};
        m.notes.forEach(n => { (byMeasure[n.measure] = byMeasure[n.measure] || []).push(Math.abs(n.offset_ms)); });
        const hard = Object.entries(byMeasure).filter(([, v]) => v.length >= 2 && v.sort((x, y) => x - y)[Math.floor(v.length / 2)] > 80).map(([k]) => k).slice(0, 4);
        const tendency = rel.significant ? (rel.median_ms > 0 ? `Joue en général après les autres (${signed(rel.median_ms)}).` : `Joue en général avant les autres (${signed(rel.median_ms)}).`)
          : 'Pas de décalage systématique par rapport aux autres musiciens.';
        return h('article', {class: 'panel ens-card', style: `--member:${COLORS[i]}`},
          h('h3', {}, h('span', {class: 'ens-dot', 'aria-hidden': 'true'}), `${m.name} · ${NAMES[m.instrument] || m.instrument}`),
          h('p', {class: 'fine', text: `Partie ${m.part} · ${fmt.plural(s.notes, 'note analysée', 'notes analysées')} · ${common} attaques communes`}),
          h('div', {class: 'ens-bar', role: 'meter', 'aria-valuemin': 0, 'aria-valuemax': 100, 'aria-valuenow': Math.round(s.within_tolerance * 100), 'aria-label': 'Notes dans la tolérance de 80 ms'},
            h('i', {style: `width:${Math.round(s.within_tolerance * 100)}%`})),
          h('p', {}, h('strong', {text: pctTxt(s.within_tolerance)}), ' des notes à 80 ms ou moins de la partition'),
          h('dl', {class: 'ens-dl'}, h('dt', {text: 'Décalage médian'}), h('dd', {text: signed(s.median_offset_ms)}),
            h('dt', {text: 'Écart moyen (sans signe)'}), h('dd', {text: `${fmt.num(s.mean_absolute_offset_ms, 0)} ms`}),
            h('dt', {text: 'Dispersion'}), h('dd', {text: `${fmt.num(s.dispersion_ms, 0)} ms`})),
          h('p', {text: tendency}),
          hard.length ? h('p', {class: 'fine', text: `Passages les plus éloignés de la partition : mesure${hard.length > 1 ? 's' : ''} ${hard.join(', ')}.`}) : null);
      })));
  }

  // Bloc 5 + O08 : Bilan croisé collectif
  function collectiveBilan(a, ctx) {
    const b = a.report.members;
    return h('section', {class: 'stack', 'aria-labelledby': 'bilan'}, h('h2', {id: 'bilan', text: 'Bilan croisé collectif'}),
      h('p', {class: 'lead', text: 'Des difficultés observées aux exercices personnalisés.'}),
      h('div', {class: 'ens-cards'}, a.members.map((m, i) => {
        const x = b[m.key] || {}, rec = x.recommendation, focus = x.focus || {};
        const mine = m.learner && m.learner === ctx.id;
        const neural = rec && rec.multimodal;
        return h('article', {class: 'panel ens-card', style: `--member:${COLORS[i]}`},
          h('h3', {}, h('span', {class: 'ens-dot', 'aria-hidden': 'true'}), m.name),
          h('p', {}, h('strong', {text: 'Difficulté observée : '}), focus.label || '—', focus.explanation ? ` (${DS.plain(focus.explanation)})` : ''),
          h('p', {}, h('strong', {text: 'Historique pédagogique : '}), x.profile ? (x.history_note || `${x.history_answers} réponses dans Pupitre.`) : 'aucun profil associé.'),
          rec ? h('p', {}, h('strong', {text: 'Exercice recommandé : '}), `${rec.title}${rec.level ? ` — niveau ${rec.level}` : ''}`) : h('p', {class: 'hint', text: 'Pas de recommandation : rien de net à travailler sur cette prise.'}),
          rec && x.profile ? h('p', {class: 'ens-estimate'}, h('span', {text: 'Probabilité de réussite : '}),
            neural && neural.status === 'ok' ? h('strong', {text: pctTxt(neural.p)}) : h('span', {text: 'pas d’estimation pour l’instant'}),
            h('span', {class: 'estimate-tag', text: 'expérimental'})) : null,
          rec && x.profile && neural && neural.status === 'ok' ? h('p', {class: 'fine', text: `Sans sa piste de cette prise : ${pctTxt(neural.without_this_analysis)}. Seule la piste de ce musicien est prise en compte, avec son propre historique.`}) : null,
          rec && x.profile && neural && neural.status === 'ok' ? DS.modalityChips(neural.modalities) : null,
          rec && !x.profile ? h('p', {class: 'hint', text: DS.plain(rec.explanation)}) : null,
          rec && rec.why ? h('p', {class: 'fine', text: rec.why}) : null,
          rec ? (mine || !m.learner ? h('a', {class: 'btn btn-primary', href: rec.href, text: 'Travailler cette compétence'})
            : h('p', {class: 'hint', text: `À ouvrir depuis le profil « ${(PROFILES.find(p => p.id === m.learner) || {}).name || m.name} » : l’exercice compterait sinon pour le profil actif.`})) : null);
      })));
  }

  function details(a) {
    return h('details', {class: 'more'}, h('summary', {text: 'Comment c’est calculé, et ce que cela ne prouve pas'}), h('div', {class: 'more-body stack'},
      h('p', {class: 'fine', text: `Tous les musiciens sont placés sur la même horloge : la première note du morceau à ${a.reference.start_s} s, au même tempo (${a.reference.tempo_bpm ?? 'celui de la partition'}) ; partition ${a.reference.name}.`}),
      h('ul', {class: 'fine'}, h('li', {text: 'Attaque commune : des notes que la partition fait jouer au même instant par plusieurs musiciens.'}),
        h('li', {text: 'Étendue : l’écart entre le musicien le plus en avance et le plus en retard sur une attaque.'}),
        h('li', {text: 'Écart entre deux musiciens : la différence de leurs décalages sur une même attaque.'})),
      h('p', {class: 'fine', text: 'Expérimental : sur des enregistrements de musiciens, l’analyse retrouve chaque note à environ 25 ms près en moyenne. Le bilan collectif est un calcul direct sur ces mesures ; il n’a pas encore été vérifié sur des ensembles d’élèves.'}),
      h('p', {class: 'fine', text: 'Les passages « instables » sont les moins fiables : une erreur de mesure sur une seule piste suffit à creuser l’écart d’une attaque. Musiciens synchronisés deux à deux sur cette prise : ' +
        (a.metrics.team_criterion_pairs || []).map(p => `${p.pair.split('|').map(k => (a.members.find(m => m.key === k) || {}).name || k).join(' / ')} : ${p.synchronised ? 'oui' : 'non'} (écart des médianes ${fmt.num(p.median_gap_ms, 0)} ms)`).join(' ; ') + '.'}),
      h('p', {class: 'fine', text: a.report.effect})));
  }

  function method(st) {
    return h('details', {class: 'more', style: 'margin-top:32px'}, h('summary', {text: 'Ce que vaut cette analyse'}), h('div', {class: 'more-body'},
      h('p', {class: 'fine', text: 'Expérimental : sur des enregistrements de musiciens, l’analyse retrouve chaque note à environ 25 ms près en moyenne. Le bilan collectif est un calcul direct sur ces mesures ; il n’a pas encore été vérifié sur des ensembles d’élèves.'}),
      h('p', {class: 'fine', text: 'Pas de chant, de piano ou de guitare polyphoniques, pas d’orchestre sur une seule piste, pas de séparation automatique des sources, pas de vidéo : l’analyse ne connaît que des pistes séparées de cordes, bois et cuivres.'})));
  }
})(window.DS);
