"""
Smart Traffic Control — met à jour simulation.html à partir de model.h

Usage :  python export_web.py                       (model.h -> simulation.html)
         python export_web.py autre_model.h page.html

Relit dans model.h : MODEL_VERSION, S_IN, M1, M2, FEAT_MU, FEAT_SIGMA,
MDL_W1, MDL_B1, MDL_W2, MDL_B2, DEMO, DEMO_LABEL, et réécrit le bloc compris
entre les marqueurs BEGIN/END MODEL DATA de la page. Le reste de la page
(scène, inférence JavaScript) n'est pas modifié.
"""
import json
import re
import sys

BEGIN = "/* BEGIN MODEL DATA — généré par export_web.py, ne pas modifier à la main */"
END = "/* END MODEL DATA */"


def read_model(path):
    src = open(path, encoding="utf-8").read()

    def define(name):
        m = re.search(r"#define\s+%s\s+(\S+)" % name, src)
        if not m:
            raise ValueError(f"#define {name} introuvable dans {path}")
        return m.group(1).strip('"')

    def scalar(name):
        m = re.search(r"const\s+float\s+%s\s*=\s*([-+0-9.eE]+)f?\s*;" % name, src)
        if not m:
            raise ValueError(f"{name} introuvable dans {path}")
        return m.group(1)

    def array(name, size=None):
        m = re.search(r"const\s+\w+\s+%s\[(\d+)\][^=]*=\s*\{([^}]*)\}" % name, src)
        if not m:
            raise ValueError(f"tableau {name} introuvable dans {path}")
        vals = [v.strip().rstrip("f") for v in m.group(2).split(",") if v.strip()]
        if len(vals) != int(m.group(1)):
            raise ValueError(f"{name} : {len(vals)} valeurs au lieu de {m.group(1)}")
        return vals

    ints = lambda vs: [int(v) for v in vs]
    # Les flottants sont recopiés tels qu'écrits en C (texte), JavaScript les
    # convertit ensuite en float32 avec Math.fround, comme le compilateur C.
    floats = lambda vs: [float(v) for v in vs]

    labels = re.search(r"DEMO_LABEL\[[^\]]*\]\s*=\s*\{([^}]*)\}", src).group(1)
    data = {
        "version": define("MODEL_VERSION"),
        "N_FEAT": int(define("N_FEAT")), "N_HID": int(define("N_HID")),
        "N_CLS": int(define("N_CLS")), "WIN": int(define("WIN")),
        "ACC_LSB": float(define("ACC_LSB").rstrip("f")),
        "GYR_LSB": float(define("GYR_LSB").rstrip("f")),
        "S_IN": float(scalar("S_IN")), "M1": float(scalar("M1")), "M2": float(scalar("M2")),
        "FEAT_MU": floats(array("FEAT_MU")), "FEAT_SIGMA": floats(array("FEAT_SIGMA")),
        "MDL_W1": ints(array("MDL_W1")), "MDL_B1": ints(array("MDL_B1")),
        "MDL_W2": ints(array("MDL_W2")), "MDL_B2": ints(array("MDL_B2")),
        "DEMO": ints(array("DEMO")),
        "DEMO_LABEL": re.findall(r'"([^"]*)"', labels),
        "synthetic": "SYNTH" in src[:400].upper(),
    }
    n, h, c, w = data["N_FEAT"], data["N_HID"], data["N_CLS"], data["WIN"]
    assert len(data["MDL_W1"]) == n * h and len(data["MDL_B1"]) == h
    assert len(data["MDL_W2"]) == h * c and len(data["MDL_B2"]) == c
    assert len(data["DEMO"]) == len(data["DEMO_LABEL"]) * w * 6
    return data


def write_page(data, page):
    html = open(page, encoding="utf-8").read()
    i, j = html.find(BEGIN), html.find(END)
    if i < 0 or j < i:
        raise ValueError(f"marqueurs MODEL DATA introuvables dans {page}")
    block = BEGIN + "\nconst MODEL = " + json.dumps(data, separators=(",", ":")) + ";\n"
    html = html[:i] + block + html[j:]
    open(page, "w", encoding="utf-8", newline="\n").write(html)


if __name__ == "__main__":
    model_h = sys.argv[1] if len(sys.argv) > 1 else "model.h"
    page = sys.argv[2] if len(sys.argv) > 2 else "simulation.html"
    d = read_model(model_h)
    write_page(d, page)
    print(f"{page} mis à jour avec {model_h} : modèle {d['version']}, "
          f"MLP {d['N_FEAT']}-{d['N_HID']}-{d['N_CLS']}, "
          f"{len(d['DEMO_LABEL'])} gestes de démo ({', '.join(d['DEMO_LABEL'])})")
