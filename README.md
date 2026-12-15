# Köpblick – En rakare riskkalkyl för bostadsrätt

Köpblick hjälper dig att se hur stor månadskostnaden för en bostadsrätt kan bli. Och hur stor risk det finns att den blir för hög för din hushållsbudget.

I stället för att bara visa ett snittscenario simulerar Köpblick tänkbara framtidsutfall med variationer i räntor, avgiftshöjningar, föreningens ekonomi och renoveringsbehov.

## Varför Köpblick finns

- **Oberoende:** Byggt för köparens och hushållets marginaler, utan kopplingar till banker, mäklare eller lead-försäljning.
- **Sannolikhetsbredd:** Visar hur kostnaden sprider sig och hur sannolikt det är att budgeten håller.
- **Tydliga gränser:** Ett beslutsstöd och en simuleringsmodell. Inte finansiell eller juridisk rådgivning eller en garanti.

## Vad du får ut

- Förväntad månadskostnad, spridning mellan scenarier och stressade utfall.
- Sannolikheten att månadskostnaden ryms inom hushållets budget.
- Risknivå (`Low`, `Medium`, `High`, `Critical`) och PDF-underlag.

## Arkitektur och filer

- **C++-kärna (`algoritm.cpp`, `bindings.cpp`):** Exponeras mot Python via `pybind11` och simulerar månadskostnader, amortering, skatter/ränteavdrag, KALP-marginaler och risknivå.
- **Backend & rapport (`main.py`, `pdf_engine.py`, `chart_engine.py`, `static/`):** FastAPI-API, PDF-generering och webbgränssnitt.
- **Regler (`rules/`):** `rules/se-2026.json`, `rules/sources.manifest.json` och `scripts/check_sources.py` för regelparitet och hash-bevakning.

## Kom igång och testa

```bash
pip install -e .
PYTHONPATH=build pytest
python3 scripts/check_sources.py
./test/run_tests
./kopblick
```
## Docker

Projektet har en flerstegs-`dockerfile` (Python 3.13-slim) som bygger C++-modulen `koapblick_core` med `cmake` och `pybind11` och startar FastAPI-tjänsten (`main:app`) på port `8000`.

```bash
docker build -t kopblick:1.0 .
docker run --rm -d --name kopblick-test -p 8001:8000 kopblick:1.0
curl -i http://localhost:8001
docker stop kopblick-test
```
## Telemetri och integritet

Inga personuppgifter (namn, e-post, IP-adress, användar-ID eller inloggning) samlas in. Avidentifierade simuleringsparametrar och utfall lagras som standard lokalt i `analytics.db` (SQLite) och kan även konfigureras mot en extern SQLite/libSQL-databas via miljövariabler (`ANALYTICS_DB_URL` och `ANALYTICS_DB_AUTH_TOKEN`, med `TURSO_DATABASE_URL` och `TURSO_AUTH_TOKEN` som reservnamn) när beständig lagring önskas oberoende av lokal containerfilsystem. Data aggregeras löpande/månatligen till `monthly_analytics_summary` och rensas (äldre än 90 dagar eller utanför gränsvärden).

Se [Teknisk dokumentation](modell.md) för modell och parametrar samt [Regelhantering](rules/README.md) för regel- och manifestkontroller.

## Licens

Licensierad under [GNU AGPL-3.0](LICENSE).