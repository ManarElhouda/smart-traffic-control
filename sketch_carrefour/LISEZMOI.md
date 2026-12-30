# Carrefour à 4 feux (comme `simulation.html`)

Un feu tricolore à chaque entrée du carrefour : Nord, Est, Sud, Ouest (12 LEDs).
L'agent est au centre, face à l'axe Nord-Sud.

| Geste reconnu (confiance ≥ 0,70) | Feux Nord et Sud | Feux Est et Ouest |
|---|---|---|
| GO | vert | rouge |
| STOP | rouge | vert |
| AUTRE ou confiance < 0,70 | inchangés | inchangés |

Le modèle ne reconnaît que le geste. C'est l'automate du sketch qui en déduit
les feux : l'axe qui était vert passe à l'orange (1 s), puis tout est rouge
(1 s, le carrefour se vide), puis l'autre axe passe au vert. Les deux axes ne
sont jamais verts en même temps. Au démarrage : Nord-Sud rouge, Est-Ouest vert.

## Deux modes : automatique et agent

| Mode | Quand | Comportement des feux |
|---|---|---|
| AUTOMATIQUE | Au démarrage, ou 30 s après le dernier geste valide | Chaque axe reste vert 10 s, puis l'autre axe passe au vert (carrefour sans agent) |
| AGENT | Dès qu'un STOP ou un GO est reconnu (confiance ≥ 0,70) | Les feux suivent les gestes de l'agent |

Un geste AUTRE (ou une confiance < 0,70) ne fait pas passer en mode agent et ne
prolonge pas le mode agent. Les durées se règlent en haut du sketch :
`T_VERT_AUTO` (10 000 ms) et `T_RETOUR_AUTO` (30 000 ms). Le moniteur série
affiche « Mode AUTOMATIQUE » ou « Mode AGENT » à chaque changement.

Les deux feux d'un même axe affichent toujours la même couleur : ils sont
branchés **en parallèle sur les mêmes broches** (2 LEDs par broche, chacune avec
sa propre résistance). Le code est donc le même qu'avec 2 feux.

## Câblage

| Couleur | Feux Nord + Sud | Feux Est + Ouest |
|---|---|---|
| rouge | D8 | D10 |
| orange (LED jaune) | D7 | D11 |
| vert | D9 | D12 |

- Chaque LED : broche → résistance **330 Ω** → anode (patte longue) ; cathode (patte courte) → GND.
  Avec 330 Ω, deux LEDs sur une broche consomment environ 18 mA, sous la limite conseillée de 20 mA.
- Feux placés aux coins, à droite de chaque route entrante : Nord au coin nord-ouest,
  Est au coin nord-est, Sud au coin sud-est, Ouest au coin sud-ouest.
- MPU6050 : VCC → 5V, GND → GND, SDA → A4, SCL → A5.
- Bouton de démo : D2 ↔ GND (résistance de tirage interne).

## Wokwi
1. Nouveau projet **Arduino Uno** sur wokwi.com.
2. Remplacer le contenu de `sketch.ino` par `sketch_carrefour.ino`.
3. Ajouter un fichier `model.h` (bouton « + ») et y coller `model.h`.
4. Onglet `diagram.json` : coller le contenu de `diagram.json` de ce dossier
   (12 LEDs et 12 résistances déjà câblées ; on peut les déplacer à la souris).
5. Lancer ▶, puis appuyer sur le bouton « Demo » : GO, AUTRE, STOP, GO…

## Arduino IDE
Ouvrir `sketch_carrefour.ino` (le dossier contient déjà `model.h`) et téléverser.

> `model.h` est une copie de celui du dossier principal (l'IDE Arduino ne voit
> que les fichiers du dossier du sketch). `train.py` la met à jour automatiquement
> à chaque entraînement : il suffit ensuite de téléverser à nouveau.
