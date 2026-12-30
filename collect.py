"""
collect.py — enregistre les gestes envoyés par collect.ino (Arduino + MPU6050)
À lancer sur le PC ou la Raspberry Pi, l'Arduino branché en USB.

Installation :  pip install pyserial
Exemple     :  python collect.py --port COM3 --geste STOP --personne manar
               (sur Raspberry Pi / Linux, le port est souvent /dev/ttyACM0 ou /dev/ttyUSB0)

Pendant l'enregistrement (30 s par défaut), refais le geste en boucle :
geste, pause d'environ 1 s, geste, pause...  Pour AUTRE : bouge la main
n'importe comment, reste immobile, gratte-toi la tête, etc.
Le fichier est créé dans data/<GESTE>/<personne>_<numéro>.csv
"""
import argparse, os, time
import serial

ap = argparse.ArgumentParser()
ap.add_argument("--port", required=True, help="ex. COM3 (Windows) ou /dev/ttyACM0")
ap.add_argument("--geste", required=True, choices=["STOP", "GO", "AUTRE"])
ap.add_argument("--personne", required=True, help="prénom sans espace, ex. manar")
ap.add_argument("--secondes", type=int, default=30)
args = ap.parse_args()

dossier = os.path.join("data", args.geste)
os.makedirs(dossier, exist_ok=True)
n = 1
while os.path.exists(os.path.join(dossier, f"{args.personne}_{n:02d}.csv")):
    n += 1
chemin = os.path.join(dossier, f"{args.personne}_{n:02d}.csv")

port = serial.Serial(args.port, 115200, timeout=1)
time.sleep(2)                       # l'Arduino redémarre à l'ouverture du port
port.reset_input_buffer()

for i in (3, 2, 1):
    print(f"Prépare le geste {args.geste}... {i}"); time.sleep(1)
print(f"ENREGISTREMENT {args.secondes} s : fais le geste {args.geste} en boucle !")

lignes, perdues, fin = 0, 0, time.time() + args.secondes
with open(chemin, "w") as f:
    f.write("ax,ay,az,gx,gy,gz\n")
    while time.time() < fin:
        ligne = port.readline().decode(errors="ignore").strip()
        parts = ligne.split(",")
        if ligne == "PERDU":
            perdues += 1
        elif len(parts) == 6 and all(p.lstrip("-").isdigit() for p in parts):
            f.write(ligne + "\n"); lignes += 1

port.close()
print(f"Terminé : {lignes} mesures ({lignes / 50:.1f} s) enregistrées dans {chemin}")
if perdues:
    print(f"Mesures perdues (mauvais contact du capteur) : {perdues}")
if lignes < args.secondes * 40:
    print("ATTENTION : moins de mesures que prévu, vérifie le câblage et le port.")
