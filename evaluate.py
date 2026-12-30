"""
evaluate.py — tests de robustesse et de fausses actions du modèle int8 (simulation).

Ré-entraîne exactement le même modèle que train.py (même graine, mêmes données
synthétiques), puis mesure :
  1. la justesse int8 sur des personnes simulées jamais vues ;
  2. la robustesse : bruit ajouté, capteur décalé (tourné sur le poignet),
     gestes plus faibles / plus forts ;
  3. les fausses actions en flux continu : 10 min de gestes AUTRE
     (600 fenêtres de 1 s) → combien déclencheraient un changement de feu.

Usage : python evaluate.py          (écrit robustesse.txt)
"""
import numpy as np
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import accuracy_score

import train as T                    # mêmes fonctions et même graine que train.py

SEUIL = 0.70
CLASSES = T.CLASSES

# --- 1) Même entraînement que train.py (données synthétiques) ---------------
persons = [T.make_person() for _ in range(10)]
Xtr_raw, ytr = T.make_dataset(persons[:7], 60)
T.make_dataset(persons[7:8], 60)                  # validation (consomme le même hasard)
Xte_raw, yte = T.make_dataset(persons[8:], 60)
Ftr = T.features(Xtr_raw)
mu = Ftr.mean(0); sigma = Ftr.std(0) + 1e-6
norm = lambda raw: ((T.features(raw) - mu) / sigma).astype(np.float32)
mlp = MLPClassifier(hidden_layer_sizes=(12,), alpha=1e-3, max_iter=1500,
                    random_state=T.SEED).fit(norm(Xtr_raw), ytr)
q = T.quantize(mlp, norm(Xtr_raw))

def predict(raw):
    P = T.infer_int8(q, norm(raw))
    return P.argmax(1), P.max(1)

def acc(raw, y):
    return accuracy_score(y, predict(raw)[0])

# --- 2) Perturbations -------------------------------------------------------
def to_phys(raw):
    p = raw.astype(np.float64)
    p[..., :3] /= T.ACC_LSB; p[..., 3:] /= T.GYR_LSB
    return p

def to_raw(p):
    r = p.copy(); r[..., :3] *= T.ACC_LSB; r[..., 3:] *= T.GYR_LSB
    return np.clip(np.round(r), -32768, 32767).astype(np.int16)

rng = np.random.default_rng(123)

def add_noise(raw, sigma_g):
    p = to_phys(raw)
    p[..., :3] += rng.normal(0, sigma_g, p[..., :3].shape)
    p[..., 3:] += rng.normal(0, sigma_g * 60, p[..., 3:].shape)
    return to_raw(p)

def rotate(raw, deg):
    """Capteur tourné de `deg` degrés autour de l'axe de l'avant-bras (x)."""
    a = np.radians(deg); c, s = np.cos(a), np.sin(a)
    R = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    p = to_phys(raw)
    p[..., :3] = p[..., :3] @ R.T; p[..., 3:] = p[..., 3:] @ R.T
    return to_raw(p)

def scale(raw, k):
    """Geste plus faible (k < 1) ou plus fort (k > 1) ; la gravité ne change pas."""
    p = to_phys(raw)
    g = p[..., :3].mean(axis=-2, keepdims=True)
    p[..., :3] = g + k * (p[..., :3] - g); p[..., 3:] *= k
    return to_raw(p)

lignes = ["=== Smart Traffic Control — robustesse (simulation, modèle int8) ===",
          f"Référence : test = 2 personnes jamais vues, {len(yte)} fenêtres -> justesse {acc(Xte_raw, yte):.3f}", ""]

new_persons = [T.make_person() for _ in range(5)]
Xn, yn = T.make_dataset(new_persons, 60)
lignes.append(f"5 nouvelles personnes simulées ({len(yn)} fenêtres) : {acc(Xn, yn):.3f}")

lignes.append("\nBruit ajouté (écart-type, accéléro en g / gyro x60 en °/s) :")
for s in [0.05, 0.10, 0.20, 0.30]:
    lignes.append(f"  sigma {s:.2f} g : {acc(add_noise(Xte_raw, s), yte):.3f}")

lignes.append("\nCapteur décalé (tourné autour de l'avant-bras) :")
for d in [10, 20, 30, 45]:
    lignes.append(f"  {d:2d} degrés : {acc(rotate(Xte_raw, d), yte):.3f}")

lignes.append("\nAmplitude du geste :")
for k in [0.5, 0.7, 1.3, 1.5]:
    lignes.append(f"  x{k:.1f} : {acc(scale(Xte_raw, k), yte):.3f}")

# --- 3) Fausses actions en flux continu (10 min de AUTRE) -------------------
flux_persons = [T.make_person() for _ in range(5)]
Xf = np.array([T.make_window("AUTRE", flux_persons[i % 5]) for i in range(600)])
cls, conf = predict(Xf)
action = (conf >= SEUIL) & (cls != 2)
vote = action[1:] & action[:-1] & (cls[1:] == cls[:-1])     # même geste 2 fenêtres de suite
lignes.append("\nFlux continu : 600 fenêtres AUTRE (= 10 min), 5 personnes simulées")
lignes.append(f"  fausses actions, règle actuelle (confiance >= {SEUIL}) : {int(action.sum())} / 10 min")
lignes.append(f"  fausses actions avec vote sur 2 fenêtres consécutives : {int(vote.sum())} / 10 min")

# Gestes manqués : STOP/GO valides rejetés par le seuil
Pte = T.infer_int8(q, norm(Xte_raw))
sg = yte != 2
rejet = (Pte[sg].max(1) < SEUIL).mean()
lignes.append(f"\nGestes STOP/GO rejetés par le seuil {SEUIL} (aucune action) : {100*rejet:.1f} %")

print("\n".join(lignes))
open("robustesse.txt", "w", encoding="utf-8").write("\n".join(lignes) + "\n")
print("\nFichier écrit : robustesse.txt")
