# Saqi: the first piece of work

Saqi tells the date farm worker each morning how long to run the water, and shows the owner how his palms have done since the 1980s.

## Two plots near Mezaira'a, Liwa

In a farm cluster about 3 km west of Mezaira'a, one plot (P-901) had palms and went bare between 2001 and 2006. Its neighbour (P-902), 250 m away, kept its palms. We do not know either owner.

![Palm vigour of both plots, 1986 to 2025](vigour-pair.svg)

Measured by Landsat (NDVI, no unit): P-901 went from about 0.09 as bare sand in the late 1980s to 0.18 in 2001, and has stayed between 0.09 and 0.12 since 2006. P-902 reached 0.31 in 2001 and 0.25 in 2025.

| | 2001 | 2025 |
| --- | --- | --- |
| P-901, went bare | ![P-901, Landsat 5, 2001](P-901-2001-landsat5.png) | ![P-901, Landsat 8, 2025](P-901-2025-landsat8.png) |
| P-902, neighbour | ![P-902, Landsat 5, 2001](P-902-2001-landsat5.png) | ![P-902, Landsat 8, 2025](P-902-2025-landsat8.png) |

Landsat 5, 3 April 2001 (P-901's greenest year), and Landsat 8, 20 March 2025. The plot named in each row is outlined in yellow. Each image is about 1.2 km across.

## What this shows, and what it does not

What this shows: palm vigour from Landsat, every year since 1986. What it does not show: why P-901 went bare. That is the owner's knowledge, not ours. It is not a salt measurement.

## How it was made

Each clear Landsat view of a plot, 1984 to 2025, gives one NDVI value; each year's point is their median. Rule, constants and sources: [docs/METHOD.md](../METHOD.md#vigour). Route: the USGS Landsat archive as copied by the Microsoft Planetary Computer, read without an account. The Earth Engine version follows once the team's project is registered.

## Story video

A 45-second story illustration of Saqi: [landscape](saqi-story-landscape.mp4), [portrait](saqi-story-portrait.mp4). The figures in its voice message are examples.

## Credits

Landsat 4, 5, 7, 8 and 9 images courtesy of the U.S. Geological Survey.

Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any government body, the festival or the sponsor.
