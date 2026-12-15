# Köpblick – Modell och parametrar

Denna dokumentation beskriver sannolikhetsmodellen, antaganden och schablonvärden bakom Köpblick.

## Syfte och sannolikhetsmodell

Månadskostnaden för ett bostadsrättsköp modelleras som en slumpvariabel över ett utfallsrum av tänkbara framtider (räntor, avgiftsförändringar, föreningsekonomi och renoveringar).

Genom simulering skattas hur ofta månadskostnaden ryms inom hushållets budget (`SAFE`), i stället för att bara visa ett enskilt snittvärde.

## Slumpvariabler och schablonvärden

- **Framtida ränta:** Modelleras med normalfördelning kring nuvarande ränta med ett svagt uppåtriktat påslag, spridning och golv mot negativa räntor.
- **Månadsavgiftens driftinflation:** Simuleras som årlig procentuell förändring inom ett angivet intervall.
- **Schablonvärden och regler:** Driftsandel av månadsavgift, låneförnyelseandel, skattesatser, ränteavdrag, amorteringskrav (från 1 april 2026) och KALP-normer hämtas från regelkonfiguration (`rules/se-2026.json`) och C++-kärnan (`algoritm.cpp`, `bindings.cpp`).

## Utfallsmått och risknivåer

Varje körning beräknar bland annat förväntad månadskostnad, en hög percentil (`p95_cost`), sannolikheten att budgeten håller (`probability_safe`), ett stressat toppscenario (`max_possible_cost`) och ett marginalmått (`necessity_degree`).

Utifrån sannolikhet och marginal klassificeras utfallet i risknivåerna `Low`, `Medium`, `High` och `Critical`. I användargränssnittet bör måtten översättas till begriplig svenska utan onödig jargong.

## Avgränsningar

Modellen bygger på antaganden och schablonvärden och är avsedd som beslutsstöd. Inte som finansiell eller juridisk rådgivning eller en garanti.
