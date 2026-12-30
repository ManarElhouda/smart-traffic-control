# Smart Traffic Control — commande des feux par gestes

Projet TinyMLOps, groupe G5 — 4IA3, ESPRIT (encadrant : M. Youssef Mejri).

Un agent de police porte un capteur MPU6050 au poignet. Un petit réseau de neurones
int8 (MLP 24-12-3, 339 paramètres) tourne **sur l'Arduino Uno** et reconnaît trois
gestes : **STOP**, **GO** et **AUTRE**. Il commande un carrefour à 4 feux sur 2 axes :

- GO → Nord-Sud passe au vert ;
- STOP → Est-Ouest passe au vert ;
- AUTRE, ou confiance < 0,70 → aucun changement.

Chaque changement passe par orange 1 s, puis rouge partout 1 s.

## Résultats (modèle v1.0-synth)

| Grandeur | Cible | Mesuré |
|---|---|---|
| Justesse int8, personnes jamais vues (simulation) | ≥ 90 % | 99,7 % |
| Écart float → int8 | ≤ 2 points | 0,0 point |
| Temps d'inférence sur l'Uno | ≤ 50 ms | ≈ 26 ms |
| Flash / RAM | ≤ 80 % / ≤ 75 % | 42 % / 41 % |
| Fausses actions, 10 min de flux | ≤ 1 | 1 (0 avec vote sur 2 fenêtres) |

Détails : `resultats.txt` (test) et `robustesse.txt` (bruit, capteur décalé, amplitude).
Le modèle actuel est entraîné sur des données **synthétiques**. La version `v2.0-reel`,
entraînée sur des gestes collectés, est en cours (S6).

## Structure du dépôt

```
smart_traffic/
├── README.md               ce fichier
├── requirements.txt        dépendances Python
├── train.py                données → caractéristiques → MLP → int8 → model.h (+ copie dans sketch_carrefour/)
├── evaluate.py             tests de robustesse et de fausses actions → robustesse.txt
├── verify.c                vérifie que le code C donne les mêmes classes que Python
├── export_web.py           recopie le modèle de model.h dans simulation.html
├── simulation.html         simulation complète du carrefour (modèle int8 identique au C)
├── model.h                 modèle int8 + inférence C (GÉNÉRÉ, ne pas modifier)
├── resultats.txt           justesse, rapport par classe, matrice de confusion
├── robustesse.txt          résultats de evaluate.py
├── collect/collect.ino     Arduino : envoie les mesures du MPU6050 en CSV à 50 Hz
├── collect.py              PC : enregistre un geste dans data/<GESTE>/<personne>_NN.csv
├── data/                   données réelles collectées (STOP/, GO/, AUTRE/)
├── sketch_carrefour/       programme final Arduino (carrefour 2 axes) + model.h + câblage Wokwi
├── sketch.ino              première version (2 LEDs), gardée pour l'historique
├── test_capteur/           Arduino : affiche les mesures du capteur (diagnostic)
├── diag_i2c/               Arduino : état des lignes SDA/SCL et scan I2C (diagnostic)
└── photo_materiels/        photos du matériel, schéma de câblage, position du capteur
```

## Installation

1. **Python 3.10 ou plus**, puis :
   ```
   pip install -r requirements.txt
   ```
2. **Arduino IDE 2** (carte « Arduino Uno », paquet `arduino:avr`). Aucune bibliothèque
   externe : le code n'utilise que `Wire.h`.
3. Optionnel : `gcc` pour `verify.c`.

## Relancer la simulation (sans matériel)

1. Ouvrir `simulation.html` dans un navigateur (double-clic, aucune installation).
2. Cliquer sur **Scénario automatique** : GO, AUTRE, geste hésitant, capteur débranché,
   STOP, GO.
3. Les cas limites sont aussi accessibles un par un : **Geste hésitant** (confiance 0,58 :
   refusé), **Capteur débranché** (feux figés) et **Test de sécurité** (40 commandes
   aléatoires, jamais deux axes non rouges en même temps).

On peut aussi simuler le programme Arduino sur [Wokwi](https://wokwi.com) : créer un
projet Arduino Uno, coller `sketch_carrefour/sketch_carrefour.ino`, `model.h` et
`diagram.json` (voir `sketch_carrefour/LISEZMOI.md`).

## Refaire toute la chaîne

```
python train.py                 # données synthétiques -> model.h, resultats.txt (graine 42)
python evaluate.py              # robustesse -> robustesse.txt
gcc verify.c -lm -o verify && ./verify     # doit afficher 100 %
python export_web.py            # met à jour simulation.html
```

Avec les vraies données :

```
# 1. téléverser collect/collect.ino, puis pour chaque geste (30 s, geste répété) :
python collect.py --port COM19 --geste STOP  --personne manar
python collect.py --port COM19 --geste GO    --personne manar
python collect.py --port COM19 --geste AUTRE --personne manar
# 2. entraîner (au moins 3 personnes pour un test sur une personne jamais vue)
python train.py --data data     # écrit model.h (v2.0-reel) et le recopie dans sketch_carrefour/
python export_web.py
```

## Déployer sur la carte

1. Ouvrir `sketch_carrefour/sketch_carrefour.ino` dans l'IDE Arduino.
2. Choisir la carte **Arduino Uno** et son port, puis **Téléverser**.
3. Ouvrir le moniteur série à **115200 bauds**. La carte affiche la version du modèle et
   l'état du capteur, puis, pour chaque geste : classe, confiance et temps d'inférence.

## Câblage

| Élément | Broche Arduino |
|---|---|
| Feu Est-Ouest : vert / orange / rouge | D12 / D11 / D10 (résistance 330 Ω chacune) |
| Feu Nord-Sud : vert / orange / rouge | D9 / D7 / D8 (résistance 330 Ω chacune) |
| MPU6050 : VCC / GND / SDA / SCL | 5V / GND / A4 / A5 |
| Bouton de démo | D2 et GND (pull-up interne) |

Schéma complet : `photo_materiels/schema_cablage.png`. Position du capteur :
`photo_materiels/position_capteur.png` (à plat sur le dessus du poignet, fils vers le coude).

## Équipe

| Rôle | Étudiant(e) |
|---|---|
| Chef de projet | Manar Elhouda Ben Farhat |
| Données | Ranim Barbouchi |
| Modèle | Asma Ben Hammouda, Hedi Marzouk |
| Embarqué | Roudayna Hammami |
| MLOps | Baraa Zouaghi |
| Simulation et tests | Ghaya Grioui |
