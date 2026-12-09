# V2 : lancement, vérifications et limites

Branche locale `design/interactive-music-identity` (partie de `ux/learner-redesign` @ `a474cc0`). Rien n'a été poussé ni déployé.

## Lancer (PowerShell, sur cette machine)
```powershell
cd C:\Users\moall\Documents\Codex\2026-12-07\declic-ux-redesign
$env:PYTHONPATH='.'
& 'C:\Users\moall\Documents\Codex\2026-12-06\new-chat\implementation\.venv\Scripts\python.exe' -m uvicorn axis7.server:app --host 127.0.0.1 --port 8000
```
Puis ouvrir http://127.0.0.1:8000/. La base utilisée est la copie `runtime\learning.sqlite` de ce dossier, pas la base d'origine.

Revenir à la V1 : branche `ux/learner-redesign`. Version d'avant les refontes : commit `225c53c`, intact.

## Vérifié (preuves dans `09-preuves/` du zip)
- Suite complète : 665 réussis, 1 ignoré, aucun échec (référence V1 : 650 réussis, 1 ignoré).
- 13 tests ajoutés : thème posé avant la feuille de style, choix mémorisé, aucun emblème sur question et correction, barre de séance neutre, rien d'animé pendant le stimulus, graphiques existants.
- 10 parcours automatisés en navigateur (ceux de la V1) rejoués.
- Contrôles V2 en navigateur : thème système et choix sur 8 pages, synchronisation entre onglets, mouvement réduit, aucune animation pendant l'audio, raccourcis clavier, cibles tactiles, anneau de focus.
- Accessibilité calculée à 320, 390, 768, 1024, 1440 et 1920 px dans les deux thèmes : contraste du texte, noms accessibles, titres, débordement horizontal. Seule réserve : le lien « laboratoire » dans une phrase fait 18 px de haut (exception WCAG pour un lien en ligne).
- Les 12 exercices (question et correction) capturés dans les deux thèmes, sans débordement ni erreur console.
- Zoom 200 % et 400 % (reflux) : ni débordement ni texte coupé sur 7 pages.
- Délais, réécoutes, envois de réponse et appels audio de `session.js` identiques à la V1 : les quatre lignes qui diffèrent ne changent que l'affichage. `axis7/` n'est pas modifié.

## Limites
- Aucun lecteur d'écran utilisé.
- Chromium seulement ; écrans et toucher émulés, pas d'appareil physique, ni Safari ni Firefox.
- Aucun test avec de vrais utilisateurs : le jugement visuel est le nôtre.
- Mode « couleurs forcées » de Windows : règles prévues mais non vérifiées.
- En thème clair, le temps corail « en cours » contraste peu avec la piste (1,8:1) ; il est aussi plus haut et le compteur « n / total » dit la même chose.
- Une seule police (celle du projet). Une police de titre plus expressive demanderait un téléchargement, à décider.
- `labo.html` déborde à 390 px (laboratoire, hors périmètre, non modifié).
- Profils de test reconnus à leur nom ; pas de renommage de profil (le serveur ne le propose pas).
