'use strict';
/* Profil : ce que DÉCLIC garde, comment l'exporter, comment le supprimer. Un profil n'est pas un compte : il n'y a ni mot
   de passe ni authentification, il distingue seulement les progressions sur cet appareil. */
(function (DS) {
  const {h, api, fmt, icon} = DS;

  DS.boot({page: 'profile', title: 'Profil', needsProfile: true, load});

  async function load(ctx) {
    const [p, list] = await Promise.all([api.progress(ctx.id), api.learners()]);
    if (ctx.stale()) return null;
    const l = p.learner, others = list.learners.filter(x => x.id !== l.id);
    const remove = async () => {
      const ok = await DS.confirmDialog({title: `Supprimer le profil « ${l.name} » ?`, danger: true, typed: l.name, confirm: 'Supprimer définitivement',
        body: [`Toutes les réponses (${fmt.plural(p.totals.answers, 'réponse', 'réponses')}) et les séances de ce profil seront effacées du serveur. Aucune sauvegarde n’est conservée.`, 'Si tu veux garder une trace, exporte tes données avant.']});
      if (!ok) return;
      try { await api.deleteLearner(l.id); DS.store.clear(); DS.toast('Profil supprimé.'); await DS.reload(); } catch (e) { DS.toast(`Suppression impossible : ${DS.tu(e.message)}`); }
    };
    return h('div', {class: 'page-narrow'},
      h('header', {class: 'page-head'}, h('h1', {text: 'Profil'}), h('p', {text: 'Ce que DÉCLIC garde de toi, et comment le récupérer ou l’effacer.'})),
      h('section', {class: 'panel stack'}, h('div', {class: 'cluster'}, h('span', {class: 'avatar', text: l.name.trim().charAt(0).toUpperCase()}), h('div', {}, h('h2', {text: l.name}), h('p', {class: 'muted', text: `Créé le ${fmt.date(l.created_at)}`}))),
        h('ul', {class: 'facts'}, h('li', {}, h('strong', {text: fmt.num(p.totals.answers, 0)}), ' réponses'), h('li', {}, h('strong', {text: fmt.num(p.totals.sessions_finished, 0)}), ' séances terminées'), h('li', {}, h('strong', {text: fmt.num(p.days.length, 0)}), ' jours de pratique'))),
      h('section', {class: 'section'}, h('h2', {text: 'Ce qu’est un profil'}),
        h('p', {text: 'Un profil sépare ta progression de celle des autres personnes qui utilisent cet appareil. Ce n’est pas un compte : il n’y a pas de mot de passe, et n’importe qui ouvrant DÉCLIC ici peut choisir ton profil. Tes données restent sur le serveur de ce poste.'})),
      h('section', {class: 'section'}, h('h2', {text: 'Changer de profil'}),
        others.length ? h('ul', {class: 'divide', style: 'margin-top:12px'}, others.map(o => h('li', {class: 'row'}, h('div', {class: 'row-main'}, h('h3', {text: o.name}), h('p', {text: `${fmt.plural(o.answers, 'réponse', 'réponses')} · dernière activité ${fmt.ago(o.last_activity)}`})),
          h('button', {type: 'button', class: 'btn btn-secondary', text: 'Ouvrir', 'aria-label': `Ouvrir le profil ${o.name}`, onclick: () => DS.activate(o.id, false)})))) : h('p', {class: 'muted', text: 'Aucun autre profil sur cet appareil.'}),
        h('div', {class: 'actions', style: 'margin-top:12px'}, h('button', {type: 'button', class: 'btn btn-secondary', onclick: () => DS.newProfileDialog()}, icon('plus'), 'Créer un profil'))),
      h('section', {class: 'section'}, h('h2', {text: 'Exporter tes données'}),
        h('p', {text: 'Un fichier JSON avec tes réponses, tes séances et tes niveaux, lisible hors de DÉCLIC.'}),
        h('div', {class: 'actions', style: 'margin-top:12px'}, h('a', {class: 'btn btn-secondary', href: api.exportUrl(l.id), download: `declic-${l.name.replace(/[^\w-]+/g, '_')}.json`}, icon('download'), 'Télécharger l’export'))),
      h('section', {class: 'section'}, h('h2', {text: 'Supprimer ce profil'}),
        h('p', {text: 'Efface définitivement toutes les données de ce profil. Pense à exporter avant.'}),
        h('div', {class: 'actions', style: 'margin-top:12px'}, h('button', {type: 'button', class: 'btn btn-danger', onclick: remove}, 'Supprimer ce profil…'))));
  }
})(window.DS);
