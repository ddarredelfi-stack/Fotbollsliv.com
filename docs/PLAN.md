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
   *Godkänn*. Den gamla tabellen ligger kvar tills någon svarat.
3. **En enda lista för allt som väntar.** *Att göra* finns överst på varje sida i panelen. En rad försvinner när saken är
   gjord. Är listan tom behöver ingen göra någonting.
4. **Allt går att stänga av, köra om och ångra.** Varje automation har en strömbrytare, ett schema, en knapp för att köra
   den nu och en historik. Ett nödstopp stänger av allihop.
5. **Sajten tål fel.** Svarar inte en källa eller databasen visas det senaste som fungerade.

## Automationerna

| Automation | Hur ofta | Vad den gör | Läge |
| --- | --- | --- | --- |
| Tabeller och skytteliga | Varje morgon | Hämtar resultaten, räknar om rankingen, lägger upp en ny säsong när den börjar och låser den när den är slut | Klar |
| Google | Varje morgon | Frågar Google vad folk söker på, hur sajten används och vilka sidor som finns med. Säger till om en sida försvinner | Klar |
| Nyheter | Varje halvtimme | Samlar artiklar från sportmedierna och säger till om en källa tystnat | Klar |
| Notiser | Varje förmiddag | Berättar för följare att deras lag har spelat | Klar |
| Säkerhetskopia | Varje natt | Sparar allt innehåll, utom det som handlar om personer | Klar |
| Städning | Varje natt | Tar bort gammalt, så att gratisdatabasen räcker | Klar |
| Inlägg | När något har hänt i tabellen, och varje vecka | Ritar en bild med lagets tröja, skriver texten och frågar ägaren innan det går ut på Instagram och X | Klar. Väntar på konton |
| Veckans krönika | Måndagar | Claude skriver ett utkast om veckans klättrare och tapp, som väntar på godkännande | Senare |
| Morgonmejl | Varje morgon | Mejlar ägaren när något väntar | Senare |

Schemana är förval och ändras i panelen.

## Steg för steg

Varje steg börjar med ett förslag som ägaren säger ja till, med bilder av hur det blir.

### 1. Motorn, panelen och databasen

- [x] Automationerna i tabellen ovan, utom de två som är till senare
- [x] Panelen på `/admin`, för dator och mobil: Översikt, Att göra, Godkänn, Google, Tabeller, Lag och tröjor, Nyheter,
      Blogg, Annonser, Automationer, Inlägg, Källor, Användare, Inställningar och Ändringslogg
- [x] Inloggning med roller: ägare och redaktör
- [x] Ägaren har slagit på databasen och skapat sitt konto i panelen
- [x] Resultaten från 2027 hämtas inte från Wikipedia. Tabellen för 2026 visas tills en ny källa är kopplad
- [x] En gräns för hur många telefoner som kan anmälas till notiserna, så att ingen kan fylla databasen
- [x] Klubbregistret. Varje lag har ett eget id, så att historik, följare och länkar följer med när det byter namn eller går
      ihop med ett annat. Automatiken frågar ägaren när ett lag är borta
- [ ] Ägaren svarar på den sista frågan om lagen från 2025, den om IF Sylvia
- [ ] En källa för resultaten 2027 som vi har lov att använda

### 2. Det nya utseendet

- [x] Sex förslag i två omgångar. Ägaren valde Tröjan: varje lag är en tröja, och numret på ryggen är platsen i tabellen
- [x] Färdiga skisser av sajten, panelen och inläggen, som ägaren sagt ja till
- [x] Alla sidor på sajten ombyggda, för mobil, surfplatta och dator
- [x] Lagens färger, med källa. Fem lag saknar färger och har en grå tröja tills någon väljer dem i panelen
- [x] Panelen i samma utseende
- [ ] Ägaren går igenom sajten och säger vad som ska ändras

### 3. Google, delning och samtycke

