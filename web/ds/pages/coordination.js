'use strict';
/* Jouer avec la partition. L'apprenant envoie un passage joué sur son instrument et sa partition (MusicXML, MIDI ou
   liste de notes) ; le réseau de coordination audio-partition de l'équipe (GraphNet, poids vérifiés par empreinte)
   estime, note par note, l'avance ou le retard. Chaque analyse est rattachée au profil, numérotée par partition et
   gardée dans l'historique. Mesure indicative : elle ne modifie ni les niveaux, ni les séances, ni les conseils, et
   l'enregistrement lui-même n'est pas conservé (seulement son empreinte). */
(function (DS) {
  const {h, svg, svgText, api, fmt} = DS;
  const NAMES = {violon: 'Violon', alto: 'Alto', violoncelle: 'Violoncelle', contrebasse: 'Contrebasse', flute: 'Flûte', hautbois: 'Hautbois',
    clarinette: 'Clarinette', basson: 'Basson', saxophone: 'Saxophone', trompette: 'Trompette', cor: 'Cor', trombone: 'Trombone', tuba: 'Tuba'};
  const NOTE = ['do', 'do#', 'ré', 'mib', 'mi', 'fa', 'fa#', 'sol', 'lab', 'la', 'sib', 'si'];
  const noteName = m => `${NOTE[((m % 12) + 12) % 12]}${Math.floor(m / 12) - 1}`;
  const signed = v => `${v > 0 ? '+' : v < 0 ? '−' : ''}${fmt.num(Math.abs(v), 0)} ms`;
  const MAX_AUDIO = 12000000;
  const b64 = file => new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).split(',')[1] || '');
    r.onerror = () => reject(r.error);
    r.readAsDataURL(file);
  });

  DS.boot({page: 'score', title: 'Jouer avec la partition', needsProfile: true, load});

  async function load(ctx) {
    const [st, past] = await Promise.all([api.coordinationStatus(), api.takes(ctx.id)]);
    if (ctx.stale()) return null;
    const head = h('header', {class: 'page-head'}, h('h1', {text: 'Jouer avec la partition'}),
      h('p', {text: 'Enregistre un passage sur ton instrument et donne sa partition : DÉCLIC mesure, note par note, si tu joues en avance ou en retard.'}));
    const result = h('section', {id: 'resultat', class: 'stack', 'aria-live': 'polite', tabindex: '-1'});
    const history = h('div', {class: 'stack'});
    const state = {takes: past.analyses};

    function drawHistory() {
      if (!state.takes.length) { history.replaceChildren(h('p', {class: 'hint', text: 'Aucune analyse pour ce profil pour l’instant.'})); return; }
      history.replaceChildren(h('ul', {class: 'panel divide', style: 'list-style:none'}, state.takes.map(t => h('li', {class: 'row'},
        h('div', {class: 'row-main'}, h('h3', {text: `${t.piece} · essai ${t.attempt}`}),
          h('p', {text: `${fmt.dateTime(t.created_at)} · ${NAMES[t.instrument] || t.instrument} · ${fmt.plural(t.summary.notes, 'note', 'notes')} · ${fmt.pct(t.summary.within_tolerance)} dans la tolérance`})),
        h('div', {class: 'cluster'},
          h('button', {type: 'button', class: 'btn btn-secondary', text: 'Voir', 'aria-label': `Voir l’analyse : ${t.piece}, essai ${t.attempt}`, onclick: () => open(t.id)}),
          h('button', {type: 'button', class: 'btn btn-quiet', text: 'Supprimer', 'aria-label': `Supprimer l’analyse : ${t.piece}, essai ${t.attempt}`, onclick: () => remove(t)}))))));
    }

    async function open(id) {
      try { show(await api.take(ctx.id, id)); } catch (e) { DS.problem(result, e, () => open(id)); }
    }

    async function remove(t) {
      const ok = await DS.confirmDialog({title: 'Supprimer cette analyse ?', danger: true, confirm: 'Supprimer',
        body: `${t.piece}, essai ${t.attempt}, du ${fmt.dateTime(t.created_at)}. Les mesures de cette analyse seront effacées ; tes séances et tes niveaux ne changent pas.`});
      if (!ok) return;
      try {
        await api.deleteTake(ctx.id, t.id);
        state.takes = state.takes.filter(x => x.id !== t.id);
        if (result.dataset.id === t.id) result.replaceChildren();
        drawHistory(); DS.toast('Analyse supprimée.');
      } catch (e) { DS.toast(e.message); }
    }

    function show(a) {
      result.dataset.id = a.id;
      result.replaceChildren(...report(a).filter(Boolean));
      result.focus({preventScroll: true});
      result.scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start'});
    }

    const form = st.available ? takeForm(ctx, st, a => { state.takes = [a].concat(state.takes); drawHistory(); show(a); })
      : h('div', {class: 'empty'}, h('h2', {text: 'Analyse indisponible sur cet ordinateur'}),
        h('p', {text: 'Les poids vérifiés du réseau de coordination ne sont pas installés (ils ne sont pas versionnés avec le code). Aucune mesure ne sera inventée à leur place.'}));
    drawHistory();
    const wanted = new URLSearchParams(location.search).get('analyse');
    if (wanted && state.takes.some(t => t.id === wanted)) open(wanted);
    return h('div', {class: 'page'}, h('p', {class: 'fine'}, h('a', {href: '/web/partition.html', text: '← Partition'})), head,
      h('p', {class: 'notice', text: `Expérimental et indicatif. ${st.domain} ${st.learning_effect}`, style: 'margin-bottom:24px'}),
      h('section', {class: 'stack', 'aria-labelledby': 'nouvelle'}, h('h2', {id: 'nouvelle', text: 'Nouvelle analyse'}), form),
      result,
      h('section', {class: 'stack', style: 'margin-top:32px', 'aria-labelledby': 'passees'}, h('h2', {id: 'passees', text: 'Tes analyses'}), history),
      validity(st));
  }

  // ---------------------------------------------------------------- Formulaire
  function takeForm(ctx, st, done) {
    let audio = null, score = null, parts = null;
    const error = h('p', {class: 'form-error', role: 'alert'});
    const status = h('p', {class: 'hint', role: 'status'});
    const field = (id, label, control, hint) => h('div', {class: 'field'}, h('label', {for: id, text: label}), control,
      hint ? h('p', {class: 'hint', id: `${id}-aide`, text: hint}) : null);

    const audioInput = h('input', {class: 'input', type: 'file', id: 'c-audio', accept: '.wav,.flac,audio/wav,audio/x-wav,audio/flac', required: true, 'aria-describedby': 'c-audio-aide',
      onchange: e => { audio = e.target.files[0] || null; error.textContent = ''; if (audio && !piece.value) piece.value = audio.name.replace(/\.[^.]+$/, '').slice(0, 80); }});
    const instrument = h('select', {class: 'input', id: 'c-instrument', required: true, 'aria-describedby': 'c-instrument-aide'},
      h('option', {value: '', text: 'Choisis ton instrument'}), st.instruments.map(i => h('option', {value: i, text: NAMES[i] || i})));
    const piece = h('input', {class: 'input', type: 'text', id: 'c-piece', maxlength: '80', required: true, autocomplete: 'off'});

    const scoreInput = h('input', {class: 'input', type: 'file', id: 'c-score', accept: '.musicxml,.xml,.mid,.midi', 'aria-describedby': 'c-score-aide', onchange: readScore});
    const part = h('select', {class: 'input', id: 'c-part'});
    const partField = field('c-part', 'Partie que tu as jouée', part);
    partField.hidden = true;
    const tempo = h('input', {class: 'input', type: 'number', id: 'c-tempo', min: '21', max: '300', step: '0.1', inputmode: 'decimal', 'aria-describedby': 'c-tempo-aide'});
    const tempoHint = h('p', {class: 'hint', id: 'c-tempo-aide', text: 'Laisse vide pour suivre le tempo écrit dans la partition.'});
    const start = h('input', {class: 'input', type: 'number', id: 'c-start', min: '0', max: '60', step: '0.01', value: '0', inputmode: 'decimal', 'aria-describedby': 'c-start-aide'});
    const scoreBox = h('div', {class: 'stack'},
      field('c-score', 'Partition (MusicXML ou MIDI)', scoreInput, 'Lue par le lecteur symbolique de la contribution OMR. Une seule note à la fois : pas d’accords.'),
      partField,
      h('div', {class: 'field'}, h('label', {for: 'c-tempo', text: 'Tempo joué (noires par minute)'}), tempo, tempoHint),
      field('c-start', 'Instant de la première note dans l’enregistrement (secondes)', start,
        'Le réseau cherche chaque note à une demi-seconde près au plus : si cet instant ou le tempo est faux, toutes les mesures le sont.'));

    const listInput = h('textarea', {class: 'input', id: 'c-list', rows: '6', spellcheck: 'false', 'aria-describedby': 'c-list-aide', placeholder: '0,50 ; 76\n1,50 ; 77\n2,50 ; 79'});
    const listBox = field('c-list', 'Notes attendues, une par ligne : instant en secondes ; note MIDI', listInput,
      'L’instant est compté depuis le début de l’enregistrement (60 = do central). Exemple : « 0,50 ; 76 » pour un mi4 à une demi-seconde.');
    listBox.hidden = true;

    const mode = name => h('label', {class: 'check'}, h('input', {type: 'radio', name: 'c-mode', value: name, checked: name === 'partition',
      onchange: () => { scoreBox.hidden = name !== 'partition'; listBox.hidden = name !== 'liste'; error.textContent = ''; }}),
      name === 'partition' ? 'Un fichier de partition' : 'Une liste de notes');
    const confirm = h('input', {type: 'checkbox', id: 'c-confirm', required: true});
    const submit = h('button', {type: 'submit', class: 'btn btn-primary', text: 'Analyser l’enregistrement'});

    async function readScore() {
      score = scoreInput.files[0] || null; parts = null; partField.hidden = true; error.textContent = '';
      tempoHint.textContent = 'Laisse vide pour suivre le tempo écrit dans la partition.';
      if (!score) return;
      status.textContent = 'Lecture de la partition…';
      try {
        const read = await api.readScore({reference_name: score.name, reference_b64: await b64(score)});
        parts = read.parts;
        part.replaceChildren(...parts.map(p => h('option', {value: p.id, text: `${p.name} · ${fmt.plural(p.notes, 'note', 'notes')}, de ${noteName(p.lowest)} à ${noteName(p.highest)}`})));
        partField.hidden = parts.length < 2;
        const written = [...new Set(read.tempos.map(t => fmt.num(t.bpm, 0)))];
        tempoHint.textContent = `Tempo écrit : ${written.join(', ') || 'aucun'} (120 par défaut si la partition n’en indique pas). Laisse vide pour le suivre.`;
        if (!piece.value) piece.value = score.name.replace(/\.[^.]+$/, '').slice(0, 80);
        status.textContent = `Partition lue : ${parts.map(p => `${p.name} (${fmt.plural(p.notes, 'note', 'notes')})`).join(', ')}.`;
      } catch (e) {
        score = null; status.textContent = ''; error.textContent = e.message;
      }
    }

    function parseList() {
      const rows = listInput.value.split(/\r?\n/).map(l => l.trim()).filter(Boolean);
      if (!rows.length) throw new Error('Écris au moins une note attendue.');
      return rows.map((line, i) => {
        const [t, m, extra] = line.split(/\s*;\s*|\s+/);
        const time = Number(String(t).replace(',', '.')), midi = Number(m);
        if (extra !== undefined || !Number.isFinite(time) || !Number.isInteger(midi)) throw new Error(`Ligne ${i + 1} illisible : écris « instant ; note MIDI », par exemple « 0,50 ; 76 ».`);
        return [time, midi];
      });
    }

    async function send(e) {
      e.preventDefault();
      error.textContent = '';
      const byScore = !scoreBox.hidden;
      try {
        if (!audio) throw new Error('Choisis l’enregistrement à analyser (WAV ou FLAC).');
        if (!/\.(wav|flac)$/i.test(audio.name)) throw new Error('Formats acceptés : WAV ou FLAC (pas de MP3 : la compression déforme les attaques).');
        if (audio.size > MAX_AUDIO) throw new Error('Enregistrement trop lourd (12 Mo au plus, soit environ une minute en qualité CD).');
        if (!instrument.value) throw new Error('Choisis ton instrument.');
        if (!piece.value.trim()) throw new Error('Donne un nom au morceau.');
        if (byScore && !score) throw new Error('Choisis la partition, ou passe à une liste de notes.');
        if (byScore && parts && parts.length > 1 && !part.value) throw new Error('Choisis la partie que tu as jouée.');
        if (!confirm.checked) throw new Error('Confirme que la partition et le tempo correspondent à cet enregistrement.');
      } catch (err) { error.textContent = err.message; return; }
      const body = {learner: ctx.id, instrument: instrument.value, piece: piece.value.trim(), confirmed: true};
      try {
        if (byScore) Object.assign(body, {reference_name: score.name, reference_b64: await b64(score), part: parts && parts.length > 1 ? part.value : null,
          tempo_bpm: tempo.value ? Number(tempo.value) : null, start_s: Number(start.value || 0)});
        else body.notes = parseList();
      } catch (err) { error.textContent = err.message; return; }
      submit.disabled = true; submit.textContent = 'Analyse en cours…';
      status.textContent = 'Analyse en cours : le réseau lit l’enregistrement par fenêtres de 4 secondes.';
      try {
        body.audio_b64 = await b64(audio);
        const a = await api.analyseTake(body);
        status.textContent = `Analyse enregistrée : ${a.piece}, essai ${a.attempt}.`;
        confirm.checked = false;
        done(a);
      } catch (err) {
        status.textContent = '';
        error.textContent = err.code === 'partie' ? `${err.message} Choisis la partie dans la liste.` : err.message;
        if (err.kind === 'network') error.textContent = err.message;
      } finally { submit.disabled = false; submit.textContent = 'Analyser l’enregistrement'; }
    }

    return h('form', {class: 'panel coord-form', novalidate: true, onsubmit: send},
      field('c-audio', 'Enregistrement (WAV ou FLAC)', audioInput, `Entre 4 et ${st.max_seconds} secondes, 16 kHz ou plus, une seule ligne mélodique jouée.`),
      h('div', {class: 'field'}, h('label', {for: 'c-instrument', text: 'Instrument'}), instrument,
        h('p', {class: 'hint', id: 'c-instrument-aide', text: 'Cordes frottées, bois et cuivres : les seules familles que le réseau a entendues. Piano, voix et guitare ne sont pas pris en charge.'})),
      field('c-piece', 'Morceau', piece),
      h('fieldset', {class: 'coord-ref'}, h('legend', {text: 'Ce que tu devais jouer'}), mode('partition'), mode('liste')),
      scoreBox, listBox,
      h('label', {class: 'check'}, confirm, 'La partition, la partie et le tempo correspondent bien à cet enregistrement. Le réseau ne vérifie pas qu’il s’agit du même morceau.'),
      error, h('div', {class: 'actions'}, submit), status);
  }

  // ---------------------------------------------------------------- Résultat
  function report(a) {
    const s = a.summary;
    const reading = s.median_offset_ms < -s.tolerance_ms ? 'globalement en avance' : s.median_offset_ms > s.tolerance_ms ? 'globalement en retard' : 'globalement à l’heure';
    const ref = a.reference.kind === 'partition' ? `partition ${a.reference.name}${a.reference.part ? `, partie ${a.reference.part}` : ''}${a.reference.tempo_bpm ? `, tempo ${fmt.num(a.reference.tempo_bpm, 0)}` : ', tempo écrit'}`
      : 'liste de notes saisie';
    return [
      h('h2', {text: `${a.piece} · essai ${a.attempt}`}),
      h('p', {class: 'fine', text: `${fmt.dateTime(a.created_at)} · ${NAMES[a.instrument] || a.instrument} · ${ref}`}),
      s.alignment_suspect ? h('p', {class: 'notice', role: 'note', text: 'Écarts très grands : l’instant de la première note, la partie ou le tempo est sans doute faux. Corrige-les avant d’en tirer une conclusion.'}) : null,
      h('ul', {class: 'facts', style: 'list-style:none;padding:0'},
        h('li', {}, h('strong', {text: fmt.pct(s.within_tolerance)}), `des notes à moins de ${s.tolerance_ms} ms`),
        h('li', {}, h('strong', {text: signed(s.median_offset_ms)}), `écart médian, ${reading}`),
        h('li', {}, h('strong', {text: `${fmt.num(s.mean_absolute_offset_ms, 0)} ms`}), 'écart moyen, sans le signe'),
        h('li', {}, h('strong', {text: `${fmt.num(s.dispersion_ms, 0)} ms`}), 'dispersion (régularité)')),
      h('p', {text: `${fmt.plural(s.notes, 'note analysée', 'notes analysées')} : ${fmt.plural(s.early, 'en avance', 'en avance')}, ${fmt.plural(s.late, 'en retard', 'en retard')} de plus de ${s.tolerance_ms} ms.${a.reference.ignored_after_end ? ` ${fmt.plural(a.reference.ignored_after_end, 'note attendue tombait', 'notes attendues tombaient')} après la fin de l’enregistrement : non analysées.` : ''}`}),
      plot(a.notes, s.tolerance_ms),
      fusionView(a.fusion),
      h('details', {class: 'more'}, h('summary', {text: 'Note par note'}),
        h('div', {class: 'more-body table-wrap'}, h('table', {class: 'est-table'},
          h('caption', {class: 'sr-only', text: 'Écart mesuré pour chaque note attendue'}),
          h('thead', {}, h('tr', {}, ['Note', 'Instant attendu', 'Écart', 'Lecture'].map(t => h('th', {scope: 'col', text: t})))),
          h('tbody', {}, a.notes.map(n => h('tr', {}, h('th', {scope: 'row', text: noteName(n.midi)}), h('td', {text: `${fmt.num(n.expected_s, 2)} s`}),
            h('td', {text: signed(n.offset_ms)}), h('td', {text: Math.abs(n.offset_ms) <= s.tolerance_ms ? 'dans la tolérance' : n.offset_ms < 0 ? 'en avance' : 'en retard'}))))))),
      h('p', {class: 'fine', text: `Provenance : réseau de coordination ${a.model_sha256.slice(0, 12)}, enregistrement de ${fmt.num(a.audio.seconds, 1)} s à ${fmt.num(a.audio.sample_rate / 1000, 1)} kHz (empreinte ${a.audio.sha256.slice(0, 12)}, le son n’est pas conservé), format ${a.schema}.`}),
    ];
  }

  // Bilan croisé : partition, coordination, essais précédents et historique Pupitre réunis par des règles explicites.
  const MODALITY = {partition: 'Référence musicale',coordination: 'Coordination (réseau du collègue)', essais_precedents: 'Tes essais précédents sur cette partition',
    historique_pupitre: 'Ton historique Pupitre', partition_optique: 'Image de partition (OMR optique)'};
  function estimate(e, label) {
    if (!e) return null;
    if (e.status === 'ok' && e.p != null) return `${label} : ${fmt.pct(e.p)}${e.p_min != null ? ` (ses cinq versions : ${fmt.pct(e.p_min)} à ${fmt.pct(e.p_max)})` : ''}`;
    return `${label} : pas d’estimation${e.explanation ? ` (${e.explanation.replace(/\.$/, '')})` : ''}`;
  }
  function fusionView(f) {
    if (!f) return h('section', {class: 'stack fusion', 'aria-labelledby': 'bilan'}, h('h3', {id: 'bilan', text: 'Bilan croisé'}),
      h('p', {class: 'fine', text: 'Bilan croisé indisponible pour cette analyse : les mesures ci-dessus restent valables.'}));
    const r = f.recommendation, t = f.trend;
    const trend = t ? `Par rapport à ton essai ${t.previous_attempt} : ${t.verdict} (écart moyen ${signed(t.delta_mean_abs_ms)}). ${t.verdict === 'stable' ? 'La variation reste dans la marge d’erreur du réseau.' : ''}`
      : 'Premier essai sur cette partition : pas encore de tendance.';
    const flagged = (f.cross || []).filter(c => c.mean_abs_ms != null);
    return h('section', {class: 'stack fusion', 'aria-labelledby': 'bilan'},
      h('h3', {id: 'bilan', text: 'Bilan croisé'}),
      h('p', {class: 'fusion-focus'}, h('strong', {text: f.focus.label}), f.focus.explanation ? ` · ${f.focus.explanation}` : ''),
      f.focus.code === 'abstention' ? null : h('p', {text: trend}),
      r ? h('div', {class: 'stack fusion-reco'},
        h('p', {}, 'À travailler dans Pupitre : ', h('a', {href: r.href, text: `${r.title}, niveau ${r.level}`}), '.'),
        h('ul', {class: 'fine', style: 'margin:0'},
          r.multimodal ? h('li', {}, h('strong', {text: r.multimodal.status === 'ok' ? `Probabilité de réussite — MultimodalGRU : ${fmt.pct(r.multimodal.p)}` : `MultimodalGRU : pas d’estimation (${r.multimodal.explanation || 'abstention'})`}),
            r.multimodal.status === 'ok' && r.multimodal.without_this_analysis != null ? ` · sans cette analyse : ${fmt.pct(r.multimodal.without_this_analysis)} (fusion neuronale : la coordination de cette analyse entre dans le réseau)` : '',
            r.multimodal.status === 'ok' ? DS.modalityChips(r.multimodal.modalities) : null) : null,
          h('li', {text: estimate(r.formula, 'Formule Elo (référence des décisions)')}),
          h('li', {text: estimate(r.neural, 'Ancien réseau EnhancedGRU (référence historique)')}),
          h('li', {text: r.why}))) : null,
      h('details', {class: 'more'}, h('summary', {text: 'Ce qui a servi à ce bilan'}), h('div', {class: 'more-body stack'},
        h('ul', {}, Object.entries(f.modalities).map(([k, m]) => h('li', {}, h('strong', {text: `${MODALITY[k] || k} : `}), `${m.status}${m.source ? ` · ${m.source}` : ''}`))),
        f.score ? h('p', {text: `Lecture de la référence : ${fmt.plural(f.score.notes, 'note', 'notes')}${f.score.notes_per_second ? `, ${fmt.num(f.score.notes_per_second, 1)} notes par seconde` : ''}, étendue ${f.score.range_semitones} demi-tons ; passages exigeants repérés : ${fmt.plural(f.score.demanding.rapides, 'note rapide', 'notes rapides')}, ${fmt.plural(f.score.demanding.sauts, 'saut', 'sauts')}, ${fmt.plural(f.score.demanding.reprises, 'reprise', 'reprises')}.`}) : null,
        flagged.length ? h('div', {class: 'table-wrap'}, h('table', {class: 'est-table'},
          h('caption', {text: 'Partition croisée avec la coordination : écart moyen par type de passage'}),
          h('thead', {}, h('tr', {}, ['Passage', 'Notes', 'Écart moyen', 'Ailleurs', 'Lecture'].map(x => h('th', {scope: 'col', text: x})))),
          h('tbody', {}, flagged.map(c => h('tr', {}, h('th', {scope: 'row', text: c.label}), h('td', {text: String(c.notes)}),
            h('td', {text: `${fmt.num(c.mean_abs_ms, 0)} ms`}), h('td', {text: `${fmt.num(c.others_mean_abs_ms, 0)} ms`}), h('td', {text: c.reason})))))) : null,
        h('p', {class: 'fine', text: `${f.version} · ${f.kind}. ${f.validation} ${f.effect}`}))));
  }

  // Écart (ms, négatif = en avance) en fonction de l'instant attendu ; la bande marque la tolérance.
  function plot(notes, tol) {
    const W = 640, H = 220, L = 54, R = 12, T = 12, B = 30, lim = 500;
    const t0 = notes[0].expected_s, t1 = Math.max(notes[notes.length - 1].expected_s, t0 + 1);
    const x = t => L + (t - t0) / (t1 - t0) * (W - L - R);
    const y = v => T + (lim - Math.max(-lim, Math.min(lim, v))) / (2 * lim) * (H - T - B);
    const early = notes.filter(n => n.offset_ms < -tol).length, late = notes.filter(n => n.offset_ms > tol).length;
    const g = svg('svg', {class: 'coord-plot', viewBox: `0 0 ${W} ${H}`, role: 'img',
      'aria-label': `Écart de chaque note : ${notes.length - early - late} dans la tolérance, ${early} en avance, ${late} en retard.`},
      svg('rect', {class: 'band', x: L, y: y(tol), width: W - L - R, height: y(-tol) - y(tol)}),
      svg('line', {class: 'zero', x1: L, x2: W - R, y1: y(0), y2: y(0)}),
      svg('line', {class: 'axis', x1: L, x2: L, y1: T, y2: H - B}),
      svgText(L - 6, y(400) + 4, '+400', {'text-anchor': 'end'}), svgText(L - 6, y(0) + 4, '0', {'text-anchor': 'end'}), svgText(L - 6, y(-400) + 4, '−400', {'text-anchor': 'end'}),
      svgText(L, H - 8, `${fmt.num(t0, 1)} s`), svgText(W - R, H - 8, `${fmt.num(t1, 1)} s`, {'text-anchor': 'end'}),
      notes.map(n => svg('circle', {cx: x(n.expected_s), cy: y(n.offset_ms), r: 4.5, class: Math.abs(n.offset_ms) <= tol ? 'is-ok' : n.offset_ms < 0 ? 'is-early' : 'is-late'})));
    return h('figure', {class: 'stack'}, g,
      h('figcaption', {class: 'coord-key'}, h('span', {}, h('i', {class: 'is-ok'}), `à moins de ${tol} ms`), h('span', {}, h('i', {class: 'is-early'}), 'en avance (bas)'),
        h('span', {}, h('i', {class: 'is-late'}), 'en retard (haut)'), h('span', {text: 'Écarts en millisecondes, limités à ±500.'})));
  }

  function validity(st) {
    const v = st.original_validation;
    return h('details', {class: 'more'}, h('summary', {text: 'Ce que vaut cette mesure'}), h('div', {class: 'more-body stack'},
      h('p', {text: `Le réseau a été validé par l’équipe sur ${fmt.num(v.clips, 0)} extraits URMP (${fmt.num(v.notes, 0)} notes) dont on avait décalé les notes artificiellement : écart moyen de ${fmt.num(v.mean_absolute_error_ms, 0)} ms entre décalage réel et décalage estimé, ${fmt.num(v.within_80ms_percent, 1)} % des notes à moins de 80 ms.`}),
      h('p', {text: 'Il n’a jamais été validé sur des élèves ni sur des prises d’apprentissage : sur ton enregistrement, le chiffre est une estimation, pas une note.'}),
      h('p', {text: 'Chaque analyse est rangée dans ton profil, avec la partition, la date, l’instrument et la version du réseau. Elle part avec l’export de tes données. Elle ne change ni tes niveaux, ni tes séances, ni les conseils de DÉCLIC.'})));
  }
})(window.DS);
