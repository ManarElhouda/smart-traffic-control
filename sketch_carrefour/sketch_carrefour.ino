// Smart Traffic Control — carrefour à DEUX AXES commandé par gestes (G5 4IA3, ESPRIT)
// Arduino Uno + MPU6050 (A4/A5) + 4 feux tricolores (12 LEDs) + bouton (D2)
// Les feux Nord et Sud sont branchés en parallèle sur D8/D7/D9, Est et Ouest sur
// D10/D11/D12 : 2 LEDs par broche, chacune avec sa résistance de 330 ohms.
//
// L'agent est au centre du carrefour et fait face à l'axe Nord-Sud.
//   GO    -> Nord-Sud VERT, Est-Ouest ROUGE
//   STOP  -> Nord-Sud ROUGE, Est-Ouest VERT
//   AUTRE ou confiance < 0,70 -> aucun changement
// Le modèle ne reconnaît que le geste ; c'est l'automate ci-dessous qui en déduit
// les deux axes. Sécurité : les deux axes ne sont JAMAIS verts en même temps,
// et chaque changement passe par ORANGE 1 s puis ROUGE PARTOUT 1 s.
//
// Deux modes de commande des feux :
//  - AUTOMATIQUE (au démarrage, ou 30 s après le dernier geste valide) : les feux
//    tournent seuls, chaque axe reste vert 10 s, comme un carrefour sans agent.
//  - AGENT : dès qu'un STOP ou un GO est reconnu (confiance >= 0,70), l'agent prend
//    la main ; les feux suivent ses gestes. AUTRE ne compte pas comme geste valide.
// Dans les deux modes, les changements passent par orange 1 s puis rouge partout 1 s.
//
// Deux sources de gestes en même temps (comme sketch.ino) :
//  1) TEMPS RÉEL : capteur lu à 50 Hz, une décision par fenêtre de 1 s,
//     le feu ne change que si 2 fenêtres de suite donnent le même geste.
//  2) DÉMO : chaque appui sur le bouton rejoue un geste enregistré (GO, AUTRE, STOP).
#include <Wire.h>
#include <avr/pgmspace.h>
#include "model.h"

// ---- Broches : axe Nord-Sud (mêmes broches rouge/vert que sketch.ino) + axe Est-Ouest
const byte NS_ROUGE = 8, NS_ORANGE = 7, NS_VERT = 9;
const byte EO_ROUGE = 10, EO_ORANGE = 11, EO_VERT = 12;
const byte BOUTON = 2, MPU = 0x68;

const float SEUIL = 0.70f;                  // confiance minimale
const unsigned long PERIODE_US = 20000;     // 50 Hz
const unsigned long T_ORANGE = 1000;        // ms
const unsigned long T_ROUGE_TOTAL = 1000;   // ms, rouge partout pour vider le carrefour
// true = les feux tournent seuls quand il n'y a pas d'agent ; false = seuls les gestes changent les feux
const bool MODE_AUTO = false;
// true = affiche la prédiction de chaque fenêtre de 1 s (pour tester les gestes)
const bool AFFICHER_FENETRES = true;
const unsigned long T_VERT_AUTO = 10000;    // ms, durée du vert en mode automatique
const unsigned long T_RETOUR_AUTO = 30000;  // ms sans geste valide avant le retour au mode automatique
const char* NOMS[N_CLS] = {"STOP", "GO", "AUTRE"};

// ---- Automate des feux
enum Etat { NS_VERT_EO_ROUGE, NS_ORANGE_EO_ROUGE, TOUT_ROUGE, NS_ROUGE_EO_VERT, NS_ROUGE_EO_ORANGE };
enum Axe { AXE_NS, AXE_EO };
Etat etat = NS_ROUGE_EO_VERT;               // départ : Nord-Sud rouge, Est-Ouest vert
Axe cible = AXE_EO;                          // axe qui doit avoir le vert
unsigned long debutEtat = 0;
bool modeAgent = false;                      // false = mode automatique
unsigned long dernierGeste = 0;              // instant du dernier STOP/GO valide

