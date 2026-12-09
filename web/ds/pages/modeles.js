'use strict';
/* Laboratoire : modèles prédictifs d'O08. Benchmark synthétique final (Kaggle T4), reproduction locale exacte des prédictions,
   rejeu sur l'historique réel, politique de décision. Les figures sont celles exportées par le benchmark, non redessinées. */
(function (DS) {
  const {h, fmt} = DS;
  DS.boot({page: 'labo', title: 'Modèles prédictifs', needsProfile: false, load});
  const n3 = v => v == null ? '—' : Number(v).toFixed(3);
  const pc = v => v == null ? '—' : `${(100 * v).toFixed(1)} %`;
  async function load() {
    const d = await DS.call('/api/learn/models');
    const b = d.benchmark || {}, M = b.metrics || [];
    const agg = {};
    M.forEach(r => { (agg[r.model] = agg[r.model] || []).push(r); });
    const mean = (rs, k) => rs.reduce((a, r) => a + r[k], 0) / rs.length;
    const order = ['MultimodalGRU', 'TimeAwareGRU', 'EnhancedGRU', 'ML_all', 'Elo'].filter(m => agg[m]);
    const repro = d.kaggle_reproduction, real = d.real_history_replay, P = d.decision_policy;
    const table = (caption, head, body) => h('div', {class: 'table-wrap'}, h('table', {class: 'est-table'}, h('caption', {text: caption}),
      h('thead', {}, h('tr', {}, head.map(x => h('th', {scope: 'col', text: x})))), h('tbody', {}, body.map(r => h('tr', {}, r.map((c, i) => i ? h('td', {text: c}) : h('th', {scope: 'row', text: c})))))));
    const fig = (name, alt) => b.figures && b.figures.includes(name) ? h('figure', {class: 'panel'}, h('img', {src: `/web/assets/multimodal-gru/${name}`, alt, style: 'width:100%;height:auto'}), h('figcaption', {class: 'fine', text: alt})) : null;
    const rc = real && real.elo_and_multimodal_common;
    return h('div', {class: 'page'},
      h('header', {class: 'page-head'}, h('h1', {text: 'Modèles prédictifs d’O08'}),
        h('p', {text: 'Ce que prédit chaque modèle, sur quelles données il a été mesuré, et lequel décide dans Pupitre.'})),
      h('section', {class: 'panel stack'}, h('h2', {text: 'Qui décide ?'}),
        h('p', {}, h('strong', {text: 'Décisions pédagogiques : '}), P.decisions, '.'),
        h('p', {}, h('strong', {text: 'Prédiction principale affichée : '}), 'MultimodalGRU (expérimental), avec la formule Elo en repli explicite.'),
        h('p', {class: 'notice', text: P.reason})),
      h('section', {class: 'stack', style: 'margin-top:24px'}, h('h2', {text: '1. Benchmark synthétique final (Kaggle T4)'}),
        h('p', {class: 'hint', text: '1 000 apprenants simulés, 22 747 tentatives de test chez 150 apprenants jamais vus. Données synthétiques uniquement : ce n’est pas une validation sur des élèves.'}),
        table('Moyenne des deux initialisations (42, 83) ; Elo et ML sont déterministes', ['Modèle', 'Perte log.', 'Brier', 'AUC', 'Exactitude', 'Exactitude équilibrée', 'F1', 'Calibration (ECE)'],
          order.map(m => [m === 'ML_all' ? 'HistGradientBoosting multimodal' : m, n3(mean(agg[m], 'logloss')), n3(mean(agg[m], 'brier')), pc(mean(agg[m], 'auc')), pc(mean(agg[m], 'accuracy')),
            pc(mean(agg[m], 'balanced_accuracy')), pc(mean(agg[m], 'f1')), pc(mean(agg[m], 'ece'))])),
        table('Gain de perte logarithmique de MultimodalGRU, IC 95 % bootstrap par apprenant', ['Comparé à', 'Gain', 'IC bas', 'IC haut'],
          (b.paired_bootstrap || []).map(r => [r.comparator === 'ML_all' ? 'HistGradientBoosting multimodal' : r.comparator, n3(r.logloss_gain), n3(r.ci_low), n3(r.ci_high)])),
        fig('01_logloss_brier.png', 'Perte logarithmique et score de Brier par modèle (figure exportée par le benchmark)'),
        fig('03_roc_calibration.png', 'Courbes ROC et de calibration (figure exportée)'),
        fig('06_missing.png', 'Performances avec et sans modalités disponibles (figure exportée)'),
        fig('05_history.png', 'Performance selon la longueur de l’historique (figure exportée)'),
        fig('07_slices.png', 'Résultats par sous-population (figure exportée)')),
      h('section', {class: 'stack', style: 'margin-top:24px'}, h('h2', {text: '2. Le modèle intégré dans Pupitre'}),
        h('p', {text: 'Architecture copiée du code du benchmark, deux checkpoints chargés strictement (23 969 paramètres chacun, empreintes vérifiées). Prédiction = moyenne des deux.'}),
        repro ? table('Reproduction locale des prédictions exportées par Kaggle (CPU)', ['Initialisation', 'Prédictions comparées', 'Écart max', 'Perte log. locale'],
          Object.entries(repro.per_seed).map(([s, r]) => [s, String(r.compared), r.max_abs_diff.toExponential(1), n3(r.logloss_ours)])) : null,
        repro ? h('p', {class: 'fine', text: `Ensemble des deux checkpoints, évalué directement : perte log. ${n3(repro.ensemble.logloss)}, AUC ${pc(repro.ensemble.auc)}, ECE ${pc(repro.ensemble.ece)}.`}) : null,
        h('p', {class: 'fine', text: 'Entrées réelles : historique (comptes par compétence, item, difficulté), temps en jours, stimulus audio de la question, dernière analyse GraphNet antérieure du profil (valeurs hors de la plage d’entraînement refusées). Modalité absente = masque appris pendant l’entraînement.'})),
      real ? h('section', {class: 'stack', style: 'margin-top:24px'}, h('h2', {text: '3. Sur un historique réel (un seul apprenant)'}),
        h('p', {class: 'hint', text: `${real.answers} réponses rejouées en lecture seule, chaque prédiction avec les seules informations antérieures. Une seule personne : cela décrit son historique, sans valider ni invalider un modèle.`}),
        rc ? table(`Sur les ${rc.n} réponses où la formule Elo a aussi répondu`, ['Modèle', 'Perte log.', 'Brier', 'AUC', 'Calibration (ECE)', 'Prédit en moyenne', 'Observé'],
          [['Formule Elo', rc.elo], ['MultimodalGRU', rc.multimodal_gru], ['Taux simple', rc.naive]].map(([k, m]) => [k, n3(m.log_loss), n3(m.brier), pc(m.auc), pc(m.ece), pc(m.mean_p), pc(m.observed)])) : null,
        rc ? h('p', {text: `Différence de perte log. (MultimodalGRU − Elo) : ${n3(rc.multimodal_minus_elo.point)}, IC 95 % [${n3(rc.multimodal_minus_elo.ci95[0])} ; ${n3(rc.multimodal_minus_elo.ci95[1])}] sur ${rc.multimodal_minus_elo.sessions} séances : Elo est meilleur sur cet historique.`}) : null,
        real.by_item_elo_mm && real.by_item_elo_mm['intervalles@1'] ? h('p', {text: `Intervalles niveau 1 : ${pc(real.by_item_elo_mm['intervalles@1'].observed)} de réussites observées ; Elo ${pc(real.by_item_elo_mm['intervalles@1'].elo)}, MultimodalGRU ${pc(real.by_item_elo_mm['intervalles@1'].multimodal_gru)}. La surestimation persiste.`}) : null,
        real.sensitivity_final_question ? h('p', {class: 'fine', text: `Sensibilité aux dix dernières réponses (toutes justes / toutes fausses) : ${pc(real.sensitivity_final_question.last_10_all_right)} / ${pc(real.sensitivity_final_question.last_10_all_wrong)} (base ${pc(real.sensitivity_final_question.base)}). Sur les apprenants simulés, le même test déplace la prédiction d’environ 17 points : cet historique (près de 400 réponses) dépasse largement les séquences d’entraînement (100 à 200).`}) : null) : null,
      h('section', {class: 'stack', style: 'margin-top:24px'}, h('h2', {text: '4. Ce qu’il reste à valider'}),
        h('ul', {}, h('li', {text: 'De vrais apprenants, nombreux, avec un protocole fixé à l’avance (les prédictions affichées sont déjà enregistrées avec leur exposition).'}),
          h('li', {text: 'La correspondance entre la « coordination » simulée et les mesures GraphNet réelles : analogue, pas identique.'}),
          h('li', {text: 'Des historiques plus longs à l’entraînement, ou une fenêtre récente, pour suivre les réponses récentes.'}))));
  }
})(window.DS);
