# Hantering av lag-, regel- och antagandeändringar

Detta dokument beskriver hur ändringar i regelverk, skattenivåer (t.ex. Skatteverket), amorteringsregler, ränte- eller KALP-antaganden och föreningsekonomiska parametrar ska hanteras i **Köpblick**.

## Arbetsflöde i sex steg

1. **Fånga lag- eller regeländring:** Dokumentera vad som ändrats, källa/underlag, när regeln börjar gälla och vilka fält i simuleringsmodellen som påverkas.
2. **Uppdatera versionshanterad regelkonfiguration:** Lägg in ändringen i en spårbar konfigurationsfil eller ett versionshanterat regelpaket under `rules/` i stället för att sprida ut konstanter i koden.
3. **Granska och uppdatera tester:** Justera och lägg till testfall för gränsvärden, risknivåer och beräkningsutfall så att både nya och gamla antaganden är tydliga.
4. **Validera i CI mot kända exempel:** Kör automatiserade tester mot kända referensscenarier och C++/Python-sviten innan sammanslagning.
5. **Sätt ny motor eller regelversion:** Versionsmärk regelpaketet eller simuleringsmotorn så att resultat går att härleda till rätt regeluppsättning.
6. **Uppdatera API-version och changelog:** Dokumentera förändringen i changelog och avgör om API-kontrakt eller svarsformat behöver en ny version.

## Integritet och avgränsning

* **Inga personuppgifter:** Ingen insamling eller lagring av PII. Eventuell avidentifierad statistik följer befintliga gränsvärden, aggregering och 90-dagars retention.
* **Kärnan i fokus:** Håll ändringar i det publika repot fokuserade på simuleringskärnan, regeluppsättningar, rapportgenerering och gränssnitt.
