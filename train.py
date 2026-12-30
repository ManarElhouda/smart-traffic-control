"""
Smart Traffic Control — commande des feux par gestes (G5 4IA3, ESPRIT)
Partie IA : données -> caractéristiques -> modèles -> int8 -> model.h + sketch.ino

Usage :  python train.py                 (données synthétiques)
         python train.py --data data      (vraies données collectées)
Sorties : model.h (recopié dans sketch_carrefour/), resultats.txt,
          test_vectors.h (vérification C = Python)

ATTENTION : les données sont SYNTHÉTIQUES (gestes simulés). À remplacer par
des enregistrements réels (phyphox ou MPU6050) dès que possible.
"""
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

SEED = 42
FS = 50                 # fréquence d'échantillonnage (Hz)
WIN = 50                # fenêtre de 1 s = 50 mesures
CLASSES = ["STOP", "GO", "AUTRE"]
ACC_LSB = 16384.0       # MPU6050 : ±2 g  -> 16384 LSB/g
GYR_LSB = 131.0         # MPU6050 : ±250 °/s -> 131 LSB/(°/s)

rng = np.random.default_rng(SEED)


# ---------------------------------------------------------------------------
# 1) Données synthétiques : chaque "personne" a sa façon de faire les gestes
# ---------------------------------------------------------------------------
def make_person():
    return dict(amp=rng.uniform(0.7, 1.3), speed=rng.uniform(0.8, 1.2),
                tilt=rng.normal(0, 15, 3), noise=rng.uniform(0.05, 0.15))

def gravity(tilt_deg):
    """Vecteur gravité (g) pour une orientation de la main légèrement variable."""
    rx, ry = np.radians(tilt_deg[:2])
    return np.array([np.sin(ry), -np.sin(rx) * np.cos(ry), np.cos(rx) * np.cos(ry)])

def make_window(cls, p):
    t = np.arange(WIN) / FS
    acc = np.zeros((WIN, 3)); gyr = np.zeros((WIN, 3))
    a, s = p["amp"], p["speed"]
    t0 = rng.uniform(0.1, 0.35)                      # début du geste dans la fenêtre

    if cls == "STOP":        # main levée, paume en avant, poussée brève puis maintien
        g = gravity(p["tilt"] + np.array([0, 75, 0]))  # main verticale
        acc[:] = g
        pulse = np.exp(-((t - t0 - 0.15 / s) ** 2) / (2 * (0.05 / s) ** 2))
        acc[:, 1] += 1.2 * a * pulse                   # poussée vers l'avant
        gyr[:, 1] += 120 * a * np.gradient(pulse) * FS / 10
    elif cls == "GO":        # balayage latéral répété (« avancez »)
        acc[:] = gravity(p["tilt"])
        f = 1.5 * s
        env = np.clip((t - t0) * 4, 0, 1)
        gyr[:, 2] = 180 * a * env * np.sin(2 * np.pi * f * (t - t0))
        acc[:, 0] += 0.6 * a * env * np.cos(2 * np.pi * f * (t - t0))
    else:                    # AUTRE : repos, secousse, rotation du poignet, geste aléatoire
        kind = rng.integers(6)
        acc[:] = gravity(p["tilt"] + rng.normal(0, 25, 3))
        if kind == 1:        # secousse rapide
            acc += rng.normal(0, 0.5 * a, (WIN, 3)); gyr += rng.normal(0, 60 * a, (WIN, 3))
        elif kind == 2:      # rotation du poignet (axe x)
            gyr[:, 0] = 150 * a * np.sin(2 * np.pi * rng.uniform(0.5, 2.5) * t)
        elif kind == 3:      # mouvement lent quelconque
            ax = rng.integers(3)
            gyr[:, ax] = rng.uniform(-60, 60) * np.sin(np.pi * t)
            acc[:, rng.integers(3)] += rng.uniform(-0.4, 0.4) * np.sin(np.pi * t)
        elif kind == 4:      # geste ambigu : petit balayage hésitant (ressemble à GO)
            f = rng.uniform(0.8, 2.5)
            gyr[:, 2] = rng.uniform(40, 110) * a * np.sin(2 * np.pi * f * (t - t0))
            acc[:, 0] += 0.3 * a * np.cos(2 * np.pi * f * (t - t0))
        elif kind == 5:      # geste ambigu : poussée sans lever la main (ressemble à STOP)
            pulse = np.exp(-((t - t0 - 0.15) ** 2) / (2 * 0.06 ** 2))
            acc[:, 1] += rng.uniform(0.5, 1.2) * a * pulse
        # kind == 0 : main au repos

    acc += rng.normal(0, p["noise"], acc.shape)
    acc *= rng.uniform(0.9, 1.1)   # variabilité d'un essai à l'autre
    gyr += rng.normal(0, p["noise"] * 60, gyr.shape)
    raw = np.hstack([acc * ACC_LSB, gyr * GYR_LSB])  # valeurs brutes comme le MPU6050
    return np.clip(np.round(raw), -32768, 32767).astype(np.int16)

