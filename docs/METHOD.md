# Saqi method

Lane 2 owns this file. Every constant below was read at its source on the date given. Nothing here was typed from memory.

## Vigour

<a id="vigour"></a>

Palm vigour is the NDVI (normalised difference vegetation index) of a plot, from Landsat, once a year. It shows how green the palm cover is. **It is not a salt measurement**, and it cannot say why a plot changed.

### Where the images come from

- **Product:** Landsat Collection 2 Level-2 surface reflectance, from the USGS, Tier 1 scenes only (scene IDs ending `_T1`). Landsat 4, 5, 7, 8 and 9.
- **Route used on 9 December 2026:** the Microsoft Planetary Computer's public STAC catalogue, collection `landsat-c2-l2`, read without an account: https://planetarycomputer.microsoft.com/api/stac/v1/collections/landsat-c2-l2 . Image files are read in small windows from the catalogue's cloud-optimised GeoTIFFs, with the anonymous read token the catalogue issues at https://planetarycomputer.microsoft.com/api/sas/v1/token/landsat-c2-l2 .
- **Why not Earth Engine yet:** Earth Engine needs a Google Cloud project registered for it. On 9 December 2026 none of the team leader's projects had the Earth Engine API turned on, and the session doing this work was not allowed to create or register one. The Earth Engine version (catalogue IDs `LANDSAT/LT05/C02/T1_L2`, `LANDSAT/LE07/C02/T1_L2`, `LANDSAT/LC08/C02/T1_L2`, `LANDSAT/LC09/C02/T1_L2`, still to be confirmed on their catalogue pages) can replace this route later; both read the same USGS product.

### Constants, as read at source on 9 December 2026

Machine-readable copy: `engine/landsat_c2l2.json`. The code reads them from there.

| What | Value | Source, read on 9 December 2026 |
| --- | --- | --- |
| Red band | Landsat 4, 5 and 7: Band 3. Landsat 8 and 9: Band 4 | USGS, "What are the band designations for the Landsat satellites?", https://www.usgs.gov/faqs/what-are-band-designations-landsat-satellites ; the catalogue's `red` asset points to files `..._SR_B3.TIF` (Landsat 5, 7) and `..._SR_B4.TIF` (Landsat 8) |
| Near-infrared band | Landsat 4, 5 and 7: Band 4. Landsat 8 and 9: Band 5 | same USGS page; the catalogue's `nir08` asset |
| Surface reflectance scale and offset | reflectance = 0.0000275 x stored value + (-0.2) | USGS, "Landsat Collection 2 Level-2 Science Products", table "Collection 2 Surface Reflectance Enhancements", scaling factor "0.0000275 + -0.2": https://www.usgs.gov/landsat-missions/landsat-collection-2-level-2-science-products ; the catalogue's `raster:bands` for `red` and `nir08` give `scale` 2.75e-05, `offset` -0.2, `nodata` 0 |
| QA_PIXEL bits | bit 0 fill, bit 1 dilated cloud, bit 2 cirrus (Landsat 8 and 9 only), bit 3 cloud, bit 4 cloud shadow, bit 6 clear | the catalogue's `classification:bitfields` on the `qa_pixel` asset of items `LT05_L2SP_161044_19901030_02_T1`, `LE07_L2SP_161044_20050929_02_T1` and `LC08_L2SP_161044_20241230_02_T1` |

### The composite rule, written before the first run

1. **Plot pixels.** A pixel belongs to a plot when its centre lies inside the plot's polygon, on each scene's own 30 m grid.
2. **Usable pixel.** QA_PIXEL bit 6 (clear) is 1, and bits 0 (fill), 1 (dilated cloud), 3 (cloud) and 4 (cloud shadow) are 0, and bit 2 (cirrus) is 0 where the sensor has it. The red and near-infrared stored values are not 0 (no data), and both reflectances lie above 0 and at most 1.
3. **One clear observation.** A scene counts for a plot when at least 80% of the plot's pixels are usable. Its value is the mean NDVI of the usable pixels, NDVI = (NIR - red) / (NIR + red).
4. **Months.** All twelve months of the calendar year. The Liwa sky is clear most of the year, and dust and haze are left to the QA mask and the median.
5. **Annual value.** The median of the year's clear observations.
6. **Minimum.** A year needs at least 4 clear observations. Otherwise its value is `null`, with the reason and the count.
7. **Years.** 1984 to 2025, the latest full year. The chart starts at the first year with a value.

