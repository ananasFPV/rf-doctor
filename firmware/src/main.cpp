// RF Doctor — каркас прошивки. Апаратні драйвери позначені TODO і перевіряються на макеті.
#include <Arduino.h>
#include <SPI.h>
#include <Wire.h>
#include <Adafruit_ADS1X15.h>
#include "rf_math.h"

// ---- піни (макет на ESP32-S3-DevKitC-1) ----
constexpr int PIN_RX_CS = 10, PIN_RX_RSSI = 4;        // RX5808 (SPI-мод)
constexpr int PIN_GEN_CS = 11;                        // RTC6705: генератор 5.6–5.95 ГГц для КСХ (замість MAX2870)
constexpr int PIN_BUZ = 13, PIN_LED = 48;
constexpr float ATT_DB = 40.0f, SPLIT_DB = 0.0f;   // дільника немає: частоту ловить RX5808 через друковану антену

Adafruit_ADS1115 ads;   // A0 = AD8318 №1 (VTX), A1 = AD8318 №2 (відбита хвиля)
DetCal cal1, cal2;
float refl_open[64];    // калібрування OPEN по точках свіпу

float read_mV(int ch) { return ads.computeVolts(ads.readADC_SingleEnded(ch)) * 1000.0f; }

void rtc_write(int cs, uint8_t reg, uint32_t data) {
  // 25 біт: 4 біти адреси, 1 біт запису, 20 біт даних, LSB першим (bit-bang у SPI-моді модуля)
  uint32_t w = (reg & 0x0F) | (1 << 4) | (data << 5);
  digitalWrite(cs, LOW);
  for (int i = 0; i < 25; i++) {
    digitalWrite(MOSI, (w >> i) & 1);
    delayMicroseconds(1); digitalWrite(SCK, HIGH); delayMicroseconds(1); digitalWrite(SCK, LOW);
  }
  digitalWrite(cs, HIGH);
}
void rx5808_write(uint8_t reg, uint32_t data) { rtc_write(PIN_RX_CS, reg, data); }

float rx_rssi_at(uint16_t f) {
  rx5808_write(0x01, rx5808_synth_reg(f));
  delay(3);                                 // осідання PLL і RSSI
  return analogReadMilliVolts(PIN_RX_RSSI);
}

// Скан 5645–5945 МГц кроком 1 МГц → частота VTX
float find_vtx_freq() {
  static float r[301];
  int best = 0;
  for (int i = 0; i <= 300; i++) { r[i] = rx_rssi_at(5645 + i); if (r[i] > r[best]) best = i; }
  if (best == 0 || best == 300) return 5645 + best;
  return peak_interp(5645 + best, r[best - 1], r[best], r[best + 1]);
}

// Генератор КСХ — той самий чип RTC6705, що стоїть у більшості аналогових VTX (25 мВт), керується по SPI.
// Свіп лише в діапазоні 5.8 ГГц (5600–5950 МГц): головні антени FPV-відео.
void gen_set(float f_MHz) {
  rtc_write(PIN_GEN_CS, 0x00, 400);                              // R-лічильник: крок 40 кГц
  rtc_write(PIN_GEN_CS, 0x01, rtc6705_synth_reg((uint16_t)f_MHz)); // N/A
}

float measure_swr_at(int idx, float f) {
  gen_set(f); delay(2);
  float refl = ad8318_dBm(read_mV(1), cal2);
  return swr_from_rl(return_loss_dB(refl_open[idx], refl));
}

void calibrate_open(float f0, float f1, int n) {
  for (int i = 0; i < n; i++) { gen_set(f0 + (f1 - f0) * i / (n - 1)); delay(2); refl_open[i] = ad8318_dBm(read_mV(1), cal2); }
}

void beep(bool ok) { tone(PIN_BUZ, ok ? 2400 : 600, ok ? 120 : 600); }

void setup() {
  Serial.begin(115200);
  pinMode(PIN_RX_CS, OUTPUT); digitalWrite(PIN_RX_CS, HIGH);
  pinMode(MOSI, OUTPUT); pinMode(SCK, OUTPUT);
  pinMode(PIN_GEN_CS, OUTPUT); digitalWrite(PIN_GEN_CS, HIGH);
  Wire.begin();
  ads.begin(); ads.setGain(GAIN_ONE);
  // TODO: TFT_eSPI екран, енкодер, Wi-Fi сторінка з журналом
}

void loop() {
  // Режим «Тест VTX» (демо-цикл раз на 2 с)
  float det = ad8318_dBm(read_mV(0), cal1);
  float p = vtx_dBm(det, ATT_DB, SPLIT_DB, 0.0f);
  float f = find_vtx_freq();
  char band; int ch; float err = nearest_channel(f, band, ch);
  Limits L{1000.0f};
  Verdict v = judge(p, err, 1.0f, L);
  Serial.printf("P=%.1f dBm (%.0f mW)  f=%.1f MHz  %c%d (%+.1f)  %s\n",
                p, dBm_to_mW(p), f, band, ch, err, v.ok() ? "ПРИДАТНИЙ" : "НЕПРИДАТНИЙ");
  beep(v.ok());
  delay(2000);
}
