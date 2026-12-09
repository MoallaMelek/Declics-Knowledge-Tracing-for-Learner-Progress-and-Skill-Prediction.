'use strict';
// Laboratoire : trois lectures indépendantes de l'API. Chacune a son chargement, son erreur et sa reprise ;
// une panne n'efface jamais les autres blocs. Aucune valeur n'est calculée hors des moyennes déjà publiées.
(function () {
  const $ = id => document.getElementById(id);
  const nf = d => new Intl.NumberFormat('fr-FR', {minimumFractionDigits: d, maximumFractionDigits: d});
  const num = (v, d = 4) => v === null || v === undefined || !isFinite(v) ? '—' : nf(d).format(v);
  const SOURCES = {
    singpad: {name: 'Chant · SingPAD', target: 'Réussite des notes du prochain groupe d’enregistrements, par concept source'},
    yousician: {name: 'Ukulélé · Yousician', target: 'Score agrégé du prochain jour actif (continu, pas une probabilité)'},
    amme: {name: 'Clavier · AMME', target: 'Score de similarité mélodique du prochain bloc (pas un pourcentage de notes justes)'}
  };
  const METRIC = {log_loss: 'perte logarithmique', mae: 'erreur absolue moyenne'};
  const MODE = {synthetic_fixture: 'Données synthétiques d’intégration (vérifient la mécanique, pas l’apprentissage)', private_research_data: 'Parcours réels du jeu de test (données privées)'};

  function h(tag, attrs, ...children) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'class') n.className = v; else if (k === 'text') n.textContent = v;
      else if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v);
    }
    for (const c of children.flat(Infinity)) if (c !== null && c !== undefined && c !== false) n.append(c instanceof Node ? c : document.createTextNode(String(c)));
    return n;
  }
  const table = (head, rows, caption) => h('div', {class: 'table-scroll'}, h('table', {}, caption ? h('caption', {text: caption}) : null,
    h('thead', {}, h('tr', {}, head.map(x => h('th', {scope: 'col', text: x})))),
    h('tbody', {}, rows.map(r => h('tr', {}, r.map(v => h('td', {}, v === null || v === undefined ? '—' : v)))))));

  async function get(url) {
    const guard = new AbortController(), timer = setTimeout(() => guard.abort(), 15000);
    try {
      const r = await fetch(url, {signal: guard.signal, cache: 'no-store'});
      const body = await r.json().catch(() => null);
      return {ok: r.ok, status: r.status, body};
    } finally { clearTimeout(timer); }
  }
  function failure(target, what, retry, detail) {
    target.replaceChildren(h('div', {class: 'problem'},
      h('h3', {text: what}),
      h('p', {text: detail || 'Le serveur DÉCLIC ne répond pas. Vérifiez qu’il est lancé (Launch.ps1), puis réessayez.'}),
      h('div', {class: 'actions'}, h('button', {type: 'button', class: 'btn btn-primary', text: 'Réessayer', onclick: retry}))));
  }
  // replaceChildren() prints "null" for optional parts; they are dropped instead.
  const put = (target, ...parts) => target.replaceChildren(...parts.flat(Infinity).filter(x => x !== null && x !== undefined && x !== false));
  const loading = (target, text) => target.replaceChildren(h('p', {class: 'loading', text}));

  async function system() {
    const out = $('system'); loading(out, 'Lecture de l’état du serveur…');
    let r; try { r = await get('/api/readiness'); } catch (e) { return failure(out, 'État du système indisponible', system); }
    const d = r.body;
    if (!d || !d.sources) return failure(out, 'État du système indisponible', system, d ? 'Le serveur a répondu sans l’état attendu : vérifiez qu’il s’agit bien du serveur DÉCLIC Phase 8 ou ultérieure.'
      : `Le serveur DÉCLIC ne répond pas correctement (HTTP ${r.status}). Vérifiez qu’il est lancé (Launch.ps1), puis réessayez.`);
    put(out,
      h('p', {class: 'verdict ' + (d.ready ? 'is-ok' : 'is-warn'), text: d.ready ? 'Démonstration prête : modèles valides, données préparées et inférence vérifiées.' : 'Démonstration partielle : au moins une base n’est pas prête. Le Parcours affichera un diagnostic pour celle-ci.'}),
      h('dl', {class: 'kv'},
        h('div', {}, h('dt', {text: 'Données'}), h('dd', {text: MODE[d.data_mode] || d.data_mode || '—'})),
        h('div', {}, h('dt', {text: 'Version'}), h('dd', {text: `${d.application || '—'} ${d.version || ''}`})),
        h('div', {}, h('dt', {text: 'Révision du code'}), h('dd', {}, h('code', {text: d.revision ? d.revision.slice(0, 12) : '—'}), d.branch ? ` · ${d.branch}` : ''))),
      table(['Base', 'Prête', 'Modèle servi', 'Architecture', 'Parcours', 'Génération'], Object.entries(d.sources).map(([k, s]) => [
        (SOURCES[k] || {name: k}).name, s.ready ? 'oui' : `non (${s.reason || 'raison inconnue'})`, h('code', {text: s.model_id || '—'}),
        s.architecture || '—', s.learners === undefined ? '—' : String(s.learners), h('code', {text: s.generation ? s.generation.slice(0, 12) + '…' : '—'})])),
      d.ready ? null : h('p', {class: 'fine', text: d.recovery || ''}));
  }

  // ---------------------------------------------------------------------------------------------
  // Bancs Phase 7 : résumé (niveau 1), comparaison par découpage (niveau 2), tables complètes (niveau 3).
  // Tous les écarts sont des différences entre valeurs publiées dans artifacts/phase7/summary.json.
  // ---------------------------------------------------------------------------------------------
  const X = window.DeclicExplain;
  const ORDER = ['singpad', 'yousician', 'amme'];
  const CONTROL = {boosted_trees: 'arbres boostés', ridge: 'régression ridge', historical_frequency: 'fréquence historique', historical_train_mean: 'moyenne d’entraînement',
    historical_previous: 'dernier résultat', historical_rolling3: 'moyenne des 3 derniers', historical_ewma: 'moyenne exponentielle', logistic: 'régression logistique', pfa: 'PFA'};
  const CONDITION = {gru: 'GRU complet', attention: 'Attention', past_gaps: 'GRU + intervalles passés', unordered: 'Agrégats sans ordre', recent3: '3 derniers groupes seulement', no_concept_embedding: 'Attention sans embeddings de concepts'};
  const STRESS = {intact: 'Historique intact', random_missing_30pct: '30 % de l’historique retiré au hasard', missing_latest2: 'Deux derniers groupes retirés', no_target_concept_history: 'Aucun historique du concept visé'};
  const mkey = metric => metric === 'log_loss' ? 'log_loss' : 'mae';
  const ctl = k => CONTROL[k] || k;
  const cond = k => CONDITION[k] || k;

  function sourceSummary(d, src) {
    const runs = d.comparisons.filter(c => c.source === src), m = d.means[src];
    const wins = runs.filter(c => c.neural_test < c.control_test).length;
    const status = X.benchStatus(m.neural, m.control, wins, runs.length);
    return {src, runs, m, wins, status, metric: runs[0] && runs[0].metric, gap: m.neural - m.control, learners: (d.datasets[src] || {}).learners};
  }
  // Traduction en langage courant de l'écart moyen.
  function plainGap(x) {
    const rel = X.pct(Math.abs(x.status.rel)), who = x.gap < 0 ? 'le réseau' : 'le contrôle';
    if (x.metric === 'mae') return `${who === 'le réseau' ? 'Le réseau' : 'Le contrôle'} se trompe en moyenne de ${X.num(Math.abs(x.gap) * 100, 2)} point de score de moins (sur 100), soit ${rel} d’erreur en moins.`;
    return `${who === 'le réseau' ? 'Le réseau' : 'Le contrôle'} obtient une log-loss ${rel} plus basse (${X.signed(x.gap, 4)} en valeur absolue).`;
  }
  function takeaway(x) {
    const n = x.runs.length, k = x.status.key;
    let t;
    if (k === 'good' || k === 'moderate') t = `Le réseau gagne sur les ${n} découpages. L’écart moyen est ${k === 'good' ? 'net' : 'modeste'} : il améliore réellement les prévisions, mais de peu.`;
    else if (k === 'uncertain') t = `Le réseau ne gagne que sur ${x.wins} découpage${x.wins > 1 ? 's' : ''} sur ${n} et l’écart moyen reste faible : en pratique, les deux approches se valent.`;
    else t = `La méthode simple gagne sur ${n - x.wins} découpage${n - x.wins > 1 ? 's' : ''} sur ${n} : ici, le réseau n’apporte rien de mesurable.`;
    if (x.m.neural_sd && x.m.neural_sd > Math.abs(x.gap)) t += ` La variation du réseau d’un découpage à l’autre (écart-type ${X.num(x.m.neural_sd, 4)}) dépasse l’écart moyen : seule la comparaison découpage par découpage permet de conclure.`;
    if (x.learners && x.learners < 100) t += ` Seulement ${X.int(x.learners)} apprenants : résultat fragile.`;
    return t;
  }

  function briefCard(x) {
    return h('article', {class: 'brief-card'},
      h('header', {}, h('h3', {text: (SOURCES[x.src] || {name: x.src}).name}), X.chip(x.status)),
      h('p', {class: 'brief-big', text: plainGap(x)}),
      h('p', {class: 'brief-nums'}, X.term(mkey(x.metric)), ` · réseau ${X.num(x.m.neural, 4)} contre contrôle ${X.num(x.m.control, 4)} · réseau meilleur sur ${x.wins}/${x.runs.length} découpages`),
      h('p', {class: 'brief-take', text: takeaway(x)}));
  }

  async function temporalBrief() {
    // Résultats statiques du laboratoire temporel (web/temporal/results.json), lus tels quels.
    try {
      const r = await fetch('/web/temporal/results.json', {cache: 'no-store'});
      if (!r.ok) return null;
      const p = await r.json();
      const eff = p.runs.map(run => ({seed: run.seed, e: run.paired.paired_delta_vs_original.temporal, ref: run.paired.log_loss.original}));
      const robust = eff.filter(x => x.e.ci95[1] < 0).length;
      const rels = eff.map(x => x.e.delta / x.ref);
      const status = robust ? {key: 'weak', label: 'Gain robuste sur ' + robust + ' découpage(s)'} : {key: 'uncertain', label: 'Indiscernable de zéro'};
      return h('article', {class: 'brief-card brief-temporal'},
        h('header', {}, h('h3', {text: 'Le temps entre les séances · SingPAD'}), X.chip(status)),
        h('p', {class: 'brief-big', text: `Donner au GRU la durée des pauses change sa log-loss de ${X.signedPct(Math.min(...rels), 2)} à ${X.signedPct(Math.max(...rels), 2)} selon le découpage.`}),
        h('p', {class: 'brief-nums'}, X.term('ci95'), ` · ${robust} intervalle${robust > 1 ? 's' : ''} sur ${eff.length} entièrement sous zéro`),
        h('p', {class: 'brief-take'}, 'Un effet trop petit pour être distingué du hasard du tirage des élèves. ', h('a', {href: '/web/temporal.html', text: 'Voir l’analyse complète du temps'})));
    } catch (e) { return null; }
  }

  function benchRow(x) {
    const metric = mkey(x.metric), digits = metric === 'log_loss' ? 3 : 3;
    const rows = x.runs.map(c => ({label: 'Graine ' + c.seed, a: c.neural_test, b: c.control_test,
      tip: `Graine ${c.seed} · réseau (${cond(c.selected)}) ${X.num(c.neural_test, 5)} · contrôle (${ctl(c.selected_control)}) ${X.num(c.control_test, 5)} · Δ ${X.signed(c.neural_test - c.control_test, 5)} (${X.signedPct((c.neural_test - c.control_test) / c.control_test)})`}));
    rows.push({label: 'Moyenne', a: x.m.neural, b: x.m.control, emphasis: true,
      tip: `Moyenne sur ${x.runs.length} découpages · réseau ${X.num(x.m.neural, 5)} · contrôle ${X.num(x.m.control, 5)} · Δ ${X.signed(x.gap, 5)} (${X.signedPct(x.status.rel)})`});
    return h('li', {class: 'bench-row'},
      h('div', {class: 'bench-name'},
        h('h3', {text: (SOURCES[x.src] || {name: x.src}).name}),
        h('p', {class: 'fine'}, X.term(metric, X.METRICS[metric].name.toLowerCase()), ', ', X.direction(metric)),
        h('p', {class: 'fine', text: (SOURCES[x.src] || {}).target || ''}),
        X.chip(x.status)),
      h('figure', {class: 'figure bench-bars'},
        X.chart(w => X.dumbbell(rows, {width: w, label: `${(SOURCES[x.src] || {name: x.src}).name} : erreur du réseau et du contrôle par découpage`, digits})),
        h('figcaption', {}, 'Axe resserré sur les valeurs pour rendre les écarts visibles ; il ne part pas de zéro.')),
      h('div', {class: 'bench-read'},
        h('p', {class: 'bench-delta'}, h('strong', {text: X.signedPct(x.status.rel)}), ' ', x.gap < 0 ? 'd’erreur pour le réseau' : 'd’erreur en plus pour le réseau'),
        h('p', {class: 'fine', text: `Δ moyen ${X.signed(x.gap, 4)} · réseau meilleur sur ${x.wins}/${x.runs.length}`}),
        h('p', {text: takeaway(x)})));
  }

  // Niveau 3 : ce qui aide le réseau sur SingPAD (variantes d'architecture, moyennes des trois graines).
  function variantsFigure(d) {
    const sp = d.variants.filter(v => v.source === 'singpad');
    const by = {};
    for (const v of sp) (by[v.condition] = by[v.condition] || []).push(v.test);
    const control = d.means.singpad.control;
    const rows = Object.entries(by).map(([k, vals]) => ({k, mean: vals.reduce((a, b) => a + b, 0) / vals.length, n: vals.length})).sort((a, b) => a.mean - b.mean);
    const best = rows[0].mean;
    return h('figure', {class: 'figure'},
      h('p', {class: 'figure-q', text: 'Qu’est-ce qui rend le réseau meilleur sur SingPAD ?'}),
      X.chart(w => X.forest(rows.map(r => ({label: cond(r.k), delta: r.mean - control, emphasis: r.k === 'gru', status: {key: r.mean < control ? 'moderate' : 'bad'},
        tip: `${cond(r.k)} · log-loss moyenne ${X.num(r.mean, 5)} sur ${r.n} graines · ${X.signed(r.mean - control, 4)} par rapport au contrôle (${X.num(control, 4)})`})),
        {label: 'Écart de log-loss de chaque variante par rapport au contrôle moyen', leftNote: '← mieux que le contrôle', rightNote: 'moins bien →', labelW: 250, width: w})),
      h('figcaption', {}, `Chaque point est la log-loss de test moyenne d’une variante (trois graines) moins celle du contrôle sélectionné (${X.num(control, 4)}). Les séquences complètes (GRU, attention) font mieux que les agrégats sans ordre ou les trois derniers groupes. C’est une comparaison de représentations, pas une preuve que l’ordre cause l’apprentissage ; capacités et entrées diffèrent. Pas d’intervalle publié pour ces moyennes. Meilleure variante : ${X.num(best, 4)}.`));
  }

  function deepTables(d) {
    const sel = d.comparisons;
    const parts = [
      h('h3', {text: 'Détail par découpage'}),
      table(['Base', 'Graine', 'Mesure', 'Réseau choisi', 'Test réseau', 'Contrôle choisi', 'Test contrôle', 'Δ réseau − contrôle', 'Contrôle appris', 'Test contrôle appris'],
        sel.map(c => [(SOURCES[c.source] || {name: c.source}).name, String(c.seed), METRIC[c.metric] || c.metric, cond(c.selected), num(c.neural_test, 5),
          ctl(c.selected_control || '—'), num(c.control_test, 5), X.signed(c.neural_test - c.control_test, 5), ctl(c.selected_learned_control || '—'), num(c.learned_control_test, 5)]),
        'Sélection sur validation avant lecture du test. Les contrôles servent à la comparaison scientifique ; aucune prévision de l’application ne passe par eux.'),
      h('h3', {text: 'Tous les contrôles candidats'}),
      table(['Base', 'Graine', 'Candidat', 'Validation', 'Test', 'Retenu'],
        sel.flatMap(c => Object.entries(c.control_candidates || {}).map(([k, v]) => [(SOURCES[c.source] || {name: c.source}).name, String(c.seed), ctl(k), num(v.validation, 5), num(v.test, 5), k === c.selected_control ? 'oui (meilleure validation)' : ''])),
        'Le candidat retenu est celui qui a la meilleure validation. Un candidat peut avoir un meilleur test sans être retenu : le choisir après coup serait tricher.'),
      h('h3', {text: 'Variantes d’architecture'}),
      table(['Base', 'Graine', 'Variante', 'Validation', 'Test', 'Paramètres', 'Époques'],
        d.variants.map(v => [(SOURCES[v.source] || {name: v.source}).name, String(v.seed), cond(v.condition), num(v.validation, 5), num(v.test, 5), X.int(v.parameters), String(v.epochs)]))];
    if (Array.isArray(d.calibration) && d.calibration.length) parts.push(
      h('h3', {text: 'Recalibrage par température (SingPAD)'}),
      table(['Graine', 'Variante', 'Température', 'Log-loss brute', 'Log-loss recalibrée', 'ECE brute', 'ECE recalibrée'],
        d.calibration.map(c => [String(c.seed), cond(c.condition), num(c.temperature, 3), num(c.raw_log_loss, 5), num(c.scaled_log_loss, 5), num(c.raw_ece, 4), num(c.scaled_ece, 4)]),
        'Température proche de 1 = probabilités déjà bien calibrées. Ajustée sur la validation ; sur le test, le recalibrage n’aide pas systématiquement.'));
    if (d.stress) {
      const rows = [];
      for (const [src, st] of Object.entries(d.stress)) {
        const intact = st.conditions.intact.metrics, key = intact.log_loss !== undefined ? 'log_loss' : 'mae';
        for (const [k, v] of Object.entries(st.conditions)) rows.push([(SOURCES[src] || {name: src}).name, STRESS[k] || k, METRIC[key], num(v.metrics[key], 5), k === 'intact' ? '—' : X.signedPct((v.metrics[key] - intact[key]) / intact[key])]);
      }
      parts.push(h('h3', {text: 'Robustesse à un historique incomplet'}),
        table(['Base', 'Condition', 'Mesure', 'Valeur', 'Écart relatif à l’historique intact'], rows,
          'Modèle figé ; seul l’historique d’entrée est dégradé, les cibles ne changent pas. Une dégradation artificielle ne reproduit pas les vraies causes de données manquantes.'));
    }
    return parts;
  }

  async function bench() {
    const out = $('bench'), limits = $('limits'), brief = $('brief'); loading(out, 'Chargement des résultats publiés…'); loading(brief, 'Chargement des résultats publiés…');
    let r; try { r = await get('/api/v6/o08/demo/research'); } catch (e) { failure(limits, 'Limites publiées indisponibles', bench); failure(brief, 'Résumé indisponible', bench); return failure(out, 'Bancs d’essai indisponibles', bench); }
    const d = r.body;
    if (!r.ok || !d || !Array.isArray(d.comparisons)) { failure(limits, 'Limites publiées indisponibles', bench); failure(brief, 'Résumé indisponible', bench, 'Les résultats Phase 7 ne sont pas lisibles sur ce serveur (artefacts manquants ?).'); return failure(out, 'Bancs d’essai indisponibles', bench, 'Les résultats Phase 7 ne sont pas lisibles sur ce serveur (artefacts manquants ?).'); }
    const sources = [...ORDER.filter(s => d.means && d.means[s]), ...Object.keys(d.means || {}).filter(s => !ORDER.includes(s))];
    const xs = sources.map(src => sourceSummary(d, src));
    const temporal = await temporalBrief();
    put(brief,
      h('div', {class: 'brief-grid'}, xs.map(briefCard), temporal),
      h('div', {class: 'reading-grid'},
        h('div', {class: 'note note-key'}, h('h4', {text: 'À retenir'}), h('p', {text: 'Le Deep Learning n’apporte un gain mesurable que sur SingPAD, la base la plus riche (plus d’un million de notes annotées), et ce gain est modeste. Sur Yousician et AMME, une méthode simple fait aussi bien ou mieux.'})),
        h('div', {class: 'note note-decision'}, h('h4', {text: 'Implication pour DÉCLIC'}), h('p', {text: `Les réseaux restent des modèles de démonstration et de recherche. Promotion dans le registre actif après ces bancs : ${d.promotion === 'none; Phase 6 active models preserved' ? 'aucune, les modèles Phase 6 restent actifs' : d.promotion}.`})),
        h('div', {class: 'note note-caveat'}, h('h4', {text: 'Ce que cela ne prouve pas'}), h('p', {text: 'Aucun bénéfice pédagogique, aucune maîtrise cognitive et aucun transfert au piano. Les trois découpages viennent du même corpus : une nouvelle cohorte reste nécessaire pour confirmer.'}))));
    put(out,
      h('div', {class: 'legend', 'aria-hidden': 'true'}, h('span', {}, h('i', {class: 'key-a'}), 'Réseau choisi sur validation'), h('span', {}, h('i', {class: 'key-b'}), 'Meilleur contrôle choisi sur validation')),
      h('ul', {class: 'bench'}, xs.map(benchRow)),
      h('p', {class: 'fine', text: `${d.scope} ${d.completed_neural_runs} entraînements neuronaux terminés (${d.completed_core_neural_runs} principaux) ; ${d.interrupted_dense_attention_runs_excluded} exécution interrompue exclue.`}),
      h('details', {class: 'deep'}, h('summary', {}, h('span', {class: 'level'}, h('b', {}, '3')), ' Ce qui fait gagner le réseau, et toutes les tables'),
        variantsFigure(d), deepTables(d)));
    put(limits,
      h('ul', {class: 'limit-list'}, (d.limitations || []).map(t => h('li', {text: t}))),
      d.work_status ? h('div', {class: 'status-list'}, h('h3', {text: 'État des travaux'}),
        h('dl', {class: 'kv'}, Object.entries(d.work_status).map(([k, v]) => h('div', {}, h('dt', {text: ({experiments: 'Expériences', skill_states: 'États descriptifs', prospective: 'Collecte prospective', taxonomy: 'Taxonomie', piano: 'Piano'})[k] || k}), h('dd', {text: v}))))) : null);
  }

  // Diagramme de fiabilité : probabilité annoncée (x) contre fréquence observée (y), par tranche publiée.
  function reliability(bins) {
    const W = 300, H = 230, l = 40, r = 10, t = 10, b = 34, x = v => l + (W - l - r) * v, y = v => H - b - (H - t - b) * v;
    const svg = X.s('svg', {class: 'viz reliability', viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'Diagramme de fiabilité : prévisions annoncées contre réussites observées'});
    for (const v of [0, .25, .5, .75, 1]) {
      svg.append(X.s('line', {x1: x(v), x2: x(v), y1: t, y2: H - b, class: 'grid'}), X.s('line', {x1: l, x2: W - r, y1: y(v), y2: y(v), class: 'grid'}));
      svg.append(X.s('text', {x: x(v), y: H - b + 16, class: 'tick', 'text-anchor': 'middle', text: Math.round(v * 100) + ' %'}), X.s('text', {x: l - 6, y: y(v) + 4, class: 'tick', 'text-anchor': 'end', text: Math.round(v * 100)}));
    }
    svg.append(X.s('line', {x1: x(0), y1: y(0), x2: x(1), y2: y(1), class: 'diag'}));
    svg.append(X.s('text', {x: (W + l) / 2, y: H - 4, class: 'axis-note', 'text-anchor': 'middle', text: 'Probabilité annoncée'}));
    const total = bins.reduce((a, c) => a + (c.weight || c.label_weight || 0), 0);
    svg.append(X.s('polyline', {points: bins.map(c => `${x(c.prediction)},${y(c.observed)}`).join(' '), class: 'rel-line'}));
    for (const c of bins) {
      const w = c.weight || c.label_weight || 0, g = X.s('g', {class: 'mark'});
      g.append(X.s('circle', {cx: x(c.prediction), cy: y(c.observed), r: 3 + 6 * Math.sqrt(w / total), class: 'rel-pt'}));
      X.tooltip(g, `Tranche ${Math.round(c.lower * 100)}–${Math.round(c.lower * 100 + 10)} % · annoncé ${X.pct(c.prediction)} · observé ${X.pct(c.observed)} · ${X.int(w)} notes`);
      svg.append(g);
    }
    return svg;
  }

  function calibrationText(bins) {
    const w = c => c.weight || c.label_weight || 0, total = bins.reduce((a, c) => a + w(c), 0);
    const overBins = bins.filter(c => c.prediction - c.observed > 0.02), over = overBins.map(c => `${Math.round(c.lower * 100)}–${Math.round(c.lower * 100 + 10)} %`);
    const share = overBins.reduce((a, c) => a + w(c), 0) / total;
    const worst = Math.max(...bins.map(c => Math.abs(c.prediction - c.observed)));
    return 'Chaque point est une tranche de prévisions (taille = nombre de notes). Sur la diagonale, « 70 % annoncé » se réalise 70 % du temps. ' +
      `Plus grand écart entre annoncé et observé : ${X.num(worst * 100, 1)} points.` + (over.length ? ` Le modèle est un peu optimiste dans les tranches ${over.join(', ')} (${X.pct(share)} des notes).` : '');
  }

  // Traduction du score de test d'un modèle servi.
  function modelReading(m) {
    const t = m.test || {};
    if (t.log_loss !== undefined) {
      const items = [
        ['log_loss', num(t.log_loss), 'Mesure principale. Elle ne se lit qu’en comparaison avec une autre méthode sur les mêmes notes (voir les bancs ci-dessus), jamais par rapport à zéro.'],
        ['auc', num(t.roc_auc, 3), `Face à une note réussie et une note ratée, le modèle place la réussie plus haut ${X.pct(t.roc_auc, 0)} du temps (50 % = hasard).`],
        ['brier', num(t.brier), 'Écart quadratique moyen entre probabilité annoncée et résultat.']];
      // Repère publié (Phase 7, graine 42, mêmes 62 152 cibles) : Brier d'un prédicteur constant au taux moyen.
      if (t.observed_targets === 62152) items[2][2] = 'Repère : annoncer toujours le taux moyen de réussite donnerait 0,1889 sur ces mêmes notes (composante « incertitude » publiée en Phase 7). Le modèle réduit cette erreur d’environ ' + X.pct(1 - t.brier / 0.18885672764939443, 0) + ' : utile, sans être spectaculaire.';
      return items;
    }
    if (t.mae !== undefined) return [['mae', num(t.mae), `En moyenne, la prévision du score du prochain jour s’écarte de ${X.num(t.mae * 100, 1)} points sur 100.`]];
    return [];
  }

  async function models() {
    const out = $('models'); loading(out, 'Chargement du registre…');
    let r; try { r = await get('/api/v5/musical/models'); } catch (e) { return failure(out, 'Registre des modèles indisponible', models); }
    const d = r.body;
    if (!r.ok || !d || !Array.isArray(d.models)) return failure(out, 'Registre des modèles indisponible', models, 'Le registre n’a pas pu être lu sur ce serveur.');
    if (!d.models.length) { out.replaceChildren(h('p', {class: 'empty-state', text: 'Aucun modèle dans le registre de ce serveur.'})); return; }
    put(out, h('ul', {class: 'model-list'}, d.models.map(m => {
      const t = m.test || {}, metric = t.log_loss !== undefined ? ['perte logarithmique', t.log_loss] : ['erreur absolue moyenne', t.mae];
      const bins = t.calibration_bins || t.calibration;
      return h('li', {class: 'model'},
        h('div', {}, h('h3', {text: (SOURCES[m.source] || {name: m.source}).name}), h('p', {class: 'fine'}, h('code', {text: m.id}), ` · ${m.model}`)),
        h('p', {text: (SOURCES[m.source] || {}).target || m.target}),
        h('p', {class: 'model-metric'}, `Score de test (${metric[0]}`, t.observed_targets ? `, ${new Intl.NumberFormat('fr-FR').format(t.observed_targets)} cibles` : '', ') et sa lecture :'),
        h('dl', {class: 'model-read'}, modelReading(m).map(([k, v, text]) => h('div', {}, h('dt', {}, X.term(k), ' ', h('strong', {text: v}), ' ', X.direction(k)), h('dd', {text})))),
        bins && bins.length ? h('details', {class: 'alt'}, h('summary', {text: 'Les probabilités sont-elles honnêtes ? (calibration)'}),
          h('figure', {class: 'figure'}, X.chart(() => reliability(bins), 'reliability-box'), h('figcaption', {text: calibrationText(bins)}))) : null,
        m.citation ? h('p', {class: 'fine', text: m.citation}) : null,
        m.limitations && m.limitations.length ? h('details', {class: 'alt'}, h('summary', {text: 'Limites déclarées (en anglais dans le registre)'}), h('ul', {}, m.limitations.map(x => h('li', {text: x})))) : null);
    })), d.message ? h('p', {class: 'fine', text: d.message}) : null);
  }

  async function integration() {
    const out = $('integration');
    if (!out) return;
    let r;
    try { r = await get('/api/science/overview'); }
    catch (e) { return failure(out, 'État des contributions indisponible', integration); }
    if (!r.ok || !r.body) return failure(out, 'État des contributions indisponible', integration);
    const d = r.body, c = d.coordination, o = d.omr, master = d.master_benchmark;
    const run = h('button', {type: 'button', class: 'btn btn-primary', text: 'Rejouer le contrôle réel de coordination'});
    run.disabled = !c.executable;
    run.addEventListener('click', async () => {
      const result = $('coordination-control'); run.disabled = true;
      loading(result, 'Inférence sur quatre secondes d’audio URMP original…');
      try {
        const response = await fetch('/api/science/coordination/control', {method: 'POST'});
        const v = await response.json();
        if (!response.ok) throw new Error(v.detail || 'Contrôle indisponible');
        put(result, h('h3', {text: 'Décalages réellement calculés, note par note'}),
          h('p', {text: 'Dance, flûte M1, secondes 8 à 12. Une valeur négative signifie une avance, positive un retard. Cet extrait n’est associé à aucun profil Pupitre.'}),
          h('audio', {controls: true, preload: 'none', src: v.audio, 'aria-label': 'Extrait original URMP utilisé pour le contrôle'}),
          table(['Note source', 'Instant attendu (ms)', 'Décalage prédit (ms)'], v.events.map(e => [e.event_id, num(e.expected_ms, 2), num(e.offset_ms, 2)])),
          h('p', {class: 'fine', text: `Écart maximal avec les prédictions originales : ${num(v.max_difference_vs_original_saved_predictions_ms, 3)} ms ; tolérance de contrôle : 1 ms. Ce contrôle ne mesure pas une supériorité scientifique.`}));
      } catch (e) { failure(result, 'Contrôle non terminé', () => run.click(), e.message); }
      finally { run.disabled = !c.executable; }
    });
    put(out, h('ul', {class: 'archive-list'},
      h('li', {}, h('div', {}, h('h3', {text: 'Coordination : contrôle réel disponible'}),
        h('p', {text: c.executable ? `${c.strict_checkpoints} checkpoints compatibles avec le notebook original. Le réseau calcule des décalages temporels par note à partir de l’audio et de la partition.` : c.reason}),
        h('p', {class: 'fine', text: 'Les identifiants M1/M2 sont locaux à un morceau. Les extraits et profils simulés ne constituent pas un historique d’apprenant.'}), run),
        h('span', {class: 'label', text: c.executable ? 'Fonctionnement vérifié' : 'Indisponible'})),
      h('li', {}, h('div', {}, h('h3', {text: 'OMR : conserver la limite vérifiée'}),
        h('p', {text: 'Les sorties optiques testées nécessitent une revue. Une partition symbolique acceptée peut alimenter le connecteur ; un aperçu PDF n’est pas une sortie OMR.'}),
        h('p', {class: 'fine', text: `${(o.tests || []).length} exemples optiques documentés ; aucune transcription optique acceptée automatiquement.`})), h('span', {class: 'label label-warn', text: 'Revue requise'})),
      h('li', {}, h('div', {}, h('h3', {text: 'Prochain modèle DL : raccordement préparé'}),
        h('p', {text: master.selected_dl.length ? master.selected_dl.map(m => `${m.source} : ${m.family}`).join(' ; ') : 'Benchmark Kaggle en attente de résultats revus. Les modèles actuellement servis et les règles des douze exercices restent en place.'}),
        h('p', {class: 'fine', text: 'Sélection sur validation, décision scientifique explicite et contrôle des empreintes. Aucune promotion par le score test ; aucune assimilation d’un domaine musical à un autre.'})), h('span', {class: 'label', text: master.selected_dl.length ? 'Recherche compatible' : 'Aucune promotion automatique'}))),
      h('details', {class: 'alt'}, h('summary', {text: 'Travaux scientifiques conservés'}),
        table(['Domaine', 'Fichiers de résultats conservés', 'Rapports originaux'], d.research_archives.map(a => [a.domain, a.saved_result_files,
          h('span', {}, (a.reports || []).map((r, i) => h('span', {}, i ? ' · ' : '', h('a', {href: r.url, text: r.label}))))])),
        h('p', {class: 'fine', text: 'Résultats synthétiques, multitâches et TabM conservés avec leurs protocoles. Leurs scores ne sont pas regroupés avec ceux des autres tâches ou représentations.'})));
  }

  X.glossary($('glossary'), ['log_loss', 'mae', 'brier', 'auc', 'ece', 'seed']);
  system(); bench(); models(); integration();
})();
