'use strict';
/* Thème clair / sombre. Chargé en synchrone dans <head>, avant la feuille de style : le bon thème est posé
   avant le premier rendu (aucun flash). Préférence : « system » (défaut, suit l'appareil), « light » ou « dark »,
   mémorisée dans ce navigateur et partagée entre les onglets. */
(function () {
  var KEY = 'declic-theme';
  var root = document.documentElement;
  var media = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  var listeners = [];
  var CHROME = {dark: '#141518', light: '#F3F4F6'};

  function pref() {
    try { var v = localStorage.getItem(KEY); return v === 'light' || v === 'dark' ? v : 'system'; } catch (e) { return 'system'; }
  }
  function apply() {
    var p = pref(), theme = p === 'system' ? (media && media.matches ? 'dark' : 'light') : p;
    root.setAttribute('data-theme', theme);
    root.style.colorScheme = theme;
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', CHROME[theme]);
    listeners.forEach(function (fn) { fn(theme, p); });
  }
  window.DSTheme = {
    pref: pref,
    current: function () { return root.getAttribute('data-theme'); },
    set: function (p) {
      try { if (p === 'system') localStorage.removeItem(KEY); else localStorage.setItem(KEY, p); } catch (e) { /* mode privé : le choix dure le temps de la page */ }
      apply();
      if (p !== 'system' && root.getAttribute('data-theme') !== p) { root.setAttribute('data-theme', p); root.style.colorScheme = p; listeners.forEach(function (fn) { fn(p, p); }); }
    },
    subscribe: function (fn) { listeners.push(fn); },
  };
  apply();
  if (media && media.addEventListener) media.addEventListener('change', function () { if (pref() === 'system') apply(); });
  window.addEventListener('storage', function (e) { if (e.key === KEY || e.key === null) apply(); });
})();
