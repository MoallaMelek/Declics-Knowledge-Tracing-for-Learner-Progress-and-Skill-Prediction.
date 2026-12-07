'use strict';
/* Aujourd'hui : quatre questions, dans cet ordre. Que faire maintenant ? Pourquoi cet exercice ? Est-ce que je
   progresse ? Qu'est-ce qui tient et qu'est-ce qui résiste ? Une seule action principale ; chaque schéma vient des
   réponses enregistrées. Les emblèmes ne montrent jamais le contenu des questions. */
(function (DS) {
  const {h, api, fmt, icon, reasonFr, titleOf} = DS;
  const SESSION = '/web/seance.html';

  DS.boot({page: 'today', title: 'Aujourd’hui', needsProfile: false, load});

  async function load(ctx) {
    if (!ctx.id) return welcome(ctx);
    const [p, l, t] = await Promise.all([api.progress(ctx.id), api.learner(ctx.id), api.timeline(ctx.id)]);
    if (ctx.stale()) return null;
    const session = p.active_session ? await api.session(p.active_session.id) : null;
    if (ctx.stale()) return null;
    const evaluated = l.initial_assessment_done;
    const mode = session ? 'resume' : !evaluated ? 'new' : 'ready';   // évaluation entamée puis interrompue : on la repropose
    return dashboard(p, t, mode, session);
  }

  const chip = id => h('span', {class: 'fam-chip', 'data-family': DS.family(id), 'aria-hidden': 'true'}, DS.motif(id));
  const heading = (id, text, href, more) => h('header', {class: 'dash-head'}, h('h2', {id, text}), href ? h('a', {href, class: 'btn btn-quiet'}, more, icon('next')) : null);

  // ------------------------------------------------------------ aucun profil
  function welcome(ctx) {
    const list = ctx.list.filter(x => !DS.isTest(x));
    const steps = [['Un profil', 'Un prénom suffit. Tout reste sur cet ordinateur.'],
      ['Un premier bilan', 'Environ 10 minutes, 30 questions courtes, pour situer ton oreille, ton rythme et ta lecture. Il n’y a rien à réussir.'],
      ['Des séances sur mesure', 'Chaque séance est composée d’après tes dernières réponses : ce qui résiste, ce qui est nouveau, ce qui mérite une révision.'],
      ['Ta progression', 'Tes niveaux, tes points forts et ce qu’il reste à travailler se mettent à jour à chaque séance.']];
    return h('div', {class: 'page'},
      h('section', {class: 'welcome', 'aria-labelledby': 'welcome-title'},
        h('div', {}, h('h1', {id: 'welcome-title', text: 'Entraîne ton oreille, sans instrument.'}),
          h('p', {class: 'lead', text: 'DÉCLIC te fait écouter, taper des rythmes et lire des notes avec ton navigateur. Chaque réponse est corrigée aussitôt, et la séance suivante s’adapte à toi.'}),
          h('div', {class: 'hero-actions'},
            h('button', {type: 'button', class: 'btn btn-primary btn-big', onclick: DS.newProfileDialog}, icon('plus'), 'Créer mon profil'),
            list.length ? h('a', {class: 'btn btn-big', href: '#profils'}, 'J’ai déjà un profil') : null),
          h('p', {class: 'fine', text: 'Ni micro, ni instrument, ni compte : des haut-parleurs ou un casque, la souris ou le doigt, et la barre d’espace pour les rythmes.'})),
        h('ul', {class: 'welcome-pads', 'aria-label': 'Les quatre familles d’exercices'},
          [['hauteur', 'Écoute'], ['rythme', 'Rythme'], ['lecture', 'Lecture et clavier'], ['tonalite', 'Harmonie']].map(([k, t]) =>
            h('li', {class: 'fam-field', 'data-family': DS.family(k)}, DS.motif(k), h('span', {text: t}))))),
      h('section', {class: 'section', 'aria-labelledby': 'how'}, h('h2', {id: 'how', text: 'Comment ça marche'}),
        h('ol', {class: 'divide', style: 'margin-top:16px'}, steps.map(([t, d], i) => h('li', {class: 'row', style: 'grid-template-columns:40px minmax(0,1fr)'},
          h('span', {class: 'avatar', 'aria-hidden': 'true', text: String(i + 1)}), h('div', {class: 'row-main'}, h('h3', {text: t}), h('p', {text: d})))))),
      list.length ? h('section', {class: 'section', id: 'profils', 'aria-labelledby': 'prof'}, h('h2', {id: 'prof', text: 'Reprendre avec un profil existant'}),
        h('div', {class: 'panel divide', style: 'margin-top:16px'}, list.map(x => h('div', {class: 'row'}, h('div', {class: 'row-main'}, h('h3', {text: x.name}),
          h('p', {text: `${fmt.plural(x.answers, 'réponse', 'réponses')} · dernière activité ${fmt.ago(x.last_activity)}`})),
          h('button', {type: 'button', class: 'btn btn-primary', text: 'Ouvrir', onclick: () => DS.activate(x.id, false)}))))) : null,
      h('section', {class: 'section', 'aria-labelledby': 'limits'}, h('h2', {id: 'limits', text: 'Ce que DÉCLIC ne fait pas'}),
        h('ul', {class: 'stack', style: 'margin-top:16px'},
          h('li', {}, h('strong', {text: 'Il n’écoute ni ta voix ni un instrument. '}), 'Tu réponds avec la souris, le clavier ou le doigt.'),
          h('li', {}, h('strong', {text: 'Il n’a pas été validé par un enseignant. '}), 'Les exercices s’appuient sur des méthodes publiées ; certains seuils sont des choix provisoires.'),
          h('li', {}, h('strong', {text: 'Tes résultats ne prouvent rien sur les autres. '}), 'Ils servent à te guider, toi.'))));
  }

  // ------------------------------------------------------------ apprenant
  function dashboard(p, t, mode, session) {
    const hello = mode === 'new' ? `Bienvenue, ${p.learner.name}.` : `${new Date().getHours() < 18 ? 'Bonjour' : 'Bonsoir'}, ${p.learner.name}.`;
    const head = h('div', {class: 'today-head'}, h('h1', {id: 'hello', text: hello}),
      h('p', {text: new Date().toLocaleDateString('fr-FR', {weekday: 'long', day: 'numeric', month: 'long'})}));
    if (mode === 'new') return h('div', {class: 'page'}, head, firstStep(), newbie());
    return h('div', {class: 'page'}, head, nextUp(p, t, mode, session),
      h('div', {class: 'dash'}, progressSection(p, t), recentSection(p, t), skillsSection(p, t), familiesSection(p)));
  }

  function firstStep() {
    return h('section', {class: 'next-up is-single', 'aria-labelledby': 'next-up-title'},
      h('div', {class: 'next-up-body'}, h('h2', {id: 'next-up-title', text: 'Ton premier bilan'}),
        h('p', {text: 'Environ 10 minutes et 30 questions courtes, pour situer ton oreille, ton rythme et ta lecture. Il n’y a rien à réussir : il sert à choisir tes premiers exercices.'}),
        h('div', {class: 'hero-actions'}, h('a', {class: 'btn btn-primary btn-big', href: SESSION}, icon('play'), 'Commencer le premier bilan'))));
  }

  function newbie() {
    const steps = [['intervalles', 'Écouter', 'Des sons courts, que tu peux réécouter ; tu choisis la réponse.'], ['rythmes', 'Taper et jouer', 'Un rythme à la barre d’espace ou du doigt, une mélodie sur un clavier à l’écran.'],
      ['lecture', 'Lire', 'Reconnaître des notes sur une portée.'], ['degres', 'Faire le point', 'À la fin, tu vois ce que tu as déjà acquis et ce qu’il reste à travailler.']];
    return h('section', {class: 'section', 'aria-labelledby': 'next-steps'}, h('h2', {id: 'next-steps', text: 'Ce qui t’attend'}),
      h('ol', {class: 'newbie'}, steps.map(([ex, t, d]) => h('li', {}, chip(ex), h('div', {}, h('h3', {text: t}), h('p', {class: 'fine', text: d}))))),
      h('p', {class: 'fine', style: 'margin-top:16px', text: 'Aucun graphique pour l’instant : ton profil se dessine au fil de la pratique.'}));
  }

  // Les derniers essais au niveau proposé : exactement les réponses que la règle regarde.
  function evidence(t, block) {
    const ev = t.attempts.filter(a => a.exercise === block.exercise && a.level === block.level).slice(-10);
    if (!ev.length) return h('p', {class: 'why-ev'}, h('small', {text: 'Pas encore essayé à ce niveau.'}));
    const right = ev.filter(a => a.correct).length;
    const text = ev.length > 1 ? `Tes ${ev.length} derniers essais à ce niveau` : 'Ton dernier essai à ce niveau';
    return h('p', {class: 'why-ev'}, DS.viz.answerDots(ev.map(a => a.correct), {label: `${text} : ${right} juste${right > 1 ? 's' : ''}`}),
      h('small', {text: `${text} : ${right} juste${right > 1 ? 's' : ''}`}));
  }
  const blockRow = (t, b) => h('li', {class: 'why-row', 'data-family': DS.family(b.exercise)}, chip(b.exercise),
    h('div', {class: 'why-main'}, h('h3', {text: `${titleOf(b.exercise)} · niveau ${b.level}`}), h('p', {text: reasonFr(b)}), evidence(t, b)));

  function howChosen(p) {
    const eligible = p.o08.upcoming.filter(u => u.available && u.status === 'ok');
    return h('details', {class: 'more'}, h('summary', {text: 'Comment c’est choisi'}), h('div', {class: 'more-body'},
      h('p', {text: 'Des règles fixes lisent tes réponses : d’abord les niveaux en cours (les plus fragiles en premier), puis les exercices nouveaux, puis une révision des niveaux acquis que tu n’as pas revus. Ce n’est pas un réseau de neurones.'}),
      eligible.length ? h('div', {}, h('p', {text: 'À part, le modèle de référence O08 (une formule transparente, pas un réseau de neurones) estime ta probabilité de réussite à la prochaine question. C’est une estimation, pas un résultat, et elle ne change pas la séance :'}),
        h('ul', {class: 'bullets', style: 'margin-top:8px'}, eligible.slice(0, 4).map(u => h('li', {text: `${titleOf(u.exercise)}, niveau ${u.level} : environ ${fmt.pct(u.p)}`}))))
        : h('p', {text: 'Le modèle de référence O08 n’a pas encore assez de réponses pour estimer quoi que ce soit : il s’abstient.'}),
      h('p', {class: 'fine'}, 'Le détail (calibration, historique des prévisions) est dans le ', h('a', {href: '/web/parcours.html#o08', text: 'laboratoire'}), '.')));
  }

  function nextUp(p, t, mode, session) {
    const plan = p.next_plan;
    let title, lead, cta, extra = null, why, whyTitle, blocks, after = null;
    const secondary = [];
    if (mode === 'resume') {
      const a = p.active_session;
      const done = a.answered;
      let seen = 0;
      const current = session.plan.find(b => (seen += b.count) > done) || session.plan[session.plan.length - 1];
      title = 'Reprends ta séance';
      lead = `${fmt.KIND[a.kind]} commencée ${fmt.ago(a.created_at)}, en pause sur « ${titleOf(current.exercise)} » : ${done} question${done > 1 ? 's' : ''} sur ${a.total} faite${done > 1 ? 's' : ''}, conservée${done > 1 ? 's' : ''}.`;
      extra = h('div', {class: 'session-resume'}, DS.beats(Array.from({length: a.total}, (_, i) => i < done ? 'done' : i === done ? 'now' : ''), {label: `${done} questions faites sur ${a.total}`}));
      cta = h('a', {class: 'btn btn-primary btn-big', href: `${SESSION}?resume=1`}, icon('play'), `Reprendre la séance (${done} / ${a.total})`);
      secondary.push(h('a', {class: 'btn btn-big', href: `${SESSION}?new=1`, text: 'Autre séance'}));
      whyTitle = 'Au programme de cette séance';
      blocks = session.plan;
      if (plan.length) after = h('p', {class: 'why-after'}, h('strong', {text: 'Ensuite, DÉCLIC propose : '}), `${titleOf(plan[0].exercise)}, niveau ${plan[0].level}. ${reasonFr(plan[0])}`);
    } else {
      title = plan.length ? 'Ta séance du jour' : 'Une séance quand tu veux';
      const skills = [...new Set(plan.map(b => DS.SKILL_OF[b.exercise]))].map(s => (DS.SKILL[s] || s).toLowerCase());
      const away = p.days_since_last != null && p.days_since_last >= 2 ? `Dernière pratique ${fmt.ago(p.last_activity)}. ` : '';
      lead = plan.length ? `${away}Environ ${DS.minutes(plan)} minutes : ${skills.join(', ')}.` : 'Tu peux commencer quand tu veux.';
      cta = h('a', {class: 'btn btn-primary btn-big', href: `${SESSION}?go=1`}, icon('play'), 'Commencer ma séance');
      if (plan.length) secondary.push(h('a', {class: 'btn btn-big', href: `${SESSION}?exercise=${encodeURIComponent(plan[0].exercise)}&level=${plan[0].level}`, text: 'Seulement le premier'}));
      whyTitle = 'Pourquoi ces exercices ?';
      blocks = plan;
    }
    why = h('div', {class: 'why-panel'}, h('h2', {id: 'why-title', text: whyTitle}),
      h('ul', {class: 'why-list', 'aria-labelledby': 'why-title'}, blocks.map(b => blockRow(t, b))), after, howChosen(p));
    return h('section', {class: 'next-up', 'aria-labelledby': 'next-up-title'},
      h('div', {class: 'next-up-body'}, h('h2', {id: 'next-up-title', text: title}), h('p', {text: lead}), extra, h('div', {class: 'hero-actions'}, cta, secondary)),
      why);
  }

  // ------------------------------------------------------------ ce que j'ai accompli, ce qui change
  function progressSection(p, t) {
    const done = DS.viz.milestones(p.mastery), levels = DS.viz.levelCounts(p.mastery);
    const days = DS.viz.practiceDays(t.attempts);
    const last = done[done.length - 1];
    const state = [levels.slipping ? `${levels.slipping} à reconsolider` : null, levels.covered ? `${levels.covered} validé${levels.covered > 1 ? 's' : ''} par un niveau plus difficile` : null].filter(Boolean);
    const summary = !days.length ? null : done.length
      ? `${fmt.plural(done.length, 'niveau franchi', 'niveaux franchis')} depuis le ${DS.viz.dayLabel(days[0].key)}, sur ${fmt.plural(days.length, 'jour pratiqué', 'jours pratiqués')} et ${fmt.plural(t.attempts.length, 'réponse', 'réponses')}. Aujourd’hui ${fmt.plural(levels.held, 'niveau est acquis', 'niveaux sont acquis')}${state.length ? ` (${state.join(', ')})` : ''}. Dernier franchi : ${titleOf(last.exercise)}, niveau ${last.level} (${fmt.ago(last.mastered_at)}).`
      : `${fmt.plural(days.length, 'jour pratiqué', 'jours pratiqués')}, aucun niveau franchi pour l’instant. Un niveau est franchi quand tes dernières réponses à ce niveau sont presque toutes justes.`;
    const {compared, short} = DS.viz.sameLevel(t.attempts);
    // Les changements nets d'abord, puis les plus récents ; trois lignes ici, tout le reste dans Progression.
    const shown = [...compared].sort((a, b) => (a.trend === 'flat') - (b.trend === 'flat')).slice(0, 3);
    return [h('section', {class: 'dash-prog', 'aria-labelledby': 'prog'}, heading('prog', 'Ton avancée dans le parcours', '/web/progression.html', 'Détail'),
      h('div', {class: 'panel stack'}, summary ? h('p', {class: 'dash-summary', text: summary}) : null, DS.viz.levelsTimeline(t.attempts, p.mastery, {table: false}),
        done.length ? h('p', {class: 'fine', text: 'Cette courbe compte des étapes du parcours. Elle ne mesure pas à elle seule ton niveau musical.'}) : null)),
      days.length ? h('section', {class: 'dash-change', 'aria-labelledby': 'chg'}, heading('chg', 'Ce qui change, à niveau égal', '/web/progression.html#comparer', 'Tout comparer'),
        h('div', {class: 'panel stack'}, shown.length ? DS.viz.compareRows(shown) : h('p', {text: 'Pas encore de comparaison : il faut au moins 16 réponses au même exercice et au même niveau.'}),
          shown.length && short.length ? h('p', {class: 'fine', text: `${fmt.plural(short.length, 'autre niveau travaillé n’a', 'autres niveaux travaillés n’ont')} pas encore assez de réponses pour être comparé${short.length > 1 ? 's' : ''}.`}) : null)) : null];
  }

  // ------------------------------------------------------------ ce qui tient, ce qui résiste
  function skillsSection(p, t) {
    return h('section', {class: 'dash-map', 'aria-labelledby': 'sk'}, heading('sk', 'Ce qui tient, ce qui résiste', '/web/competences.html', 'Compétences'),
      DS.viz.skillMap(p, t.thresholds, {foldUnknown: true}));
  }

  // ------------------------------------------------------------ dernières séances
  function recentSection(p, t) {
    const recent = p.sessions.filter(s => s.status !== 'active' && s.answered).slice(-3).reverse();
    return h('section', {class: 'dash-recent', 'aria-labelledby': 'rc'}, heading('rc', 'Dernières séances', '/web/historique.html', 'Historique'),
      recent.length ? h('ul', {class: 'recent'}, recent.map(s => {
        const results = t.attempts.filter(a => a.session === s.id).map(a => a.correct);
        return h('li', {}, h('a', {href: `${SESSION}?bilan=${encodeURIComponent(s.id)}`},
          h('span', {class: 'recent-top'}, h('strong', {text: fmt.KIND[s.kind]}), h('span', {text: fmt.dateShort(s.created_at)})),
          DS.viz.answerDots(results, {planned: s.total}),
          h('span', {class: 'recent-sub', text: `${s.correct} juste${s.correct > 1 ? 's' : ''} sur ${s.answered}${s.status === 'interrompue' ? ' · interrompue' : ''}`})));
      })) : h('div', {class: 'empty'}, h('p', {text: 'Pas encore de séance terminée.'})),
      recent.length ? DS.viz.dotsKey() : null);
  }

  // ------------------------------------------------------------ explorer
  function familiesSection(p) {
    return h('section', {class: 'dash-fam', 'aria-labelledby': 'fam'}, heading('fam', 'Explorer', '/web/pratiquer.html', 'Tous les exercices'),
      h('ul', {class: 'fam-tiles'}, DS.FAMILIES.map(([fam, name]) => {
        const levels = p.mastery.filter(m => DS.family(m.exercise) === fam && m.status !== 'mesure');
        const done = levels.filter(m => DS.viz.levelState(m, p.frontier[m.exercise]) === 'done').length;
        const first = levels[0] ? levels[0].exercise : 'intervalles';
        return h('li', {'data-family': fam}, h('a', {href: `/web/pratiquer.html?famille=${fam}`},
          h('span', {class: 'fam-chip', 'aria-hidden': 'true'}, DS.motif(first)),
          h('span', {}, h('strong', {text: name}), h('small', {text: `${done} niveau${done > 1 ? 'x' : ''} acquis sur ${levels.length}`}))));
      })));
  }
})(window.DS);
