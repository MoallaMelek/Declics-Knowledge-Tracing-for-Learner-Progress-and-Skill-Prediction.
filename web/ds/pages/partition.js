'use strict';
/* Partition : point d'entrée des deux analyses fondées sur le réseau de coordination de la collègue.
   Jouer seul = analyse individuelle existante (coordination.html) ; Jouer ensemble = analyse collective (ensemble.html). */
(function (DS) {
  const {h, icon} = DS;
  DS.boot({page: 'score', title: 'Partition', needsProfile: true, load});
  function load() {
    const card = (ic, title, text, href, label, fam) => h('article', {class: 'panel mode-card', 'data-family': fam},
      h('div', {class: 'mode-icon', 'aria-hidden': 'true'}, icon(ic)), h('h2', {text: title}), h('p', {text}),
      h('a', {class: 'btn btn-primary', href, text: label}));
    return h('div', {class: 'page'},
      h('header', {class: 'page-head'}, h('h1', {text: 'Partition'}),
        h('p', {text: 'Joue un passage avec sa partition : DÉCLIC mesure, note par note, l’avance et le retard, seul ou en groupe.'})),
      h('div', {class: 'mode-cards'},
        card('solo', 'Jouer seul', 'Analyse ton interprétation, découvre tes avances et tes retards, et identifie les difficultés à travailler.',
          '/web/coordination.html', 'Analyse individuelle', 'jeu'),
        card('group', 'Jouer ensemble', 'Analyse la synchronisation entre les musiciens d’un même ensemble et découvre les passages à retravailler collectivement.',
          '/web/ensemble.html', 'Analyse collective', 'harmonie')),
      h('p', {class: 'notice', style: 'margin-top:24px', text: 'Expérimental. Le réseau de coordination (contribution de l’équipe) a été entraîné sur des pistes séparées de cordes, bois et cuivres (URMP), une note à la fois. La partition est lue par le lecteur symbolique MusicXML/MIDI de la contribution OMR ; la lecture optique d’une image de partition n’est pas disponible.'}));
  }
})(window.DS);
