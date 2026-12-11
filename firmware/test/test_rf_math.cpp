// Перевірка математики на ПК:  g++ -std=c++17 -I../src test_rf_math.cpp -o t && ./t
#include <cstdio>
#include <cassert>
#include "rf_math.h"
int main() {
  DetCal c;
  assert(fabsf(ad8318_dBm(-24.5f * (-10.0f - 20.0f), c) - (-10.0f)) < 0.01f);
  assert(fabsf(swr_from_rl(17.2f) - 1.32f) < 0.01f);
  assert(rx5808_synth_reg(5658) == (((5658 - 479) / 2 / 32) << 7 | ((5658 - 479) / 2 % 32)));
  char b; int ch; float e = nearest_channel(5657.6f, b, ch);
  assert(b == 'R' && ch == 1 && fabsf(e + 0.4f) < 0.01f);
  assert(fabsf(peak_interp(5658, 1, 2, 1) - 5658) < 1e-4f);
  assert(rtc6705_synth_reg(5800) == ((145000u / 32) << 7 | (145000u % 32)));  // N=4531, A=8
  Verdict v = judge(29.7f, -0.4f, 1.32f, Limits{1000.0f});
  assert(v.ok());
  printf("all ok: 30 dBm = %.0f mW, RL 17.2 dB -> SWR %.2f\n", dBm_to_mW(30), swr_from_rl(17.2f));
}
