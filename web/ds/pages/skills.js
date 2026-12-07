'use strict';
/* Compétences : ce que tu réussis, observé sur tes réponses. Aucune note globale, aucun radar : une réussite récente
   par compétence, le repère du hasard, la quantité de pratique et les niveaux atteints. Rien n'est affiché comme une
   mesure quand les données sont insuffisantes (le serveur exige au moins 6 réponses d'entraînement). */
(function (DS) {
  const {h, api, fmt, icon, titleOf} = DS;
  const SESSION = '/web/seance.html';
  const BLURB = {hauteur: 'Distinguer un son plus aigu d’un son plus grave.', intervalles: 'Reconnaître l’écart entre deux notes.', accords: 'Entendre la couleur d’un accord.',
    memoire: 'Retenir une mélodie et la comparer à une autre.', reproduction: 'Rejouer au clavier ce que tu viens d’entendre.', pulsation: 'Garder un tempo régulier.',
    rythme: 'Percevoir et reproduire des rythmes.', lecture: 'Lire une note sur la portée.', tonalite: 'Situer une note ou un accord dans sa tonalité.'};

  DS.boot({page: 'skills', title: 'Compétences', needsProfile: true, load});

  async function load(ctx) {
    const [cat, p] = await Promise.all([api.catalog(), api.progress(ctx.id)]);
    if (ctx.stale()) return null;
    if (!p.totals.answers) return h('div', {class: 'page'}, header(), h('div', {class: 'empty'}, h('h2', {text: 'Tes compétences apparaîtront ici'}),
      h('p', {text: 'Elles se construisent à partir de tes réponses. Commence par l’évaluation initiale ou une première séance.'}), h('a', {class: 'btn btn-primary', href: '/web/aujourdhui.html', text: 'Aller à Aujourd’hui'})));
    const bySkill = Object.fromEntries(p.skills.map(s => [s.id, s]));
    const mastery = p.mastery.filter(m => m.status !== 'mesure');
    const strong = new Set(p.strengths), weak = new Set(p.weaknesses);
    const rated = p.skills.filter(s => s.status === 'evalue').length;
    return h('div', {class: 'page'}, header(),
      h('p', {class: 'lead', text: rated ? `${rated} compétence${rated > 1 ? 's' : ''} sur ${cat.skills.length} ${rated > 1 ? 'ont' : 'a'} assez de réponses pour être lue${rated > 1 ? 's' : ''}. Les autres se précisent au fil de tes séances.` : 'Pas encore assez de réponses pour lire tes compétences : il en faut au moins 6 par compétence.'}),
      h('h2', {class: 'sr-only', text: 'Compétences par domaine'}), h('ul', {style: 'margin-top:24px'}, cat.skills.map(sk => skillRow(sk, bySkill[sk.id], cat, mastery, p, strong, weak))),
      h('aside', {class: 'notice', style: 'margin-top:32px'}, h('strong', {text: 'Comment lire ces chiffres. '}),
        'La réussite est calculée sur tes 20 dernières réponses de la compétence. Le repère vertical marque ce que donnerait le hasard (par exemple 50 % quand il y a deux choix). ' +
        'Quand tu passes à un niveau plus difficile, la réussite baisse normalement : ce n’est pas une régression.'));
  }
  const header = () => h('header', {class: 'page-head'}, h('h1', {text: 'Compétences'}), h('p', {text: 'Ce que tu réussis, d’après tes réponses. Aucune note globale : chaque compétence est lue séparément.'}));

  function skillRow(sk, s, cat, mastery, p, strong, weak) {
    const exs = cat.exercises.filter(e => e.skill === sk.id && e.mastery_window != null);
    const meas = cat.exercises.filter(e => e.skill === sk.id && e.mastery_window == null);
    const lv = mastery.filter(m => exs.some(e => e.id === m.exercise));
    const done = lv.filter(m => m.status === 'maitrise' || m.covered_by).length;
    const errs = (p.recurring_errors || []).filter(x => exs.concat(meas).some(e => e.id === x.exercise));
    const read = s && s.status === 'evalue';
    const target = exs.map(e => ({e, f: p.frontier[e.id]})).find(x => x.f && x.f.level != null && x.f.available) || (exs[0] && {e: exs[0], f: p.frontier[exs[0].id]});
    const tags = [];
    if (strong.has(sk.id)) tags.push(h('span', {class: 'tag tag-strong', text: 'point fort'}));
    if (weak.has(sk.id)) tags.push(h('span', {class: 'tag tag-work', text: 'à travailler'}));

    let summary;
    if (!s || !s.attempts) summary = h('p', {class: 'muted', text: 'Pas encore pratiquée.'});
    else if (!read) summary = h('p', {class: 'muted', text: `${fmt.plural(s.attempts, 'réponse', 'réponses')} pour l’instant : il en faut au moins 6 pour lire cette compétence.`});
    else summary = h('div', {},
      h('div', {class: 'skill-measure'}, h('strong', {text: fmt.pct(s.recent_rate)}),
        h('div', {class: 'meter', role: 'img', 'aria-label': `Réussite récente ${fmt.pct(s.recent_rate)}, hasard ${fmt.pct(s.chance)}`}, h('i', {style: `width:${s.recent_rate * 100}%`}), h('b', {style: `left:calc(${s.chance * 100}% - 1px)`, title: 'Repère du hasard'}))),
      h('p', {class: 'fine', text: `de réussite sur tes ${s.recent_count} dernières réponses ; le hasard donnerait environ ${fmt.pct(s.chance)}.`}));

    const details = h('details', {class: 'more'}, h('summary', {text: 'Voir le détail'}), h('div', {class: 'more-body stack'},
      s && s.attempts ? h('p', {text: `${fmt.plural(s.attempts, 'réponse', 'réponses')} d’entraînement au total${s.last_practiced ? `, dernière pratique ${fmt.ago(s.last_practiced)}` : ''}.`}) : null,
      lv.length ? h('div', {}, h('h4', {text: 'Niveaux'}), h('div', {class: 'divide', style: 'margin-top:8px'}, exs.map(e => {
        const ms = mastery.filter(m => m.exercise === e.id), f = p.frontier[e.id];
        return h('div', {class: 'row'}, h('div', {class: 'row-main'}, h('h5', {text: titleOf(e.id)}),
          DS.viz.levelButtons(ms, f, {onPick: m => { location.href = `${SESSION}?exercise=${encodeURIComponent(e.id)}&level=${m.level}`; }})));
      }))) : null,
      s && s.trend ? h('p', {class: 'fine', text: `Comparaison indicative : sur la première moitié de ta pratique, ${fmt.pct(s.trend.first_rate)} de réussite au niveau moyen ${fmt.num(s.trend.first_mean_level)} ; sur la seconde, ${fmt.pct(s.trend.second_rate)} au niveau moyen ${fmt.num(s.trend.second_mean_level)}. Monter de niveau fait baisser la réussite : regarde les deux chiffres ensemble.`}) : null,
      errs.length ? h('div', {}, h('h4', {text: 'Erreurs qui reviennent'}), h('ul', {class: 'stack', style: 'margin-top:8px'}, errs.map(x => h('li', {text: `${titleOf(x.exercise)} : ${DS.tu(x.error)} (${fmt.plural(x.count, 'fois', 'fois')}).`})))) : null,
      meas.length ? h('p', {class: 'fine', text: `Mesure associée : ${meas.map(e => titleOf(e.id)).join(', ')}.${sk.id === 'hauteur' && p.pitch_threshold ? ` Ton dernier seuil estimé : environ ${fmt.num(p.pitch_threshold.threshold_cents)} cents (${p.pitch_threshold.reliability}).` : ''}`}) : null));

    // Quatre lectures distinctes : réussite observée, niveaux, quantité de pratique, difficultés.
    const levels = lv.length ? h('div', {class: 'skill-levels'},
      DS.beats(lv.map(m => m.status === 'maitrise' || m.covered_by ? 'on' : ''), {label: `${done} niveau${done > 1 ? 'x' : ''} acquis sur ${lv.length}`}),
      h('span', {class: 'fine', text: `${done} niveau${done > 1 ? 'x' : ''} acquis sur ${lv.length}`})) : null;
    const amount = s && s.attempts ? `${fmt.plural(s.attempts, 'réponse', 'réponses')}${s.last_practiced ? ` · ${fmt.ago(s.last_practiced)}` : ''}` : '';
    const trouble = errs.length ? `${fmt.plural(errs.length, 'erreur qui revient', 'erreurs qui reviennent')} (détail ci-dessous)` : '';
    return h('li', {class: 'skill', 'data-family': DS.family(sk.id)}, h('span', {class: 'fam-field', 'aria-hidden': 'true'}, DS.motif(sk.id)),
      h('div', {class: 'row-main'}, h('h3', {}, sk.label, ' ', ...tags), h('p', {class: 'ex-sub', text: BLURB[sk.id] || ''}), summary, levels,
        amount || trouble ? h('p', {class: 'fine', text: [amount, trouble].filter(Boolean).join(' · ')}) : null, details),
      target ? h('div', {class: 'ex-act'}, h('a', {class: 'btn', 'aria-label': `S’entraîner : ${sk.label}`, href: `${SESSION}?exercise=${encodeURIComponent(target.e.id)}&level=${target.f && target.f.level != null ? target.f.level : 1}`, text: 'S’entraîner'})) : null);
  }
})(window.DS);
