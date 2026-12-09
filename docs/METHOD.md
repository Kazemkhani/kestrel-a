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