### Landsat 7 stripes and sensor changes

- **Landsat 7 stripes.** Landsat 7 images taken after its scan-line corrector failed in 2003 have stripes with no data. Those pixels are fill, so rule 3 drops any Landsat 7 scene whose stripes cover more than a fifth of the plot. No gap filling.
- **Sensor changes.** Thematic Mapper (Landsat 4 and 5), Enhanced Thematic Mapper Plus (Landsat 7) and the Operational Land Imager (Landsat 8 and 9) measure red and near infrared in slightly different ways. This first version does not adjust between them. A year's median mixes whichever sensors flew that year, and `pair.json` records how many observations came from each. Read a change in the series as a change only when it is much larger than the step at a sensor change, and compare before and after images like with like where possible.

### What vigour cannot tell

Why a plot changed. A fall can be salt, a stopped pump, removed palms, a pest, or the owner's choice. The owner knows; the satellite does not.

## The Mezaira'a cluster: cells, not drawn plots

<a id="cluster"></a>

Written on 10 December 2026, before any cell's series or label was computed.

**The box.** 53.705 to 53.745 E, 23.086 to 23.119 N: about 4.1 km by 3.7 km, about 3 km west of Mezaira'a, Liwa (`engine/cluster.json`). It is the box of the Landsat views made for the Check-in 2 plots, and it holds five farm groups.

**Why cells and not plot outlines.** A Landsat pixel is 30 m. The farm plots here are often under 100 m across, with houses, sheds, windbreaks and sand between them, so outlines traced from 30 m data are not reliable, and we did not draw them by hand. The map shows a regular grid of cells instead, and says so. A cell is not a farm and not a plot: one plot can span several cells, and one cell can touch two plots.

- **Grid.** Square cells of 90 m (3 by 3 Landsat pixels), on the Landsat pixel grid itself (EPSG:32639, pixel corners at 15 m past a multiple of 30 m). Every Landsat scene over the box shares this grid, so each cell holds exactly 9 whole pixels in every scene and nothing is resampled. Scenes on another grid (9 of 936, from the neighbouring path 160) are left out and counted.
- **Which cells.** A pixel is *vegetated in a year* when its annual vigour (the median of its clear views, at least 4, as in rule 5 and 6 above) is more than two sand steps above that year's bare-sand level (both defined below). A pixel *once had palm cover* when it was vegetated in 3 consecutive years at any time from 1984 to 2025. A cell enters the map when at least 5 of its 9 pixels once had palm cover. This keeps plots that lost their palms long ago, which a recent land-cover map cannot show.
- **Cell ids.** `C-001` upwards, numbered from north to south, then west to east, by cell centre. Ids are anonymous: no owner is recorded or guessed.
- **Cell vigour.** Exactly the composite rule above, with the cell as the plot: a scene counts when at least 80% of the cell's 9 pixels are usable, and the year's value is the median of at least 4 such scenes.
- **ESA WorldCover 2021, as a check only.** For every cell we record the share of its area in WorldCover 2021 (10 m) classes "Tree cover" and "Cropland", and "Bare / sparse vegetation". WorldCover does not choose cells, because it is one snapshot of 2021: a plot that lost its palms before 2021 is "bare" in it, and those plots are the ones this map exists to show. We report how often WorldCover 2021 agrees with our labels for 2021.
- **OpenStreetMap: not used.** On 10 December 2026 the public Overpass service refused the session's query (the service had banned the address). By the fences, a refusal is not worked around; OpenStreetMap farmland outlines can be added later from a downloaded extract, with "© OpenStreetMap contributors".

