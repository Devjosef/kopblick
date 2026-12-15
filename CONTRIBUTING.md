# Bidra till Köpblick

Tack för att du vill bidra till **Köpblick**! Projektet är byggt som ett transparent risk- och simuleringsverktyg för bostadsrättsköp med fokus på tydlighet, prestanda och integritet.

## Licens och bidragsvillkor

Köpblick släpps under **GNU AGPL-3.0** (se `LICENSE`). Genom att skicka in en pull request eller ett bidrag godkänner du att ditt bidrag licensieras under samma villkor som projektet.

## Utvecklingsmiljö, bygge och tester

1. Aktivera din lokala Python-miljö och installera projektets beroenden.
2. Bygg C++-simuleringsmodulen (`koapblick_core`) så att den finns i `build/` innan du startar API:et eller kör tester som anropar kärnmotorn.
3. Kör befintliga tester lokalt (till exempel `pytest`) och säkerställ att nya funktioner eller regeländringar täcks av tester.
4. Håll ändringar fokuserade och undvik att checka in genererade filer, databaser, virtuella miljöer eller hemligheter.

## Integritet, aggregerad statistik och avgränsning

* **Inga personuppgifter:** Bidrag får inte införa insamling eller lagring av personuppgifter (som namn, e-post, användar-ID:n, inloggningar eller bestående IP-loggar).
* **Avidentifierad statistik och 90-dagars retention:** Eventuell simuleringsstatistik ska vara avidentifierad, hållas inom definierade gränsvärden, rullas samman för aggregerad statistik och rensas när data passerat 90 dagar.
* **Fokus på kärnan:** Håll pull requests fokuserade på kärnmodellen, riskreglerna, rapportgenereringen och gränssnittet. Undvik att lägga in kommersiell B2B-logik, API-nyckelhantering eller externa spårningsskript i det öppna repot.

## Pull requests och commit-flöde

* Skapa en egen gren för din ändring och håll varje pull request tydligt avgränsad till ett sammanhängande problem eller en funktion.
* Följ befintlig kodstil och namngivning i Python, C++ och webbgränssnittet, och lämna inte oanvända importer, döda variabler eller onödiga kommentarer kvar.
* Skriv tydliga commit-meddelanden som förklarar vad som ändrats och varför.
* Kontrollera `git status` före commit så att inga hemligheter, lokala databaser, byggartefakter eller miljöfiler följer med.

