// Test du capteur MPU6050 : affiche OK + mesures, ou PERDU, 5 fois par seconde.
// Toucher les fils un par un : celui qui fait passer à PERDU est le mauvais contact.
// Après le test, téléverser à nouveau sketch_carrefour.ino.
#include <Wire.h>
const uint8_t MPU = 0x68;

void setup() {
  Serial.begin(115200);
  Wire.begin();
  Wire.setWireTimeout(3000, true);   // ne bloque pas si un fil est débranché
  Serial.println(F("Test MPU6050 : OK = capteur repond, PERDU = mauvais contact"));
}

void loop() {
  Wire.beginTransmission(MPU);
  Wire.write(0x6B); Wire.write(0);                 // réveille le capteur à chaque fois
  bool ok = (Wire.endTransmission() == 0);
  if (ok) {
    Wire.beginTransmission(MPU);
    Wire.write(0x3B);
    ok = (Wire.endTransmission(false) == 0) && (Wire.requestFrom(MPU, (uint8_t)6) == 6);
  }
  if (ok) {
    int16_t ax = (Wire.read() << 8) | Wire.read();
    int16_t ay = (Wire.read() << 8) | Wire.read();
    int16_t az = (Wire.read() << 8) | Wire.read();
    Serial.print(F("OK     ax=")); Serial.print(ax / 16384.0, 2);
    Serial.print(F(" ay="));        Serial.print(ay / 16384.0, 2);
    Serial.print(F(" az="));        Serial.print(az / 16384.0, 2);
    Serial.println(F("  (en g)"));
  } else {
    Serial.println(F("PERDU  --> verifier VCC-5V, GND-GND, SDA-A4, SCL-A5"));
  }
  delay(200);
}