## Labels: steady, slipping, lost

<a id="labels"></a>

Rule version `v1-desk`. Written on 10 December 2026 after seeing the two Check-in 2 plots and the reference sand statistics, and before any cell's series or label was computed. Code: `engine/labels.py`; tests on invented series: `tests/engine/test_labels.py`. A label describes the palm vigour on a cell. It never says why the vigour changed.

### Two numbers from the data, not from memory

- **Bare-sand level, one per year.** Four boxes of bare dune sand inside the cluster, away from every farm group (`engine/reference_sand.geojson`, 2,421 pixels). For each year, the bare-sand level is the 95th percentile of those pixels' annual vigour. It is computed by the program from the same composites as the cells, so it moves with every sensor change: on the data read on 10 December 2026 it is about 0.08 to 0.09 in the Landsat 5 years and about 0.11 to 0.12 in the Landsat 8 and 9 years.
- **Sand step.** The largest change of the reference sand's median vigour from one year to the next, 1986 to 2025. Bare sand does not change, so this is the size of a change we cannot read as real: mostly a sensor change. Computed by the program; on the data read on 10 December 2026 it is 0.031 (2012 to 2013, Landsat 7 to Landsat 8). Caution: it is taken from the whole record, so a person in 2005 would have known only the steps up to then.

### Words used by the rule

- **Vigour above bare** for a year: the cell's vigour minus that year's bare-sand level.
- **Bare year:** vigour above bare at most one sand step. Why: a plot that lost its palms keeps some trunks, shrubs or disturbed soil, and does not return exactly to dune sand; within one sand step of bare sand we cannot tell the difference.
- **Vegetated year:** vigour above bare more than two sand steps. Why: clearly more than any change a sensor change alone makes.
- **Had palm cover:** 3 vegetated years in a row (calendar years; a year with no value breaks the run).

### The rule, for year Y, using values up to Y only

Take the 3 latest years with a value up to Y (the *recent window*), and all years with a value before them (the *earlier years*).

1. **not_enough_data** when the recent window does not have 3 values inside the 5 calendar years ending at Y, or when the cell never had palm cover up to Y.
2. **steady** when the cell had palm cover only inside the recent window (a young planting: nothing to fall from).
3. **lost** when the cell had palm cover in the earlier years and all 3 values of the recent window are bare years. Its *lost year* (`since_year`) is the first year of the unbroken run of bare years that reaches Y.
4. **slipping** when the cell had palm cover in the earlier years, and its mean vigour above bare over the recent window is at or below half of its best earlier level (the highest mean over any 3 consecutive values in the earlier years). Why half: a fall to half of a cell's own best is larger than any sensor step (a cell with palm cover has a best level above two sand steps, so half of it is more than one step), and a 3-value mean keeps one odd year from deciding.
5. **steady** otherwise.

The label shown on the map is the state for 2025, the latest full year, with `since_year` (for steady and slipping: the first year of the unbroken run of that state reaching 2025).

These parameters are the team's own choices, written down before computing and not tuned on any outcome. They are provisional: the pre-registered backtest (`docs/PREREG-BACKTEST.md`, WP-07) will tune a rule on half the cells and test it once on the other half.

## The desk backtest, first version

<a id="backtest"></a>

For every cell labelled lost, the state is recomputed for every year before its lost year with data up to that year only. **Caught:** the slipping flag fired in some year before the lost year; lead = lost year minus the first year it fired. **Missed:** it never fired before. **Not testable:** the year before the lost year was not steady or slipping (for example, too few values). For every cell steady in 2025: **false alarm** if the flag ever fired, otherwise **quiet and steady**. Cells slipping in 2025 are reported apart: nobody knows yet whether they will be lost. Two simple rules are scored by the same code: "vigour lower than the year before" and "no warning at all". The lead is reported as a median and a range, never a mean alone. Results: `docs/BACKTEST.md`.
