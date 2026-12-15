# Hantering av lag-, regel- och antagandeändringar

Detta dokument beskriver hur ändringar i regelverk, skattenivåer (t.ex. Skatteverket), amorteringsregler, ränte- eller KALP-antaganden och föreningsekonomiska parametrar ska hanteras i **Köpblick**.

## Skyddsnät mot tyst drift

- **Käll- och regelbevakning (`scripts/check_sources.py` + `rules/sources.manifest.json`):** Beräknar SHA-256-hashar för `rules/se-2026.json` och filer under `rules/sources/`. Körs i CI (`.github/workflows/ci.yml`) som en spärr som stoppar flödet om källunderlaget eller regelfilen ändrats utan att manifestet medvetet uppdaterats efter granskning.
- **Regel- och motorvalidering (`test/test_rules_2026.py`):** Kontrollerar metadata, förväntade sektioner (`statutory_rules`, `implementation_status`, `model_defaults`), rimliga värdeintervall samt att `core.Config()` stämmer med `brytpunkt_under_66`, `brytpunkt_over_66`, `default_drift_ratio`, `simulations` och `max_simulations`.
- **Medveten avgränsning:** Alla parametrar i `model_defaults` (som `kommunalskatt` och KALP-värden) är ännu inte exponerade på `core.Config()`, och vissa regeldelar har kända begränsningar i motorn. Ett grönt test betyder att godkända regler och kopplade konfigurationsfält stämmer – inte att hela lagtexten är fullt modellerad.

## Arbetsflöde i sex steg

1. **Fånga lag- eller regeländring:** Dokumentera vad som ändrats, källa/underlag (under `rules/sources/`), när regeln börjar gälla och vilka fält i simuleringsmodellen som påverkas.
2. **Uppdatera versionshanterad regelkonfiguration:** Lägg in ändringen i en spårbar konfigurationsfil eller ett versionshanterat regelpaket under `rules/` (t.ex. `rules/se-2026.json`) i stället för att sprida ut konstanter i koden.
3. **Granska och uppdatera tester:** Justera och lägg till testfall i `test/` (t.ex. `test/test_rules_2026.py`) för gränsvärden, risknivåer och beräkningsutfall så att både nya och gamla antaganden är tydliga.
4. **Uppdatera källmanifest och validera i CI:** Kör `python3 scripts/check_sources.py --update` efter granskning så manifestet speglar godkänt läge, och verifiera med `python3 scripts/check_sources.py` samt `pytest test/` i CI innan sammanslagning.
5. **Sätt ny motor eller regelversion:** Versionsmärk regelpaketet eller simuleringsmotorn så att resultat går att härleda till rätt regeluppsättning.
6. **Uppdatera API-version och changelog:** Dokumentera förändringen i changelog och avgör om API-kontrakt eller svarsformat behöver en ny version.

## Integritet och avgränsning

- **Inga personuppgifter:** Ingen insamling eller lagring av PII. Eventuell avidentifierad statistik följer befintliga gränsvärden, aggregering och 90-dagars retention.
- **Kärnan i fokus:** Håll ändringar i det publika repot fokuserade på simuleringskärnan, regeluppsättningar, rapportgenerering och gränssnitt.
