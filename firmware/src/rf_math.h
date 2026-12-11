// Чиста математика вимірювань — без заліза, тестується на ПК.
#pragma once
#include <math.h>
#include <stdint.h>

// ---------- AD8318: логарифмічний детектор ----------
// Vout = slope * (Pin - intercept); slope ≈ -24.5 мВ/дБ, intercept ≈ +20 дБм (уточнюється калібруванням)
struct DetCal { float slope_mV_dB = -24.5f; float intercept_dBm = 20.0f; };
inline float ad8318_dBm(float vout_mV, const DetCal& c) { return vout_mV / c.slope_mV_dB + c.intercept_dBm; }

// Потужність VTX: детектор бачить сигнал після атенюатора і дільника
inline float vtx_dBm(float det_dBm, float att_dB, float split_dB, float freq_corr_dB) {
  return det_dBm + att_dB + split_dB + freq_corr_dB;
}
inline float dBm_to_mW(float dBm) { return powf(10.0f, dBm / 10.0f); }

// ---------- КСХ ----------
// Return loss = (відбита при OPEN) - (відбита з антеною); OPEN відбиває 100%
inline float return_loss_dB(float refl_open_dBm, float refl_dut_dBm) { return refl_open_dBm - refl_dut_dBm; }
inline float swr_from_rl(float rl_dB) {
  float g = powf(10.0f, -rl_dB / 20.0f);
  if (g >= 0.999f) return 99.0f;
  return (1 + g) / (1 - g);
}

// ---------- RX5808: регістр синтезатора ----------
// f_LO = f_RF - 479 МГц; N = (f_LO/2)/32; A = (f_LO/2)%32; регістр 0x01 = (N<<7)|A
inline uint32_t rx5808_synth_reg(uint16_t f_MHz) {
  uint32_t lo = (f_MHz - 479) / 2;
  return ((lo / 32) << 7) | (lo % 32);
}

// RTC6705 (чип звичайного VTX, тут — генератор для КСХ): опорна 8 МГц, R = 400,
// f = 2·(N·32 + A)·8 МГц / 400  →  N·32 + A = f[МГц] · 25
inline uint32_t rtc6705_synth_reg(uint16_t f_MHz) {
  uint32_t n = (uint32_t)f_MHz * 25u;
  return ((n / 32) << 7) | (n % 32);
}

// ---------- таблиця каналів 5.8 ГГц ----------
struct Band { char name; uint16_t f[8]; };
static const Band BANDS[] = {
  {'A', {5865, 5845, 5825, 5805, 5785, 5765, 5745, 5725}},
  {'B', {5733, 5752, 5771, 5790, 5809, 5828, 5847, 5866}},
  {'E', {5705, 5685, 5665, 5645, 5885, 5905, 5925, 5945}},
  {'F', {5740, 5760, 5780, 5800, 5820, 5840, 5860, 5880}},
  {'R', {5658, 5695, 5732, 5769, 5806, 5843, 5880, 5917}},
};
// Найближчий канал до виміряної частоти; повертає відхилення в МГц
inline float nearest_channel(float f, char& band, int& ch) {
  float best = 1e9f;
  for (auto& b : BANDS)
    for (int i = 0; i < 8; i++) {
      float d = f - b.f[i];
      if (fabsf(d) < fabsf(best)) { best = d; band = b.name; ch = i + 1; }
    }
  return best;
}

// Уточнення піку параболою по трьох точках RSSI (крок 1 МГц)
inline float peak_interp(float f0, float r_m1, float r_0, float r_p1, float step = 1.0f) {
  float den = r_m1 - 2 * r_0 + r_p1;
  if (fabsf(den) < 1e-6f) return f0;
  return f0 + step * 0.5f * (r_m1 - r_p1) / den;
}

// ---------- вердикт ----------
struct Limits { float target_mW; float pwr_tol_dB = 1.5f; float freq_tol_MHz = 3.0f; float swr_max = 2.0f; };
struct Verdict { bool power_ok, freq_ok, swr_ok; bool ok() const { return power_ok && freq_ok && swr_ok; } };
inline Verdict judge(float meas_dBm, float freq_err, float swr, const Limits& L) {
  float target_dBm = 10.0f * log10f(L.target_mW);
  return { fabsf(meas_dBm - target_dBm) <= L.pwr_tol_dB, fabsf(freq_err) <= L.freq_tol_MHz, swr <= L.swr_max };
}
