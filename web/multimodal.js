'use strict';
// Laboratoire multimodal O08 : écrit par Codex, finalisé par Claude (7 décembre 2026).
// Chaque valeur affichée vient de l'API, donc de fichiers réels (jeu de données, checkpoints,
// prédictions sauvegardées). Aucune valeur illustrative n'est fabriquée ici.
(() => {
  const $ = id => document.getElementById(id);
  let generation = 0;      // incrémenté à chaque nouvelle sélection : les réponses périmées sont ignorées
  let current = null;      // dernière réponse valide /learner, utilisée par « Révéler »
  const previewInfo = {};  // infos d'aperçu de partition, par fragment

  // ---------- petits utilitaires ----------
  const num = (x, n = 4) => Number.isFinite(x) ? x.toFixed(n) : 'indisponible';
  const signed = (x, n = 4) => Number.isFinite(x) ? `${x > 0 ? '+' : ''}${x.toFixed(n)}` : 'indisponible';
  const minutes = s => Number.isFinite(s) && s > 0
    ? `${Math.floor(s / 60)} min ${String(Math.round(s % 60)).padStart(2, '0')} s` : 'durée inconnue';
  const text = (tag, value, cls) => {
    const node = document.createElement(tag);
    node.textContent = value;
    if (cls) node.className = cls;
    return node;
  };
  async function get(url) {
    const r = await fetch(url, {cache: 'no-store'});
    if (!r.ok) throw new Error(`${r.status} : ${await r.text()}`);
    return r.json();
  }
  // Tableau simple ; boldMin = indices de colonnes numériques où la plus petite valeur est mise en gras.
  function tab(headers, rows, {boldMin = null} = {}) {
    const table = text('table', '', 'mm-table');
    const head = document.createElement('thead'), tr = document.createElement('tr');
    headers.forEach(v => tr.append(text('th', v)));
    head.append(tr); table.append(head);
    const body = document.createElement('tbody');
    rows.forEach(row => {
      const r = document.createElement('tr');
      r.dataset.model = String(row[0]);
      let best = null;
      if (boldMin) best = Math.min(...boldMin.map(i => Number(row[i])));
      row.forEach((v, i) => {
        const cell = text('td', String(v));
        if (boldMin && boldMin.includes(i) && Number(v) === best) cell.className = 'mm-best';
        r.append(cell);
      });
      body.append(r);
    });
    table.append(body);
    return table;
  }

  // ---------- traductions : les identifiants techniques restent inchangés ----------
  const FR = {
    exploratory_out_of_participant_prediction: 'Prévision exploratoire hors participant : le modèle a été entraîné sur d’autres personnes.',
    coordination_unavailable: 'Coordination réelle indisponible : checkpoint original et alignement confirmé requis.',
    trained_model_unavailable: 'Aucun modèle entraîné pour cette condition.',
    dataset_revision_mismatch: 'Le checkpoint vient d’une autre révision du jeu de données.',
    target_or_information_mismatch: 'Cible ou informations différentes de celles du checkpoint.',
    not_an_eligible_heldout_model: 'Ce participant a servi à entraîner ou valider ce modèle.',
    independent_timing_labels_not_available: 'Pas d’annotations temporelles indépendantes.',
    symbolic_connector_ready: 'Connecteur symbolique prêt · aucune transcription optique acceptée',
    optical_reference_accepted: 'Référence optique acceptée',
    review_required_on_tested_examples: 'revue requise sur les exemples testés',
    accepted: 'acceptée',
    checkpoint_missing: 'Checkpoint coordination manquant',
    genuine_features_available: 'Coordination réelle disponible',
    partial_real_features: 'Coordination réelle partielle : conditions C bloquées',
    loaded: 'chargé', verified: 'vérifié', prepared: 'préparé', complete: 'terminée', ready: 'prêt', missing: 'absente',
    confirmed_reference_required: 'références et alignements confirmés requis',
    control_reference_missing: 'contrôle sans valeurs de référence du collègue',
    control_mismatch: 'le contrôle ne reproduit pas les prédictions du collègue',
    manifest_invalid: 'manifeste invalide', validation_failed: 'validation échouée',
    output_outside_artifacts: 'dossier de sortie hors artifacts/multimodal',
    observation_not_real: 'observations non réelles refusées', checkpoint: 'checkpoint', original_control: 'contrôle original',
    dataset: 'jeu de données', experiments: 'expériences', laboratory: 'laboratoire', blocked: 'bloqué',
    reference_not_accepted: 'référence non acceptée', ambiguous_correspondence: 'correspondance ambiguë',
    reference_revision_mismatch: 'révision de référence différente', alignment_missing: 'alignement manquant',
    reference_missing: 'référence manquante', observation_unavailable: 'observation indisponible',
    coarse_estimate_only: 'estimation grossière seulement',
    diagnostic_estimate_not_validated: 'Diagnostic non validé',
    default_v1: 'expérience v1 par défaut', active_pointer: 'pointeur active.json', environment: 'variable d’environnement',
  };
  const fr = code => FR[code] || code;
  const LIMITS_FR = {
    '11 independent people, not 7512': 'Onze personnes indépendantes, pas 7 512 exemples : les régions d’intérêt ne sont pas des apprenants.',
    'Calendar dates absent': 'Dates calendaires absentes : seul l’ordre réel T1–T4 est connu.',
    'No note-level audio alignment verified': 'Aucun alignement audio note à note n’est vérifié.',
    'HS uses initial published notation metadata, not an accepted complete OMR transcription':
      'HS utilise les métadonnées initiales de la notation publiée, pas une transcription OMR complète acceptée.',
    'PD is gesture distance, not general mastery': 'PD est une distance gestuelle, pas une maîtrise musicale générale.',
    'Coordination unavailable until original checkpoint and confirmed reference alignment':
      'Coordination indisponible tant que le checkpoint original et un alignement de référence confirmé manquent.',
    'Static S on four fragments is redundant with fragment identity in H; no independent OMR benefit demonstrated':
      'Sur quatre fragments, S statique est redondant avec l’identité du fragment déjà fournie à H : aucun bénéfice OMR indépendant n’est démontré.',
    'Three optimization seeds are not three population replications':
      'Trois graines d’optimisation ne sont pas trois réplications sur des populations.',
  };
  const MATRIX_FR = {
    'executed': 'exécutée',
    'executed: initial PDF notation metadata only': 'exécutée : métadonnées initiales du PDF seulement',
    'blocked: real coordination and aligned reference unavailable': 'bloquée : coordination réelle et référence alignée indisponibles',
    'not run': 'non exécutée',
  };
  function modelLabel(model) {
    if (model === 'last-observed') return 'Persistance : dernière valeur observée';
    if (model === 'constant-train') return 'Constante : moyenne d’entraînement';
    if (model.startsWith('ridge-')) return `Régression Ridge · ${model.slice(6)}`;
    if (model.startsWith('trees-')) return `Arbres à gradient · ${model.slice(6)}`;
    const m = /^GRU-(\w+)-s(\d+)$/.exec(model);
    return m ? `GRU · ${m[1]} · graine ${m[2]}` : model;
  }

  // ---------- graphiques SVG ----------
  function chart(rows) {
    const ns = 'http://www.w3.org/2000/svg', svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 500 190'); svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', 'PD observé aux essais passés seulement');
    const max = Math.max(...rows.map(r => r.PD), .1) * 1.2;
    const pts = rows.map((r, i) => [50 + i * 125, 150 - r.PD / max * 120]);
    const line = document.createElementNS(ns, 'polyline');
    line.setAttribute('points', pts.map(p => p.join(',')).join(' ')); svg.append(line);
    rows.forEach((r, i) => {
      const c = document.createElementNS(ns, 'circle');
      c.setAttribute('cx', pts[i][0]); c.setAttribute('cy', pts[i][1]); c.setAttribute('r', 5); svg.append(c);
      for (const [s, y] of [[`T${r.trial}`, 177], [num(r.PD), pts[i][1] - 15]]) {
        const t = document.createElementNS(ns, 'text');
        t.textContent = s; t.setAttribute('x', pts[i][0]); t.setAttribute('y', y); t.setAttribute('text-anchor', 'middle');
        svg.append(t);
      }
    });
    return svg;
  }
  // Graphique en pente : pour chaque graine, MAE de test du GRU standard puis du GRU avec intervalles.
  function timingChart(runs) {
    const ns = 'http://www.w3.org/2000/svg', svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 500 260'); svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', 'MAE de test par graine, GRU standard contre GRU avec intervalles passés');
    const values = runs.map(r => r.test_MAE), lo = Math.min(...values) - .002, hi = Math.max(...values) + .002;
    const y = v => 220 - (v - lo) / (hi - lo) * 190, x = {gru: 130, past_gaps: 370};
    const add = (tag, attrs, content) => {
      const n = document.createElementNS(ns, tag);
      Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, v));
      if (content !== undefined) n.textContent = content;
      svg.append(n); return n;
    };
    add('text', {x: x.gru, y: 250, 'text-anchor': 'middle'}, 'GRU standard');
    add('text', {x: x.past_gaps, y: 250, 'text-anchor': 'middle'}, 'GRU + intervalles');
    for (const seed of [...new Set(runs.map(r => r.seed))]) {
      const a = runs.find(r => r.seed === seed && r.condition === 'gru');
      const b = runs.find(r => r.seed === seed && r.condition === 'past_gaps');
      if (!a || !b) continue;
      add('line', {x1: x.gru, y1: y(a.test_MAE), x2: x.past_gaps, y2: y(b.test_MAE), class: 'mm-slope'});
      for (const [r, cx, anchor, dx] of [[a, x.gru, 'end', -12], [b, x.past_gaps, 'start', 12]]) {
        add('circle', {cx, cy: y(r.test_MAE), r: 5});
        add('text', {x: cx + dx, y: y(r.test_MAE) + 4, 'text-anchor': anchor}, `${num(r.test_MAE)} · g${seed}`);
      }
    }
    return svg;
  }

  // ---------- trace exacte des portes du GRU ----------
  const GATES = {reset: 'r', update: 'z', candidate: 'n', hidden: 'h'};
  function trace(f) {
    const box = $('gru-trace');
    box.replaceChildren();
    if (!f.eligible) { box.append(text('p', 'Aucune activation montrée : aucune prévision éligible dans cette condition.')); return; }
    box.append(text('p', `Checkpoint entraîné · graine ${f.seed} · ${f.hidden_dim} dimensions · entrée historique ${f.history_shape.join(' × ')}`));
    box.append(text('p', 'r = porte de réinitialisation · z = porte de mise à jour · n = candidat · h = état caché après l’essai', 'mm-heat-labels'));
    f.trace.forEach((step, i) => {
      Object.entries(GATES).forEach(([key, letter]) => {
        const row = text('div', '', 'mm-heat-row');
        row.append(text('b', `T${i + 1} · ${letter}`));
        step[key].forEach((v, j) => {
          const cell = text('span', num(v, 2));
          const alpha = Math.min(.8, Math.abs(v) * .7 + .06);
          cell.style.backgroundColor = v >= 0 ? `rgba(49,88,130,${alpha})` : `rgba(184,108,50,${alpha})`;
          cell.style.color = Math.abs(v) > .65 ? 'white' : '#17202d';
          cell.title = `Dimension ${j + 1}, ${letter} = ${v}`;
          row.append(cell);
        });
        box.append(row);
      });
    });
  }

  // ---------- sélection d'une séquence ----------
  // Efface immédiatement tout ce qui dépend de l'ancienne sélection : aucune valeur périmée ne reste
  // affichée sous un nouveau participant, pendant le calcul ou après une erreur réseau.
  function clearSelection(message) {
    current = null;
    $('reveal').disabled = true;
    $('forecast').replaceChildren(text('p', message, 'mm-pending'));
    $('revealed').replaceChildren();
    $('history-chart').replaceChildren();
    $('history-table').replaceChildren();
    $('gru-trace').replaceChildren(text('p', 'Activations en attente d’une prévision valide.'));
    $('provenance').textContent = '';
    $('description').textContent = '';
    $('alignment-record').replaceChildren();
    $('score-features').replaceChildren();
    for (const id of ['audio', 'expert-audio']) {
      const a = $(id);
      a.pause(); a.removeAttribute('src'); a.load();
    }
    $('audio-title').textContent = '';
    $('expert-title').textContent = '';
    $('audio-duration').textContent = '';
    $('expert-duration').textContent = '';
  }

  async function showScore(fragment, version) {
    $('score-title').textContent = `${fragment} · partition publiée`;
    $('score-link').href = `/api/multimodal/score/${fragment}`;
    $('score-preview').src = `/api/multimodal/score-preview/${fragment}`;
    $('score-caption').textContent = 'Chargement de l’aperçu…';
    try {
      previewInfo[fragment] ??= await get(`/api/multimodal/score-preview-info/${fragment}`);
      if (version !== generation) return;
      const info = previewInfo[fragment];
      $('score-caption').textContent = info.available
        ? `Page 1/${info.page_count} · image PNG rendue depuis le PDF original (${info.renderer}). Aperçu visuel : ce n’est pas une sortie OMR.`
        : 'Aperçu indisponible : ouvrir le PDF original.';
    } catch (e) {
      if (version === generation) $('score-caption').textContent = `Aperçu indisponible (${e.message}).`;
    }
  }

  async function showAlignment(key, version) {
    try {
      const a = await get(`/api/multimodal/alignment/${encodeURIComponent(key)}`);
      if (version !== generation) return;
      $('alignment-record').replaceChildren(
        tab(['Diagnostic chroma/DTW', 'Valeur'], [
          ['Statut', fr(a.status)],
          ['Vérifié note à note', a.note_level_verified ? 'oui' : 'non'],
          ['Durée apprenant / expert', `${minutes(a.learner_seconds)} / ${minutes(a.expert_seconds)}`],
          ['Coût chroma moyen', num(a.mean_chroma_cost, 3)],
          ['Points d’ancrage estimés', (a.anchors_seconds || []).length],
        ]),
        text('p', 'Estimation grossière audio vers expert : ni alignement partition-note accepté, ni annotation d’attaque indépendante, ni sortie de coordination.', 'fine'));
    } catch (e) {
      if (version === generation) $('alignment-record').replaceChildren(text('p', `Diagnostic indisponible (${e.message}).`, 'fine'));
    }
  }

  async function update() {
    const version = ++generation;
    const learner = $('learner').value, condition = $('condition').value;
    const cutoff = Number($('cutoff').value), info = $('information').value;
    $('cutoff-label').textContent = cutoff;
    $('selection-status').textContent = `${learner} · ${condition} · calcul du checkpoint entraîné…`;
    clearSelection('Calcul de la prévision…');
    try {
      const d = await get(`/api/multimodal/learner/${encodeURIComponent(learner)}?condition=${condition}&cutoff=${cutoff}&information=${info}`);
      if (version !== generation) return;
      current = d;
      $('selection-status').textContent = `${learner} · ${condition} · ${d.fragment} · historique T1–T${cutoff}`;
      $('history-chart').replaceChildren(chart(d.profile.history));
      $('history-table').replaceChildren(tab(['Essai', 'PD observé', 'dSI observé', 'Couverture PD'],
        d.profile.history.map(r => [`T${r.trial}`, num(r.PD), num(r.dSI), `${r.valid_PD}/${r.n_roi}`])));
      const f = d.forecast;
      $('forecast').replaceChildren(
        text('div', f.eligible ? num(f.prediction_PD) : 'Abstention', 'mm-value'),
        text('p', f.eligible ? `Prévision du PD de T${cutoff + 1} · ${f.model}` : `Pas de prévision : ${fr(f.status)}`),
        text('p', f.eligible ? fr(f.status) : 'Aucune valeur de substitution n’est calculée.', 'fine'));
      const change = d.profile.PD_change;
      $('description').textContent = (Number.isFinite(change) ? `Variation observée depuis T1 : ${signed(change)} PD. ` : 'Un seul essai observé : pas encore de variation. ')
        + 'Ces valeurs décrivent le geste sur ce fragment ; aucune maîtrise musicale générale validée n’est estimée.';
      $('provenance').textContent = JSON.stringify({...f, trace: 'Activations exactes affichées plus bas', calendar_time: d.calendar_time}, null, 2);
      trace(f);
      const last = d.profile.history.at(-1);
      $('audio-title').textContent = `${last.key} · dernier essai visible`;
      $('audio').src = `/api/multimodal/audio/${encodeURIComponent(last.key)}`;
      const expert = `${Number(d.fragment.slice(1)) <= 2 ? 'First' : 'Second'}_Violin_${d.fragment}_Audio`;
      $('expert-title').textContent = `${expert} · enregistrement expert, pas un apprenant`;
      $('expert-audio').src = `/api/multimodal/audio/${expert}`;
      $('score-features').replaceChildren(tab(['Contexte initial vérifié (PDF)', 'Valeur'], [
        ['Mesure', d.reference.initial_meter.join('/')], ['Armure (quintes)', d.reference.initial_key_fifths],
        ['Partie de violon', d.reference.part_rank], ['Pages', d.reference.pages],
        ['Transcription optique complète', 'Non disponible']]));
      showScore(d.fragment, version);
      showAlignment(last.key, version);
      $('reveal').disabled = false;
    } catch (e) {
      if (version !== generation) return;
      clearSelection('Prévision indisponible : la requête a échoué, aucune ancienne valeur n’est conservée.');
      $('selection-status').textContent = `Erreur réseau ou serveur : ${e.message}`;
    }
  }

  $('reveal').addEventListener('click', async () => {
    if (!current) return;
    const version = generation, d = current;
    try {
      const r = await get(`/api/multimodal/learner/${encodeURIComponent(d.learner)}/reveal?condition=${d.condition}&cutoff=${d.cutoff}`);
      if (version !== generation) return;
      const error = d.forecast.eligible ? ` · erreur absolue ${num(Math.abs(d.forecast.prediction_PD - r.observed_PD))}` : '';
      $('revealed').replaceChildren(text('strong', `T${r.trial} réel : ${num(r.observed_PD)} PD${error}`),
        text('p', 'Résultat révélé après la prévision, jamais injecté dans son entrée.'));
    } catch (e) {
      if (version === generation) $('revealed').textContent = `Révélation impossible : ${e.message}`;
    }
  });
  ['learner', 'condition', 'information', 'cutoff'].forEach(id => $(id).addEventListener('change', update));
  for (const [audio, label] of [['audio', 'audio-duration'], ['expert-audio', 'expert-duration']]) {
    $(audio).addEventListener('loadedmetadata', () => { $(label).textContent = `Durée : ${minutes($(audio).duration)}`; });
    $(audio).addEventListener('error', () => { if ($(audio).getAttribute('src')) $(label).textContent = 'Audio illisible dans ce navigateur.'; });
  }

  // ---------- états des producteurs, lus depuis les données actives ----------
  function showProducers(d, alignment) {
    const omr = d.producers.omr, coord = d.producers.coordination, active = d.active, attempt = coord.last_connection_attempt;
    $('state-omr').textContent = fr(omr.status);
    $('state-omr').classList.toggle('mm-blocked', !omr.optical_reference_accepted);
    const externalControl = coord.external_urmp_control;
    $('state-coordination').textContent = externalControl?.executable && !coord.trained_model_loaded
      ? 'Contrôle URMP vérifié ; observations Violin AR indisponibles'
      : coord.trained_model_loaded ? `Checkpoint chargé · ${fr(coord.status)}` : fr(coord.status);
    $('state-coordination').classList.toggle('mm-blocked', coord.status !== 'genuine_features_available');
    $('state-o08').textContent = active.run_status === 'complete' ? `Expérience réelle exploratoire · ${active.run}` : `Expérience ${fr(active.run_status)}`;
    const rows = [
      ['OMR (partition)', fr(omr.status), `${omr.references} références de fragment · ${omr.full_symbolic_references} référence(s) symbolique(s) complète(s) · transcription optique : ${fr(omr.optical_status)}`],
      ['Coordination (audio)', externalControl?.executable && !coord.trained_model_loaded ? 'Producteur vérifié sur URMP ; non raccordé à cette cohorte' : fr(coord.status), `modèle lié à Violin AR : ${coord.trained_model_loaded ? 'oui' : 'non'} · ${coord.rows_with_real_coordination}/${coord.rows} essais avec coordination réelle · ${coord.channels} canaux, tenseur ${coord.tensor_shape.join(' × ')}`],
      ['Dernière tentative de raccordement', attempt.attempted ? `${fr(attempt.last_status)} (étape ${attempt.last_stage})` : 'aucune tentative enregistrée',
        attempt.attempted ? `dossier ${attempt.folder}${attempt.detail ? ` · ${attempt.detail}` : ''}` : 'procédure prête : scripts/connect_coordination.py'],
      ['Jeu de données actif', active.dataset, `SHA-256 ${active.dataset_sha256.slice(0, 16)}… · source : ${fr(active.source)}`],
      ['Expérience lue par la page', active.run_relative, `statut : ${fr(active.run_status)}`],
    ];
    if (alignment && alignment.status !== 'not_run') {
      rows.push(['Alignement audio → expert', fr(alignment.status),
        `${alignment.note_level_verified}/${alignment.n_recordings} enregistrements vérifiés note à note · coût chroma médian ${num(alignment.mean_chroma_cost?.median, 3)} · alignement partition confirmé : ${alignment.confirmed_score_to_audio_alignment ? 'oui' : 'non'}`]);
    }
    $('producers').replaceChildren(tab(['Élément', 'État', 'Détail mesuré'], rows));
  }

  function showAnalysis(a) {
    if (a.status !== 'complete') { $('seed-table').textContent = 'Analyse indisponible : expérience non terminée.'; return; }
    const seedRows = [];
    for (const [info, parts] of Object.entries(a.seed_variability)) {
      for (const [part, label] of [['primary', 'T4 · 22 prévisions'], ['secondary', 'toutes · 66 transitions']]) {
        const v = parts[part], seeds = Object.entries(v.per_seed).map(([m, x]) => `${m.split('-s').at(-1)} : ${num(x)}`).join(' · ');
        seedRows.push([`GRU-${info}`, label, seeds, `${num(v.mean)} ± ${num(v.sd)}`, `${num(v.min)} – ${num(v.max)}`]);
      }
    }
    $('seed-table').replaceChildren(tab(['Modèle', 'Test', 'MAE par graine', 'Moyenne ± écart-type', 'Min – max'], seedRows));
    $('posthoc-table').replaceChildren(tab(['Identifiant', 'Modèle', 'Δ MAE vs persistance', 'IC bootstrap 95 % (personnes)', 'Personnes mieux prédites'],
      a.post_hoc_vs_persistence.map(c => [c.model, modelLabel(c.model), signed(c.MAE_difference_model_minus_persistence),
        `[${c.post_hoc_grouped_bootstrap_95_percentile.map(x => signed(x)).join(' ; ')}]`, `${c.people_where_model_is_better}/${c.people}`])));
    const wanted = [['last-observed', 'Persistance'], ['trees-H', 'Arbres H'], ['ridge-H', 'Ridge H'],
      ['GRU-H-seed-mean', 'GRU H (moy. graines)'], ['GRU-HS-seed-mean', 'GRU HS (moy. graines)'],
      ['GRU-HC-seed-mean', 'GRU HC (moy. graines)'], ['GRU-HSC-seed-mean', 'GRU HSC (moy. graines)']];
    const cols = wanted.filter(([k]) => k in a.per_participant_primary[0]);
    $('participants-table').replaceChildren(tab(['Participant', ...cols.map(([, h]) => h)],
      a.per_participant_primary.map(r => [r.learner, ...cols.map(([k]) => num(r[k]))]), {boldMin: cols.map((_, i) => i + 1)}));
    $('analysis-check').textContent = `Contrôle d’intégrité : les MAE du résumé v1 sont recalculées depuis predictions.csv avec un écart maximal de ${a.summary_recomputation_max_abs_difference}.`;
  }

  function showTiming(t) {
    if (t.status !== 'complete') { $('timing-summary').textContent = 'Étude temporelle non exécutée.'; return; }
    const label = c => c === 'gru' ? 'GRU standard' : 'GRU + intervalles passés';
    $('timing-chart').replaceChildren(timingChart(t.runs));
    const s = t.test_MAE_by_condition;
    $('timing-summary').replaceChildren(tab(['Variante', 'MAE test moyenne ± écart-type', 'Min – max'],
      Object.entries(s).map(([c, v]) => [label(c), `${num(v.mean)} ± ${num(v.sd)}`, `${num(v.min)} – ${num(v.max)}`])),
      text('p', `Différence appariée moyenne (intervalles − standard) : ${signed(t.mean_paired_difference, 5)} MAE.`),
      text('p', `Intervalles réels : ${t.active_day_intervals.count} écarts entre jours actifs (min ${t.active_day_intervals.min}, médiane ${t.active_day_intervals.median}, max ${t.active_day_intervals.max} jours).`, 'fine'));
    $('timing-table').replaceChildren(tab(['Variante', 'Graine', 'MAE validation', 'MAE test', 'RMSE test', 'MAE test historique (Phase 7)', 'Écart absolu'],
      t.runs.map(r => [label(r.condition), r.seed, num(r.validation_MAE), num(r.test_MAE), num(r.test_RMSE),
        num(r.historical_test_MAE), Number.isFinite(r.abs_difference_test) ? r.abs_difference_test.toExponential(1) : 'indisponible'])));
    const params = [...new Set(t.runs.map(r => r.trainable_parameters))].join(' / ');
    const effect = Math.max(...t.paired_by_seed.map(p => Math.abs(p.past_gaps_minus_gru_test_MAE)));
    const reading = [
      `past_gaps ajoute log(1 + jours depuis le jour actif précédent) dans un canal d’entrée existant : même nombre de paramètres entraînables (${params}).`,
      t.max_abs_difference_with_historical_phase7 < 1e-6
        ? `Les six entraînements reproduisent les valeurs historiques de la Phase 7 (écart maximal ${t.max_abs_difference_with_historical_phase7.toExponential(1)}).`
        : `Écart avec la Phase 7 : ${t.max_abs_difference_with_historical_phase7} — à examiner.`,
      `L’intervalle change la MAE de test d’au plus ${num(effect, 5)} selon la graine, avec un signe qui varie : aucun bénéfice démontré.`,
      `Contrôles non neuronaux historiques sur les mêmes découpages : ${t.historical_best_non_neural_controls.map(c => `graine ${c.seed} ${c.best_control} ${num(c.control_test_MAE)}`).join(' ; ')}. Ils restent au niveau des GRU.`,
      'Tests de causalité : modifier la date ou le résultat futur ne change pas la prévision passée (trois graines).',
      'Violin AR n’ayant pas de dates, aucune décroissance calendaire n’y est utilisée ni revendiquée.',
    ];
    $('timing-reading').replaceChildren(...reading.map(r => text('li', r)));
  }

  // ---------- chargement initial ----------
  (async () => {
    try {
      const d = await get('/api/multimodal/overview');
      $('overview').replaceChildren();
      [[d.participants.length, 'participants réels'], [d.attempts, 'essais / audios décodés'], [d.transitions, 'transitions futures'],
       [d.invalid_PD_roi, 'ROI non finies masquées']].forEach(([n, label]) => {
        const c = text('div', '', 'mm-stat'); c.append(text('strong', String(n)), text('span', label)); $('overview').append(c);
      });
      d.participants.forEach(v => { const o = document.createElement('option'); o.value = v; o.textContent = v; $('learner').append(o); });
      const alignment = await get('/api/multimodal/alignment').catch(() => null);
      showProducers(d, alignment);
      if (d.results.status === 'complete') {
        $('results').replaceChildren(tab(['Identifiant', 'Modèle', 'MAE PD ↓', 'RMSE PD ↓', 'Écart-type entre personnes', 'Prévisions / personnes'],
          d.results.primary.map(r => [r.model, modelLabel(r.model), num(r.MAE), num(r.RMSE), num(r.participant_MAE_SD), `${r.n_predictions} / ${r.n_people}`])));
        $('matrix').replaceChildren(tab(['Condition', 'État'], Object.entries(d.results.matrix).map(([k, v]) => [k, MATRIX_FR[v] || v])));
        const c = d.results.paired_comparisons.find(r => r.a === 'GRU-HS-s42' && r.b === 'GRU-H-s42');
        $('comparison').textContent = c ? `GRU-HS − GRU-H (graine 42, comparaison pré-enregistrée) : ${signed(c.MAE_difference_a_minus_b)} MAE PD ; intervalle bootstrap exploratoire par personne [${c.exploratory_grouped_bootstrap_95_percentile.map(x => signed(x)).join(' ; ')}]. Une différence négative favoriserait HS.` : '';
      } else {
        $('results').textContent = 'Expérience non terminée ; aucun résultat fictif.';
      }
      (d.results.limits || d.limits).forEach(v => $('limits').append(text('li', LIMITS_FR[v] || v)));
      await update();
      get('/api/multimodal/analysis').then(showAnalysis).catch(e => { $('seed-table').textContent = `Analyse indisponible (${e.message}).`; });
      get('/api/multimodal/timing-consistency').then(showTiming).catch(e => { $('timing-summary').textContent = `Étude temporelle indisponible (${e.message}).`; });
    } catch (e) {
      $('overview').replaceChildren(text('p', e.message, 'mm-error'));
    }
  })();
})();
