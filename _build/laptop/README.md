Modèle 3D de l'ordinateur de la page Kleaner (`img/kleaner-laptop.webp`). Jamais chargé par le site : il sert à refaire l'image.

1. `model.js` + three.js 0.149 (`npm i three@0.149.0`, fichier `build/three.min.js`) dans une page vide, fond transparent.
2. `Laptop3D(scene, canvas, ecran, { pw: 720, ph: 432 }).jump({ ry: -0.3, el: 0.24, op: 1 })`, puis capture en 1640 px de large, rognée au plus juste (et une version 820 px).
3. Reporter la matrice de l'écran (ramenée à une image de 1000 px de large) dans `.k-lid` de `assets/kleaner.css`.

Écrans de Kleaner (`img/kleaner-app/`, `screens.json`) : `captures.py`, depuis le mode démo du dépôt Kleaner. À relancer quand l'interface change ; les légendes sont dans `_build/install.json` (`page.demo.steps`).