def make_dataset(persons, n_per_class):
    X, y = [], []
    for p in persons:
        for c, name in enumerate(CLASSES):
            for _ in range(n_per_class):
                X.append(make_window(name, p)); y.append(c)
    return np.array(X), np.array(y)

# ---------------------------------------------------------------------------
# 1 bis) VRAIES données : dossier data/<CLASSE>/<personne>_<n>.csv
#   - format Arduino (collect.py) : colonnes ax,ay,az,gx,gy,gz en valeurs brutes, 50 Hz
#   - format phyphox : deux fichiers <personne>_<n>_acc.csv et <personne>_<n>_gyr.csv
#     (accélération AVEC g en m/s², gyroscope en rad/s), rééchantillonnés à 50 Hz
# Chaque enregistrement est découpé en fenêtres de 1 s qui se chevauchent de 50 %.
# ---------------------------------------------------------------------------
import os, glob

def read_csv_any(path):
    for sep in [",", ";", "\t"]:
        try:
            a = np.genfromtxt(path, delimiter=sep, skip_header=1)
            if a.ndim == 2 and a.shape[1] >= 4 and not np.isnan(a).all():
                return a[~np.isnan(a).any(axis=1)]
        except ValueError:
            pass
    raise ValueError(f"Impossible de lire {path}")

def load_recording(stem):
    if os.path.exists(stem + ".csv"):                       # format Arduino
        return read_csv_any(stem + ".csv")[:, :6].astype(np.int16)
    acc, gyr = read_csv_any(stem + "_acc.csv"), read_csv_any(stem + "_gyr.csv")
    t0 = max(acc[0, 0], gyr[0, 0]); t1 = min(acc[-1, 0], gyr[-1, 0])
    t = np.arange(t0, t1, 1 / FS)
    a = np.stack([np.interp(t, acc[:, 0], acc[:, k]) for k in (1, 2, 3)], 1) / 9.80665   # m/s² -> g
    g = np.stack([np.interp(t, gyr[:, 0], gyr[:, k]) for k in (1, 2, 3)], 1) * 57.29578  # rad/s -> °/s
    raw = np.hstack([a * ACC_LSB, g * GYR_LSB])
    return np.clip(np.round(raw), -32768, 32767).astype(np.int16)

