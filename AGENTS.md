# Saqi: instructions for any AI assistant

Saqi is Team Visionary's Track 1 entry for the Tatweer Hackathon, Edition 2. Every page a visitor sees follows our design doctrine.

1. Read `docs/DESIGN-DOCTRINE.md` and `docs/DESIGN.md` before changing any page, style or picture.
2. Use the brand kit only: the drawn lockup and symbol in `web/brand/` (never retype Saqi or ساقي), the tokens and motion in `web/s/saqi.css`, the display face for headlines, Noto for body text. One accent per screen: Saqi Teal.
3. Show, don't write. No walls of text. Honesty notes stay, gathered in each page's About panel. Keep every rule in `docs/RULES.md` (the claims gate reads it).
4. Every English string has its Arabic twin (`data-l="en"` and `data-l="ar"`), right to left done properly, marked machine translated until a native speaker checks it.
5. Before merging, screenshot every page you changed at 390 x 844 and 1440 x 900, in English and Arabic, and critique each as the most demanding designer you know. Run `bash scripts/gates.sh` and read its last line.
