# Farm profiles (format `saqi-farm-profile-1`)

The morning line and the farm card read one small JSON file per farm. **Only the stand-in farm `F-00` is committed here.** Real farms live in `private/farms/<farm_id>.json` (gitignored; the guard refuses any file under `private/`) or in the folder named by `SAQI_FARMS_DIR`. A committed file that is not marked as a stand-in is refused by `engine/farms.py`.

| Key | Meaning | Measured how |
| --- | --- | --- |
| `farm_id` | `F-01`, `F-02` and so on. `F-00` is the stand-in | |
| `stand_in`, `fixture` | both `true` only for the stand-in | |
| `label` | starts `STAND-IN` for the stand-in | |
| `location` | `lon`, `lat`, `place_en`, `place_ar`, `location_public` | `lon`/`lat` rounded to 0.01 degree before Open-Meteo sees them |
| `consent_tier` | 1, 2 or 3, chosen by the owner (03-PRODUCT-SAQI.md section 9) | |
| `irrigation_method` | `drip` or `bubbler` (anything else gets no advice) | asked |
| `palm_spacing_m` | `in_row`, `between_rows`, `how` | paced or taped |
| `palm_height_m` | optional; else FAO-56 Table 12's 8 m | |
| `flush_weekday` | the day the owner agreed for the long flush | asked |
| `languages` | `owner` and `worker`: `ur`, `hi`, `bn`, `ml`, `ar` or `en` | asked; never nationality |
| `cells` | the map squares (cluster cell ids) over the farm, for the card's chart | owner points at the map |
| `lines[]` | `line_id`, `palms`, `emitters_per_palm`, `current_run_minutes`, `current_run_how` (`timed` or `reported`), `bucket_test` (`date`, `by_role`, `catches`: litres caught and seconds, per emitter) | bucket test: 07-EVIDENCE-PLAN.md section 4 |
| `well_readings[]` | `date`, `ec_ds_per_m`, `pen_calibrated`, `above_pen_range`, `water_temp_c`, `by_role` | calibrated pen: section 5 |
| `access_tokens`, `link_codes`, `sessions` | hashes and expiry only, written by `python -m server.access`; never in the stand-in | |

No names, no phone numbers. Roles only (`by_role`: "a teammate").

**Getting an owner his card.** `python -m server.access link F-01` prints a private link (`/card/F-01?code=...`) that works once, within 24 hours; opening it sets a cookie for that farm and moves to the clean address. A program (the voice agent's server) uses a farm token from `python -m server.access token F-01` in the header `X-Saqi-Farm-Key`. A secret in `?key=` is never accepted.
