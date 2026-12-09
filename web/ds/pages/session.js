'use strict';
/* Séance : espace immersif et concentré. Écran de départ → questions (interaction adaptée à chaque exercice)
   → correction pédagogique → bilan. Les mécanismes de timing, de correction et de mesure sont ceux de
   learn/audio.js, learn/widgets.js (seules ses formulations tutoient désormais) et du serveur : rien n'est modifié
   ici, seulement la présentation. Validité des mesures : aucun visuel ne dépend du stimulus d'une question, rien ne
   s'anime pendant l'audio, et la barre d'avancement ne dit jamais si une réponse précédente était juste.
   Les prévisions O08 restent enregistrées par le serveur avant chaque réponse ; ici elles ne sont plus
   annoncées dans le retour pédagogique : un détail facultatif, fermé par défaut, les rappelle. */
(function (DS) {
  const {h, api, fmt, icon, titleOf, reasonFr, SKILL} = DS;
  const L = window.Learn;                       // learn/audio.js + learn/widgets.js
  const params = new URLSearchParams(location.search);
  const HOME = '/web/aujourdhui.html';
  let learner = null, session = null, cleanup = [], mainEl = null, itemShown = false;

  DS.boot({page: 'session', title: 'Séance', needsProfile: true, footer: false, load, onForeignProfile: () => {
    cleanupAll();
    show(h('div', {class: 'stage'}, h('div', {class: 'problem', role: 'alert'}, h('h2', {text: 'Le profil actif a changé dans un autre onglet'}),
      h('p', {text: 'Pour ne jamais mélanger les résultats de deux personnes, cette séance est arrêtée ici. Elle reste enregistrée et se reprend depuis Aujourd’hui.'}),
      h('a', {class: 'btn btn-primary', href: HOME, text: 'Retour à Aujourd’hui'}))), false);
  }});

  // ------------------------------------------------------------------ utilitaires d'écran
  function cleanupAll() { cleanup.forEach(f => { try { f(); } catch (e) { /* ignore */ } }); cleanup = []; try { L.audio.stop(); } catch (e) { /* ignore */ } }
  function show(node, immersive) {
    cleanupAll();
    document.body.classList.toggle('is-session', !!immersive);
    itemShown = !!immersive;
    mainEl = document.getElementById('main');
    mainEl.replaceChildren(...[].concat(node).filter(Boolean));
    window.scrollTo({top: 0});
    const focus = mainEl.querySelector('[data-autofocus]') || mainEl.querySelector('h1');
    if (focus) { if (!/^(BUTTON|INPUT|A)$/.test(focus.tagName)) focus.setAttribute('tabindex', '-1'); focus.focus({preventScroll: true}); }
  }
  const fail = (e, retry) => { document.body.classList.remove('is-session'); DS.problem(document.getElementById('main'), e, retry); };

  // ------------------------------------------------------------------ chargement
  async function load(ctx) {
    document.body.classList.remove('is-session');
    learner = await api.learner(ctx.id);
    if (ctx.stale()) return null;
    if (params.get('bilan')) { summaryScreen(params.get('bilan'), ctx); return placeholder(); }
    // « Reprendre » et « Commencer ma séance » du tableau de bord démarrent directement : un seul clic.
    if ((params.get('resume') === '1' && learner.active_session) || (params.get('go') === '1' && !learner.active_session && learner.initial_assessment_done)) {
      begin({kind: 'auto'}); return placeholder();
    }
    return startScreen();
  }
  const placeholder = () => h('div', {class: 'page-narrow'}, DS.skeleton());

  // ------------------------------------------------------------------ départ (compact)
  function startScreen() {
    const exercise = params.get('exercise'), level = Number(params.get('level'));
    const active = learner.active_session;
    const first = !learner.initial_assessment_done;
    const forceNew = params.get('new') === '1';
    let title, lead, label, body;
    // Un lien abîmé ou ancien ne doit pas proposer « Commencer » puis échouer : on le dit tout de suite.
    if ((exercise && !Object.prototype.hasOwnProperty.call(DS.TITLES, exercise)) || (params.has('level') && !(Number.isInteger(level) && level >= 1))) {
      return h('div', {class: 'page-narrow'}, h('div', {class: 'empty'}, h('h1', {text: 'Exercice introuvable'}),
        h('p', {text: 'Ce lien ne correspond à aucun exercice ou niveau de DÉCLIC. Tes résultats ne sont pas touchés.'}),
        h('a', {class: 'btn btn-primary', href: '/web/pratiquer.html', text: 'Voir tous les exercices'})));
    }
    if (exercise && level) {
      title = `${titleOf(exercise)}, niveau ${level}`;
      lead = 'Un exercice choisi pour toi. Il compte dans ta progression comme les autres séances.';
      label = 'Commencer cet exercice'; body = {kind: 'ciblee', exercise, level};
    } else if (active && !forceNew) {
      title = 'Ta séance t’attend';
      lead = `${active.progress.answered} question${active.progress.answered > 1 ? 's' : ''} sur ${active.progress.total} déjà faite${active.progress.answered > 1 ? 's' : ''}. Tu reprends à la question où tu t’étais arrêté ; tes réponses sont conservées.`;
      label = `Reprendre la séance (${active.progress.answered} / ${active.progress.total})`; body = {kind: 'auto'};
    } else if (first) {
      title = 'Ton premier bilan';
      lead = 'Environ 10 minutes, 30 questions courtes pour situer ton oreille, ton rythme et ta lecture. Il n’y a rien à réussir : il sert à choisir tes premiers exercices.';
      label = 'Commencer le bilan'; body = {kind: forceNew && active ? 'evaluation' : 'auto'};
    } else {
      title = 'Prêt pour une séance ?';
      lead = 'Environ 10 minutes, composées d’après tes derniers résultats : ce qui te résiste, ce qui est nouveau, et une révision.';
      label = 'Commencer la séance'; body = {kind: forceNew ? 'seance' : 'auto'};
    }
    const interrupts = active && body.kind !== 'auto';
    const go = async () => {
      if (interrupts) {
        const ok = await DS.confirmDialog({title: 'Interrompre ta séance en cours ?',
          body: [`Ta séance (${active.progress.answered} sur ${active.progress.total}) ne pourra plus être reprise. Les réponses déjà données restent enregistrées et comptent dans ta progression ; les questions non faites ne comptent pas comme des erreurs.`],
          confirm: 'Interrompre et commencer', cancel: 'Garder ma séance', danger: true});
        if (!ok) return;
      }
      begin(body);
    };
    // Visuel : l'emblème de l'exercice choisi, ou les quatre familles quand la séance les mélange.
    const art = exercise && level ? h('div', {class: 'fam-field', 'data-family': DS.family(exercise)}, DS.motif(exercise))
      : h('div', {class: 'welcome-pads is-art', 'aria-hidden': 'true'}, ['hauteur', 'rythme', 'lecture', 'tonalite'].map(k => h('div', {class: 'fam-field', 'data-family': DS.family(k)}, DS.motif(k))));
    return h('div', {class: 'page page-start'},
      h('div', {class: 'start'}, h('div', {class: 'start-body'},
        h('h1', {text: title}), h('p', {class: 'lead', text: lead}),
        interrupts ? h('p', {class: 'notice', role: 'status'}, h('strong', {text: 'À savoir : '}), `tu as une séance en cours (${active.progress.answered} / ${active.progress.total}). La commencer remplace l’ancienne.`) : null,
        h('div', {class: 'cluster'}, h('button', {type: 'button', class: 'btn btn-primary btn-big', 'data-autofocus': true, onclick: go}, icon('play'), label),
          interrupts ? h('button', {type: 'button', class: 'btn btn-secondary', onclick: () => begin({kind: 'auto'})}, 'Reprendre ma séance plutôt') : null,
          h('a', {class: 'btn btn-quiet', href: HOME, text: 'Plus tard'}))), art),
      h('ul', {class: 'tips fine'},
        h('li', {}, h('strong', {text: 'Du son : '}), 'haut-parleurs ou casque, volume moyen. Tu peux réécouter quand l’exercice le permet.'),
        h('li', {}, h('strong', {text: 'Aucun instrument : '}), 'tu réponds en touchant l’écran, avec la souris ou au clavier.'),
        h('li', {}, h('strong', {text: 'Pas de micro : '}), 'seules tes réponses sont enregistrées.'),
        h('li', {}, h('strong', {text: 'Quitter à tout moment : '}), 'le bouton « Quitter » met la séance en pause, tu la reprends depuis Aujourd’hui.')),
      L.audio.available() ? null : h('div', {class: 'problem'}, h('h2', {text: 'Son indisponible'}), h('p', {text: 'Ce navigateur ne peut pas produire de son. Utilise Edge, Chrome ou Firefox récents.'})));
  }

  async function begin(body) {
    try { L.audio.context(); } catch (e) { /* l'écran de question l'expliquera */ }
    try {
      const r = await api.startSession(learner.id, body);
      session = r.session;
      history.replaceState(null, '', location.pathname);
      nextItem();
    } catch (e) { fail(e, () => begin(body)); }
  }

  async function nextItem() {
    try {
      const r = await api.next(session.id);
      if (r.status === 'complete') return summaryScreen(session.id);
      itemScreen(r.item, r.progress);
    } catch (e) { fail(e, nextItem); }
  }

  // ------------------------------------------------------------------ barre de séance
  // Un temps par question (groupés par quatre) : fait / en cours / à venir, sans jamais dire juste ou faux.
  function bar(progress, corrected, item) {
    const answered = progress.answered;
    const states = Array.from({length: progress.total}, (_, i) => i < answered ? 'done' : (!corrected && i === answered) ? 'now' : '');
    const tag = item && item.exercise === 'hauteur-seuil' ? 'Mesure' : session && session.kind === 'evaluation' ? 'Premier bilan' : null;
    return h('div', {class: 'session-bar', 'data-family': item ? DS.family(item.exercise) : null}, h('div', {class: 'session-bar-in'},
      h('button', {type: 'button', class: 'btn btn-quiet', onclick: leave, 'aria-label': 'Quitter : la séance est mise en pause'}, icon('close'), h('span', {text: 'Quitter'})),
      h('div', {class: 'session-progress'},
        DS.beats(states, {label: 'Avancement de la séance', attrs: {role: 'progressbar', 'aria-valuemin': 0, 'aria-valuemax': progress.total, 'aria-valuenow': answered}}),
        item ? h('p', {class: 'session-meta'}, h('i', {'aria-hidden': 'true'}), h('span', {class: 'meta-text', text: `${SKILL[item.skill] || item.skill} · ${item.title} · niveau ${item.level}`}),
          tag ? h('span', {class: 'tag tag-measure', text: tag}) : null) : null),
      h('span', {class: 'session-count', text: `${Math.min(corrected ? answered : answered + 1, progress.total)} / ${progress.total}`})));
  }
  function leave() { location.assign(HOME); }
  async function finishNow() {
    const ok = await DS.confirmDialog({title: 'Terminer la séance maintenant ?', body: ['Les questions auxquelles tu n’as pas répondu ne comptent pas comme des erreurs. Tu verras le bilan de ce que tu as fait.'], confirm: 'Terminer et voir le bilan', cancel: 'Continuer'});
    if (!ok) return;
    try { await api.finish(session.id); summaryScreen(session.id); } catch (e) { fail(e, finishNow); }
  }
  const helpBlock = (item, s) => h('details', {class: 'more stage-help'}, h('summary', {text: 'Aide'}), h('div', {class: 'more-body'},
    h('p', {}, h('strong', {text: 'Pourquoi cet exercice ? '}), DS.tu(reasonFromServed(item, s))),
    h('div', {class: 'cluster'}, h('button', {type: 'button', class: 'btn btn-quiet', onclick: finishNow, text: 'Terminer la séance maintenant'}))));
  const reasonFromServed = (item, s) => reasonFr({exercise: item.exercise, level: item.level, reason: s.block_reason || ''});

  // ------------------------------------------------------------------ estimation avant la réponse (EnhancedGRU)
  /* La chance affichée est celle que le réseau a calculée et enregistrée côté serveur à la création de la question,
     à partir des seules réponses antérieures ; elle est relue telle quelle (même chiffre après un rechargement).
     Jamais pendant le premier bilan ni pendant une mesure : aucun ajout qui puisse influencer ces mesures.
     Le serveur enregistre si elle était visible au moment de répondre (observations exposées / non exposées). */
  const EST_KEY = 'declic.estimates';
  const estimatesOn = () => { try { return localStorage.getItem(EST_KEY) !== 'off'; } catch (e) { return true; } };
  const setEstimates = on => { try { localStorage.setItem(EST_KEY, on ? 'on' : 'off'); } catch (e) { /* préférence non conservée */ } };
  function estimateBox(primary) {
    const b = primary && primary.before;
    if (!b) return {node: null, shown: () => false};
    let on = estimatesOn();
    // Libellés pour l'apprenant : le chiffre et l'état viennent du serveur tels quels ; seuls les noms de modèles et
    // les explications techniques sont reformulés ici (le détail scientifique reste au Laboratoire).
    const title = b.title ? 'Probabilité de réussite' : null;
    const fallback = /repli/i.test(b.title || '');
    const detail = fallback ? 'Estimation simplifiée : l’estimation habituelle n’est pas disponible pour cette question.'
      : /Aucun modèle/i.test(b.detail || '') ? 'Encore quelques réponses avant une première estimation.' : b.detail;
    const box = h('div', {class: 'estimate', 'data-state': b.state, 'aria-live': 'polite'});
    const draw = () => {
      const toggle = h('button', {type: 'button', class: 'estimate-toggle', text: on ? 'Masquer' : 'Afficher l’estimation',
        onclick: () => { on = !on; setEstimates(on); draw(); }});
      box.replaceChildren(...(on ? [
        title ? h('span', {class: 'estimate-title', text: title}) : null,
        h('span', {class: 'estimate-main'}, b.state === 'ok' ? h('strong', {text: b.text}) : h('span', {text: b.text}),
          detail ? h('span', {class: 'estimate-detail', text: ` ${detail}`}) : null),
        primary.source === 'multimodal' ? DS.modalityChips(primary.modalities) : null,
        toggle,
        primary.source === 'multimodal' ? h('span', {class: 'estimate-note', text: 'Estimation expérimentale — les séances restent décidées par les règles pédagogiques.'}) : null]
        : [h('span', {class: 'estimate-main fine', text: 'Estimation masquée.'}), toggle]));
    };
    draw();
    return {node: box, shown: () => on && b.state === 'ok'};
  }

  // ------------------------------------------------------------------ une question
  /* Le déroulé de chaque tâche d'écoute : ce que l'on va entendre, dans l'ordre. Il est fixe pour un exercice donné
     (identique d'une question à l'autre), ne bouge pas pendant l'audio et ne montre ni nombre de notes ni contenu. */
  const FRAME = {'hauteur-comparaison': ['1er son', '2e son'], 'hauteur-seuil': ['1er son', '2e son'], intervalles: ['Une note', 'Une autre'], accords: ['Un accord'],
    melodies: ['Mélodie A', 'Mélodie B'], rythmes: ['Rythme A', 'Rythme B'], degres: ['La tonalité', 'La dernière note'], cadences: ['Une suite d’accords']};
  const frame = ex => FRAME[ex] ? h('ol', {class: 'frame', 'aria-label': 'Ce que tu vas entendre'}, FRAME[ex].map(label => h('li', {text: label}))) : null;
  function itemScreen(item, progress) {
    const s = item.served, ex = item.exercise;
    const started = performance.now();
    let stimulusEnd = null, replays = 0, busy = false, onInvalid = null;
    const message = h('p', {class: 'form-error', role: 'alert'});
    const body = h('div', {class: 'stage-body'});
    const prompt = h('h1', {class: 'prompt', id: 'q', text: DS.tu(s.prompt)});
    // Évaluation initiale et mesure de seuil : aucun ajout pédagogique (ni schéma de la tâche, ni zone de frappe agrandie).
    const assessment = ex === 'hauteur-seuil' || Boolean(session && session.kind === 'evaluation');
    const est = assessment ? {node: null, shown: () => false} : estimateBox(item.primary);
    const stage = h('article', {class: `stage${item.response_type === 'keyboard' ? ' is-wide' : ''}`, 'aria-labelledby': 'q', 'data-family': DS.family(ex), 'data-type': item.response_type},
      est.node, prompt, body, message, helpBlock(item, s));
    if (assessment) stage.setAttribute('data-assessment', '');
    show([bar(progress, false, item), stage], true);

    let heard = false;
    async function listen(auto) {
      if (!s.audio.length) return;
      // Sans geste préalable sur cette page, le navigateur refuse de jouer le son tout seul : on laisse alors le bouton « Écouter ».
      if (auto) { try { if (L.audio.context().state !== 'running') return; } catch (e) { return; } }
      if (!auto && heard) { if (replays >= s.replays) return; replays++; }
      heard = true;
      const btn = body.querySelector('.player');
      // État de lecture franc et immobile (pas d'animation pendant l'audio).
      if (btn) { btn.disabled = true; btn.classList.add('is-playing'); face(btn, 'playing', 'ear', 'Lecture…'); }
      try { const p = L.audio.play(s.audio); await p.done; } catch (e) { message.textContent = e.message; }
      stimulusEnd = performance.now();
      if (btn) { btn.classList.remove('is-playing'); setPlayer(btn); }
    }
    const left = () => s.replays - replays;
    function face(btn, state, ic, text) {
      btn.dataset.state = state;
      btn.querySelector('.pb').replaceChildren(icon(ic));
      btn.querySelector('.pl').textContent = text;
    }
    function setPlayer(btn) {
      const none = s.replays != null && heard && left() <= 0;
      btn.disabled = none;
      face(btn, none ? 'none' : heard ? 'heard' : 'idle', heard && !none ? 'replay' : 'play', none ? 'Plus de réécoute' : heard ? `Réécouter${s.replays ? ` (${left()})` : ''}` : 'Écouter');
    }
    function player(compact) {
      return h('button', {type: 'button', class: `player${compact ? ' is-compact' : ''}`, 'data-state': 'idle', onclick: () => listen(false)}, h('span', {class: 'pb'}, icon('play')),
        h('span', {class: 'pl', text: 'Écouter'}));
    }
    // Les deux temps d'un exercice de frappe : le repère change avec les mêmes événements que la consigne écrite.
    function phases(...labels) {
      const list = h('ol', {class: 'phases', 'aria-hidden': 'true'}, labels.map(l => h('li', {text: l})));
      return {list, at: i => [...list.children].forEach((li, n) => li.classList.toggle('is-on', n === i))};
    }
    async function submit(response) {
      if (busy) return; busy = true; message.textContent = '';
      const response_ms = Math.round(performance.now() - (stimulusEnd || started));
      try {
        const r = await api.answer(item.id, {response, response_ms, replays, estimate_shown: est.shown()});
        feedbackScreen(item, r, response);
      } catch (e) {
        busy = false;
        if (e.status === 422) { message.textContent = DS.tu(e.message); if (onInvalid) onInvalid(); }
        else if (e.status === 409) fail(e, () => location.reload());
        else fail(e, () => submit(response));
      }
    }
    const bindKeys = (fn) => { document.addEventListener('keydown', fn); cleanup.push(() => document.removeEventListener('keydown', fn)); };

    if (item.response_type === 'choice') {
      // Scène d'écoute : le déroulé de la tâche et le bouton d'écoute, identiques d'un essai à l'autre (aucun indice).
      body.append(...(s.audio.length ? [h('div', {class: 'scene'}, assessment ? null : frame(ex), player())] : []), h('div', {class: `options${s.options.length > 4 ? ' is-many' : ''}`, role: 'group', 'aria-label': 'Réponses possibles'},
        s.options.map((o, i) => h('button', {type: 'button', class: 'opt', 'data-value': o.value, onclick: ev => { ev.currentTarget.classList.add('is-picked'); submit({choice: o.value}); }},
          i < 9 ? h('kbd', {text: String(i + 1)}) : null, h('span', {text: DS.tu(o.label)})))));
      bindKeys(e => { const n = Number(e.key); if (n >= 1 && n <= Math.min(9, s.options.length) && !e.repeat) submit({choice: s.options[n - 1].value}); });
      listen(true);
    } else if (item.response_type === 'staff') {
      const box = h('div', {class: 'staff'}); L.widgets.staff(box, s.staff);
      let accidental = 'natural';
      const accs = s.accidentals ? h('div', {class: 'acc-row', role: 'group', 'aria-label': 'Altération, à choisir avant le nom de la note'},
        [['flat', 'bémol'], ['natural', 'sans altération'], ['sharp', 'dièse']].map(([v, label]) => h('button', {type: 'button', class: 'chip', 'aria-pressed': String(v === 'natural'), 'data-acc': v, text: label,
          onclick: () => { accidental = v; accs.querySelectorAll('.chip').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.acc === v))); }}))) : null;
      body.append(...[box, accs, h('div', {class: 'options opts-notes', role: 'group', 'aria-label': 'Nom de la note'},
        s.options.map((o, i) => h('button', {type: 'button', class: 'opt', onclick: () => submit({choice: o.value, accidental})}, h('kbd', {text: String(i + 1)}), h('span', {text: o.label}))))].filter(Boolean));
      bindKeys(e => { const n = Number(e.key); if (n >= 1 && n <= s.options.length && !e.repeat) submit({choice: s.options[n - 1].value, accidental}); });
    } else if (item.response_type === 'keyboard') {
      const box = h('div', {class: 'kb-box'});
      const validate = h('button', {type: 'button', class: 'btn btn-primary btn-big', text: 'Valider ma réponse', disabled: true});
      const kb = L.widgets.keyboard(box, {low: s.keyboard.low, high: s.keyboard.high, start: s.keyboard.start, max: 16, onChange: notes => { validate.disabled = !notes.length; }});
      cleanup.push(kb.destroy);
      validate.addEventListener('click', () => submit({notes: kb.notes()}));
      body.append(h('div', {class: 'listen-row'}, player(true), h('p', {class: 'fine', text: `${s.keyboard.length} notes · la première est marquée en orange sur le clavier`})), box, h('div', {}, validate));
      requestAnimationFrame(() => { const st = box.querySelector('.is-start'); if (st) st.scrollIntoView({inline: 'center', block: 'nearest'}); });
      listen(true);
    } else if (item.response_type === 'tap' && ex === 'pulsation') {
      const pad = h('div', {class: 'tap-box'});
      const tp = L.widgets.tapper(pad, {label: 'Touche ici, ou barre d’espace'}); cleanup.push(tp.destroy);
      const go = h('button', {type: 'button', class: 'btn btn-primary btn-big', text: 'Démarrer', 'data-autofocus': true});
      const state = h('p', {class: 'tap-state', 'aria-live': 'polite', text: `${s.tap.sync} clics : tape avec eux, puis continue seul ${s.tap.cont} fois jusqu’au son aigu de fin.`});
      const phase = phases('Avec les clics', 'Seul');
      async function run() {
        go.disabled = true; message.textContent = '';
        const played = L.audio.play(s.audio, {extra: [{t: s.tap.end_signal, d: 0.35, midi: 88, v: 0.6}]});
        tp.start(played.startPerf);
        state.textContent = 'Tape avec les clics…'; phase.at(0);
        setTimeout(() => { state.textContent = 'Continue seul, au même tempo…'; phase.at(1); }, s.tap.sync * s.tap.ioi * 1000 + 150);
        await played.done;
        tp.stop(); stimulusEnd = performance.now();
        state.textContent = 'Fin. Correction…'; phase.at(-1);
        submit({taps: tp.taps()});
      }
      onInvalid = () => { go.disabled = false; go.textContent = 'Recommencer'; state.textContent = 'Recommence quand tu es prêt.'; phase.at(-1); };
      go.addEventListener('click', run);
      body.append(phase.list, state, pad, h('div', {}, go));
    } else if (item.response_type === 'tap') {
      const pad = h('div', {class: 'tap-box'});
      const tp = L.widgets.tapper(pad, {label: 'Touche ici, ou barre d’espace'}); cleanup.push(tp.destroy);
      const mine = h('button', {type: 'button', class: 'btn btn-primary', text: 'À moi de taper', disabled: true});
      const validate = h('button', {type: 'button', class: 'btn btn-primary btn-big', text: 'Valider mon rythme', disabled: true});
      const state = h('p', {class: 'tap-state', 'aria-live': 'polite', text: `Écoute le décompte (4 clics) puis le rythme (${s.tap.expected} sons).`});
      const phase = phases('Écoute', 'À toi'); phase.at(0);
      mine.addEventListener('click', () => { tp.start(performance.now()); mine.disabled = true; validate.disabled = false; state.textContent = 'Tape le rythme, puis valide (Entrée).'; phase.at(1); });
      validate.addEventListener('click', () => { tp.stop(); submit({taps: tp.taps()}); });
      bindKeys(e => { if (e.key === 'Enter' && !validate.disabled) { e.preventDefault(); validate.click(); } });
      onInvalid = () => { tp.stop(); mine.disabled = false; validate.disabled = true; state.textContent = 'Réécoute si besoin, puis recommence.'; phase.at(0); };
      listen(true).then(() => { mine.disabled = false; });
      body.append(phase.list, state, h('div', {class: 'listen-row'}, player(true), mine), pad, h('div', {}, validate));
    }
  }

  // ------------------------------------------------------------------ correction
  // Le bouton suivant reçoit le focus : une frappe clavier lancée pendant l'exercice (espace de la pulsation, Entrée)
  // ne doit pas l'activer et sauter la correction. Les clics souris restent immédiats.
  function guarded(go) {
    const shown = performance.now();
    return e => { if (e && e.detail === 0 && performance.now() - shown < 900) return; go(); };
  }
  function feedbackScreen(item, r, response) {
    const res = r.result, ok = res.correct;
    if (item.exercise === 'hauteur-seuil') return measureScreen(item, r);
    const extra = [];
    const hear = (label, events) => h('button', {type: 'button', class: 'btn btn-secondary', onclick: () => L.audio.play(events)}, icon('replay'), label);
    if (item.response_type === 'keyboard') {
      extra.push(hear('Écouter la bonne mélodie', res.details.expected.map((m, i) => ({t: i * 0.55, d: 0.5, midi: m}))), hear('Écouter ma réponse', res.details.given.map((m, i) => ({t: i * 0.55, d: 0.5, midi: m}))));
    } else if (item.response_type === 'staff') {
      L.audio.note(res.details.reveal_midi, 0.7);
      extra.push(h('button', {type: 'button', class: 'btn btn-secondary', onclick: () => L.audio.note(res.details.reveal_midi, 0.7)}, icon('replay'), 'Réentendre la note'));
    } else if (item.served.audio.length) extra.push(hear('Réentendre l’exercice', item.served.audio));
    const done = r.progress.answered >= r.progress.total;
    const next = h('button', {type: 'button', class: 'btn btn-primary btn-big', 'data-autofocus': true, onclick: guarded(() => done ? summaryScreen(session.id) : nextItem())},
      done ? 'Voir le bilan' : 'Question suivante', icon('next'));
    const metrics = [];
    if (res.details.cents != null) metrics.push(`écart joué : ${fmt.num(res.details.cents)} cents`);
    if (res.details.max_error_beats != null) metrics.push(`écart maximal ${res.details.max_error_beats} temps (tolérance ${res.details.tolerance_beats})`);
    // Message personnel (moteur local axis7/coaching.py) : il rappelle l'estimation réellement faite avant la réponse,
    // seulement si elle était affichée. Les chiffres et comparaisons scientifiques restent dans Progression.
    const coach = res.coach;
    const coachBlock = coach ? h('div', {class: 'coach'}, h('p', {class: 'coach-text', text: coach.text}),
      coach.context ? h('p', {class: 'coach-context', text: coach.context}) : null) : null;
    const detail = h('p', {class: 'fine'}, h('a', {href: '/web/progression.html#estimations', text: 'Comment ces estimations sont faites et vérifiées'}));
    // Après la réponse seulement : la comparaison note à note (même règle positionnelle que la correction du serveur)
    // ou la portée revue avec son nom. Les illustrations (ds/review.js) sont réservées à l'entraînement : l'évaluation
    // initiale garde le même retour qu'auparavant.
    const illustrated = session && session.kind !== 'evaluation' && DS.review ? DS.review(item, res, response) : null;
    let review = null;
    if (item.response_type === 'keyboard' && res.details.expected) {
      const row = (label, notes, ref) => h('div', {}, h('span', {text: label}), h('ol', {}, notes.map((m, i) => {
        const diff = ref && ref[i] !== m;
        return h('li', {class: diff ? 'is-diff' : null}, L.widgets.noteName(m), diff ? h('span', {class: 'sr-only', text: ' (différente)'}) : null);
      })));
      review = h('div', {class: 'compare'}, row('Attendu', res.details.expected), row('Ta réponse', res.details.given, res.details.expected));
    } else if (item.response_type === 'staff' && item.served.staff) {
      review = h('div', {class: 'staff'}); L.widgets.staff(review, item.served.staff);
    }
    show([bar(r.progress, true, item), h('article', {class: `stage feedback enter ${ok ? 'is-ok' : 'is-ko'}${item.response_type === 'keyboard' ? ' is-wide' : ''}`, 'data-family': DS.family(item.exercise)},
      h('div', {class: 'verdict'}, h('span', {class: 'verdict-mark'}, icon(ok ? 'check' : 'close')), h('h1', {role: 'status', text: ok ? 'Juste !' : 'Pas encore'})),
      coachBlock,
      h('p', {class: 'feedback-text', text: DS.tu(res.feedback)}),
      metrics.length ? h('p', {class: 'fine', style: 'margin-top:8px', text: metrics.join(' · ')}) : null,
      review, illustrated,
      extra.length ? h('div', {class: 'listen-row', style: 'margin-top:20px'}, extra) : null,
      h('div', {class: 'next'}, next), detail ? h('div', {style: 'margin-top:24px'}, detail) : null)], true);
    const onKey = e => { if (e.key === 'Enter' && !e.repeat && document.activeElement?.tagName !== 'BUTTON' && document.activeElement?.tagName !== 'SUMMARY') next.click(); };
    document.addEventListener('keydown', onKey); cleanup.push(() => document.removeEventListener('keydown', onKey));
  }

  // Une mesure ne donne aucune correction pendant son déroulement (le résultat est dans le bilan).
  function measureScreen(item, r) {
    const done = r.progress.answered >= r.progress.total;
    const next = h('button', {type: 'button', class: 'btn btn-primary btn-big', 'data-autofocus': true, onclick: guarded(() => done ? summaryScreen(session.id) : nextItem())}, done ? 'Voir le bilan' : 'Question suivante', icon('next'));
    show([bar(r.progress, true, item), h('article', {class: 'stage enter', 'data-family': DS.family(item.exercise)},
      h('span', {class: 'measure-mark', 'aria-hidden': 'true'}, icon('check')), h('h1', {role: 'status', class: 'prompt', text: 'Réponse enregistrée'}),
      h('p', {class: 'feedback-text', style: 'margin-top:16px', text: 'C’est une mesure : pas de correction pendant qu’elle se déroule, pour ne pas l’influencer. L’écart s’adapte à tes réponses et ton seuil apparaît dans le bilan.'}), h('div', {class: 'next'}, next))], true);
  }

  // ------------------------------------------------------------------ bilan
  async function summaryScreen(sid, ctx) {
    let s;
    try { s = await api.summary(sid); } catch (e) { return fail(e, () => summaryScreen(sid, ctx)); }
    if (ctx && ctx.stale()) return;
    learner = await api.learner(learner.id).catch(() => learner);
    // Réponses une par une (lecture seule) : pour montrer le déroulé et comparer à exercice et niveau égaux.
    const history = await api.timeline(learner.id).then(t => t.attempts).catch(() => []);
    if (ctx && ctx.stale()) return;
    const mine = history.filter(a => a.session === s.session.id);
    const earlier = b => {
      if (!mine.length) return null;
      const before = history.filter(a => a.exercise === b.exercise && a.level === b.level && a.session !== s.session.id && a.at < mine[0].at).slice(-10);
      return before.length >= 4 ? `Avant cette séance, au même niveau : ${before.filter(a => a.correct).length} sur tes ${before.length} dernières réponses.` : 'Pas assez de réponses antérieures à ce niveau pour comparer.';
    };
    const gained = s.newly_mastered;   // le serveur ne lit que les réponses données jusqu’à la fin de la séance
    // La proposition de suite est toujours calculée maintenant : on le dit quand la séance n’est plus la dernière.
    const old = mine.length > 0 && history.some(a => a.session !== s.session.id && a.at > mine[mine.length - 1].at);
    const ofBlock = b => mine.filter(a => a.exercise === b.exercise && a.level === b.level).map(a => a.correct);
    const ended = s.session.status === 'terminee';
    const scored = s.predictions.filter(p => p.status === 'ok');
    const abstained = s.predictions.filter(p => p.status === 'abstained').length;
    const t = s.pitch_threshold;
    const plan = s.next_plan || [];
    const blocks = s.blocks.filter(b => b.answered);
    // Le titre compte les mêmes réponses que les pastilles : les réponses de la mesure de seuil n'ont ni juste ni faux.
    const scoredBlocks = blocks.filter(b => b.exercise !== 'hauteur-seuil');
    const nCorrect = scoredBlocks.reduce((a, b) => a + b.correct, 0), nScored = scoredBlocks.reduce((a, b) => a + b.answered, 0);
    const headline = !s.answered ? 'Aucune réponse dans cette séance' : !nScored ? `${fmt.plural(s.answered, 'réponse', 'réponses')} de mesure`
      : `${nCorrect} réponse${nCorrect > 1 ? 's' : ''} juste${nCorrect > 1 ? 's' : ''} sur ${nScored}`;
    const sub = !s.answered ? 'Rien n’a été enregistré : aucune question n’a reçu de réponse.' : s.unanswered_served ? `${fmt.plural(s.unanswered_served, 'question affichée est restée', 'questions affichées sont restées')} sans réponse, sans compter comme ${s.unanswered_served > 1 ? 'des erreurs' : 'une erreur'}.` :
      ended ? 'Toutes tes réponses sont enregistrées dans ta progression.' : 'Cette séance n’est pas terminée.';
    const kindLine = `${fmt.KIND[s.session.kind]} ${fmt.STATUS[s.session.status] || ''} · ${fmt.dateTime(s.session.created_at)}`;
    show([h('div', {class: 'page-narrow summary'},
      h('div', {class: 'summary-score'}, h('p', {class: 'fine', text: kindLine}), h('h1', {text: headline}),
        mine.some(a => a.exercise !== 'hauteur-seuil') ? h('div', {class: 'summary-strip'}, DS.viz.answerDots(mine.filter(a => a.exercise !== 'hauteur-seuil').map(a => a.correct)), DS.viz.dotsKey(false),
          mine.some(a => a.exercise === 'hauteur-seuil') ? h('p', {class: 'fine', text: 'Sans les réponses de la mesure de seuil.'}) : null) : null, h('p', {text: sub})),
      // 1-2 : activité terminée et résultat observé, par exercice
      blocks.length ? h('section', {class: 'section', 'aria-labelledby': 'b-work'}, h('h2', {id: 'b-work', text: 'Ce que tu as travaillé'}),
        h('ul', {style: 'margin-top:12px'}, blocks.map(b => {
          const measure = b.exercise === 'hauteur-seuil', answers = ofBlock(b);
          return h('li', {class: 'summary-block is-plain', 'data-family': DS.family(b.exercise)}, h('i', {'aria-hidden': 'true'}),
            h('div', {class: 'row-main'}, h('h3', {text: `${b.title} · niveau ${b.level}`}),
              h('p', {text: measure ? `${fmt.plural(b.answered, 'réponse', 'réponses')} de mesure : le résultat est le seuil, plus bas.` : `${b.correct} juste${b.correct > 1 ? 's' : ''} sur ${b.answered}${b.answered < b.planned ? ` (${b.planned} prévues)` : ''}`}),
              !measure && answers.length ? DS.viz.answerDots(answers, {planned: Math.max(b.planned, answers.length)}) : null,
              !measure && s.session.kind !== 'evaluation' && earlier(b) ? h('p', {class: 'fine', text: earlier(b)}) : null));
        }))) : null,
      // 4 : corrections / difficultés importantes
      s.errors.length ? h('section', {class: 'section', 'aria-labelledby': 'b-err'}, h('h2', {id: 'b-err', text: 'À surveiller'}),
        h('ul', {class: 'errbars', style: 'margin-top:12px'}, s.errors.slice(0, 4).map(e => h('li', {'data-family': DS.family(e.exercise)},
          h('span', {class: 'errbar-text'}, h('strong', {text: e.title}), ` : ${DS.tu(e.error)}`),
          h('span', {class: 'errbar', 'aria-hidden': 'true'}, h('i', {style: `width:${e.count / s.errors[0].count * 100}%`})),
          h('span', {class: 'errbar-n', text: `${e.count} fois`}))))) : null,
      // 5 : progression constatée (documentée uniquement)
      gained.length || t ? h('section', {class: 'section', 'aria-labelledby': 'b-prog'}, h('h2', {id: 'b-prog', text: 'Ce qui avance'}),
        gained.length ? h('ul', {class: 'stack', style: 'margin-top:12px'}, gained.map(m => h('li', {}, h('span', {class: 'tag tag-strong', text: 'niveau acquis'}), ` ${m.title}, niveau ${m.level}`))) : null,
        t ? h('p', {style: 'margin-top:12px', text: t.threshold_cents ? `Ton seuil de hauteur est estimé à environ ${fmt.num(t.threshold_cents)} cents (100 cents = un demi-ton)${t.reliability.startsWith('indicatif') ? ', de façon indicative : moins de 4 changements de sens' : ''}.` : `Pas d’estimation fiable de ton seuil cette fois : ${DS.tu(t.reliability)}.`}) : null) : null,
      // 6 : prochaine activité recommandée
      plan.length ? h('section', {class: 'section', 'aria-labelledby': 'b-next'}, h('h2', {id: 'b-next', text: old ? 'À faire aujourd’hui' : 'La suite que je te propose'}),
        old ? h('p', {class: 'fine', text: 'Proposition calculée maintenant, avec tout ton historique. Elle ne fait pas partie de ce bilan.'}) : null,
        h('ul', {style: 'margin-top:12px'}, plan.slice(0, 3).map(b => h('li', {class: 'summary-block is-plain', 'data-family': DS.family(b.exercise)}, h('i', {'aria-hidden': 'true'}),
          h('div', {class: 'row-main'}, h('h3', {text: `${titleOf(b.exercise)}, niveau ${b.level}`}), h('p', {text: reasonFr(b)})))))) : null,
      // 7 : retour au dashboard
      h('div', {class: 'cluster section'}, h('a', {class: 'btn btn-primary btn-big', href: HOME, 'data-autofocus': true}, 'Retour à Aujourd’hui'),
        h('button', {type: 'button', class: 'btn btn-secondary', onclick: () => { params.delete('bilan'); begin({kind: 'seance'}); }}, 'Faire une autre séance'),
        h('a', {class: 'btn btn-quiet', href: '/web/historique.html', text: 'Historique'})),
      // estimations de la séance, à la demande (chiffres du modèle de référence, tels qu'enregistrés par le serveur)
      scored.length || abstained ? h('details', {class: 'more'}, h('summary', {text: 'Tes chances estimées pendant la séance'}), h('div', {class: 'more-body'},
        h('p', {class: 'fine', text: scored.length
          ? `${fmt.plural(scored.length, 'estimation enregistrée', 'estimations enregistrées')} avant tes réponses : ${fmt.pct(scored.reduce((a, p) => a + p.p, 0) / scored.length)} de réussite estimée en moyenne, ${fmt.pct(scored.filter(p => p.outcome).length / scored.length)} de réponses justes.`
          : 'Aucune estimation pour cette séance.'}),
        abstained ? h('p', {class: 'fine', text: `${fmt.plural(abstained, 'question sans estimation', 'questions sans estimation')} : DÉCLIC attend d’avoir au moins 5 de tes réponses sur une compétence avant d’estimer tes chances, plutôt que d’inventer un chiffre.`}) : null,
        h('p', {class: 'fine'}, 'Ces estimations ne changent rien au déroulement de tes séances. ',
          h('a', {href: '/web/progression.html#estimations', text: 'Voir leur évolution dans Progression'}), '.'))) : null)], false);
  }
})(window.DS);
