# The morning line, worked by hand

Two examples, every step written out, so anyone can check `engine/morning.py` with a pencil. Example A uses **invented round constants** (`tests/engine/constants_fixture.json`, not FAO values) and is asserted by `tests/engine/test_morning.py::test_hand_worked_example_a`. Example B is the stand-in farm F-00 with the **real constants** and the forecast recorded on 10 December 2026, asserted by `test_stand_in_farm_on_the_recorded_forecast`. Method: `docs/METHOD.md#morning`.

## Example A: invented constants, round numbers

Constants (invented): Kc mid 1.0, palm height 3 m, date palm ECe 5.0 dS/m. Farm: drip, palms 10 m by 10 m, two lines, 5 emitters per palm, flush day Friday. Line 1 bucket test: three emitters each 1.0 litre in 60 s. Line 2: three emitters each 2.0 litres in 120 s. Well: 5.0 dS/m, calibrated pen, read the day before. Weather: ET0 5.0 mm every day, lowest humidity 45%, 10 m wind 1.0 m/s. Day: Thursday 10 December 2026.

| Step | Working | Result |
| --- | --- | --- |
| Wind at 2 m | 1.0 x 4.87 / ln(67.8 x 10 - 5.42) = 1.0 x 4.87 / 6.511 | 0.748 m/s, held at the limit 1.0 |
| Kc adjustment | [0.04 x (1.0 - 2) - 0.004 x (45 - 45)] x (3/3)^0.3 = -0.04 | negative, so not used |
| Kc | 1.0 + 0 | 1.0 |
| Crop need | 1.0 x 5.0 mm | 5.0 mm |
| Litres per palm | 5.0 mm x 100 m² (1 mm on 1 m² = 1 litre) | 500 litres |
| Flows | line 1: 1.0 / 60 s x 60 = 1.0 l/min; line 2: 2.0 / 120 x 60 = 1.0 l/min | all six 1.0 l/min |
| Efficiency | lowest quarter (ceil(6/4) = 2 emitters) mean 1.0 / all mean 1.0 | 1.0 |
| Gross need | 500 / 1.0 | 500 litres per palm |
| Flow per palm | 1.0 l/min x 5 emitters | 5 l/min on each line |
| Run today | 500 / 5 = 100 minutes, already a multiple of 5 | **100 minutes, each line** |
| LR | 5.0 / (5 x 5.0 - 5.0) = 5 / 20 | 0.25 |
| Leaching per day | 500 / (1 - 0.25) - 500 = 666.67 - 500 | 166.67 litres |
| Flush volume | 7 days (5 to 11 December) x 166.67 / 1.0 | 1,166.67 litres per palm |
| Flush | 1,166.67 / 5 = 233.3 minutes, rounded **up** | **235 minutes on Friday, each line** |
| Floor, today | 100 min x 5 l/min = 500 >= 500 | passes |
| Floor, week | 7 x 100 x 5 + 235 x 5 = 3,500 + 1,175 = 4,675 >= 7 x 500 + 1,166.67 = 4,666.67 | passes |

## Example B: the stand-in farm F-00, real constants, forecast of 10 December 2026

STAND-IN: every farm number is invented (`fixtures/farms/F-00.json`). The weather is real: Open-Meteo forecast fetched 2026-12-10 07:54 UAE for the point 53.73 E, 23.09 N (`fixtures/weather/open-meteo-F-00-2026-12-10.json`). Farm: bubblers, palms 8 m by 8 m, two lines (30 and 28 palms, 2 emitters per palm), flush day Friday, well 3.4 dS/m.

| Step | Working | Result |
| --- | --- | --- |
| ET0 today | Open-Meteo daily `et0_fao_evapotranspiration`, 10 Dec | 4.81 mm |
| Window | 14 days, 3 to 16 Dec: mean 10 m wind 3.470 m/s, mean lowest humidity 35.14% | |
| Wind at 2 m | 3.470 x 4.87 / ln(672.58) = 3.470 x 0.7479 | 2.596 m/s (inside 1 to 6) |
| Kc adjustment | [0.04 x 0.596 - 0.004 x (35.14 - 45)] x (8/3)^0.3 = (0.02384 + 0.03944) x 1.3424 | +0.0849 |
| Kc | 0.95 (FAO-56 Table 12) + 0.0849 | 1.0349 |
| Crop need | 1.0349 x 4.81 mm = 4.978 mm; x 64 m² | 318.58 litres per palm |
| Flows | 0.86, 0.91, 0.95, 0.97, 0.98, 1.02 l/min (each litres caught in 60 s) | |
| Efficiency | lowest 2: (0.86 + 0.91)/2 = 0.885; all: 5.69/6 = 0.9483; 0.885/0.9483 | 0.9332 |
| Gross need | 318.58 / 0.9332 | 341.39 litres per palm |
| Line 1 | (0.98 + 0.95 + 0.86)/3 = 0.93 l/min x 2 = 1.86 l/min; 341.39 / 1.86 = 183.5 | **185 minutes** (reported now: 180) |
| Line 2 | (1.02 + 0.97 + 0.91)/3 = 0.9667 x 2 = 1.9333 l/min; 341.39 / 1.9333 = 176.6 | **180 minutes** (reported now: 180) |
| LR | 3.4 / (5 x 4.0 - 3.4) = 3.4 / 16.6 (FAO-29 eq. 9, Table 4 ECe 4.0) | 0.2048 |
| Flush week | 5 to 11 Dec ET0: 3.76 + 3.05 + 3.51 + 4.94 + 4.93 + 4.81 + 4.23 = 29.23 mm; x 1.0349 x 64 | 1,936.0 litres crop need |
| Leaching | 1,936.0 x 0.2048 / (1 - 0.2048) (eq. 7: AW - ET) | 498.6 litres |
| Flush volume | 498.6 / 0.9332 | 534.3 litres per palm |
| Flush | line 1: 534.3 / 1.86 = 287.3; line 2: 534.3 / 1.9333 = 276.4 | **Friday 11 Dec: 290 and 280 minutes** |
| Floor, week | line 1 delivers 2,641.2 litres, line 2 2,658.3, against a floor of 2,608.9 | passes |

Spoken (English, for judges): "Good morning. Today, Thursday: Line 1, 185 minutes. Line 2, 180 minutes. On Friday, add one long flush to wash the salt below the roots: Line 1, 290 more minutes. Line 2, 280 more minutes. This is advice. The owner decides."

These are stand-in numbers. They are not a result for any real farm.
