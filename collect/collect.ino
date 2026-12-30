// collect.ino — COLLECTE des données (à téléverser AVANT le modèle)
// Arduino Uno + MPU6050 (SDA A4, SCL A5). Envoie 50 mesures par seconde
// sur le port série au format : ax,ay,az,gx,gy,gz (valeurs brutes)
// Le script collect.py (sur PC ou Raspberry Pi) les enregistre dans un fichier CSV.
#include <Wire.h>

const byte MPU = 0x68;
const unsigned long PERIODE_US = 20000;   // 20 ms = 50 Hz
unsigned long prochain;

// Réveille le capteur (±2 g, ±250 °/s par défaut) ; true s'il répond
bool reveiller() {
  Wire.beginTransmission(MPU);
  Wire.write(0x6B);          // registre PWR_MGMT_1
  Wire.write(0);
  return Wire.endTransmission() == 0;
}

void setup() {
  Serial.begin(115200);
  Wire.begin();
  Wire.setWireTimeout(3000, true);   // ne bloque pas si un fil du capteur se débranche
  reveiller();
  Serial.println(F("ax,ay,az,gx,gy,gz"));
  prochain = micros();
}

void loop() {
  if ((long)(micros() - prochain) < 0) return;
  prochain += PERIODE_US;

  Wire.beginTransmission(MPU);
  Wire.write(0x3B);          // premier registre : ACCEL_XOUT_H
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom(MPU, (uint8_t)14) != 14) {
    Serial.println(F("PERDU"));   // mesure ratée (mauvais contact) : collect.py l'ignore
    reveiller();
    return;
  }
  int16_t v[7];              // ax ay az temp gx gy gz
  for (int i = 0; i < 7; i++) v[i] = (Wire.read() << 8) | Wire.read();

  Serial.print(v[0]); Serial.print(',');
  Serial.print(v[1]); Serial.print(',');
  Serial.print(v[2]); Serial.print(',');
  Serial.print(v[4]); Serial.print(',');
  Serial.print(v[5]); Serial.print(',');
  Serial.println(v[6]);
}