def load_real_data(folder):
    """Retourne les fenêtres X, les classes y et la personne de chaque fenêtre."""
    X, y, who = [], [], []
    for c, name in enumerate(CLASSES):
        files = glob.glob(os.path.join(folder, name, "*.csv"))
        stems = sorted({f[:-4].removesuffix("_acc").removesuffix("_gyr") for f in files})
        for stem in stems:
            rec = load_recording(stem)
            person = os.path.basename(stem).split("_")[0]
            for start in range(0, len(rec) - WIN + 1, WIN // 2):
                X.append(rec[start:start + WIN]); y.append(c); who.append(person)
        print(f"  {name:5s} : {len(stems)} enregistrements")
    return np.array(X), np.array(y), np.array(who)


# ---------------------------------------------------------------------------
# 2) Caractéristiques : moyenne, écart-type, min, max par axe -> 24 valeurs
#    (calcul identique à celui de l'Arduino, en float32)
# ---------------------------------------------------------------------------
def features(raw):
    phys = raw.astype(np.float32).copy()
    phys[..., :3] /= np.float32(ACC_LSB)
    phys[..., 3:] /= np.float32(GYR_LSB)
    mean = phys.mean(axis=-2)
    std = np.sqrt(np.maximum((phys ** 2).mean(axis=-2) - mean ** 2, 0))
    return np.concatenate([mean, std, phys.min(axis=-2), phys.max(axis=-2)], -1).astype(np.float32)


# ---------------------------------------------------------------------------
# 3) Quantification int8 et inférence entière (copie exacte du code C)
# ---------------------------------------------------------------------------
def roundf(x):                       # arrondi "loin de zéro" comme roundf() en C
    return np.sign(x) * np.floor(np.abs(x) + 0.5)

def q8(x, s):
    return np.clip(roundf(x / s), -127, 127).astype(np.int32)

def quantize(mlp, Xn_train):
    W1, W2 = mlp.coefs_; b1, b2 = mlp.intercepts_
    s_in = np.float32(np.abs(Xn_train).max() / 127)
    s_w1 = np.float32(np.abs(W1).max() / 127); s_w2 = np.float32(np.abs(W2).max() / 127)
    h = np.maximum(Xn_train @ W1 + b1, 0)
    s_h = np.float32(np.percentile(h, 99.9) / 127)
    return dict(s_in=s_in, s_h=s_h,
                W1=q8(W1, s_w1), b1=roundf(b1 / (s_in * s_w1)).astype(np.int32),
                W2=q8(W2, s_w2), b2=roundf(b2 / (s_h * s_w2)).astype(np.int32),
                m1=np.float32(s_in * s_w1 / s_h), m2=np.float32(s_h * s_w2))

def infer_int8(q, Xn):
    xi = q8(Xn, q["s_in"])
    acc1 = xi @ q["W1"] + q["b1"]
    hq = np.clip(roundf(np.maximum(acc1, 0).astype(np.float32) * q["m1"]), 0, 127).astype(np.int32)
    logits = (hq @ q["W2"] + q["b2"]).astype(np.float32) * q["m2"]
    e = np.exp(logits - logits.max(-1, keepdims=True))
    return e / e.sum(-1, keepdims=True)


INFER_C = r"""
// ---------------- Inférence (identique à infer_int8 en Python) ----------------
#include <math.h>
static int8_t q8(float x) {
  float r = roundf(x);
  if (r > 127) r = 127;
  if (r < -127) r = -127;
  return (int8_t)r;
}

// Accumulateur de caractéristiques : on ajoute les mesures une par une,
// sans stocker la fenêtre (économise la RAM de l'Uno)
struct FeatAcc { float sum[6], sq[6], mn[6], mx[6]; int n; };
static void feat_reset(struct FeatAcc* A) {
  for (int a = 0; a < 6; a++) { A->sum[a] = 0; A->sq[a] = 0; A->mn[a] = 1e9f; A->mx[a] = -1e9f; }
  A->n = 0;
}
static void feat_add(struct FeatAcc* A, const int16_t raw[6]) {
  for (int a = 0; a < 6; a++) {
    float v = (float)raw[a] / (a < 3 ? ACC_LSB : GYR_LSB);
    A->sum[a] += v; A->sq[a] += v * v;
    if (v < A->mn[a]) A->mn[a] = v;
    if (v > A->mx[a]) A->mx[a] = v;
  }
  A->n++;
}

// Classe à partir des mesures accumulées : 0 STOP, 1 GO, 2 AUTRE ; confiance dans *conf
static int classify_acc(const struct FeatAcc* A, float* conf) {
  float f[N_FEAT];
  for (int a = 0; a < 6; a++) {
    float m = A->sum[a] / A->n, var = A->sq[a] / A->n - m * m;
    f[a] = m; f[6 + a] = sqrtf(var > 0 ? var : 0); f[12 + a] = A->mn[a]; f[18 + a] = A->mx[a];
  }
  int8_t xi[N_FEAT];
  for (int k = 0; k < N_FEAT; k++) xi[k] = q8(((f[k] - FEAT_MU[k]) / FEAT_SIGMA[k]) / S_IN);

  int8_t h[N_HID];
  for (int j = 0; j < N_HID; j++) {
    int32_t acc = MDL_B1[j];
    for (int k = 0; k < N_FEAT; k++) acc += (int32_t)xi[k] * (int8_t)pgm_read_byte(&MDL_W1[j * N_FEAT + k]);
    float v = roundf((acc > 0 ? (float)acc : 0.0f) * M1);
    h[j] = (int8_t)(v > 127 ? 127 : v);
  }
  float logit[N_CLS], best = -1e9f; int cls = 0;
  for (int c = 0; c < N_CLS; c++) {
    int32_t acc = MDL_B2[c];
    for (int j = 0; j < N_HID; j++) acc += (int32_t)h[j] * (int8_t)pgm_read_byte(&MDL_W2[c * N_HID + j]);
    logit[c] = (float)acc * M2;
    if (logit[c] > best) { best = logit[c]; cls = c; }
  }
  float s = 0;
  for (int c = 0; c < N_CLS; c++) s += expf(logit[c] - best);
  *conf = 1.0f / s;
  return cls;
}

// Fenêtre brute [WIN][6] stockée en PROGMEM (gestes de démonstration)
static int classify(const int16_t* win, float* conf) {
  struct FeatAcc A; feat_reset(&A);
  int16_t raw[6];
  for (int i = 0; i < WIN; i++) {
    for (int a = 0; a < 6; a++) raw[a] = (int16_t)pgm_read_word(&win[i * 6 + a]);
    feat_add(&A, raw);
  }
  return classify_acc(&A, conf);
}
"""

# ---------------------------------------------------------------------------
# 4) Export C
# ---------------------------------------------------------------------------
def c_array(name, a, ctype, progmem=True):
    flat = ", ".join(str(int(v)) for v in np.asarray(a).ravel())
    pm = " PROGMEM" if progmem else ""
    return f"const {ctype} {name}[{np.asarray(a).size}]{pm} = {{{flat}}};\n"

def c_floats(name, a):
    return f"const float {name}[{len(a)}] = {{{', '.join(f'{v:.8e}f' for v in a)}}};\n"

def write_model_h(q, mu, sigma, demo_windows, path="model.h", real=False):
    H = q["W1"].shape[1]
    s = ["// Généré par train.py — ne pas modifier à la main\n",
         "// Modèle : MLP 24-%d-3, poids int8, données %s\n" % (H, "réelles" if real else "SYNTHÉTIQUES"),
         "#pragma once\n#include <stdint.h>\n",
         "#ifndef PROGMEM\n#define PROGMEM\n#define pgm_read_byte(p) (*(p))\n#define pgm_read_word(p) (*(p))\n#endif\n",
         f"#define MODEL_VERSION \"{'v2.0-reel' if real else 'v1.0-synth'}\"\n#define N_FEAT 24\n#define N_HID {H}\n#define N_CLS 3\n#define WIN {WIN}\n",
         f"#define ACC_LSB {ACC_LSB}f\n#define GYR_LSB {GYR_LSB}f\n",
         f"const float S_IN = {q['s_in']:.8e}f;\nconst float M1 = {q['m1']:.8e}f;\nconst float M2 = {q['m2']:.8e}f;\n",
         c_floats("FEAT_MU", mu), c_floats("FEAT_SIGMA", sigma),
         c_array("MDL_W1", q["W1"].T, "int8_t"),       # stocké [N_HID][N_FEAT]
         c_array("MDL_B1", q["b1"], "int32_t", progmem=False),
         c_array("MDL_W2", q["W2"].T, "int8_t"),       # stocké [N_CLS][N_HID]
         c_array("MDL_B2", q["b2"], "int32_t", progmem=False),
         "// Gestes de démonstration (fenêtres du jeu de test) : GO, AUTRE, STOP\n",
         "#define N_DEMO 3\n",
         c_array("DEMO", demo_windows, "int16_t"),
         "const char* const DEMO_LABEL[N_DEMO] = {\"GO\", \"AUTRE\", \"STOP\"};\n",
         INFER_C]
    open(path, "w").write("".join(s))


# ---------------------------------------------------------------------------
# Programme principal
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", help="dossier des vraies données (sinon : données synthétiques)")
    args = ap.parse_args()

    if args.data:
        print("Chargement des vraies données depuis", args.data)
        X, y, who = load_real_data(args.data)
        people = sorted(set(who))
        if len(people) >= 3:          # test = 1 personne jamais vue, val = 1 autre personne
            te, va = people[-1], people[-2]
            mte, mva = who == te, who == va
            source = f"vraies données, test = {te} (jamais vu), val = {va}"
        else:                          # trop peu de personnes : découpage aléatoire
            print("ATTENTION : moins de 3 personnes, le test n'est pas indépendant")
            perm = rng.permutation(len(y)); n = len(y)
            mte = np.zeros(n, bool); mte[perm[: n // 6]] = True
            mva = np.zeros(n, bool); mva[perm[n // 6: n // 3]] = True
            source = "vraies données, découpage aléatoire"
        mtr = ~(mte | mva)
        Xtr_raw, ytr = X[mtr], y[mtr]; Xva_raw, yva = X[mva], y[mva]; Xte_raw, yte = X[mte], y[mte]
    else:
        persons = [make_person() for _ in range(10)]
        # Séparation PAR PERSONNE : le test ne contient que des personnes jamais vues
        Xtr_raw, ytr = make_dataset(persons[:7], 60)
        Xva_raw, yva = make_dataset(persons[7:8], 60)
        Xte_raw, yte = make_dataset(persons[8:], 60)
        source = "données SYNTHÉTIQUES, test = 2 personnes simulées jamais vues"

    Ftr, Fva, Fte = features(Xtr_raw), features(Xva_raw), features(Xte_raw)
    mu = Ftr.mean(0); sigma = Ftr.std(0) + 1e-6
    Xtr, Xva, Xte = [((F - mu) / sigma).astype(np.float32) for F in (Ftr, Fva, Fte)]

    # Baseline : régression logistique
    base = LogisticRegression(max_iter=2000, random_state=SEED).fit(Xtr, ytr)
    acc_base = accuracy_score(yte, base.predict(Xte))

    # Candidat / retenu : petit réseau 24-12-3
    mlp = MLPClassifier(hidden_layer_sizes=(12,), alpha=1e-3, max_iter=1500,
                        random_state=SEED).fit(Xtr, ytr)
    acc_val = accuracy_score(yva, mlp.predict(Xva))
    acc_float = accuracy_score(yte, mlp.predict(Xte))

    # Quantification int8
    q = quantize(mlp, Xtr)
    P = infer_int8(q, Xte); pred8 = P.argmax(1)
    acc_int8 = accuracy_score(yte, pred8)

    n_params = 24 * 12 + 12 + 12 * 3 + 3
    macs = 24 * 12 + 12 * 3
    rep = classification_report(yte, pred8, target_names=CLASSES, digits=3)
    cm = confusion_matrix(yte, pred8)

    out = [
        "=== Smart Traffic Control — résultats ===",
        f"Source : {source}",
        f"Fenêtres : train {len(ytr)} | val {len(yva)} | test {len(yte)}",
        f"Baseline régression logistique : {acc_base:.3f}  ({24*3+3} paramètres)",
        f"MLP 24-12-3 float : val {acc_val:.3f} | test {acc_float:.3f}",
        f"MLP 24-12-3 int8  : test {acc_int8:.3f}   (écart float -> int8 : {100*(acc_float-acc_int8):+.2f} points)",
        f"Paramètres : {n_params} | MAC : {macs} | Taille poids int8 ≈ {24*12+12*3} o + biais {4*15} o",
        "\nRapport par classe (int8) :\n" + rep,
        "Matrice de confusion (lignes = vrai, colonnes = prédit ; STOP, GO, AUTRE) :\n" + str(cm),
    ]
    print("\n".join(out)); open("resultats.txt", "w").write("\n".join(out) + "\n")

    # Fenêtres de démo : un exemple bien reconnu de chaque classe, ordre GO, AUTRE, STOP
    demo = []
    for c in [1, 2, 0]:
        ok = np.where((yte == c) & (pred8 == c))[0]
        demo.append(Xte_raw[ok[np.argmax(P[ok, c])]])
    write_model_h(q, mu, sigma, np.array(demo), real=bool(args.data))

    # L'IDE Arduino ne voit que les fichiers du dossier du sketch :
    # on recopie model.h à côté de chaque sketch, pour ne jamais garder un ancien modèle.
    import shutil
    copies = []
    for dossier in ["sketch_carrefour"]:
        if os.path.isdir(dossier):
            shutil.copyfile("model.h", os.path.join(dossier, "model.h"))
            copies.append(os.path.join(dossier, "model.h"))

    # Vecteurs pour vérifier que le C donne les mêmes classes que Python
    with open("test_vectors.h", "w") as f:
        f.write(f"#define N_TEST {len(yte)}\n")
        f.write(c_array("TEST_RAW", Xte_raw, "int16_t", progmem=False))
        f.write(c_array("TEST_PY", pred8, "uint8_t", progmem=False))
    print("\nFichiers écrits : model.h, test_vectors.h, resultats.txt")
    if copies:
        print("model.h recopié dans : " + ", ".join(copies))
    else:
        print("ATTENTION : dossier sketch_carrefour introuvable, model.h n'a pas été recopié")
    print("Pour mettre à jour la page web : python export_web.py")
