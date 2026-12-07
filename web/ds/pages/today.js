'use strict';
/* Aujourd'hui : le cœur de DÉCLIC. Six états distincts (aucun profil, nouvel apprenant, séance en cours,
   historique insuffisant, apprenant actif, erreur/chargement : ce dernier est géré par le noyau).
   Une seule activité principale à l'écran, représentée par l'emblème de l'exercice proposé (ou les quatre
   familles quand la séance les mélange) : ces dessins ne montrent jamais le contenu des questions. */
(function (DS) {
  const {h, api, fmt, icon, reasonFr, titleOf, SKILL} = DS;
  const SESSION = '/web/seance.html';

  DS.boot({page: 'today', title: 'Aujourd’hui', needsProfile: false, load});

  async function load(ctx) {
    if (!ctx.id) return welcome(ctx);
    const [p, l] = await Promise.all([api.progress(ctx.id), api.learner(ctx.id)]);
    if (ctx.stale()) return null;
    const answers = p.totals.answers;
    const evaluated = l.initial_assessment_done;
    const rated = p.skills.filter(s => s.status === 'evalue').length;
    if (p.active_session) return active(p, l, 'resume');
    if (!evaluated && answers === 0) return active(p, l, 'new');
    if (!evaluated) return active(p, l, 'new');      // évaluation entamée puis interrompue : on la propose de nouveau
    if (rated < 3) return active(p, l, 'thin');
    return active(p, l, 'full');
  }

  const famField = (id, cls) => h('div', {class: `fam-field ${cls || ''}`, 'data-family': DS.family(id), 'aria-hidden': 'true'}, DS.motif(id));
  const famPads = cls => h('div', {class: `welcome-pads is-art ${cls || ''}`, 'aria-hidden': 'true'},
    ['hauteur', 'rythme', 'lecture', 'tonalite'].map(k => h('div', {class: 'fam-field', 'data-family': DS.family(k)}, DS.motif(k))));
  const heading = (id, text, href, more) => h('header', {}, h('h2', {id, text}), href ? h('a', {href, class: 'btn btn-quiet'}, more, icon('next')) : null);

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

  // ------------------------------------------------------------ apprenant (4 états)
  function active(p, l, mode) {
    const name = p.learner.name;
    const hello = `${new Date().getHours() < 18 ? 'Bonjour' : 'Bonsoir'}, ${name}.`;
    const plan = p.next_plan;
    const a = p.active_session;
    let title = hello, next, lead, cta, secondary = [], detail = null, visual;
    if (mode === 'resume') {
      next = 'Ta séance t’attend';
      lead = `Ta ${fmt.KIND[a.kind].toLowerCase()} est en pause : ${a.answered} question${a.answered > 1 ? 's' : ''} sur ${a.total} déjà faite${a.answered > 1 ? 's' : ''}, elle${a.answered > 1 ? 's sont' : ' est'} conservée${a.answered > 1 ? 's' : ''}. Commencée ${fmt.ago(a.created_at)}.`;
      detail = h('div', {class: 'session-resume'}, DS.beats(Array.from({length: a.total}, (_, i) => i < a.answered ? 'done' : i === a.answered ? 'now' : ''), {label: `${a.answered} questions sur ${a.total}`}));
      cta = h('a', {class: 'btn btn-primary btn-big', href: `${SESSION}?resume=1`}, icon('play'), `Reprendre la séance (${a.answered} / ${a.total})`);
      secondary.push(h('a', {class: 'btn btn-big', href: `${SESSION}?new=1`, text: 'Commencer une autre séance'}));
      visual = famPads('next-up-pads');
    } else if (mode === 'new') {
      title = `Bienvenue, ${name}.`;
      next = 'Ton premier bilan';
      lead = 'Environ 10 minutes et 30 questions courtes, pour situer ton oreille, ton rythme et ta lecture. Il n’y a rien à réussir : il sert à choisir tes premiers exercices.';
      cta = h('a', {class: 'btn btn-primary btn-big', href: SESSION}, icon('play'), 'Commencer le premier bilan');
      visual = famPads('next-up-pads');
    } else {
      next = plan.length ? `Ta séance du jour, environ ${DS.minutes(plan)} minutes` : 'Une séance quand tu veux';
      lead = mode === 'thin'
        ? `Tu as répondu à ${fmt.plural(p.totals.answers, 'question', 'questions')} : c’est un début. Il faut encore quelques exercices pour que ton profil se précise ; rien n’est jugé d’ici là.`
        : `${p.days_since_last != null && p.days_since_last >= 2 ? `Tu as pratiqué pour la dernière fois ${fmt.ago(p.last_activity)}. ` : ''}${plan.length ? 'Voici ce que je te propose.' : 'Tu peux commencer quand tu veux.'}`;
      if (plan.length) detail = h('ul', {class: 'plan', 'aria-label': 'Au programme'}, plan.map(b => h('li', {'data-family': DS.family(b.exercise)}, h('i', {'aria-hidden': 'true'}), titleOf(b.exercise))));
      cta = h('a', {class: 'btn btn-primary btn-big', href: `${SESSION}?go=1`}, icon('play'), 'Commencer ma séance');
      visual = plan.length ? famField(plan[0].exercise, 'next-up-field') : famPads('next-up-pads');
    }
    const head = h('div', {class: 'today-head'}, h('h1', {id: 'hello', text: title}),
      h('p', {text: new Date().toLocaleDateString('fr-FR', {weekday: 'long', day: 'numeric', month: 'long'})}));
    const nextUp = h('section', {class: 'next-up', 'aria-labelledby': 'next-up-title'},
      h('div', {class: 'next-up-body'}, h('h2', {id: 'next-up-title', text: next}), h('p', {text: lead}), detail, h('div', {class: 'hero-actions'}, cta, secondary)),
      visual);
    const worked = p.skills.filter(s => s.attempts).length;
    const facts = p.totals.answers ? h('ul', {class: 'facts', style: 'margin-top:24px', 'aria-label': 'Repères'},
      h('li', {}, h('strong', {text: p.totals.sessions_finished}), `séance${p.totals.sessions_finished > 1 ? 's' : ''} terminée${p.totals.sessions_finished > 1 ? 's' : ''}`),
      h('li', {}, h('strong', {text: p.totals.answers}), `réponse${p.totals.answers > 1 ? 's' : ''}`),
      h('li', {}, h('strong', {text: fmt.pct(p.totals.correct / p.totals.answers)}), 'de réponses justes'),
      h('li', {}, h('strong', {text: `${worked} / ${p.skills.length}`}), `compétence${worked > 1 ? 's' : ''} travaillée${worked > 1 ? 's' : ''}`)) : null;
    if (mode === 'new') return h('div', {class: 'page'}, head, nextUp, facts, newbie());
    return h('div', {class: 'page'}, head, nextUp, facts,
      h('div', {class: 'split section'}, h('div', {}, practiceSection(p), skillsSection(p, mode)), h('div', {}, nextSection(p, mode), recentSection(p))));
  }

  function newbie() {
    const steps = [['intervalles', 'Écouter', 'Des sons courts, que tu peux réécouter ; tu choisis la réponse.'], ['rythmes', 'Taper et jouer', 'Un rythme à la barre d’espace ou du doigt, une mélodie sur un clavier à l’écran.'],
      ['lecture', 'Lire', 'Reconnaître des notes sur une portée.'], ['degres', 'Faire le point', 'À la fin, tu vois ce que tu as déjà acquis et ce qu’il reste à travailler.']];
    return h('section', {class: 'section', 'aria-labelledby': 'next-steps'}, h('h2', {id: 'next-steps', text: 'Ce qui t’attend'}),
      h('ol', {style: 'margin-top:16px'}, steps.map(([ex, t, d]) => h('li', {class: 'ex', 'data-family': DS.family(ex)},
        h('span', {class: 'fam-chip', 'aria-hidden': 'true'}, DS.motif(ex)), h('div', {class: 'row-main'}, h('h3', {text: t}), h('p', {text: d}))))),
      h('p', {class: 'fine', style: 'margin-top:16px', text: 'Aucun graphique pour l’instant : ton profil se dessine au fil de la pratique.'}));
  }

  function practiceSection(p) {
    return h('section', {'aria-labelledby': 'prog'}, heading('prog', 'Ta pratique récente', '/web/progression.html', 'Tout voir'), DS.viz.practiceGrid(p.days, {max: 10}));
  }

  function skillsSection(p, mode) {
    const worked = p.skills.filter(s => s.attempts);
    const tag = s => s.status !== 'evalue' ? h('span', {class: 'tag tag-new', text: 'à préciser'}) : p.strengths.includes(s.id) ? h('span', {class: 'tag tag-strong', text: 'point fort'})
      : p.weaknesses.includes(s.id) ? h('span', {class: 'tag tag-work', text: 'à travailler'}) : h('span', {class: 'tag', text: 'en progrès'});
    const row = s => {
      const rated = s.status === 'evalue' && s.recent_rate != null;
      return h('li', {'data-family': DS.family(s.id)}, h('i', {'aria-hidden': 'true'}),
        h('div', {class: 'board-name'}, h('h3', {}, s.label, ' ', tag(s)), h('p', {class: 'fine', text: `${fmt.plural(s.attempts, 'réponse', 'réponses')} · ${fmt.ago(s.last_practiced)}`})),
        rated ? h('div', {class: 'meter', role: 'img', 'aria-label': `${s.label} : ${fmt.pct(s.recent_rate)} de réussite sur les ${s.recent_count} dernières réponses, ${fmt.pct(s.chance)} au hasard`},
          h('i', {style: `width:${Math.round(s.recent_rate * 100)}%`}), h('b', {style: `left:${Math.round(s.chance * 100)}%`})) : h('span', {class: 'fine', text: 'pas assez de données'}),
        h('span', {class: 'val', text: rated ? fmt.pct(s.recent_rate) : ''}));
    };
    return h('section', {class: 'section', 'aria-labelledby': 'sk'}, heading('sk', 'Tes compétences', '/web/competences.html', 'Le détail'),
      mode === 'thin' ? h('p', {class: 'fine', style: 'margin-bottom:12px', text: 'Une compétence n’est classée qu’à partir de 6 réponses : « à préciser » veut dire que les données manquent, pas que le niveau est faible.'}) : null,
      worked.length ? h('ul', {class: 'board'}, worked.map(row)) : h('div', {class: 'empty'}, h('p', {text: 'Aucune compétence travaillée pour l’instant.'})),
      worked.length ? h('p', {class: 'fine', style: 'margin-top:12px', text: `Réussite sur tes dernières réponses ; le repère marque le score du hasard.${p.skills.length - worked.length ? ` ${fmt.plural(p.skills.length - worked.length, 'compétence pas encore travaillée', 'compétences pas encore travaillées')}.` : ''}`}) : null);
  }

  function nextSection(p, mode) {
    const plan = p.next_plan, first = plan[0];
    const eligible = p.o08.upcoming.filter(u => u.available);
    const body = !first ? h('p', {text: 'Pas de recommandation pour l’instant.'}) : h('div', {class: 'stack'},
      h('div', {class: 'goal', 'data-family': DS.family(first.exercise)}, h('span', {class: 'fam-chip', 'aria-hidden': 'true'}, DS.motif(first.exercise)),
        h('div', {}, h('h3', {text: `${titleOf(first.exercise)} · niveau ${first.level}`}), h('p', {class: 'fine', text: reasonFr(first)}))),
      h('a', {class: 'btn', href: `${SESSION}?exercise=${encodeURIComponent(first.exercise)}&level=${first.level}`}, 'Travailler cet exercice seul'),
      p.weaknesses.length ? h('p', {class: 'fine', text: `Ce qui demande encore le plus de pratique : ${p.weaknesses.map(w => SKILL[w] || w).join(', ')}.`}) : null);
    const explain = h('details', {class: 'more'}, h('summary', {text: 'Comprendre cette recommandation'}), h('div', {class: 'more-body'},
      h('p', {}, h('strong', {text: 'Comment elle est choisie. '}), 'La séance est composée par des règles simples et visibles, à partir de tes réponses : d’abord les niveaux en cours (les plus fragiles en premier), puis les exercices nouveaux, puis une révision des niveaux acquis que tu n’as pas revus depuis un moment. Ce n’est pas un réseau de neurones.'),
      plan.length ? h('ul', {class: 'stack'}, plan.map(b => h('li', {}, h('strong', {text: `${titleOf(b.exercise)}, niveau ${b.level}`}), ` : ${reasonFr(b)}`))) : null,
      h('p', {}, h('strong', {text: 'Ce qui est observé. '}), `${fmt.plural(p.totals.answers, 'réponse enregistrée', 'réponses enregistrées')}, dont ${fmt.pct(p.totals.correct / Math.max(1, p.totals.answers))} justes. Ces chiffres sont des résultats, pas des estimations.`),
      eligible.some(u => u.status === 'ok') ? h('div', {}, h('p', {}, h('strong', {text: 'Ce qui est estimé. '}), 'Avant chaque question, le modèle de référence O08 (une formule transparente, pas un réseau de neurones) estime ta probabilité de réussite à partir de tes réponses précédentes. Ce n’est ni un niveau de maîtrise ni une promesse :'),
        h('ul', {class: 'stack', style: 'margin-top:8px'}, eligible.filter(u => u.status === 'ok').slice(0, 5).map(u => h('li', {text: `${titleOf(u.exercise)}, niveau ${u.level} : environ ${fmt.pct(u.p)}`})))) : h('p', {text: 'Pas encore assez de réponses dans plusieurs compétences pour qu’une estimation soit calculée : le modèle s’abstient plutôt que d’inventer un chiffre.'}),
      h('p', {class: 'fine'}, 'Le détail technique (calibration, comparaison avec un taux simple, historique des prévisions) est dans le ', h('a', {href: '/web/parcours.html#o08', text: 'laboratoire'}), '.')));
    return h('section', {'aria-labelledby': 'nx'}, h('h2', {id: 'nx', text: 'Prochain objectif'}), h('div', {class: 'panel stack', style: 'margin-top:12px'}, body, explain));
  }

  function recentSection(p) {
    const recent = p.sessions.filter(s => s.status !== 'active' || s.answered).slice(-3).reverse();
    return h('section', {class: 'section', 'aria-labelledby': 'rc'}, heading('rc', 'Activité récente', '/web/historique.html', 'Historique'),
      recent.length ? h('ul', {class: 'divide'}, recent.map(s => h('li', {class: 'row'}, h('div', {class: 'row-main'}, h('h3', {text: `${fmt.KIND[s.kind]} · ${fmt.STATUS[s.status]}`}),
        h('p', {text: `${fmt.dateTime(s.created_at)} · ${s.answered ? `${s.correct} juste${s.correct > 1 ? 's' : ''} sur ${s.answered}` : 'aucune réponse'}`})),
        s.status === 'active' ? h('a', {class: 'btn btn-quiet', href: `${SESSION}?resume=1`, text: 'Reprendre'}) : s.answered ? h('a', {class: 'btn btn-quiet', href: `${SESSION}?bilan=${encodeURIComponent(s.id)}`, text: 'Bilan'}) : null)))
        : h('div', {class: 'empty'}, h('p', {text: 'Pas encore de séance.'})));
  }
})(window.DS);
