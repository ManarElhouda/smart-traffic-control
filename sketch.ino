// Smart Traffic Control — commande des feux par gestes (G5 4IA3, ESPRIT)
// Arduino Uno + MPU6050 (A4/A5) + LED rouge (D8) + LED verte (D9) + bouton (D2)
//
// Deux modes en même temps :
//  1) TEMPS RÉEL : le capteur est lu 50 fois par seconde ; toutes les 1 s,
//     le modèle TinyML int8 classe le geste (STOP, GO, AUTRE).
//     Le feu ne change que si 2 fenêtres de suite donnent le même geste.
//  2) DÉMO : chaque appui sur le bouton rejoue un geste enregistré
//     (GO, AUTRE, STOP), utile dans Wokwi où l'on ne peut pas bouger la main.
#include <Wire.h>
#include <avr/pgmspace.h>
#include "model.h"

const byte ROUGE = 8, VERTE = 9, BOUTON = 2, MPU = 0x68;
const float SEUIL = 0.70f;                  // confiance minimale
const unsigned long PERIODE_US = 20000;     // 50 Hz
const char* NOMS[N_CLS] = {"STOP", "GO", "AUTRE"};

struct FeatAcc fen;                         // caractéristiques de la fenêtre en cours
unsigned long prochain;
int dernier = -1;                           // geste de la fenêtre précédente
int demo = 0;

void appliquer(int cls, float conf, unsigned long duree_us, const __FlashStringHelper* source) {
  Serial.print(source);
  Serial.print(F(" | Predit : "));    Serial.print(NOMS[cls]);
  Serial.print(F(" | Confiance : ")); Serial.print(conf, 2);
  Serial.print(F(" | Inference : ")); Serial.print(duree_us); Serial.print(F(" us"));
  if (conf >= SEUIL && cls == 0) {
    digitalWrite(VERTE, LOW); digitalWrite(ROUGE, HIGH); Serial.println(F("  -> FEU ROUGE"));
  } else if (conf >= SEUIL && cls == 1) {
    digitalWrite(ROUGE, LOW); digitalWrite(VERTE, HIGH); Serial.println(F("  -> FEU VERT"));
  } else {
    Serial.println(F("  -> aucun changement"));
  }
}

bool lireMPU(int16_t raw[6]) {
  Wire.beginTransmission(MPU);
  Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0) return false;
  Wire.requestFrom(MPU, (uint8_t)14);
  int16_t v[7];
  for (int i = 0; i < 7; i++) v[i] = (Wire.read() << 8) | Wire.read();
  raw[0] = v[0]; raw[1] = v[1]; raw[2] = v[2];      // accéléromètre
  raw[3] = v[4]; raw[4] = v[5]; raw[5] = v[6];      // gyroscope (v[3] = température)
  return true;
}

void setup() {
  Serial.begin(115200);
  pinMode(ROUGE, OUTPUT);
  pinMode(VERTE, OUTPUT);
  pinMode(BOUTON, INPUT_PULLUP);
  digitalWrite(ROUGE, HIGH);                 // état initial : feu rouge

  Wire.begin();
  Wire.beginTransmission(MPU);
  Wire.write(0x6B); Wire.write(0);           // réveille le MPU6050
  bool imu = (Wire.endTransmission() == 0);

  Serial.print(F("Smart Traffic Control - modele ")); Serial.println(F(MODEL_VERSION));
  Serial.println(imu ? F("MPU6050 : OK") : F("MPU6050 : non detecte"));
  Serial.println(F("Temps reel actif. Bouton = rejouer un geste enregistre."));
  feat_reset(&fen);
  prochain = micros();
}

void loop() {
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
    while (digitalRead(BOUTON) == LOW) {}
    delay(50);
    prochain = micros();                     // reprend proprement le temps réel
    feat_reset(&fen);
  }
}