- [x] Egen adress, titel och delningsbild för varje lag
- [x] `sitemap.xml`, `robots.txt` och vidareskickning från den gamla sajtens adresser
- [x] Färdiga sidor med mindre än hälften så mycket kod att ladda
- [ ] Minst 90 av 100 i Googles test för mobil, mätt på den publicerade sajten
- [x] En ruta för samtycke. Google Analytics börjar mäta först när besökaren har sagt ja
- [x] Sidan om personuppgifter, med en länk längst ner på varje sida och i rutan för samtycke
- [ ] Ägaren läser sidan om personuppgifter och säger vad som ska ändras
- [x] Google i panelen: vad folk söker på, hur sajten används och vilka sidor som finns med
- [x] Ägaren har gjort en nyckel hos Google och släppt in panelen
- [x] Fler sidor som Google kan hitta: en för varje serie och säsong, varje län och varje derby. Sajten har nu 295 sidor

### 4. Öppna på fotbollsliv.com

- [ ] Ägaren hämtar blogginläggen från den gamla sajten. De finns bara i databasen där
- [ ] Den gamla tjänsten sägs upp så snart inläggen är hämtade. Sajten där ligger redan nere
- [x] Grenen är ihopslagen med `main`, så att varje ändring där publiceras av sig själv
- [x] Domänen är flyttad. fotbollsliv.com visar den nya sajten, www.fotbollsliv.com och fotbollsliv.se leder dit, och
      mejlen ligger kvar där den var
- [x] Domänen finns i Google Search Console
- [x] Ägaren har skickat in listan över sidorna i Google Search Console
- [x] *Logga in* är dolt tills ägaren öppnar för besökarnas konton

### 5. Inläggen

- [x] Sju mallar med lagens tröjor, för Instagram, Story och X. En kö i panelen och en fråga före varje inlägg
- [ ] Ägaren skapar konton på Instagram och X, kopplar dem hos Buffer och väljer dem i panelen. Det är gratis, och
      stegen står i README
- [ ] Ett första inlägg på riktigt, för att se att allt kommer fram
- [ ] Ägaren godkänner varje inlägg de första veckorna. Sedan går de ut av sig själva, en sort i taget
- [ ] Facebook, när Instagram och X har fungerat ett tag

### 6. Säsongen 2027

- [x] Säsongsbytet. Sajten byter av sig själv när det första resultatet har kommit, och varje lag får sitt nummer efter
      sin första match. Panelen visar hur långt säsongen har kommit och kan stoppa bytet eller ångra det
- [x] Låset. En tabell låses med sina vikter två veckor efter den sista matchen. 2025 och 2026 är redan låsta
- [ ] Ägaren skriver in när Ettan Södra och division 2 börjar, när det är bestämt. Panelen påminner en månad före
      premiären
- [ ] Säsongen läggs upp före premiären i april, och de nya lagen får län och färger
- [ ] Sajten byggs om varje natt, så att siffrorna i de färdiga sidorna följer med
- [ ] De första omgångarna följs varje dag

### 7. Alla tider och division 3–5

- [ ] Division 3 och nedåt. Det krävs ett avtal med Svenska Fotbollförbundet, eller lov från någon som samlar tabellerna
- [ ] En flik där alla säsonger räknas ihop

### 8. Apparna

- [ ] Samma kod blir appar för iPhone och Android
- [ ] Sidan om personuppgifter berättar också vad notiserna sparar

### Senare

- Glömt lösenord och ta bort konto. Sedan öppnar ägaren för besökarnas konton, under *Inställningar*
- Tvåstegsinloggning i panelen
- Veckans krönika och morgonmejlet
- Nyheter om laget på varje lagsida

## Val som är gjorda

- **Koden behålls.** Webben, appen och servern fungerar. Panelen byggs in i den server som finns, så det blir ingen ny
  tjänst att sköta.
- **MongoDB är databasen.** Koden använder den redan, och gratisnivån räcker långt.
- **Resultaten i `backend/data/` är grunden.** Databasen har det som ändrats sedan dess. Utan databas visas filerna.
- **Wikipedia är ingen källa för resultat framöver.** Där hämtas bara det som hör till lagsidorna, till exempel färger,
  och tips om vad ett nytt lag har hetat. Ägaren avgör om tipset stämmer.
- **Inga klubbmärken.** De är skyddade. Tröjan i lagets färger gör att laget känns igen ändå. Tröjorna är våra egna
  teckningar, inte klubbarnas riktiga matchtröjor.
- **Vercels schema väcker automationerna.** Det finns ingen server att hålla igång.
- **Buffer skickar inläggen.** Gratisnivån räcker för tre konton. Sajten ritar bilderna, skriver texterna och håller reda
  på vad som redan är skickat.
