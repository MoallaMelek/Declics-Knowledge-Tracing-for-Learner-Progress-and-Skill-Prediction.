'use strict';
/* Séance : espace immersif et concentré. Écran de départ → questions (interaction adaptée à chaque exercice)
   → correction pédagogique → bilan. Les mécanismes de timing, de correction et de mesure sont ceux de
   learn/audio.js, learn/widgets.js et du serveur : rien n'est modifié ici, seulement la présentation.
   Les prévisions O08 restent enregistrées par le serveur avant chaque réponse ; ici elles ne sont plus
   annoncées dans le retour pédagogique : un détail facultatif, fermé par défaut, les rappelle. */
(function (DS) {
  const {h, api, fmt, icon, titleOf, reasonFr, SKILL} = DS;
  const L = window.Learn;                       // learn/audio.js + learn/widgets.js (inchangés)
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
    if (exercise && level) {
      title = `${titleOf(exercise)}, niveau ${level}`;
      lead = 'Un exercice choisi pour toi. Il compte dans ta progression comme les autres séances.';
      label = 'Commencer cet exercice'; body = {kind: 'ciblee', exercise, level};
    } else if (active && !forceNew) {
      title = 'Ta séance t’attend';
      lead = `${active.progress.answered} question${active.progress.answered > 1 ? 's' : ''} sur ${active.progress.total} déjà faite${active.progress.answered > 1 ? 's' : ''}. Tu reprends à la question où tu t’étais arrêté ; tes réponses sont conservées.`;
      label = `Reprendre la séance (${active.progress.answered} / ${active.progress.total})`; body = {kind: 'auto'};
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
    return h('div', {class: 'page-narrow stack'},
      h('h1', {text: title}), h('p', {class: 'feedback-text', text: lead}),
      interrupts ? h('p', {class: 'notice', role: 'status'}, h('strong', {text: 'À savoir : '}), `tu as une séance en cours (${active.progress.answered} / ${active.progress.total}). La commencer remplace l’ancienne.`) : null,
      h('div', {class: 'cluster'}, h('button', {type: 'button', class: 'btn btn-primary btn-big', 'data-autofocus': true, onclick: go}, icon('play'), label),
        interrupts ? h('button', {type: 'button', class: 'btn btn-secondary', onclick: () => begin({kind: 'auto'})}, 'Reprendre ma séance plutôt') : null,
        h('a', {class: 'btn btn-quiet', href: HOME, text: 'Plus tard'})),
      h('ul', {class: 'stack fine', style: 'margin-top:24px'},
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
  function bar(progress, corrected) {
    const answered = progress.answered;
    const ticks = Array.from({length: progress.total}, (_, i) => h('span', {class: `tick ${i < answered ? 'is-done' : (!corrected && i === answered) ? 'is-now' : ''}`}));
    return h('div', {class: 'session-bar'}, h('div', {class: 'session-bar-in'},
      h('button', {type: 'button', class: 'btn btn-quiet', onclick: leave, 'aria-label': 'Quitter : la séance est mise en pause'}, icon('close'), 'Quitter'),
      h('div', {class: 'ticks', role: 'progressbar', 'aria-valuemin': 0, 'aria-valuemax': progress.total, 'aria-valuenow': answered, 'aria-label': 'Avancement de la séance'}, ticks),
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

  // ------------------------------------------------------------------ une question
  function itemScreen(item, progress) {
    const s = item.served, ex = item.exercise;
    const started = performance.now();
    let stimulusEnd = null, replays = 0, busy = false, onInvalid = null;
    const message = h('p', {class: 'form-error', role: 'alert'});
    const body = h('div', {class: 'stage-body'});
    const prompt = h('h1', {class: 'prompt', id: 'q', text: DS.tu(s.prompt)});
    const stage = h('article', {class: 'stage enter', 'aria-labelledby': 'q'},
      h('p', {class: 'stage-skill', text: `${SKILL[item.skill] || item.skill} · ${item.title} · niveau ${item.level}`}), prompt, body, message, helpBlock(item, s));
    show([bar(progress, false), stage], true);

    let heard = false;
    async function listen(auto) {
      if (!s.audio.length) return;
      // Sans geste préalable sur cette page, le navigateur refuse de jouer le son tout seul : on laisse alors le bouton « Écouter ».
      if (auto) { try { if (L.audio.context().state !== 'running') return; } catch (e) { return; } }
      if (!auto && heard) { if (replays >= s.replays) return; replays++; }
      heard = true;
      const btn = body.querySelector('.player');
      if (btn) { btn.disabled = true; btn.classList.add('is-playing'); }
      try { const p = L.audio.play(s.audio); await p.done; } catch (e) { message.textContent = e.message; }
      stimulusEnd = performance.now();
      if (btn) { btn.classList.remove('is-playing'); setPlayer(btn); }
    }
    const left = () => s.replays - replays;
    function setPlayer(btn) {
      const none = s.replays != null && heard && left() <= 0;
      btn.disabled = none;
      btn.querySelector('.pl').textContent = none ? 'Plus de réécoute' : heard ? `Réécouter${s.replays ? ` (${left()})` : ''}` : 'Écouter';
    }
    function player() {
      return h('button', {type: 'button', class: 'player', onclick: () => listen(false)}, h('span', {class: 'pb'}, icon('play')),
        h('span', {class: 'pl', text: 'Écouter'}), h('span', {class: 'bars', 'aria-hidden': 'true'}, h('i'), h('i'), h('i')));
    }
    async function submit(response) {
      if (busy) return; busy = true; message.textContent = '';
      const response_ms = Math.round(performance.now() - (stimulusEnd || started));
      try {
        const r = await api.answer(item.id, {response, response_ms, replays});
        feedbackScreen(item, r);
      } catch (e) {
        busy = false;
        if (e.status === 422) { message.textContent = DS.tu(e.message); if (onInvalid) onInvalid(); }
        else if (e.status === 409) fail(e, () => location.reload());
        else fail(e, () => submit(response));
      }
    }
    const bindKeys = (fn) => { document.addEventListener('keydown', fn); cleanup.push(() => document.removeEventListener('keydown', fn)); };

    if (item.response_type === 'choice') {
      body.append(...(s.audio.length ? [player()] : []), h('div', {class: 'options', role: 'group', 'aria-label': 'Réponses possibles'},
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
      body.append(h('div', {class: 'cluster'}, player(), h('span', {class: 'fine', text: `${s.keyboard.length} notes · la première est marquée en doré sur le clavier`})), box, h('div', {}, validate));
      requestAnimationFrame(() => { const st = box.querySelector('.is-start'); if (st) st.scrollIntoView({inline: 'center', block: 'nearest'}); });
      listen(true);
    } else if (item.response_type === 'tap' && ex === 'pulsation') {
      const pad = h('div', {class: 'tap-box'});
      const tp = L.widgets.tapper(pad, {label: 'Touche ici, ou barre d’espace'}); cleanup.push(tp.destroy);
      const go = h('button', {type: 'button', class: 'btn btn-primary btn-big', text: 'Démarrer', 'data-autofocus': true});
      const state = h('p', {class: 'tap-state', 'aria-live': 'polite', text: `${s.tap.sync} clics : tape avec eux, puis continue seul ${s.tap.cont} fois jusqu’au son aigu de fin.`});
      async function run() {
        go.disabled = true; message.textContent = '';
        const played = L.audio.play(s.audio, {extra: [{t: s.tap.end_signal, d: 0.35, midi: 88, v: 0.6}]});
        tp.start(played.startPerf);
        state.textContent = 'Tape avec les clics…';
        setTimeout(() => { state.textContent = 'Continue seul, au même tempo…'; }, s.tap.sync * s.tap.ioi * 1000 + 150);
        await played.done;
        tp.stop(); stimulusEnd = performance.now();
        state.textContent = 'Fin. Correction…';
        submit({taps: tp.taps()});
      }
      onInvalid = () => { go.disabled = false; go.textContent = 'Recommencer'; state.textContent = 'Recommence quand tu es prêt.'; };
      go.addEventListener('click', run);
      body.append(state, pad, h('div', {}, go));
    } else if (item.response_type === 'tap') {
      const pad = h('div', {class: 'tap-box'});
      const tp = L.widgets.tapper(pad, {label: 'Touche ici, ou barre d’espace'}); cleanup.push(tp.destroy);
      const mine = h('button', {type: 'button', class: 'btn btn-primary', text: 'À moi de taper', disabled: true});
      const validate = h('button', {type: 'button', class: 'btn btn-primary btn-big', text: 'Valider mon rythme', disabled: true});
      const state = h('p', {class: 'tap-state', 'aria-live': 'polite', text: `Écoute le décompte (4 clics) puis le rythme (${s.tap.expected} sons).`});
      mine.addEventListener('click', () => { tp.start(performance.now()); mine.disabled = true; validate.disabled = false; state.textContent = 'Tape le rythme, puis valide (Entrée).'; });
      validate.addEventListener('click', () => { tp.stop(); submit({taps: tp.taps()}); });
      bindKeys(e => { if (e.key === 'Enter' && !validate.disabled) { e.preventDefault(); validate.click(); } });
      onInvalid = () => { tp.stop(); mine.disabled = false; validate.disabled = true; state.textContent = 'Réécoute si besoin, puis recommence.'; };
      listen(true).then(() => { mine.disabled = false; });
      body.append(state, h('div', {class: 'cluster'}, player(), mine), pad, h('div', {}, validate));
    }
  }

  // ------------------------------------------------------------------ correction
  function feedbackScreen(item, r) {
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
    const next = h('button', {type: 'button', class: 'btn btn-primary btn-big', 'data-autofocus': true, onclick: () => done ? summaryScreen(session.id) : nextItem()},
      done ? 'Voir le bilan' : 'Question suivante', icon('next'));
    const metrics = [];
    if (res.details.cents != null) metrics.push(`écart joué : ${fmt.num(res.details.cents)} cents`);
    if (res.details.max_error_beats != null) metrics.push(`écart maximal ${res.details.max_error_beats} temps (tolérance ${res.details.tolerance_beats})`);
    const p = res.prediction;
    const detail = p && p.status === 'ok' ? h('details', {class: 'more'}, h('summary', {text: 'Détail technique'}), h('div', {class: 'more-body'},
      h('p', {class: 'fine', text: `Avant ta réponse, le modèle de référence O08 (une formule transparente, pas un réseau de neurones) avait estimé ${fmt.pct(p.p)} de chances de réussite, contre ${fmt.pct(p.baseline)} pour ton taux de réussite simple. Résultat : ${ok ? 'réussi' : 'non réussi'}. C’est une estimation enregistrée pour la recherche, pas un jugement sur toi.`}))) : null;
    show([bar(r.progress, true), h('article', {class: `stage feedback enter ${ok ? 'is-ok' : 'is-ko'}`},
      h('p', {class: 'stage-skill', text: `${item.title} · niveau ${item.level}`}),
      h('div', {class: 'verdict'}, h('span', {class: 'verdict-mark'}, icon(ok ? 'check' : 'replay')), h('h1', {role: 'status', text: ok ? 'Juste !' : 'Pas encore'})),
      h('p', {class: 'feedback-text', style: 'margin-top:16px', text: DS.tu(res.feedback)}),
      metrics.length ? h('p', {class: 'fine', style: 'margin-top:8px', text: metrics.join(' · ')}) : null,
      extra.length ? h('div', {class: 'cluster', style: 'margin-top:20px'}, extra) : null,
      h('div', {class: 'next'}, next), h('div', {style: 'margin-top:24px'}, detail))], true);
    const onKey = e => { if (e.key === 'Enter' && document.activeElement?.tagName !== 'BUTTON' && document.activeElement?.tagName !== 'SUMMARY') next.click(); };
    document.addEventListener('keydown', onKey); cleanup.push(() => document.removeEventListener('keydown', onKey));
  }

  // Une mesure ne donne aucune correction pendant son déroulement (le résultat est dans le bilan).
  function measureScreen(item, r) {
    const done = r.progress.answered >= r.progress.total;
    const next = h('button', {type: 'button', class: 'btn btn-primary btn-big', 'data-autofocus': true, onclick: () => done ? summaryScreen(session.id) : nextItem()}, done ? 'Voir le bilan' : 'Question suivante', icon('next'));
    show([bar(r.progress, true), h('article', {class: 'stage enter'}, h('p', {class: 'stage-skill', text: item.title}), h('h1', {role: 'status', class: 'prompt', text: 'Réponse enregistrée'}),
      h('p', {class: 'feedback-text', style: 'margin-top:16px', text: 'C’est une mesure : pas de correction pendant qu’elle se déroule, pour ne pas l’influencer. L’écart s’adapte à tes réponses et ton seuil apparaît dans le bilan.'}), h('div', {class: 'next', style: 'margin-top:24px'}, next))], true);
  }

  // ------------------------------------------------------------------ bilan
  async function summaryScreen(sid, ctx) {
    let s;
    try { s = await api.summary(sid); } catch (e) { return fail(e, () => summaryScreen(sid, ctx)); }
    if (ctx && ctx.stale()) return;
    learner = await api.learner(learner.id).catch(() => learner);
    const ended = s.session.status === 'terminee';
    const scored = s.predictions.filter(p => p.status === 'ok');
    const abstained = s.predictions.filter(p => p.status === 'abstained').length;
    const t = s.pitch_threshold;
    const plan = s.next_plan || [];
    const blocks = s.blocks.filter(b => b.answered);
    const rate = s.answered ? s.correct / s.answered : null;
    const headline = !s.answered ? 'Aucune réponse dans cette séance' : `${s.correct} réponse${s.correct > 1 ? 's' : ''} juste${s.correct > 1 ? 's' : ''} sur ${s.answered}`;
    const sub = !s.answered ? 'Rien n’a été enregistré : aucune question n’a reçu de réponse.' : s.unanswered_served ? `${fmt.plural(s.unanswered_served, 'question affichée est restée', 'questions affichées sont restées')} sans réponse : elle${s.unanswered_served > 1 ? 's' : ''} ne compte${s.unanswered_served > 1 ? 'nt' : ''} pas comme des erreurs.` :
      ended ? 'Toutes tes réponses sont enregistrées dans ta progression.' : 'Cette séance n’est pas terminée.';
    show([h('div', {class: 'page-narrow stack'},
      h('div', {}, h('p', {class: 'stage-skill', text: `${fmt.KIND[s.session.kind]} ${fmt.STATUS[s.session.status] || ''} · ${fmt.dateTime(s.session.created_at)}`}), h('h1', {text: headline}), h('p', {class: 'feedback-text', style: 'margin-top:12px', text: sub})),
      // 1-2 : activité terminée et résultat observé, par exercice
      blocks.length ? h('section', {'aria-labelledby': 'b-work'}, h('h2', {id: 'b-work', text: 'Ce que tu as travaillé'}),
        h('ul', {class: 'divide', style: 'margin-top:12px'}, blocks.map(b => h('li', {class: 'row'}, h('div', {class: 'row-main'}, h('h3', {text: `${b.title} · niveau ${b.level}`}),
          h('p', {text: `${b.correct} juste${b.correct > 1 ? 's' : ''} sur ${b.answered}${b.answered < b.planned ? ` (${b.planned} prévues)` : ''}`})),
          h('div', {style: 'width:120px', role: 'img', 'aria-label': `${b.correct} sur ${b.answered}`}, h('div', {class: 'meter'}, h('i', {style: `width:${(b.correct / b.answered * 100).toFixed(0)}%`}))))))) : null,
      // 4 : corrections / difficultés importantes
      s.errors.length ? h('section', {'aria-labelledby': 'b-err'}, h('h2', {id: 'b-err', text: 'À surveiller'}),
        h('ul', {class: 'stack', style: 'margin-top:12px'}, s.errors.slice(0, 4).map(e => h('li', {text: `${e.title} : ${DS.tu(e.error)} (${e.count} fois dans cette séance).`})))) : null,
      // 5 : progression constatée (documentée uniquement)
      s.newly_mastered.length || t ? h('section', {'aria-labelledby': 'b-prog'}, h('h2', {id: 'b-prog', text: 'Ce qui avance'}),
        s.newly_mastered.length ? h('ul', {class: 'stack', style: 'margin-top:12px'}, s.newly_mastered.map(m => h('li', {}, h('span', {class: 'tag tag-strong', text: 'niveau acquis'}), ` ${m.title}, niveau ${m.level}`))) : null,
        t ? h('p', {style: 'margin-top:12px', text: t.threshold_cents ? `Ton seuil de hauteur est estimé à environ ${fmt.num(t.threshold_cents)} cents (100 cents = un demi-ton)${t.reliability.startsWith('indicatif') ? ', de façon indicative : moins de 4 changements de sens' : ''}.` : `Pas d’estimation fiable de ton seuil cette fois : ${DS.tu(t.reliability)}.`}) : null) : null,
      // 6 : prochaine activité recommandée
      plan.length ? h('section', {'aria-labelledby': 'b-next'}, h('h2', {id: 'b-next', text: 'La suite que je te propose'}),
        h('ul', {class: 'stack', style: 'margin-top:12px'}, plan.slice(0, 3).map(b => h('li', {}, h('strong', {text: `${titleOf(b.exercise)}, niveau ${b.level}`}), ` : ${reasonFr(b)}`)))) : null,
      // 7 : retour au dashboard
      h('div', {class: 'cluster'}, h('a', {class: 'btn btn-primary btn-big', href: HOME, 'data-autofocus': true}, 'Retour à Aujourd’hui'),
        h('button', {type: 'button', class: 'btn btn-secondary', onclick: () => { params.delete('bilan'); begin({kind: 'seance'}); }}, 'Faire une autre séance'),
        h('a', {class: 'btn btn-quiet', href: '/web/historique.html', text: 'Historique'})),
      // détails techniques, à la demande
      scored.length || abstained ? h('details', {class: 'more'}, h('summary', {text: 'Détails techniques de la séance'}), h('div', {class: 'more-body'},
        h('p', {class: 'fine', text: scored.length
          ? `${fmt.plural(scored.length, 'estimation enregistrée', 'estimations enregistrées')} avant tes réponses par le modèle de référence O08 (une formule transparente, pas un réseau de neurones) : ${fmt.pct(scored.reduce((a, p) => a + p.p, 0) / scored.length)} de réussite estimée en moyenne, ${fmt.pct(scored.filter(p => p.outcome).length / scored.length)} observée.`
          : 'Aucune estimation pour cette séance.'}),
        abstained ? h('p', {class: 'fine', text: `${fmt.plural(abstained, 'question sans estimation', 'questions sans estimation')} : le modèle s’abstient tant qu’une compétence a moins de 5 réponses, plutôt que d’inventer un chiffre.`}) : null,
        h('a', {href: '/web/parcours.html#o08', text: 'Voir le détail dans le laboratoire (calibration, comparaison avec un taux simple)'}))) : null)], false);
  }
})(window.DS);