void afficherFeux() {
  bool nsR = true, nsO = false, nsV = false, eoR = true, eoO = false, eoV = false;
  switch (etat) {
    case NS_VERT_EO_ROUGE:   nsR = false; nsV = true; break;
    case NS_ORANGE_EO_ROUGE: nsR = false; nsO = true; break;
    case TOUT_ROUGE:         break;
    case NS_ROUGE_EO_VERT:   eoR = false; eoV = true; break;
    case NS_ROUGE_EO_ORANGE: eoR = false; eoO = true; break;
  }
  digitalWrite(NS_ROUGE, nsR); digitalWrite(NS_ORANGE, nsO); digitalWrite(NS_VERT, nsV);
  digitalWrite(EO_ROUGE, eoR); digitalWrite(EO_ORANGE, eoO); digitalWrite(EO_VERT, eoV);
}

void changerEtat(Etat e) {
  etat = e; debutEtat = millis(); afficherFeux();
  switch (e) {
    case NS_VERT_EO_ROUGE:   Serial.println(F("   Feux : N-S VERT   | E-O ROUGE")); break;
    case NS_ORANGE_EO_ROUGE: Serial.println(F("   Feux : N-S ORANGE | E-O ROUGE")); break;
    case TOUT_ROUGE:         Serial.println(F("   Feux : N-S ROUGE  | E-O ROUGE (carrefour vide)")); break;
    case NS_ROUGE_EO_VERT:   Serial.println(F("   Feux : N-S ROUGE  | E-O VERT")); break;
    case NS_ROUGE_EO_ORANGE: Serial.println(F("   Feux : N-S ROUGE  | E-O ORANGE")); break;
  }
}

// À appeler souvent : fait avancer l'automate sans bloquer la lecture du capteur
void majFeux() {
  // Retour au mode automatique si l'agent ne fait plus de geste valide
  if (MODE_AUTO && modeAgent && millis() - dernierGeste >= T_RETOUR_AUTO) {
    modeAgent = false;
    if (etat == NS_VERT_EO_ROUGE || etat == NS_ROUGE_EO_VERT) debutEtat = millis();  // vert complet
    Serial.println(F("Mode AUTOMATIQUE (pas de geste depuis 30 s)"));
  }
  unsigned long t = millis() - debutEtat;
  // Mode automatique : après 10 s de vert, on donne le vert à l'autre axe
  if (MODE_AUTO && !modeAgent && t >= T_VERT_AUTO) {
    if (etat == NS_VERT_EO_ROUGE) cible = AXE_EO;
    else if (etat == NS_ROUGE_EO_VERT) cible = AXE_NS;
  }
  switch (etat) {
    case NS_VERT_EO_ROUGE:   if (cible == AXE_EO) changerEtat(NS_ORANGE_EO_ROUGE); break;
    case NS_ROUGE_EO_VERT:   if (cible == AXE_NS) changerEtat(NS_ROUGE_EO_ORANGE); break;
    case NS_ORANGE_EO_ROUGE:
    case NS_ROUGE_EO_ORANGE: if (t >= T_ORANGE) changerEtat(TOUT_ROUGE); break;
    case TOUT_ROUGE:         if (t >= T_ROUGE_TOTAL) changerEtat(cible == AXE_NS ? NS_VERT_EO_ROUGE : NS_ROUGE_EO_VERT); break;
  }
}

// ---- Décision : geste -> axe qui doit passer au vert
void appliquer(int cls, float conf, unsigned long duree_us, const __FlashStringHelper* source) {
  Serial.print(source);
  Serial.print(F(" | Predit : "));    Serial.print(NOMS[cls]);
  Serial.print(F(" | Confiance : ")); Serial.print(conf, 2);
  Serial.print(F(" | Inference : ")); Serial.print(duree_us); Serial.print(F(" us"));
  bool valide = conf >= SEUIL && (cls == 0 || cls == 1);
  bool prendLaMain = valide && !modeAgent;
  if (valide) { modeAgent = true; dernierGeste = millis(); }
  if (conf >= SEUIL && cls == 0) {
    Serial.println(F("  -> STOP : N-S s'arrete, E-O passe"));
    cible = AXE_EO;
  } else if (conf >= SEUIL && cls == 1) {
    Serial.println(F("  -> GO : N-S passe, E-O s'arrete"));
    cible = AXE_NS;
  } else {
    Serial.println(F("  -> aucun changement"));
  }
  if (prendLaMain) Serial.println(F("Mode AGENT (l'agent prend la main)"));
}

// Réveille le MPU6050 ; renvoie true s'il répond.
bool reveillerMPU() {
  Wire.beginTransmission(MPU);
  Wire.write(0x6B); Wire.write(0);
  return Wire.endTransmission() == 0;
}

