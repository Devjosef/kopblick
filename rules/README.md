# Hantering av lag-, regel- och antagandeändringar

Detta dokument beskriver hur ändringar i regelverk, skattenivåer (t.ex. Skatteverket), amorteringsregler, ränte- eller KALP-antaganden och föreningsekonomiska parametrar ska hanteras i **Köpblick**.

> **KORSREFERA ALLTID** mot officiella primärkällor och granskat underlag innan nya värden eller antaganden förs in i regler, motor eller tester.

## Skyddsnät mot tyst drift

- **Käll- och regelbevakning (`scripts/check_sources.py` + `rules/sources.manifest.json`):** Beräknar SHA-256-hashar för `rules/se-2026.json` och filer under `rules/sources/`. Körs i CI (`.github/workflows/ci.yml`) som en spärr som stoppar flödet om källunderlaget eller regelfilen ändrats utan att manifestet medvetet uppdaterats efter granskning.
- **Regel- och motorvalidering (`test/test_rules_2026.py`):** Kontrollerar struktur, metadata (`id`, `country`, `effective_from`), sektioner (`statutory_rules`, `implementation_status`, `model_defaults`), värdeintervall samt paritet mellan `rules/se-2026.json` och `core.Config()` (inklusive `prisbasbelopp`, `statlig_skatt`, brytpunkter, ränteavdragsparametrar, `default_drift_ratio`, `simulations`, `max_simulations` och övriga kopplade `model_defaults`). Körs med `PYTHONPATH=build pytest` så att `build/koapblick_core.so` laddas.
- **Medveten avgränsning:** Alla parametrar i `model_defaults` (som `kommunalskatt` och KALP-värden) är ännu inte exponerade på `core.Config()`, och vissa regeldelar har kända förenklingar i motorn (till exempel att `jobbskatteavdrag` för `66+` sätts till `0.0`, medan `calculate_grundavdrag_over_66` finns implementerat i `algoritm.cpp`). Ett grönt test betyder att godkända regler och kopplade konfigurationsfält stämmer – inte att hela lagtexten är fullt modellerad.

## Arbetsflöde i sex steg

1. **Fånga lag- eller regeländring:** Dokumentera vad som ändrats, källa/underlag (under `rules/sources/`), när regeln börjar gälla och vilka fält i simuleringsmodellen som påverkas. KORSREFERA ALLTID uppgifterna mot officiella källor innan nästa steg.
2. **Uppdatera versionshanterad regelkonfiguration:** Lägg in ändringen i en spårbar konfigurationsfil eller ett versionshanterat regelpaket under `rules/` (t.ex. `rules/se-2026.json`) i stället för att sprida ut konstanter i koden.
3. **Granska och uppdatera tester:** Justera och lägg till testfall i `test/` (t.ex. `test/test_rules_2026.py`) för gränsvärden, risknivåer och beräkningsutfall så att både nya och gamla antaganden är tydliga.
4. **Uppdatera källmanifest och validera i CI:** Kör `python3 scripts/check_sources.py --update` efter granskning så manifestet speglar godkänt läge, och verifiera med `python3 scripts/check_sources.py` samt `PYTHONPATH=build pytest` i CI innan sammanslagning.
5. **Sätt ny motor eller regelversion:** Versionsmärk regelpaketet eller simuleringsmotorn så att resultat går att härleda till rätt regeluppsättning.
6. **Uppdatera API-version och changelog:** Dokumentera förändringen i changelog och avgör om API-kontrakt eller svarsformat behöver en ny version.

## Integritet och avgränsning

- **Inga personuppgifter:** Ingen insamling eller lagring av PII. Eventuell avidentifierad statistik följer befintliga gränsvärden, aggregering och 90-dagars retention.
- **Kärnan i fokus:** Håll ändringar i det publika repot fokuserade på simuleringskärnan, regeluppsättningar, rapportgenerering och gränssnitt.