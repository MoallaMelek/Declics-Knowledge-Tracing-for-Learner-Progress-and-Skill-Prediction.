'use strict';
/* Laboratoire : modèles prédictifs d'O08. Benchmark synthétique final (Kaggle T4), reproduction locale exacte des prédictions,
   rejeu sur l'historique réel, politique de décision. Les figures sont celles exportées par le benchmark, non redessinées.
   Présentation « tableau de bord de recherche » : les valeurs, libellés et phrases sont ceux de la version précédente ;
   seuls la hiérarchie et le regroupement changent. Synthétique et réel sont marqués et teintés différemment. */
(function (DS) {
  const {h, fmt} = DS;
  DS.boot({page: 'labo', title: 'Modèles prédictifs', needsProfile: false, load});
  const n3 = v => v == null ? '—' : Number(v).toFixed(3);
  const pc = v => v == null ? '—' : `${(100 * v).toFixed(1)} %`;
  // Titres neutres des neuf figures exportées (nom de fichier conservé en légende : aucune interprétation ajoutée).
  const FIG = {
    '01_logloss_brier.png': 'Perte logarithmique et score de Brier par modèle (figure exportée par le benchmark)',
    '02_learning.png': 'Courbes d’entraînement (figure exportée)',
    '03_roc_calibration.png': 'Courbes ROC et de calibration (figure exportée)',
    '04_observed.png': 'Prédit contre observé (figure exportée)',
    '05_history.png': 'Performance selon la longueur de l’historique (figure exportée)',
    '06_missing.png': 'Performances avec et sans modalités disponibles (figure exportée)',
    '07_slices.png': 'Résultats par sous-population (figure exportée)',
    '08_counterfactuals.png': 'Tests contrefactuels (figure exportée)',
    '09_incremental.png': 'Apport incrémental (figure exportée)',
  };
  const MAIN_FIGS = ['01_logloss_brier.png', '03_roc_calibration.png', '06_missing.png', '05_history.png', '07_slices.png'];

  function viewer(name) {
    const dlg = h('dialog', {class: 'dlg fig-viewer', 'aria-label': FIG[name] || name},
      h('img', {src: `/web/assets/multimodal-gru/${name}`, alt: FIG[name] || name}),
      h('div', {class: 'fig-viewer-bar'}, h('p', {class: 'fine', text: `${FIG[name] || name} · ${name}`}),
        h('button', {type: 'button', class: 'btn', onclick: () => { dlg.close(); dlg.remove(); }}, DS.icon('close'), 'Fermer')));
    dlg.addEventListener('close', () => dlg.remove());
    dlg.addEventListener('click', e => { if (e.target === dlg) dlg.close(); });
    document.body.append(dlg); dlg.showModal();
    dlg.querySelector('button').focus();
  }

  async function load() {
    const d = await DS.call('/api/learn/models');
    const b = d.benchmark || {}, M = b.metrics || [];
    const agg = {};
    M.forEach(r => { (agg[r.model] = agg[r.model] || []).push(r); });
    const mean = (rs, k) => rs.reduce((a, r) => a + r[k], 0) / rs.length;
    const order = ['MultimodalGRU', 'TimeAwareGRU', 'EnhancedGRU', 'ML_all', 'Elo'].filter(m => agg[m]);
    const repro = d.kaggle_reproduction, real = d.real_history_replay, P = d.decision_policy;
    const table = (caption, head, body, focus) => h('div', {class: 'table-wrap'}, h('table', {class: 'est-table lab-table'}, h('caption', {text: caption}),
      h('thead', {}, h('tr', {}, head.map(x => h('th', {scope: 'col', text: x})))),
      h('tbody', {}, body.map(r => h('tr', {class: focus && r[0] === focus ? 'is-focus' : null}, r.map((c, i) => i ? h('td', {text: c}) : h('th', {scope: 'row', text: c})))))));
    const has = name => b.figures && b.figures.includes(name);
    const figBtn = (name, big) => has(name) ? h('figure', {class: `fig-card${big ? ' is-big' : ''}`},
      h('button', {type: 'button', class: 'fig-open', onclick: () => viewer(name), 'aria-label': `Agrandir : ${FIG[name] || name}`},
        h('img', {src: `/web/assets/multimodal-gru/${name}`, alt: FIG[name] || name, loading: 'lazy', decoding: 'async'})),
      h('figcaption', {class: 'fine', text: FIG[name] || name})) : null;
    const rc = real && real.elo_and_multimodal_common;
    const kpi = (label, value, sub) => h('div', {class: 'kpi'}, h('span', {class: 'kpi-l', text: label}), h('strong', {text: value}), sub ? h('small', {text: sub}) : null);
    const evidence = (kind, text) => h('span', {class: `evidence is-${kind}`}, h('i', {'aria-hidden': 'true'}), text);
    const mm = agg.MultimodalGRU, eloGain = (b.paired_bootstrap || []).find(r => r.comparator === 'Elo');
    const extra = (b.figures || []).filter(f => /\.png$/.test(f));

    return h('div', {class: 'page lab-page'},
      h('header', {class: 'page-head lab-hero'},
        h('p', {class: 'eyebrow'}, DS.icon('lab'), 'Laboratoire scientifique'),
        h('h1', {text: 'Modèles prédictifs d’O08'}),
        h('p', {text: 'Ce que prédit chaque modèle, sur quelles données il a été mesuré, et lequel décide dans Pupitre.'}),
        h('nav', {class: 'lab-toc', 'aria-label': 'Sur cette page'},
          [['#bench', '1. Benchmark synthétique'], ['#integre', '2. Modèle intégré'], ['#reel', '3. Historique réel'], ['#limites', '4. À valider']].map(([href, t]) => h('a', {href, text: t})))),

      h('section', {class: 'decide', 'aria-labelledby': 'decide-t'},
        h('h2', {id: 'decide-t', text: 'Qui décide ?'}),
        h('div', {class: 'decide-grid'},
          h('div', {class: 'decide-col is-rules'}, h('span', {class: 'decide-k', text: 'Décide'}),
            h('p', {}, h('strong', {text: 'Décisions pédagogiques : '}), P.decisions, '.')),
          h('div', {class: 'decide-col is-model'}, h('span', {class: 'decide-k', text: 'Prédit, sans décider'}),
            h('p', {}, h('strong', {text: 'Prédiction principale affichée : '}), 'MultimodalGRU (expérimental), avec la formule Elo en repli explicite.'))),
        h('p', {class: 'notice', text: P.reason})),

      h('section', {class: 'lab-sec is-synthetic', id: 'bench', 'aria-labelledby': 'bench-t'},
        h('header', {class: 'lab-sec-head'}, evidence('synthetic', 'Données synthétiques'), h('h2', {id: 'bench-t', text: '1. Benchmark synthétique final (Kaggle T4)'}),
          h('p', {class: 'hint', text: '1 000 apprenants simulés, 22 747 tentatives de test chez 150 apprenants jamais vus. Données synthétiques uniquement : ce n’est pas une validation sur des élèves.'})),
        mm ? h('div', {class: 'kpis', 'aria-label': 'MultimodalGRU, moyenne des deux initialisations'},
          kpi('MultimodalGRU · perte log.', n3(mean(mm, 'logloss')), 'moins = mieux'),
          kpi('AUC', pc(mean(mm, 'auc'))),
          kpi('Calibration (ECE)', pc(mean(mm, 'ece'))),
          eloGain ? kpi('Gain de perte log. contre Elo', n3(eloGain.logloss_gain), `IC 95 % [${n3(eloGain.ci_low)} ; ${n3(eloGain.ci_high)}]`) : null) : null,
        table('Moyenne des deux initialisations (42, 83) ; Elo et ML sont déterministes', ['Modèle', 'Perte log.', 'Brier', 'AUC', 'Exactitude', 'Exactitude équilibrée', 'F1', 'Calibration (ECE)'],
          order.map(m => [m === 'ML_all' ? 'HistGradientBoosting multimodal' : m, n3(mean(agg[m], 'logloss')), n3(mean(agg[m], 'brier')), pc(mean(agg[m], 'auc')), pc(mean(agg[m], 'accuracy')),
            pc(mean(agg[m], 'balanced_accuracy')), pc(mean(agg[m], 'f1')), pc(mean(agg[m], 'ece'))]), 'MultimodalGRU'),
        table('Gain de perte logarithmique de MultimodalGRU, IC 95 % bootstrap par apprenant', ['Comparé à', 'Gain', 'IC bas', 'IC haut'],
          (b.paired_bootstrap || []).map(r => [r.comparator === 'ML_all' ? 'HistGradientBoosting multimodal' : r.comparator, n3(r.logloss_gain), n3(r.ci_low), n3(r.ci_high)])),
        h('div', {class: 'fig-grid'}, MAIN_FIGS.map((f, i) => figBtn(f, i < 2))),
        extra.length ? h('details', {class: 'more fig-all'}, h('summary', {text: `Les ${extra.length} figures exportées par le benchmark`}),
          h('div', {class: 'fig-thumbs'}, extra.map(f => figBtn(f, false)))) : null),

      h('section', {class: 'lab-sec is-integration', id: 'integre', 'aria-labelledby': 'int-t'},
        h('header', {class: 'lab-sec-head'}, evidence('repro', 'Reproduction locale'), h('h2', {id: 'int-t', text: '2. Le modèle intégré dans Pupitre'}),
          h('p', {text: 'Architecture copiée du code du benchmark, deux checkpoints chargés strictement (23 969 paramètres chacun, empreintes vérifiées). Prédiction = moyenne des deux.'})),
        repro ? table('Reproduction locale des prédictions exportées par Kaggle (CPU)', ['Initialisation', 'Prédictions comparées', 'Écart max', 'Perte log. locale'],
          Object.entries(repro.per_seed).map(([s, r]) => [s, String(r.compared), r.max_abs_diff.toExponential(1), n3(r.logloss_ours)])) : null,
        repro ? h('p', {class: 'fine', text: `Ensemble des deux checkpoints, évalué directement : perte log. ${n3(repro.ensemble.logloss)}, AUC ${pc(repro.ensemble.auc)}, ECE ${pc(repro.ensemble.ece)}.`}) : null,
        h('p', {class: 'fine', text: 'Entrées réelles : historique (comptes par compétence, item, difficulté), temps en jours, stimulus audio de la question, dernière analyse GraphNet antérieure du profil (valeurs hors de la plage d’entraînement refusées). Modalité absente = masque appris pendant l’entraînement.'})),

      real ? h('section', {class: 'lab-sec is-real', id: 'reel', 'aria-labelledby': 'real-t'},
        h('header', {class: 'lab-sec-head'}, evidence('real', 'Historique réel · un apprenant'), h('h2', {id: 'real-t', text: '3. Sur un historique réel (un seul apprenant)'}),
          h('p', {class: 'hint', text: `${real.answers} réponses rejouées en lecture seule, chaque prédiction avec les seules informations antérieures. Une seule personne : cela décrit son historique, sans valider ni invalider un modèle.`})),
        rc ? h('div', {class: 'kpis'}, kpi('Formule Elo · perte log.', n3(rc.elo.log_loss)), kpi('MultimodalGRU · perte log.', n3(rc.multimodal_gru.log_loss)),
          kpi('Différence (MultimodalGRU − Elo)', n3(rc.multimodal_minus_elo.point), `IC 95 % [${n3(rc.multimodal_minus_elo.ci95[0])} ; ${n3(rc.multimodal_minus_elo.ci95[1])}]`)) : null,
        rc ? table(`Sur les ${rc.n} réponses où la formule Elo a aussi répondu`, ['Modèle', 'Perte log.', 'Brier', 'AUC', 'Calibration (ECE)', 'Prédit en moyenne', 'Observé'],
          [['Formule Elo', rc.elo], ['MultimodalGRU', rc.multimodal_gru], ['Taux simple', rc.naive]].map(([k, m]) => [k, n3(m.log_loss), n3(m.brier), pc(m.auc), pc(m.ece), pc(m.mean_p), pc(m.observed)])) : null,
        rc ? h('p', {text: `Différence de perte log. (MultimodalGRU − Elo) : ${n3(rc.multimodal_minus_elo.point)}, IC 95 % [${n3(rc.multimodal_minus_elo.ci95[0])} ; ${n3(rc.multimodal_minus_elo.ci95[1])}] sur ${rc.multimodal_minus_elo.sessions} séances : Elo est meilleur sur cet historique.`}) : null,
        real.by_item_elo_mm && real.by_item_elo_mm['intervalles@1'] ? h('p', {text: `Intervalles niveau 1 : ${pc(real.by_item_elo_mm['intervalles@1'].observed)} de réussites observées ; Elo ${pc(real.by_item_elo_mm['intervalles@1'].elo)}, MultimodalGRU ${pc(real.by_item_elo_mm['intervalles@1'].multimodal_gru)}. La surestimation persiste.`}) : null,
        real.sensitivity_final_question ? h('p', {class: 'fine', text: `Sensibilité aux dix dernières réponses (toutes justes / toutes fausses) : ${pc(real.sensitivity_final_question.last_10_all_right)} / ${pc(real.sensitivity_final_question.last_10_all_wrong)} (base ${pc(real.sensitivity_final_question.base)}). Sur les apprenants simulés, le même test déplace la prédiction d’environ 17 points : cet historique (près de 400 réponses) dépasse largement les séquences d’entraînement (100 à 200).`}) : null) : null,

      h('section', {class: 'lab-sec is-limits', id: 'limites', 'aria-labelledby': 'lim-t'},
        h('header', {class: 'lab-sec-head'}, evidence('limits', 'Limites'), h('h2', {id: 'lim-t', text: '4. Ce qu’il reste à valider'})),
        h('ul', {class: 'limits'}, h('li', {text: 'De vrais apprenants, nombreux, avec un protocole fixé à l’avance (les prédictions affichées sont déjà enregistrées avec leur exposition).'}),
          h('li', {text: 'La correspondance entre la « coordination » simulée et les mesures GraphNet réelles : analogue, pas identique.'}),
          h('li', {text: 'Des historiques plus longs à l’entraînement, ou une fenêtre récente, pour suivre les réponses récentes.'}))));
  }
})(window.DS);