bool mpuPresent = false;
unsigned long dernierEssai = 0;

// Lit le capteur. Si le contact se perd, réessaie de le réveiller toutes les secondes.
bool lireMPU(int16_t raw[6]) {
  if (!mpuPresent) {
    if (millis() - dernierEssai < 1000) return false;
    dernierEssai = millis();
    if (!reveillerMPU()) return false;
    mpuPresent = true;
    Serial.println(F("MPU6050 : OK (capteur retrouve)"));
  }
  Wire.beginTransmission(MPU);
  Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom(MPU, (uint8_t)14) != 14) {
    mpuPresent = false; dernierEssai = millis();
    Serial.println(F("MPU6050 : contact perdu (verifier les fils du capteur)"));
    return false;
  }
  int16_t v[7];
  for (int i = 0; i < 7; i++) v[i] = (Wire.read() << 8) | Wire.read();
  raw[0] = v[0]; raw[1] = v[1]; raw[2] = v[2];      // accéléromètre
  raw[3] = v[4]; raw[4] = v[5]; raw[5] = v[6];      // gyroscope (v[3] = température)
  return true;
}

struct FeatAcc fen;                         // caractéristiques de la fenêtre en cours
unsigned long prochain;
int dernier = -1;                           // geste de la fenêtre précédente
int demo = 0;

void setup() {
  Serial.begin(115200);
  const byte leds[] = {NS_ROUGE, NS_ORANGE, NS_VERT, EO_ROUGE, EO_ORANGE, EO_VERT};
  for (byte p : leds) pinMode(p, OUTPUT);
  pinMode(BOUTON, INPUT_PULLUP);

  Wire.begin();
  Wire.setWireTimeout(3000, true);           // ne bloque pas si un fil du capteur se débranche
  bool imu = reveillerMPU();                 // réveille le MPU6050
  mpuPresent = imu; dernierEssai = millis();

  Serial.print(F("Smart Traffic Control (carrefour 2 axes) - modele ")); Serial.println(F(MODEL_VERSION));
  Serial.println(imu ? F("MPU6050 : OK") : F("MPU6050 : non detecte (nouvel essai chaque seconde)"));
  Serial.println(F("GO = Nord-Sud vert, STOP = Est-Ouest vert. Bouton = rejouer un geste enregistre."));
  if (MODE_AUTO) Serial.println(F("Mode AUTOMATIQUE : chaque axe vert 10 s, jusqu'au premier geste de l'agent."));
  else          Serial.println(F("Mode CAPTEUR : les feux ne changent qu'avec un geste STOP ou GO."));
  changerEtat(NS_ROUGE_EO_VERT);
  feat_reset(&fen);
  prochain = micros();
}

void loop() {
  majFeux();

  // ---- Mode temps réel : une mesure toutes les 20 ms ----
  if ((long)(micros() - prochain) >= 0) {
    prochain += PERIODE_US;
    int16_t raw[6];
    if (lireMPU(raw)) feat_add(&fen, raw);

    if (fen.n == WIN) {                      // fenêtre de 1 s complète
      unsigned long t0 = micros();
      float conf;
      int cls = classify_acc(&fen, &conf);
      unsigned long duree = micros() - t0;
      feat_reset(&fen);
      if (AFFICHER_FENETRES) {
        Serial.print(F("  [1 s] ")); Serial.print(NOMS[cls]);
        Serial.print(F(" (confiance ")); Serial.print(conf, 2); Serial.println(F(")"));
      }

      if (cls == dernier && cls != 2) appliquer(cls, conf, duree, F("Temps reel (2 fenetres)"));
      dernier = cls;
    }
  }

  // ---- Mode démo : le bouton rejoue un geste enregistré ----
  if (digitalRead(BOUTON) == LOW) {
    unsigned long t0 = micros();
    float conf;
    int cls = classify(&DEMO[demo * WIN * 6], &conf);
    unsigned long duree = micros() - t0;
    Serial.print(F("Geste rejoue : ")); Serial.println(DEMO_LABEL[demo]);
    appliquer(cls, conf, duree, F("Demo"));
    demo = (demo + 1) % N_DEMO;

    delay(50);
    while (digitalRead(BOUTON) == LOW) majFeux();   // les feux continuent pendant l'appui
    delay(50);
    prochain = micros();                     // reprend proprement le temps réel
    feat_reset(&fen);
  }
}
