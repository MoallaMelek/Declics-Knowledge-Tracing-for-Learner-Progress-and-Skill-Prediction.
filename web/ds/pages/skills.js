'use strict';
/* Compétences : d'abord la vue d'ensemble, puis une compétence à la fois. Aucune note globale, aucun radar : une
   réussite récente par compétence, le repère du hasard, la quantité de pratique et les niveaux atteints. Rien n'est
   affiché comme une mesure quand les données sont insuffisantes (le serveur exige au moins 6 réponses d'entraînement). */
(function (DS) {
  const {h, api, fmt, titleOf} = DS;
  const SESSION = '/web/seance.html';
  const BLURB = {hauteur: 'Distinguer un son plus aigu d’un son plus grave.', intervalles: 'Reconnaître l’écart entre deux notes.', accords: 'Entendre la couleur d’un accord.',
    memoire: 'Retenir une mélodie et la comparer à une autre.', reproduction: 'Rejouer au clavier ce que tu viens d’entendre.', pulsation: 'Garder un tempo régulier.',
    rythme: 'Percevoir et reproduire des rythmes.', lecture: 'Lire une note sur la portée.', tonalite: 'Situer une note ou un accord dans sa tonalité.'};

  DS.boot({page: 'skills', title: 'Compétences', needsProfile: true, load});

  const header = () => h('header', {class: 'page-head'}, h('h1', {text: 'Compétences'}), h('p', {text: 'Ce qui tient, ce qui résiste, d’après tes réponses. Ouvre une compétence pour voir ses niveaux.'}));

  async function load(ctx) {
    const [cat, p, t] = await Promise.all([api.catalog(), api.progress(ctx.id), api.timeline(ctx.id)]);
    if (ctx.stale()) return null;
    if (!p.totals.answers) return h('div', {class: 'page'}, header(), h('div', {class: 'empty'}, h('h2', {text: 'Tes compétences apparaîtront ici'}),
      h('p', {text: 'Elles se construisent à partir de tes réponses. Commence par l’évaluation initiale ou une première séance.'}), h('a', {class: 'btn btn-primary', href: '/web/aujourdhui.html', text: 'Aller à Aujourd’hui'})));

    const items = new Map();
    const open = (id, {scroll = false} = {}) => {
      for (const [key, item] of items) {
        const on = key === id && item.button.getAttribute('aria-expanded') !== 'true';
        item.button.setAttribute('aria-expanded', String(on));
        item.panel.hidden = !on;
        if (on && !item.panel.firstChild) item.panel.append(detail(item.skill, item.group, cat, p));
      }
      if (items.has(id)) {
        history.replaceState(null, '', items.get(id).button.getAttribute('aria-expanded') === 'true' ? `#s-${id}` : location.pathname);
        if (scroll) items.get(id).button.scrollIntoView({block: 'start'});
      }
    };
    const row = (s, group, parts) => {
      const panel = h('div', {class: 'smap-detail', id: `d-${s.id}`, hidden: true});
      const button = h('button', {type: 'button', class: 'smap-row', id: `s-${s.id}`, 'aria-expanded': 'false', 'aria-controls': `d-${s.id}`, onclick: () => open(s.id)}, parts);
      items.set(s.id, {button, panel, skill: s, group});
      return h('div', {class: 'smap-item', 'data-family': DS.family(s.id)}, button, panel);
    };
    const map = DS.viz.skillMap(p, t.thresholds, {row});
    const wanted = location.hash.startsWith('#s-') ? location.hash.slice(3) : null;
    // L'ancre vient d'un lien (tableau de bord) : ouvrir après insertion dans la page.
    if (wanted && items.has(wanted)) setTimeout(() => open(wanted, {scroll: true}), 0);

    const rated = p.skills.filter(s => s.status === 'evalue').length;
    return h('div', {class: 'page'}, header(),
      h('p', {class: 'lead', text: rated ? `${rated} compétence${rated > 1 ? 's' : ''} sur ${p.skills.length} ${rated > 1 ? 'ont' : 'a'} assez de réponses pour être lue${rated > 1 ? 's' : ''}.` : 'Pas encore assez de réponses pour lire tes compétences : il en faut au moins 6 par compétence.'}),
      h('h2', {class: 'sr-only', text: 'Carte des compétences'}), h('div', {class: 'smap-page'}, map),
      h('details', {class: 'more', style: 'margin-top:24px'}, h('summary', {text: 'Comment lire cette carte'}), h('div', {class: 'more-body stack'},
        h('p', {text: 'La réussite est calculée sur tes 20 dernières réponses d’entraînement de la compétence. Le trait vertical marque ce que donnerait le hasard (50 % quand il y a deux choix).'}),
        h('p', {text: 'Les groupes comparent ta réussite au hasard. Ils ne mesurent ni un talent ni une maîtrise définitive.'}),
        h('p', {text: 'Quand tu passes à un niveau plus difficile, la réussite baisse normalement : ce n’est pas une régression.'}))));
  }

  function detail(s, group, cat, p) {
    const all = cat.exercises.filter(e => e.skill === s.id);
    const exs = all.filter(e => e.mastery_window != null), meas = all.filter(e => e.mastery_window == null);
    const errs = (p.recurring_errors || []).filter(x => all.some(e => e.id === x.exercise));
    const mastery = p.mastery.filter(m => m.status !== 'mesure');
    const target = exs.map(e => ({e, f: p.frontier[e.id]})).find(x => x.f && x.f.level != null && x.f.available) || (exs[0] && {e: exs[0], f: p.frontier[exs[0].id]});

    let reading;
    if (!s.attempts) reading = 'Pas encore pratiquée.';
    else if (group === 'inconnu') reading = `${fmt.plural(s.attempts, 'réponse', 'réponses')} pour l’instant : il en faut au moins 6 pour lire cette compétence.`;
    else reading = `${fmt.pct(s.recent_rate)} de réussite sur tes ${s.recent_count} dernières réponses ; ${DS.viz.chanceText(s)}.`;
    const amount = s.attempts ? `${fmt.plural(s.attempts, 'réponse', 'réponses')} d’entraînement au total${s.last_practiced ? `, dernière pratique ${fmt.ago(s.last_practiced)}` : ''}.` : null;

    return h('div', {class: 'stack'},
      h('p', {class: 'muted', text: BLURB[s.id] || ''}),
      h('p', {}, h('strong', {text: reading})), amount ? h('p', {class: 'fine', text: amount}) : null,
      exs.length ? h('div', {class: 'smap-levels'}, exs.map(e => h('div', {}, h('h4', {text: titleOf(e.id)}),
        DS.viz.levelButtons(mastery.filter(m => m.exercise === e.id), p.frontier[e.id], {onPick: m => { location.href = `${SESSION}?exercise=${encodeURIComponent(e.id)}&level=${m.level}`; }})))) : null,
      s.trend ? h('p', {class: 'fine', text: `Comparaison indicative : première moitié de ta pratique, ${fmt.pct(s.trend.first_rate)} au niveau moyen ${fmt.num(s.trend.first_mean_level)} ; seconde moitié, ${fmt.pct(s.trend.second_rate)} au niveau moyen ${fmt.num(s.trend.second_mean_level)}. Monter de niveau fait baisser la réussite : lis les deux chiffres ensemble.`}) : null,
      errs.length ? h('div', {}, h('h4', {text: 'Erreurs qui reviennent'}), h('ul', {}, errs.map(x => h('li', {class: 'fine', text: `${titleOf(x.exercise)} : ${DS.tu(x.error)} (${x.count} fois)`})))) : null,
      meas.length ? h('p', {class: 'fine', text: `Mesure associée : ${meas.map(e => titleOf(e.id)).join(', ')}.${s.id === 'hauteur' && p.pitch_threshold && p.pitch_threshold.threshold_cents != null ? ` Dernier seuil estimé : environ ${fmt.num(p.pitch_threshold.threshold_cents)} cents (${DS.tu(p.pitch_threshold.reliability)}).` : ''}`}) : null,
      target ? h('div', {}, h('a', {class: 'btn btn-primary', href: `${SESSION}?exercise=${encodeURIComponent(target.e.id)}&level=${target.f && target.f.level != null ? target.f.level : 1}`, text: `S’entraîner : ${titleOf(target.e.id)}`})) : null);
  }
})(window.DS);
