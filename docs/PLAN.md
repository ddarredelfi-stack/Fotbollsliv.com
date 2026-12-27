# Plan: en sajt som sköter sig själv

Fotbollsliv är Sveriges gemensamma tabell för herrfotbollen. Alla lag rankas mot varandra, oavsett division, med poäng
som viktas efter serien. Runt tabellen finns skytteliga, lagsidor, jämförelser, nyheter, blogg och notiser för den som
följer ett lag.

**Målet:** sajten uppdaterar sig själv. En adminpanel visar vad som händer, frågar när något ser fel ut och låter ägaren
styra allt utan att röra koden.

## Så ska det fungera

1. **Automatiskt när allt stämmer.** Det som går att kontrollera publiceras direkt, till exempel en tabell där alla mål
   och matcher går ihop.
2. **En fråga när något ser konstigt ut.** Ett lag som försvinner eller en match som blir ospelad läggs under
   *Godkännanden*. Den gamla tabellen ligger kvar tills någon svarat.
3. **En enda lista för allt som väntar.** *Att göra* finns överst på varje sida i panelen. En rad försvinner när saken är
   gjord. Är listan tom behöver ingen göra någonting.
4. **Allt går att stänga av, köra om och ångra.** Varje automation har en strömbrytare, ett schema, en knapp för att köra
   den nu och en historik. Ett nödstopp stänger av allihop.
5. **Sajten tål fel.** Svarar inte en källa eller databasen visas det senaste som fungerade.

## Automationerna

| Automation | Hur ofta | Vad den gör | Etapp |
| --- | --- | --- | --- |
| Tabeller och skytteliga | Varje morgon | Hämtar resultaten, räknar om rankingen, lägger upp en ny säsong när den börjar | 1 |
| Nyheter | Varje halvtimme | Samlar artiklar från sportmedierna och säger till om en källa tystnat | 1 |
| Notiser | Varje förmiddag | Berättar för följare att deras lag har spelat | 1 |
| Städning | Varje natt | Tar bort gammalt, så att gratisdatabasen räcker | 1 |
| Veckans krönika | Måndagar | Claude skriver ett utkast om veckans klättrare och tapp, som väntar på godkännande | 3 |
| Morgonmejl | Varje morgon | Mejlar ägaren när något väntar | 3 |

Schemana är förval och ändras i panelen.

## Etapper

### 1. Motorn och panelen

- [x] Automationerna för etapp 1 i tabellen ovan
- [x] Panelen på `/admin`, för dator och mobil: Översikt, Att göra, Godkännanden, Automationer, Tabeller, Nyheter, Blogg,
      Annonser, Användare, Inställningar och Ändringslogg
- [x] Inloggning med roller: ägare och redaktör

### 2. Live på fotbollsliv.com

- [ ] Ägaren slår på databasen (gratis, några klick i Vercel) och skapar sitt konto i panelen
- [ ] En text om personuppgifter, och samtycke för besöksstatistiken
- [ ] Ägaren hämtar det som ska sparas från den gamla sajten
- [ ] Grenen slås ihop med `main`, så att varje ändring publiceras av sig själv
- [ ] Domänen pekas om. Bara webbadressen flyttas, mejlen ligger kvar där den är
- [ ] Den gamla tjänsten sägs upp när allt har fungerat en vecka
- [ ] Glömt lösenord och ta bort konto. Sedan öppnar ägaren för besökarnas konton, under *Inställningar*
- [ ] Tvåstegsinloggning i panelen

### 3. Claude som redaktör

- [ ] Claude skriver veckans krönika som utkast i panelen. Inget publiceras utan ett ja
- [ ] Morgonmejlet
- [ ] Nyheter om laget på varje lagsida

### 4. Säsongen 2027, klart i mars

- [ ] Säsongen läggs upp av sig själv, och de nya lagen får län
- [ ] De första omgångarna följs varje dag
- [ ] Texten om sajten beskriver hur ofta den uppdateras

### 5. Fler divisioner och apparna

- [ ] Division 3 och nedåt. Resultaten ägs av Svenska Fotbollförbundet, så det krävs ett avtal med dem
- [ ] Apparna för iPhone och Android

## Val som är gjorda

- **Koden behålls.** Webben, appen och servern fungerar. Panelen byggs in i den server som finns, så det blir ingen ny
  tjänst att sköta.
- **MongoDB är databasen.** Koden använder den redan, och gratisnivån räcker långt.
- **Resultaten i `backend/data/` är grunden.** Databasen har det som ändrats sedan dess. Utan databas visas filerna.
- **Vercels schema väcker automationerna.** Det finns ingen server att hålla igång.
