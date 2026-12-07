'use strict';
/* Progression : l'évolution dans le temps, uniquement à partir des réponses enregistrées. Aucune courbe n'est lissée
   ni complétée : sous 3 jours de pratique on liste les jours au lieu de dessiner une tendance. */
(function (DS) {
  const {h, api, fmt, icon, titleOf} = DS;

  DS.boot({page: 'progress', title: 'Progression', needsProfile: true, load});

  async function load(ctx) {
    const [cat, p] = await Promise.all([api.catalog(), api.progress(ctx.id)]);
    if (ctx.stale()) return null;
    const head = h('header', {class: 'page-head'}, h('h1', {text: 'Progression'}), h('p', {text: 'Comment ta pratique évolue dans le temps.'}));
    if (!p.totals.answers) return h('div', {class: 'page'}, head, h('div', {class: 'empty'}, h('h2', {text: 'Ta progression commencera avec ta première séance'}),
      h('p', {text: 'Chaque réponse est enregistrée : tu verras ici ta pratique jour après jour et les niveaux que tu franchis.'}), h('a', {class: 'btn btn-primary', href: '/web/aujourdhui.html', text: 'Aller à Aujourd’hui'})));

    const first = p.days.length ? p.days[0].date : null;
    const facts = h('ul', {class: 'facts', 'aria-label': 'Repères'},
      fact(fmt.num(p.totals.answers, 0), 'réponses enregistrées'), fact(fmt.pct(p.totals.correct / p.totals.answers), 'de réponses justes au total'),
      fact(fmt.num(p.totals.sessions_finished, 0), p.totals.sessions_finished > 1 ? 'séances terminées' : 'séance terminée'), fact(fmt.num(p.days.length, 0), p.days.length > 1 ? 'jours de pratique' : 'jour de pratique'));

    const levels = p.mastery.filter(m => m.status === 'maitrise' && m.mastered_at).sort((a, b) => b.mastered_at.localeCompare(a.mastered_at));
    const trends = p.skills.filter(s => s.trend);
    return h('div', {class: 'page'}, head, facts,
      first ? h('p', {class: 'fine', text: `Première pratique : ${fmt.date(first)}. Dernière : ${fmt.ago(p.last_activity)}.`}) : null,
      h('section', {class: 'section', 'aria-labelledby': 'p-days'}, h('h2', {id: 'p-days', style: 'margin-bottom:12px', text: 'Ta pratique'}), DS.viz.practiceGrid(p.days)),
      h('section', {class: 'section', 'aria-labelledby': 'p-lv'}, h('h2', {id: 'p-lv', text: 'Niveaux franchis'}),
        levels.length ? h('ul', {class: 'timeline', style: 'margin-top:12px'}, levels.slice(0, 12).map(m => h('li', {'data-family': DS.family(m.exercise)}, h('i', {'aria-hidden': 'true'}),
          h('div', {class: 'row-main'}, h('h3', {text: `${titleOf(m.exercise)} · niveau ${m.level}`}), h('p', {text: `Acquis le ${fmt.date(m.mastered_at)}${m.label ? ` (${m.label})` : ''}.`})), h('span', {class: 'tag tag-strong'}, icon('check'), 'acquis'))))
          : h('p', {class: 'muted', style: 'margin-top:12px', text: 'Aucun niveau n’est encore acquis : un niveau compte comme acquis quand tes dernières réponses y sont assez régulières.'}),
        levels.length > 12 ? h('p', {class: 'fine', text: `Les 12 plus récents sur ${levels.length}.`}) : null),
      h('section', {class: 'section', 'aria-labelledby': 'p-sk'}, h('h2', {id: 'p-sk', text: 'Évolution par compétence'}),
        trends.length ? h('div', {}, h('p', {class: 'muted', style: 'margin-top:8px', text: 'On compare la première moitié de ta pratique à la seconde, avec le niveau moyen travaillé. Quand tu montes de niveau, la réussite baisse normalement.'}),
          h('div', {style: 'margin-top:12px'}, trends.map(s => {
            const dl = s.trend.second_mean_level - s.trend.first_mean_level, dr = s.trend.second_rate - s.trend.first_rate;
            const read = dl > 0.3 ? (dr > -0.1 ? 'Tu travailles des niveaux plus élevés avec une réussite qui tient.' : 'Tu as monté de niveau : la réussite baisse, c’est attendu au début d’un niveau.') : dr > 0.05 ? 'Ta réussite progresse.' : dr < -0.1 ? 'Ta réussite baisse sans changement de niveau : une séance ciblée peut aider.' : 'Plutôt stable.';
            const pair = (label, rate, level, cls) => h('div', {class: `trend-pair ${cls}`}, h('span', {text: label}), h('div', {class: 'meter is-thin', 'aria-hidden': 'true'}, h('i', {style: `width:${rate * 100}%`})),
              h('strong', {text: fmt.pct(rate)}), h('span', {text: `niveau ${fmt.num(level)}`}));
            return h('div', {class: 'trend', 'data-family': DS.family(s.id)}, h('div', {class: 'row-main'}, h('h3', {text: s.label}), h('p', {text: read})),
              h('div', {}, pair('Avant', s.trend.first_rate, s.trend.first_mean_level, 'is-before'), pair('Ensuite', s.trend.second_rate, s.trend.second_mean_level, '')));
          }))) : h('p', {class: 'muted', style: 'margin-top:12px', text: 'Il faut au moins 10 réponses dans une compétence pour comparer son début et sa fin. Continue de pratiquer.'})),
      p.pitch_threshold ? h('section', {class: 'section', 'aria-labelledby': 'p-th'}, h('h2', {id: 'p-th', text: 'Seuil de hauteur'}),
        h('p', {style: 'margin-top:8px', text: `Ta dernière mesure donne un seuil d’environ ${fmt.num(p.pitch_threshold.threshold_cents)} cents (100 cents = un demi-ton), mesuré le ${fmt.date(p.pitch_threshold.measured_at)}.`}),
        h('p', {class: 'fine', text: `Fiabilité : ${DS.tu(p.pitch_threshold.reliability)}. Une seule mesure ne dit rien de l’évolution : refais-la de temps en temps pour comparer.`})) : null,
      h('p', {class: 'fine', style: 'margin-top:32px'}, 'Prévisions et calibration du modèle de référence : voir le ', h('a', {href: '/web/parcours.html#o08', text: 'laboratoire'}), '. Elles ne changent rien à ce que tu vois ici, qui vient uniquement de tes réponses.'));
  }
  const fact = (v, t) => h('li', {}, h('strong', {text: v}), t);
})(window.DS);
