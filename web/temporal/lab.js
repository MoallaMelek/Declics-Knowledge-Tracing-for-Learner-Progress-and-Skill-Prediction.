'use strict';
// Temporal Intelligence Lab. Toutes les valeurs viennent de /web/temporal/results.json.
// Les phrases d'interprétation sont calculées à partir de ces valeurs : si les résultats changent,
// le texte change avec eux. Aucun nombre n'est inventé ni lissé.

function renderTemporal(payload) {
  const X = window.DeclicExplain, {h, num, signed, pct, signedPct, int, chip} = X;
  const $ = id => document.getElementById(id);
  const labels = {original: 'EnhancedGRU original', temporal: 'Time-Aware EnhancedGRU', query_gap_only: 'Pause de reprise seule', past_gaps: 'Dernière pause historique (phase 7)', no_items: 'Sans embeddings exercice', no_counts: 'Sans cumuls', dkt: 'GRU standard (DKT)', classical: 'Contrôle classique', attention: 'Attention causale', temporal_attention: 'Attention causale temporelle', decay: 'GRU temporel à décroissance', without_frequency: 'Temporel sans fréquence récente', without_skill_age: 'Temporel sans ancienneté par compétence'};
  const role = {temporal: 'ajoute le temps', query_gap_only: 'ajoute le temps', past_gaps: 'ajoute le temps', no_items: 'retire une entrée', no_counts: 'retire une entrée', dkt: 'modèle plus simple', classical: 'méthode sans réseau'};
  // Quatre décimales suffisent sauf près de zéro : une borne de 0,00002 ne doit pas s'afficher « 0,0000 ».
  const digits = (...v) => v.some(x => x !== 0 && Math.abs(x) < 5e-4) ? 5 : 4;
  const sd = v => signed(v, digits(v));
  const ci = x => x?.length ? '[' + x.map(v => signed(v, digits(...x))).join(' ; ') + ']' : '—';
  // Durées lisibles : « 3 min » plutôt que « 0,05 h ».
  const elapsed = d => { const dec = v => Math.abs(v - Math.round(v)) < 0.05 || v >= 10 ? 0 : 1; return d < 1 / 24 ? num(d * 1440, 0) + ' min' : d < 1 ? num(d * 24, dec(d * 24)) + ' h' : num(d, dec(d)) + ' j'; };
  const color = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const note = (cls, title, ...body) => h('div', {class: 'note ' + cls}, h('h4', {text: title}), h('p', {}, ...body));
  function rows(id, entries) {
    const table = $(id).tBodies[0]; table.replaceChildren();
    for (const entry of entries) {
      const tr = table.insertRow(); if (entry.focus) tr.className = 'focus';
      const th = document.createElement('th'); th.scope = 'row'; th.textContent = entry.cells[0]; tr.append(th);
      entry.cells.slice(1).forEach((value, i) => {
        const td = tr.insertCell(); if (value instanceof Node) td.append(value); else td.textContent = value;
        if (!(value instanceof Node) && !(entry.text || []).includes(i + 1)) td.className = 'num';
        if ((entry.best || []).includes(i + 1)) td.classList.add('best');
      });
    }
  }

  const runs = payload.runs;
  const paired = (r, key) => r.paired.paired_delta_vs_original[key];
  const ref = r => r.paired.log_loss.original;
  const effects = runs.map(r => ({seed: r.seed, e: paired(r, 'temporal'), ref: ref(r)}));
  effects.forEach(x => { x.status = X.pairedStatus(x.e.delta, x.e.ci95, x.ref); });
  const robustGain = effects.filter(x => x.e.ci95[1] < 0).length, robustLoss = effects.filter(x => x.e.ci95[0] > 0).length;
  const gains = effects.filter(x => x.e.delta < 0).length;
  const rels = effects.map(x => x.e.delta / x.ref);

  // ---------- En-tête : verdict ----------
  const verdict = robustGain === effects.length ? {key: 'good', label: 'Gain robuste'} : robustGain ? {key: 'uncertain', label: 'Gain fragile'} : robustLoss ? {key: 'bad', label: 'Dégradation'} : {key: 'uncertain', label: 'Gain non démontré'};
  $('headline').replaceChildren(chip(verdict), h('strong', {class: 'headline-text', text: robustGain === 0 && robustLoss === 0 ? 'Ajouter le temps ne change pas mesurablement la prévision.' : robustGain === effects.length ? 'Le temps améliore la prévision sur chaque découpage.' : 'L’effet du temps dépend du découpage.'}));
  $('overview').textContent = `${gains} découpage${gains > 1 ? 's' : ''} sur ${effects.length} penche${gains > 1 ? 'nt' : ''} vers le modèle temporel, de ${signedPct(Math.min(...rels), 2)} à ${signedPct(Math.max(...rels), 2)} de log-loss. ${robustGain} intervalle${robustGain > 1 ? 's' : ''} à 95 % sur ${effects.length} entièrement sous zéro.`;
  const a = payload.audit.singpad;
  const testShare = runs.map(r => r.gap_buckets[0].note_weight / r.paired.note_weight);
  const facts = [[int(a.learners), 'élèves SingPAD', 'chacun avec au moins deux groupes horodatés'], [int(a.groups), 'groupes horodatés', `${pct(a.buckets[0].groups / a.buckets.reduce((s, b) => s + b.groups, 0), 0)} suivent le précédent de moins d’une heure`], [String(runs.length), 'découpages', `${runs[0].splits.test.count} élèves de test chacun, tirés du même corpus`]];
  for (const [value, label, sub] of facts) $('numbers').append(h('span', {}, h('strong', {text: value}), label, h('small', {text: sub})));

  // ---------- Niveau 1 : quatre questions ----------
  const long = runs.flatMap(r => r.gap_buckets.slice(-2).map(b => ({seed: r.seed, label: b.label, e: b.paired_delta_vs_original?.temporal, ref: b.log_loss?.original, learners: b.learners}))).filter(x => x.e);
  const longBetter = long.filter(x => x.e.delta < 0), longRobust = long.filter(x => x.e.ci95[1] < 0).length;
  const bestLong = Math.min(...long.map(x => x.e.delta / x.ref));
  const short = runs.map(r => ({b: r.gap_buckets[0], e: r.gap_buckets[0].paired_delta_vs_original?.temporal})).filter(x => x.e);
  const shortMax = Math.max(...short.map(x => Math.abs(x.e.delta / x.b.log_loss.original)));
  const minLearnersLong = Math.min(...long.map(x => x.learners)), maxLearnersLong = Math.max(...long.map(x => x.learners));
  $('qa').replaceChildren(
    note('note-key', 'Est-ce utile ?', robustGain ? `Partiellement : ${robustGain} découpage(s) sur ${effects.length} montrent un gain robuste.` : `Pas de façon mesurable. Sur ${effects.length} découpages, l’écart de log-loss va de ${signedPct(Math.min(...rels), 2)} à ${signedPct(Math.max(...rels), 2)}, et les ${effects.length} intervalles à 95 % contiennent zéro.`),
    note('note-why', 'Où ça pourrait aider ?', `Après 7 jours de pause ou plus, le modèle temporel fait mieux dans ${longBetter.length} cas sur ${long.length} (classe de pause × découpage), jusqu’à ${signedPct(bestLong, 1)}. Mais ${longRobust ? longRobust + ' seulement' : 'aucun'} de ces intervalles n’exclut zéro : seulement ${minLearnersLong} à ${maxLearnersLong} élèves par classe. C’est une piste, pas un résultat.`),
    note('note-caveat', 'Où ça n’aide pas ?', `Pour les reprises dans l’heure, qui représentent ${pct(Math.min(...testShare), 0)} à ${pct(Math.max(...testShare), 0)} des notes de test, l’écart ne dépasse pas ${pct(shortMax, 2)}. Comme ces notes dominent, elles diluent tout effet éventuel des longues pauses.`),
    note('note-decision', 'Verdict et décision', verdict.key === 'uncertain' && !robustGain ? 'Gain non démontré. Garder l’EnhancedGRU original comme référence et ne pas promouvoir le modèle temporel. Le retester avec l’heure réelle d’ouverture des exercices et davantage de reprises longues.' : 'Voir la conclusion détaillée en bas de page.'));
  $('verdictChart').replaceChildren(X.chart(w => X.forest(effects.map(x => ({label: 'Graine ' + x.seed, delta: x.e.delta, ci: x.e.ci95, status: x.status, emphasis: true,
    tip: `Graine ${x.seed} · Δ ${signed(x.e.delta, 5)} (${signedPct(x.e.delta / x.ref, 2)}) · IC 95 % ${ci(x.e.ci95)} · ${x.status.label}`})),
  {label: 'Écart de log-loss du modèle temporel par graine, avec intervalle à 95 %', leftNote: '← temporel meilleur', rightNote: 'original meilleur →', labelW: 110, width: w, rowH: 40})));

  // ---------- Niveau 2 : taille de l'effet ----------
  const scaleKeys = ['temporal', 'past_gaps', 'query_gap_only', 'no_items', 'no_counts', 'dkt', 'classical'];
  const scale = scaleKeys.map(k => {
    const ds = runs.map(r => paired(r, k)), mean = ds.reduce((s, d) => s + d.delta, 0) / ds.length;
    const robust = ds.filter(d => d.ci95[1] < 0 || d.ci95[0] > 0).length;
    const relMean = runs.reduce((s, r) => s + paired(r, k).delta / ref(r), 0) / runs.length;
    return {k, mean, relMean, lo: Math.min(...ds.map(d => d.delta)), hi: Math.max(...ds.map(d => d.delta)), robust, n: ds.length};
  });
  const scaleStatus = x => x.robust === x.n ? (x.mean > 0 ? {key: 'bad', label: 'dégrade sur chaque découpage'} : {key: 'good', label: 'aide sur chaque découpage'}) : x.robust ? {key: 'weak', label: `robuste sur ${x.robust}/${x.n}`} : {key: 'uncertain', label: 'jamais distinct de zéro'};
  $('scaleChart').replaceChildren(X.chart(w => X.forest(scale.map(x => ({label: labels[x.k], delta: x.mean, ci: [x.lo, x.hi], status: scaleStatus(x), emphasis: x.k === 'temporal', group: x.k === 'no_items',
    tip: `${labels[x.k]} (${role[x.k]}) · Δ moyen ${signed(x.mean, 5)} (${signedPct(x.relMean, 2)}) · étendue des graines ${signed(x.lo, 4)} à ${signed(x.hi, 4)} · ${scaleStatus(x).label}`})),
  {label: 'Écart moyen de log-loss de chaque modification, sur trois découpages', leftNote: '← meilleur que l’original', rightNote: 'moins bon →', labelW: 250, width: w, rowH: 34})));
  const t = scale[0], dkt = scale.find(x => x.k === 'dkt'), cls = scale.find(x => x.k === 'classical'), absT = runs.reduce((s, r) => s + Math.abs(paired(r, 'temporal').delta), 0) / runs.length;
  $('scaleCaption').textContent = 'Point = écart moyen sur les trois découpages ; trait = du découpage le plus favorable au moins favorable (pas un intervalle de confiance). Les trois premières lignes ajoutent du temps ; les suivantes retirent une entrée ou simplifient le modèle. Point plein = écart robuste sur chaque découpage ; point creux = jamais distinct de zéro.';
  $('scaleNotes').replaceChildren(
    note('note-key', 'À retenir', `En moyenne, le temps déplace la log-loss d’environ ${num(absT, 4)} (en valeur absolue). Passer à un GRU standard la dégrade de ${num(dkt.mean, 4)}, soit environ ${num(dkt.mean / absT, 0)} fois plus ; l’écart avec la méthode classique est environ ${num(cls.mean / absT, 0)} fois plus grand.`),
    note('note-why', 'Pourquoi c’est important', 'Les éléments déjà présents dans l’EnhancedGRU (cumuls, encodage des exercices, architecture) pèsent bien plus que le temps. Le modèle original capte donc déjà l’essentiel de ce qui est prévisible dans ces données.'),
    note('note-caveat', 'Ce que cela ne prouve pas', 'Que le temps soit sans importance pour apprendre. Cela dit seulement que, dans SingPAD et sous ce protocole, connaître la durée des pauses n’aide pas à prévoir la prochaine note.'));

  // ---------- Niveau 2 : selon la pause ----------
  const bucketLabels = runs[0].gap_buckets.map(b => b.label);
  const gapRows = [];
  bucketLabels.forEach((label, i) => runs.forEach((r, j) => {
    const b = r.gap_buckets[i], e = b.paired_delta_vs_original?.temporal;
    if (!e) return;
    const st = X.pairedStatus(e.delta, e.ci95, b.log_loss.original);
    gapRows.push({label: j === 0 ? `${label} · graine ${r.seed}` : `graine ${r.seed}`, delta: e.delta, ci: e.ci95, status: st, group: j === 0 && i > 0, emphasis: j === 0,
      tip: `${label}, graine ${r.seed} · ${b.learners} élèves, ${int(b.note_weight)} notes (${pct(b.note_weight / r.paired.note_weight)} du test) · Δ ${signed(e.delta, 5)} (${signedPct(e.delta / b.log_loss.original, 2)}) · IC ${ci(e.ci95)} · ${st.label}`});
  }));
  $('gapChart').replaceChildren(X.chart(w => X.forest(gapRows, {label: 'Écart de log-loss du modèle temporel par classe de pause et par graine', leftNote: '← temporel meilleur', rightNote: 'original meilleur →', labelW: 170, width: w, rowH: 26})));
  const widest = Math.max(...gapRows.map(r => r.ci[1] - r.ci[0])), narrowest = Math.min(...gapRows.map(r => r.ci[1] - r.ci[0]));
  $('gapCaption').textContent = `Les intervalles s’élargissent avec la durée de la pause, faute de données : de ${num(narrowest, 4)} de large pour les reprises dans l’heure à ${num(widest, 4)} pour les plus longues. Survolez un point pour voir le nombre d’élèves et de notes.`;
  $('gapNotes').replaceChildren(
    note('note-key', 'Lecture', `Après 7 jours de pause, ${longBetter.length} point${longBetter.length > 1 ? 's' : ''} sur ${long.length} ${longBetter.length > 1 ? 'sont' : 'est'} à gauche de zéro : ${longBetter.length > long.length / 2 ? 'la direction attendue si le temps aidait' : 'pas de direction nette'}. ${longRobust ? longRobust + ' intervalle(s) seulement excluent zéro.' : 'Mais tous les intervalles traversent zéro.'}`),
    note('note-caveat', 'Limite', `Seulement ${minLearnersLong} à ${maxLearnersLong} élèves de test par classe de pause longue. Pour trancher, il faudrait beaucoup plus de reprises après une longue interruption.`));

  // ---------- Niveau 2 : données brutes ----------
  function dataView() {
    const source = $('dataset').value, au = payload.audit[source], available = Boolean(au.buckets);
    $('dataChart').hidden = !available; $('dataTable').hidden = !available; $('dataMetric').disabled = !available;
    $('dataInfo').textContent = source === 'singpad' ? 'Horloge locale sans fuseau. Les enregistrements simultanés sont prédits ensemble. Le poids compte les notes.' : source === 'yousician' ? 'Jours relatifs à l’inscription. Le poids compte les jours actifs, chacun représenté par un taux de réussite.' : au.status + '.';
    $('dataDetails').textContent = available && au.gap_days_quantiles.length ? 'Pause médiane ' + elapsed(au.gap_days_quantiles[2]) + ' · 95e percentile ' + elapsed(au.gap_days_quantiles[4]) + ' · ' + num(au.weekly_groups_quantiles[2], 0) + ' groupes sur les sept jours précédents (médiane) · ' + num(au.missing_or_invalid_dates, 0) + ' dates manquantes ou invalides dans les groupes préparés.' : num(au.learners, 0) + ' élèves et ' + num(au.groups, 0) + ' groupes préparés.';
    if (!available) { $('dataNotes').replaceChildren(note('note-caveat', 'Pas de durée calendaire', 'AMME ne fournit que l’ordre des blocs : aucune durée de pause n’est inventée à partir des numéros de blocs.')); return; }
    const buckets = au.buckets.filter(b => b.groups > 0), empty = au.buckets.filter(b => !b.groups);
    rows('dataTable', au.buckets.map(b => ({cells: [b.label, num(b.learners, 0), num(b.groups, 0), num(b.label_weight, 0), b.observed === null || b.observed === undefined ? '—' : pct(b.observed)]})));
    const groupCount = buckets.reduce((s, b) => s + b.groups, 0), volume = $('dataMetric').value === 'volume';
    $('dataChart').replaceChildren(X.chart(w => X.hbars(buckets.map(b => ({label: b.label, value: volume ? b.groups / groupCount : b.observed, text: volume ? pct(b.groups / groupCount) : pct(b.observed), cls: 'is-subject',
      tip: `${b.label} · réussite ${pct(b.observed)} · ${int(b.groups)} groupes (${pct(b.groups / groupCount)}) · ${int(b.learners)} élèves`})),
    {max: 1, label: volume ? 'Part des groupes par durée de pause' : 'Réussite observée par durée de pause', labelW: 120, width: w})));
    const obs = buckets.map(b => b.observed), first = obs[0], last = obs.at(-1), lo = Math.min(...obs), hi = Math.max(...obs);
    const decreasing = obs.every((v, i) => i === 0 || v <= obs[i - 1]);
    $('dataNotes').replaceChildren(
      note('note-key', 'Ce que montrent les données', `La réussite moyenne reste entre ${pct(lo)} et ${pct(hi)} quelle que soit la pause. De la classe la plus courte à la plus longue, elle passe de ${pct(first)} à ${pct(last)} (${signed((last - first) * 100, 1)} point${Math.abs(last - first) * 100 >= 2 ? 's' : ''}), ${decreasing ? 'en baisse régulière mais faible' : 'sans tendance régulière'}. ${source === 'singpad' ? `${pct(buckets[0].groups / groupCount, 0)} des groupes suivent le précédent de moins d’une heure.` : ''}`),
      note('note-why', 'Pourquoi cela explique le verdict', 'Si la réussite ne chute presque pas après une pause, connaître la durée de la pause n’apporte presque rien au modèle : il n’y a pas de signal fort à apprendre.'),
      note('note-caveat', 'Ce que cela ne prouve pas', `Qu’il n’y a pas d’oubli. Ces moyennes mélangent des élèves et des exercices différents ; ceux qui reviennent après une longue pause ne sont peut-être pas comparables aux autres.${empty.length ? ' Classe sans données : ' + empty.map(b => b.label).join(', ') + '.' : ''}`));
  }

  // ---------- Niveau 2 : scénario synthétique ----------
  const display = runs.find(r => r.scenarios);
  function lineChart(curve, selected, W) {
    const H = 250, l = 46, r = 14, tp = 14, b = 34;
    const vals = curve.flatMap(p => [p.original, p.temporal]);
    let lo = Math.floor(Math.min(...vals) * 20) / 20, hi = Math.ceil(Math.max(...vals) * 20) / 20;
    if (hi - lo < 0.1) hi = lo + 0.1;
    const x = k => l + (W - l - r) * (k + .5) / curve.length, y = v => H - b - (H - tp - b) * (v - lo) / (hi - lo);
    const svg = X.s('svg', {class: 'viz lines', viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'Probabilité prévue par chaque modèle selon la durée de la pause'});
    for (const v of X.niceTicks(lo, hi, 4)) svg.append(X.s('line', {x1: l, x2: W - r, y1: y(v), y2: y(v), class: 'grid'}), X.s('text', {x: l - 8, y: y(v) + 4, class: 'tick', 'text-anchor': 'end', text: Math.round(v * 100) + ' %'}));
    const firstOut = curve.findIndex(p => !p.in_training_range && p.days > 1);
    if (firstOut >= 0) svg.append(X.s('rect', {x: x(firstOut) - (x(1) - x(0)) / 2, y: tp, width: W - r - x(firstOut) + (x(1) - x(0)) / 2, height: H - tp - b, class: 'out-zone'}), X.s('text', {x: W - r - 4, y: tp + 14, class: 'axis-note', 'text-anchor': 'end', text: 'hors entraînement'}));
    curve.forEach((p, k) => { if (k % (W < 600 ? 2 : 1) === 0 || k === selected) svg.append(X.s('text', {x: x(k), y: H - 12, class: 'tick', 'text-anchor': 'middle', text: p.days < 1 ? num(p.days * 24, 0) + ' h' : num(p.days, 0) + ' j'})); });
    svg.append(X.s('line', {x1: x(selected), x2: x(selected), y1: tp, y2: H - b, class: 'cursor'}));
    for (const [key, cls] of [['original', 'line-b'], ['temporal', 'line-a']]) {
      svg.append(X.s('polyline', {points: curve.map((p, k) => `${x(k)},${y(p[key])}`).join(' '), class: 'line ' + cls}));
      curve.forEach((p, k) => {
        const g = X.s('g', {class: 'mark'});
        g.append(X.s('circle', {cx: x(k), cy: y(p[key]), r: k === selected ? 6 : 3.5, class: 'dot ' + cls}));
        X.tooltip(g, `${labels[key]} · pause ${elapsed(p.days)} · ${pct(p[key])}${p.in_training_range ? '' : ' · hors de la plage d’entraînement'}`);
        svg.append(g);
      });
    }
    return svg;
  }
  function scenarioView(reset = false) {
    const sc = display.scenarios[+$('profile').value], input = $('pause'), curve = sc.curve;
    input.max = curve.length - 1; if (reset) input.value = curve.findIndex(p => p.reference);
    const k = +input.value, point = curve[k];
    $('pauseValue').textContent = elapsed(point.days); input.setAttribute('aria-valuetext', elapsed(point.days));
    $('originalP').textContent = pct(point.original); $('temporalP').textContent = pct(point.temporal);
    $('temporalDiff').textContent = `${signed((point.temporal - point.original) * 100, 1)} point${Math.abs(point.temporal - point.original) * 100 >= 2 ? 's' : ''} par rapport à l’original.`;
    const notes = [point.reference ? 'Durée initiale du scénario synthétique.' : 'Durée alternative calculée par les modèles sur ce profil synthétique.'];
    if (!point.in_training_range) notes.push('Durée hors de la plage observée à l’entraînement : le modèle extrapole.');
    $('scenarioStatus').textContent = notes.join(' '); $('scenarioStatus').classList.toggle('warn', !point.in_training_range);
    $('scenarioChart').replaceChildren(X.chart(w => lineChart(curve, k, w)));
    const inRange = curve.filter(p => p.in_training_range), firstP = inRange[0], lastP = inRange.at(-1);
    const flat = curve.every(p => Math.abs(p.original - curve[0].original) < 1e-9), rises = lastP.temporal > firstP.temporal;
    $('scenarioNotes').replaceChildren(
      note('note-key', 'Lecture', `${flat ? 'La courbe de l’original est plate : il ne reçoit pas la durée, sa prévision ne peut pas en dépendre. ' : ''}Le modèle temporel ${rises ? 'augmente' : 'diminue'} sa prévision quand la pause s’allonge : de ${pct(firstP.temporal)} après ${elapsed(firstP.days)} à ${pct(lastP.temporal)} après ${elapsed(lastP.days)} (${signed((lastP.temporal - firstP.temporal) * 100, 1)} points) sur ce profil.`),
      note('note-caveat', 'Attention à l’interprétation', rises ? 'Ce sens est contre-intuitif : on attendrait un oubli. Le réseau n’apprend pas une loi de l’oubli ; il reproduit une association des données rétrospectives (par exemple, qui revient après une longue pause et sur quels exercices). Ce n’est pas un effet causal de la pause.' : 'Le réseau reproduit une association des données rétrospectives, pas une loi de l’oubli ; ce n’est pas un effet causal de la pause.'),
      note('note-why', 'Pourquoi ce graphe reste utile', 'Il montre que le modèle temporel utilise bien la durée (sa prévision bouge de plusieurs points), alors que sa log-loss sur le vrai test ne s’améliore pas : réagir au temps ne suffit pas à mieux prévoir.'));
  }

  // ---------- Niveau 3 : tables ----------
  const lecture = (e, refv) => { const st = X.pairedStatus(e.delta, e.ci95, refv); return chip(st); };
  function resultsView() {
    const r = runs.find(run => run.seed === +$('seed').value), ordered = ['original', 'temporal', 'query_gap_only', 'past_gaps', 'no_items', 'no_counts', 'dkt', 'classical'];
    $('split').textContent = 'Élèves par partition · ' + r.splits.train.count + ' entraînement, ' + r.splits.validation.count + ' validation, ' + r.splits.test.count + ' test. ' + int(r.paired.note_weight) + ' notes de test, ' + int(r.paired.time_groups) + ' groupes.';
    const cols = {validation: m => m.validation_log_loss, log_loss: m => m.test.log_loss, brier: m => m.test.brier, roc_auc: m => m.test.roc_auc, ece: m => m.test.ece};
    const bestOf = (f, higher) => { const v = ordered.map(k => f(r.models[k])); return higher ? Math.max(...v) : Math.min(...v); };
    const best = {validation: bestOf(cols.validation), log_loss: bestOf(cols.log_loss), brier: bestOf(cols.brier), roc_auc: bestOf(cols.roc_auc, true), ece: bestOf(cols.ece)};
    rows('modelTable', ordered.map(key => {
      const v = r.models[key], m = v.test, d = paired(r, key), b = [];
      if (v.validation_log_loss === best.validation) b.push(1); if (m.log_loss === best.log_loss) b.push(2); if (m.brier === best.brier) b.push(4); if (m.roc_auc === best.roc_auc) b.push(5); if (m.ece === best.ece) b.push(6);
      return {focus: key === 'temporal', best: b, cells: [labels[key] + (v.name ? ' · ' + v.name : ''), num(v.validation_log_loss), num(m.log_loss), key === 'original' ? 'référence' : signedPct(d.delta / ref(r), 2), num(m.brier), num(m.roc_auc), num(m.ece)]};
    }));
    rows('gapTable', r.gap_buckets.map(b => {
      const e = b.paired_delta_vs_original?.temporal;
      return {text: [7], cells: [b.label, num(b.learners, 0), num(b.time_groups, 0), num(b.note_weight, 0), num(b.log_loss?.original), num(b.log_loss?.temporal), e ? sd(e.delta) + ' ' + ci(e.ci95) : '—', e ? lecture(e, b.log_loss.original) : '—']};
    }));
    rows('ablationTable', ['no_items', 'no_counts', 'past_gaps', 'query_gap_only', 'temporal'].map(key => {
      const e = paired(r, key);
      return {focus: key === 'temporal', text: [4], cells: [labels[key], sd(e.delta), signedPct(e.delta / ref(r), 2), ci(e.ci95), lecture(e, ref(r))]};
    }));
  }

  for (const r of runs) {
    $('seed').add(new Option(String(r.seed), r.seed));
    const e = paired(r, 'temporal');
    $('conclusions').append(h('p', {}, `Graine ${r.seed} · Δ log-loss ${signed(e.delta)} (${signedPct(e.delta / ref(r), 2)}) · IC 95 % ${ci(e.ci95)} · `, chip(X.pairedStatus(e.delta, e.ci95, ref(r)))));
  }
  const longEffects = runs.map(r => r.gap_buckets.at(-1).paired_delta_vs_original?.temporal).filter(Boolean);
  const longGains = longEffects.filter(e => e.ci95?.[1] < 0).length;
  $('conclusions').append(h('p', {text: 'Après 30 jours ou plus, ' + longGains + ' intervalle(s) sur ' + longEffects.length + ' se situent entièrement sous zéro.'}));
  if (display.secondary) {
    const extra = display.secondary; $('secondary').hidden = false;
    const refLoss = name => name === 'original' ? display.models.original.test.log_loss : name === 'temporal' ? display.models.temporal.test.log_loss : extra.models[name]?.test.log_loss;
    rows('secondaryTable', Object.entries(extra.comparisons).map(([name, e]) => ({text: [1, 5], cells: [labels[name], labels[e.reference], num(extra.models[name].test.log_loss), sd(e.delta), ci(e.ci95), lecture(e, refLoss(e.reference))]})));
    $('archExtra').textContent = 'Deux prolongements ont été entraînés sur la graine 42 seulement. Le GRU à décroissance réduit son état caché avant la mise à jour avec un taux appris. L’attention temporelle ajoute l’horloge aux entrées de l’attention causale. Aucun ne se distingue de sa référence (détail dans « Toutes les métriques »).';
  }
  $('conclusionNotes').replaceChildren(
    note('note-key', 'Verdict actuel', `${verdict.label}. Sur ${effects.length} découpages de SingPAD, ajouter la durée des pauses à l’EnhancedGRU change sa log-loss de ${signedPct(Math.min(...rels), 2)} à ${signedPct(Math.max(...rels), 2)}, sans qu’aucun intervalle à 95 % n’exclue zéro${robustGain ? ' (sauf ' + robustGain + ')' : ''}.`),
    note('note-decision', 'Décision recommandée', 'Ne pas remplacer l’EnhancedGRU servi. Garder le modèle temporel comme piste de recherche, à retester quand l’heure d’ouverture réelle des exercices sera collectée et que les reprises longues seront plus nombreuses.'),
    note('note-why', 'Implication pour DÉCLIC', 'Pour prévoir la prochaine note, l’historique des réussites et l’encodage des exercices comptent bien plus que le calendrier. Un rappel « vous n’avez pas pratiqué depuis longtemps » ne peut pas s’appuyer sur ce modèle.'),
    note('note-caveat', 'Ce que cela ne prouve pas', 'Ni que l’oubli n’existe pas, ni qu’une pause est sans effet sur l’apprentissage. Étude rétrospective, une seule base (chant), découpages qui se recouvrent, heure du groupe utilisée comme approximation de l’heure de la demande.'));

  X.glossary($('glossary'), ['log_loss', 'delta', 'ci95', 'brier', 'auc', 'ece', 'seed']);
  for (const [i, sc] of display.scenarios.entries()) $('profile').add(new Option(sc.label, i));
  $('observed').onclick = () => scenarioView(true); $('profile').onchange = () => scenarioView(true); $('pause').oninput = () => scenarioView();
  $('dataset').onchange = dataView; $('dataMetric').onchange = dataView; $('seed').onchange = resultsView;
  dataView(); scenarioView(true); resultsView();
}

fetch('/web/temporal/results.json')
  .then(response => {
    if (!response.ok) throw new Error('HTTP ' + response.status);
    return response.json();
  })
  .then(renderTemporal)
  .catch(() => {
    const status = document.getElementById('temporal-load');
    status.textContent = 'Les résultats du laboratoire n’ont pas pu être chargés. Rechargez la page.';
    status.hidden = false;
  });
