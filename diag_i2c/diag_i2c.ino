// Diagnostic du bus I2C (capteur MPU6050 sur A4 = SDA, A5 = SCL).
// Affiche l'état des lignes SDA/SCL, puis les adresses des appareils trouvés.
#include <Wire.h>

void setup() {
  Serial.begin(115200);
  delay(300);
}

void loop() {
  // 1) État des lignes au repos (le module GY-521 a ses propres résistances de tirage vers VCC)
  pinMode(A4, INPUT); pinMode(A5, INPUT);
  delay(5);
  int sda = digitalRead(A4), scl = digitalRead(A5);
  Serial.print(F("Lignes : SDA(A4)=")); Serial.print(sda ? F("HAUT") : F("BAS"));
  Serial.print(F("  SCL(A5)="));       Serial.println(scl ? F("HAUT") : F("BAS"));

  // 2) Recherche des appareils
  Wire.begin();
  Wire.setWireTimeout(3000, true);
  int n = 0;
  for (uint8_t adr = 1; adr < 127; adr++) {
    Wire.beginTransmission(adr);
    if (Wire.endTransmission() == 0) {
      Serial.print(F("  appareil trouve a l'adresse 0x")); Serial.println(adr, HEX);
      n++;
    }
  }
  if (n == 0) Serial.println(F("  aucun appareil trouve"));
  Wire.end();
  Serial.println(F("---"));
  delay(1500);
}
