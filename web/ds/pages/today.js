'use strict';
/* Aujourd'hui : le cœur de DÉCLIC. Six états distincts (aucun profil, nouvel apprenant, séance en cours,
   historique insuffisant, apprenant actif, erreur/chargement : ce dernier est géré par le noyau). */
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

  // ------------------------------------------------------------ aucun profil
  function welcome(ctx) {
    const list = ctx.list.filter(x => !DS.isTest(x));
    const steps = [['Un profil', 'Un prénom suffit. Tout reste sur cet ordinateur.'],
      ['Un premier bilan', 'Environ 10 minutes, 30 questions courtes, pour situer ton oreille, ton rythme et ta lecture. Il n’y a rien à réussir.'],
      ['Des séances sur mesure', 'Chaque séance est composée d’après tes dernières réponses : ce qui résiste, ce qui est nouveau, ce qui mérite une révision.'],
      ['Ta progression', 'Tes niveaux, tes points forts et ce qu’il reste à travailler se mettent à jour à chaque séance.']];
    return [
      h('section', {class: 'hero on-forest'}, h('div', {class: 'hero-in'},
        h('div', {}, h('h1', {text: 'Entraîne ton oreille, sans instrument.'}),
          h('p', {style: 'margin-top:16px', text: 'DÉCLIC te fait écouter, taper des rythmes et lire des notes avec ton navigateur. Chaque réponse est corrigée aussitôt, et la séance suivante s’adapte à toi.'}),
          h('div', {class: 'hero-actions'},
            h('button', {type: 'button', class: 'btn btn-gold btn-big', onclick: DS.newProfileDialog}, icon('plus'), 'Créer mon profil'),
            list.length ? h('a', {class: 'btn btn-secondary btn-big', href: '#profils'}, 'J’ai déjà un profil') : null)),
        h('p', {class: 'hero-side'}, 'Ni micro, ni instrument, ni compte : des haut-parleurs ou un casque, la souris ou le doigt, et la barre d’espace pour les rythmes.'))),
      h('div', {class: 'page'},
        h('section', {class: 'section', style: 'margin-top:0', 'aria-labelledby': 'how'}, h('h2', {id: 'how', text: 'Comment ça marche'}),
          h('ol', {class: 'divide', style: 'margin-top:16px'}, steps.map(([t, d], i) => h('li', {class: 'row', style: 'grid-template-columns:40px minmax(0,1fr)'},
            h('span', {class: 'avatar', 'aria-hidden': 'true', text: String(i + 1)}), h('div', {}, h('h3', {text: t}), h('p', {text: d})))))),
        list.length ? h('section', {class: 'section', id: 'profils', 'aria-labelledby': 'prof'}, h('h2', {id: 'prof', text: 'Reprendre avec un profil existant'}),
          h('div', {class: 'panel divide', style: 'margin-top:16px'}, list.map(x => h('div', {class: 'row'}, h('div', {class: 'row-main'}, h('h3', {text: x.name}),
            h('p', {text: `${fmt.plural(x.answers, 'réponse', 'réponses')} · dernière activité ${fmt.ago(x.last_activity)}`})),
            h('button', {type: 'button', class: 'btn btn-primary', text: 'Ouvrir', onclick: () => DS.activate(x.id, false)}))))) : null,
        h('section', {class: 'section', 'aria-labelledby': 'limits'}, h('h2', {id: 'limits', text: 'Ce que DÉCLIC ne fait pas'}),
          h('ul', {class: 'stack', style: 'margin-top:16px'},
            h('li', {}, h('strong', {text: 'Il n’écoute ni ta voix ni un instrument. '}), 'Tu réponds avec la souris, le clavier ou le doigt.'),
            h('li', {}, h('strong', {text: 'Il n’a pas été validé par un enseignant. '}), 'Les exercices s’appuient sur des méthodes publiées ; certains seuils sont des choix provisoires.'),
            h('li', {}, h('strong', {text: 'Tes résultats ne prouvent rien sur les autres. '}), 'Ils servent à te guider, toi.'))))];
  }

  // ------------------------------------------------------------ apprenant (4 états)
  function active(p, l, mode) {
    const name = p.learner.name;
    const hello = `${new Date().getHours() < 18 ? 'Bonjour' : 'Bonsoir'}, ${name}.`;
    const plan = p.next_plan;
    const a = p.active_session;
    let title = hello, lead, cta, secondary = [], why = null;
    if (mode === 'resume') {
      lead = `Ta ${fmt.KIND[a.kind].toLowerCase()} t’attend : ${a.answered} question${a.answered > 1 ? 's' : ''} sur ${a.total} déjà faite${a.answered > 1 ? 's' : ''}, elle${a.answered > 1 ? 's sont' : ' est'} conservée${a.answered > 1 ? 's' : ''}. Commencée ${fmt.ago(a.created_at)}.`;
      cta = h('a', {class: 'btn btn-gold btn-big', href: `${SESSION}?resume=1`}, icon('play'), `Reprendre la séance (${a.answered} / ${a.total})`);
      secondary.push(h('a', {class: 'btn btn-secondary', href: `${SESSION}?new=1`, text: 'Commencer une autre séance'}));
    } else if (mode === 'new') {
      title = `Bienvenue, ${name}.`;
      lead = 'On commence par un premier bilan : environ 10 minutes et 30 questions courtes, pour situer ton oreille, ton rythme et ta lecture. Il n’y a rien à réussir : il sert à choisir tes premiers exercices.';
      cta = h('a', {class: 'btn btn-gold btn-big', href: SESSION}, icon('play'), 'Commencer le premier bilan');
    } else {
      lead = mode === 'thin'
        ? `Tu as répondu à ${fmt.plural(p.totals.answers, 'question', 'questions')} : c’est un début. Il faut encore quelques exercices pour que ton profil se précise ; rien n’est jugé d’ici là.`
        : `${p.days_since_last != null && p.days_since_last >= 2 ? `Ta dernière séance date d’${fmt.ago(p.last_activity).replace('il y a ', 'il y a ')}. ` : ''}${plan.length ? 'Voici ce que je te propose pour aujourd’hui.' : 'Tu peux commencer quand tu veux.'}`;
      cta = h('a', {class: 'btn btn-gold btn-big', href: `${SESSION}?go=1`}, icon('play'), 'Commencer ma séance');
      if (plan.length) why = h('p', {class: 'why', text: `Environ ${DS.minutes(plan)} minutes · ${plan.map(b => titleOf(b.exercise)).slice(0, 3).join(', ')}.`});
    }
    const facts = h('ul', {class: 'facts', 'aria-label': 'Repères'},
      h('li', {}, h('strong', {text: p.totals.sessions_finished}), ` séance${p.totals.sessions_finished > 1 ? 's' : ''} terminée${p.totals.sessions_finished > 1 ? 's' : ''}`),
      h('li', {}, h('strong', {text: p.totals.answers}), ` réponse${p.totals.answers > 1 ? 's' : ''}`),
      p.totals.answers ? h('li', {}, h('strong', {text: fmt.pct(p.totals.correct / p.totals.answers)}), ' de réponses justes') : null,
      h('li', {}, h('strong', {text: p.skills.filter(s => s.attempts).length}), ` compétence${p.skills.filter(s => s.attempts).length > 1 ? 's' : ''} travaillée${p.skills.filter(s => s.attempts).length > 1 ? 's' : ''} sur ${p.skills.length}`));
    const hero = h('section', {class: 'hero on-forest', 'aria-labelledby': 'hello'}, h('div', {class: 'hero-in'},
      h('div', {}, h('h1', {id: 'hello', text: title}), h('p', {style: 'margin-top:16px', text: lead}), why ? h('div', {style: 'margin-top:12px'}, why) : null,
        h('div', {class: 'hero-actions'}, cta, secondary)),
      p.totals.answers ? h('div', {class: 'hero-side'}, facts, a ? h('div', {}, h('p', {class: 'fine', style: 'color:var(--on-forest-2)', text: 'Séance en cours'}),
        h('div', {class: 'ticks', style: 'margin-top:8px', role: 'img', 'aria-label': `${a.answered} questions sur ${a.total}`}, Array.from({length: a.total}, (_, i) => h('span', {class: `tick ${i < a.answered ? 'is-done' : i === a.answered ? 'is-now' : ''}`})))) : null) : null));
    if (mode === 'new') return [hero, h('div', {class: 'page'}, newbie())];
    return [hero, h('div', {class: 'page'}, h('div', {class: 'split'}, h('div', {}, progressSection(p, mode), skillsSection(p, mode)), h('div', {}, nextSection(p, mode), recentSection(p))))];
  }

  function newbie() {
    return h('section', {'aria-labelledby': 'next-steps'}, h('h2', {id: 'next-steps', text: 'Ce qui t’attend'}),
      h('ol', {class: 'divide', style: 'margin-top:16px'}, [['Écouter', 'Des sons courts, que tu peux réécouter ; tu choisis la réponse.'], ['Taper et jouer', 'Un rythme à la barre d’espace ou du doigt, une mélodie sur un clavier à l’écran.'],
        ['Lire', 'Reconnaître des notes sur une portée.'], ['Bilan', 'À la fin, tu vois ce que tu as déjà acquis et ce qu’il reste à travailler.']].map(([t, d]) => h('li', {class: 'row'}, h('div', {class: 'row-main'}, h('h3', {text: t}), h('p', {text: d}))))),
      h('p', {class: 'fine', style: 'margin-top:16px', text: 'Aucun graphique pour l’instant : ton profil se dessine au fil de la pratique.'}));
  }

  function progressSection(p, mode) {
    return h('section', {class: 'section', style: 'margin-top:0', 'aria-labelledby': 'prog'}, h('header', {}, h('h2', {id: 'prog', text: 'Ta progression récente'}),
      h('a', {href: '/web/progression.html', class: 'btn btn-quiet'}, 'Tout voir', icon('next'))), DS.viz.dayCharts(p.days, {max: 10}));
  }

  function skillsSection(p, mode) {
    const worked = p.skills.filter(s => s.attempts);
    const tag = s => s.status !== 'evalue' ? h('span', {class: 'tag tag-new', text: 'à préciser'}) : p.strengths.includes(s.id) ? h('span', {class: 'tag tag-strong', text: 'point fort'})
      : p.weaknesses.includes(s.id) ? h('span', {class: 'tag tag-work', text: 'à travailler'}) : h('span', {class: 'tag', text: 'en progrès'});
    return h('section', {class: 'section', 'aria-labelledby': 'sk'}, h('header', {}, h('h2', {id: 'sk', text: 'Tes compétences'}), h('a', {href: '/web/competences.html', class: 'btn btn-quiet'}, 'Le détail', icon('next'))),
      mode === 'thin' ? h('p', {class: 'fine', style: 'margin-bottom:12px', text: 'Une compétence n’est classée qu’à partir de 6 réponses : « à préciser » veut dire que les données manquent, pas que le niveau est faible.'}) : null,
      worked.length ? h('ul', {class: 'divide'}, worked.map(s => h('li', {class: 'row'}, h('div', {class: 'row-main'}, h('h3', {text: s.label}), h('p', {text: `${fmt.plural(s.attempts, 'réponse', 'réponses')} · dernière pratique ${fmt.ago(s.last_practiced)}`})), tag(s)))) :
        h('div', {class: 'empty'}, h('p', {text: 'Aucune compétence travaillée pour l’instant.'})),
      p.skills.length - worked.length ? h('p', {class: 'fine', style: 'margin-top:12px', text: `${fmt.plural(p.skills.length - worked.length, 'compétence pas encore travaillée', 'compétences pas encore travaillées')}.`}) : null);
  }

  function nextSection(p, mode) {
    const plan = p.next_plan, first = plan[0];
    const eligible = p.o08.upcoming.filter(u => u.available);
    const body = !first ? h('p', {text: 'Pas de recommandation pour l’instant.'}) : h('div', {class: 'stack'},
      h('div', {}, h('h3', {text: `${titleOf(first.exercise)} · niveau ${first.level}`}), h('p', {class: 'fine', text: reasonFr(first)})),
      h('a', {class: 'btn btn-primary', href: `${SESSION}?exercise=${encodeURIComponent(first.exercise)}&level=${first.level}`}, 'Travailler cet exercice seul'),
      p.weaknesses.length ? h('p', {class: 'fine', text: `Ce qui demande encore le plus de pratique : ${p.weaknesses.map(w => SKILL[w] || w).join(', ')}.`}) : null);
    const explain = h('details', {class: 'more'}, h('summary', {text: 'Comprendre cette recommandation'}), h('div', {class: 'more-body'},
      h('p', {}, h('strong', {text: 'Comment elle est choisie. '}), 'La séance est composée par des règles simples et visibles, à partir de tes réponses : d’abord les niveaux en cours (les plus fragiles en premier), puis les exercices nouveaux, puis une révision des niveaux acquis que tu n’as pas revus depuis un moment. Ce n’est pas un réseau de neurones.'),
      plan.length ? h('ul', {class: 'stack'}, plan.map(b => h('li', {}, h('strong', {text: `${titleOf(b.exercise)}, niveau ${b.level}`}), ` : ${reasonFr(b)}`))) : null,
      h('p', {}, h('strong', {text: 'Ce qui est observé. '}), `${fmt.plural(p.totals.answers, 'réponse enregistrée', 'réponses enregistrées')}, dont ${fmt.pct(p.totals.correct / Math.max(1, p.totals.answers))} justes. Ces chiffres sont des résultats, pas des estimations.`),
      eligible.some(u => u.status === 'ok') ? h('div', {}, h('p', {}, h('strong', {text: 'Ce qui est estimé. '}), 'Avant chaque question, le modèle de référence O08 (une formule transparente, pas un réseau de neurones) estime ta probabilité de réussite à partir de tes réponses précédentes. Ce n’est ni un niveau de maîtrise ni une promesse :'),
        h('ul', {class: 'stack', style: 'margin-top:8px'}, eligible.filter(u => u.status === 'ok').slice(0, 5).map(u => h('li', {text: `${titleOf(u.exercise)}, niveau ${u.level} : environ ${fmt.pct(u.p)}`})))) : h('p', {text: 'Pas encore assez de réponses dans plusieurs compétences pour qu’une estimation soit calculée : le modèle s’abstient plutôt que d’inventer un chiffre.'}),
      h('p', {class: 'fine'}, 'Le détail technique (calibration, comparaison avec un taux simple, historique des prévisions) est dans le ', h('a', {href: '/web/parcours.html#o08', text: 'laboratoire'}), '.')));
    return h('section', {'aria-labelledby': 'nx'}, h('h2', {id: 'nx', text: 'Prochain objectif'}), h('div', {class: 'panel stack', style: 'margin-top:16px'}, body, explain));
  }

  function recentSection(p) {
    const recent = p.sessions.filter(s => s.status !== 'active' || s.answered).slice(-3).reverse();
    return h('section', {class: 'section', 'aria-labelledby': 'rc'}, h('header', {}, h('h2', {id: 'rc', text: 'Activité récente'}), h('a', {href: '/web/historique.html', class: 'btn btn-quiet'}, 'Historique', icon('next'))),
      recent.length ? h('ul', {class: 'divide'}, recent.map(s => h('li', {class: 'row'}, h('div', {class: 'row-main'}, h('h3', {text: `${fmt.KIND[s.kind]} · ${fmt.STATUS[s.status]}`}),
        h('p', {text: `${fmt.dateTime(s.created_at)} · ${s.answered ? `${s.correct} juste${s.correct > 1 ? 's' : ''} sur ${s.answered}` : 'aucune réponse'}`})),
        s.status === 'active' ? h('a', {class: 'btn btn-secondary', href: `${SESSION}?resume=1`, text: 'Reprendre'}) : s.answered ? h('a', {class: 'btn btn-quiet', href: `${SESSION}?bilan=${encodeURIComponent(s.id)}`, text: 'Bilan'}) : null)))
        : h('div', {class: 'empty'}, h('p', {text: 'Pas encore de séance.'})));
  }
})(window.DS);
