# Fotbollsliv

Sajt och app för svensk herrfotboll: en gemensam super-maratontabell för alla divisioner, skytteliga, nyheter, lagjämförelse
och sidor för lag, serier, län och derbyn. Samma kod blir webbplats, iPhone-app och Android-app.

## Arkitektur

```
Sajten, iPhone, Android      frontend/  ──┐                              ┌──>  backend/data/ (resultaten som grund)
Adminpanelen                 /admin     ──┼──>  backend/ (FastAPI)  ─────┼──>  MongoDB (det som ändrats, konton, historik)
Vercels schema, var 10:e minut          ──┘                              ├──>  Wikipedia (resultat t.o.m. 2026, tips om nya namn), RSS (nyheter)
                                                                         ├──>  Buffer (inlägg till Instagram och X)
                                                                         ├──>  Google (sökningar, besök, sidor som finns med)
                                                                         └──>  Expo Push (notiser till telefoner)
```

- **`frontend/`** – Expo (React Native) med TypeScript. Skärmarna ligger i `app/`, där filnamnet är adressen:
  `app/(tabs)/tabell.tsx` är `/tabell`. Gemensam kod ligger i `lib/` och `components/`. En fil som slutar på `.web.tsx`
  gäller bara sajten, och då har apparna filen utan `.web`.
- **`backend/`** – servern, i Python. Den räknar fram poäng, placeringar och statistik ur resultaten.

| Fil i `backend/` | Vad den gör |
| --- | --- |
| `server.py` | Startar allt och svarar på det som sajten och apparna frågar efter |
| `content.py` | Innehållet: läser `data/` och databasen och räknar fram rankingen |
| `groups.py` | Sidorna för serier, län och derbyn, och deras adresser |
| `automation.py` | Automationerna, deras schema, frågor till ägaren och ångra |
| `import_season.py`, `news.py` | Hämtar en säsong från Wikipedia, till och med 2026, och nyheter från sportmedierna |
| `season_change.py` | Säsongsbytet: när serierna börjar och slutar, vilken säsong sajten visar och låset |
| `clubs.py`, `colors.py` | Det vi vet om lagen utöver resultaten: korta namn, orter och tröjornas färger, ur `data/teams.json` |
| `register.py` | Klubbregistret: vilka namn som är samma klubb, och vilka klubbar som har gått ihop |
| `recognize.py` | Känner igen lagen när en ny säsong börjar och ger varje klubb ett eget id |
| `cloth.py`, `shirts.py` | Ritar lagens tröjor |
| `sharing.py`, `pictures.py` | Bilden som visas när någon delar en länk och det som sökmotorerna läser |
| `page_data.py` | Sparar siffrorna som ligger färdiga i sajtens sidor, se [Resultaten](#resultaten-i-backenddata) |
| `accounts.py`, `notifications.py` | Besökarnas konton och notiserna till telefoner |
| `social.py`, `social_pictures.py` | Mallarna för inläggen till Instagram och X: texterna och bilderna |
| `social_queue.py`, `buffer.py` | Kön med inlägg, det som behöver ett ja och kontakten med Buffer, som skickar dem |
| `google_api.py`, `google_numbers.py` | Frågorna till Google, och det som panelen visar om sökningar, besök och sidor |
| `admin.py`, `admin_seasons.py`, `admin_teams.py`, `admin_clubs.py`, `admin_content.py`, `admin_social.py`, `admin_google.py` | Adminpanelens sidor. Utseendet ligger i `templates/` och `static/` |
| `questions.py` | Det som automatiken frågar ägaren om |
| `swedish.py` | Datum, tal och uppräkningar på svenska |
| `config.py`, `database.py` | Miljövariablerna och databasen |

**Tabellerna** täcker Allsvenskan, Superettan, Ettan (Division 1) och Division 2, och skytteligan har de främsta i varje
serie. Till och med 2026 kommer de från svenska Wikipedia. Division 3 och nedåt saknas, eftersom Svenska
Fotbollförbundets data kräver ett avtal med dem.

**Från 2027 hämtas inga resultat från Wikipedia**, eftersom ägaren inte litar på dem. Gränsen heter `LAST_SEASON` i
`import_season.py`. Tills en ny källa är kopplad visar sajten tabellen för 2026, och panelen påminner under *Att göra*.

**Utan databas** visar sajten resultaten i `backend/data/` och nyheterna. Panelen, automationerna, inläggen, bloggen,
annonserna, konton och notiser är då avstängda.

Vad appen ska kunna beskrivs i [docs/PRD.md](docs/PRD.md) och vägen framåt i [docs/PLAN.md](docs/PLAN.md).

### Utseendet

Varje lag är en tröja i sina egna färger, och numret på ryggen är lagets plats i tabellen. Tröjorna är våra egna
teckningar, inte klubbarnas riktiga matchtröjor. Servern ritar en tröja när någon frågar efter den, och bilden sparas
sedan på Vercel. När laget får en ny plats eller nya färger får bilden en ny adress. Ändra så här:

| Det här | Ändras här |
| --- | --- |
| Färger, typsnitt och storlekar på alla sidor | `frontend/lib/theme.ts` |
| Det som beror på hur bred skärmen är | `frontend/lib/style.ts` |
| Ett lags färger och korta namn | Panelen, under *Lag och tröjor*. Det som gäller från början, med källor, ligger i `backend/data/teams.json` |
| Hur en tröja ser ut | `backend/cloth.py`, och `backend/static/shirt.js` för den som ritas direkt i webbläsaren. Ändra båda och öka `DRAWING` i `content.py`. Kör sedan `python shirts.py`, som gör om de tröjor som är färdiga filer |
| Bilden när någon delar en länk | `backend/sharing.py` |
| Inläggen till Instagram och X | Texterna i `backend/social.py` och bilderna i `backend/social_pictures.py` |
| Typsnittet Mona Sans | `frontend/scripts/fonts.py` gör de små filer som sajten och apparna laddar |
| Hur tung sajten är att ladda | `frontend/metro.config.js` |

### Serier, län och derbyn

Förutom en sida för varje lag har sajten en för varje serie och säsong, som `/serie/ettan-sodra`, en för varje län, som
`/lan/skane`, och en för varje derby, som `/derby/aik-djurgardens-if`. Alla derbyn samlas på `/derbyn`. Sidorna räknas fram
ur tabellerna och kommer med i `sitemap.xml` av sig själva.

- **Ett derby** är två lag i samma serie med högst 15 km mellan sig. Avståndet heter `NEARBY` i `backend/content.py`.
- **Ett län** får en sida när det har minst två lag.
- **En serie** har adressen utan år för den senaste säsongen. När en ny börjar får den förra sitt år, som
  `/serie/ettan-sodra-2026`.
- **Division 2 Norrland** spelas i grupper, så den sidan visar inga platser i serien. Det står i `IN_GROUPS` i
  `backend/groups.py`.

Spelar två lag inte längre i samma serie leder derbyts adress till jämförelsen av dem.

Var lagen finns på kartan kommer från Wikipedia och [GeoNames](https://www.geonames.org), med licensen CC BY 4.0.

## Sköta sajten

Allt innehåll styrs i adminpanelen, på `/admin`. Det som väntar på en människa står i listan *Att göra*. Är den tom
behöver ingen göra någonting.

### Första gången

1. Slå på [databasen](#databasen).
2. Sätt `CRON_SECRET` och `ADMIN_SETUP_CODE` bland [miljövariablerna](#miljövariabler) och publicera.
3. Öppna `/admin/start`, skriv in startkoden och välj ett lösenord. Koden fungerar en gång.

Har ägaren glömt sitt lösenord sätter du en ny `ADMIN_SETUP_CODE`, publicerar och gör om steg 3 med samma e-post. En
redaktör får ett nytt lösenord av ägaren, under *Användare*.

Besökare kan inte skapa konto förrän ägaren öppnar för det, under *Inställningar*. Till dess visar sajten inte
*Logga in*. Stänger ägaren igen kan de som redan har ett konto fortfarande logga in.

### Automationerna

| Automation | Förval | Vad den gör |
| --- | --- | --- |
| Tabeller och skytteliga | 05:30 | Hämtar resultaten och räknar om rankingen. Lägger upp en ny säsong när den börjar och låser den när den är slut. För 2027 saknas en källa |
| Google | 06:10 | Frågar Google om sökningar, besök och vilka sidor som finns med. Säger till om en sida försvinner |
| Nyheter | Varje halvtimme | Samlar artiklar och säger till om en källa har tystnat |
| Notiser till följare | 09:00 | Berättar för den som följer ett lag att det har spelat |
| Inlägg till Instagram och X | Var tionde minut | Planerar inläggen, frågar ägaren och skickar det som är dags |
| Säkerhetskopia | 03:30 | Sparar allt innehåll, utom det som handlar om personer. De sju senaste finns kvar |
| Städning | 04:00 | Tar bort gammalt, så att databasen inte blir full |

Schemat i `vercel.json` anropar `/api/cron/tick` var tionde minut. Då körs det som är dags enligt panelen, där tiderna
ändras. Tabellerna publiceras direkt när siffrorna går ihop. Ser något konstigt ut, till exempel att ett lag är borta,
ligger de gamla kvar och frågan hamnar under *Godkänn*. De tio senaste versionerna av en säsong går att återställa.

### När en ny säsong börjar

Sajten byter säsong av sig själv när det första resultatet har kommit. Varje lag får sitt nummer efter sin första match.
Till dess hänger tröjan utan nummer, och sajten skriver ut när serien börjar. Pilen visar hur laget har rört sig på en
vecka. När säsongen är slut jämför den med året före.

Två veckor efter den sista matchen låses tabellen med sina vikter. Sedan ändrar varken automatiken eller nya vikter den.
Säsongerna 2025 och 2026 är redan låsta.

Allt det här styrs under *Tabeller* i panelen. Där går det att stoppa bytet, visa den förra säsongen igen, skriva in när
serierna börjar och låsa eller låsa upp en säsong. De datum som redan är kända ligger i `backend/data/calendar.json`, med
källor. Det som skrivs in i panelen går före.

### När ett lag byter namn

Varje lag har ett klubb-id som aldrig ändras och som bara syns i panelen. Byter laget namn följer historiken, följarna och
de gamla länkarna med. Äldre tabeller visar namnet som laget hade då, och den som söker på det hittar laget.

Automatiken gissar aldrig. Saknas ett lag i de nya tabellerna, fast det inte åkte ur, hamnar frågan under *Godkänn*. Där
svarar du att laget har bytt namn, gått ihop med ett annat eller spelar någon annanstans. Svaret går att ångra under
*Klara*, eller ändra på lagets sida under *Lag och tröjor*. Där lägger du också in ett namn som börjar gälla nästa säsong.

Skriver en källa ett namn på ett nytt sätt mitt i säsongen känns laget igen på siffrorna. De lagen står under *Källor*.

### Inläggen till Instagram och X

Sju mallar gör inlägg av tabellen, till exempel *Ny etta*, *Går om en rival* och *Veckans tröja*. Panelen visar det som är
planerat, under *Inlägg*. Där går det också att ändra en text eller göra ett eget inlägg.

Från början väntar varje inlägg på ett ja. När *Fråga mig före varje inlägg* är avstängd, under *Automationer*, gäller
valet för varje mall, under *Mallar*. Inget skickas av sig självt så länge en ny tabell väntar på svar.

Sajten skickar aldrig samma inlägg två gånger på egen hand. Går det inte att se om det kom ut frågar panelen först.

Inget skickas förrän ägaren har valt vilka konton inläggen ska gå till. Så här gör du:

1. Gör Instagram-kontot till ett professionellt konto, i Instagrams inställningar.
2. Skapa ett gratis konto hos [Buffer](https://buffer.com/signup) och lägg till Instagram och X där.
3. Gör en [nyckel](https://publish.buffer.com/settings/api) med behörigheterna `account:read`, `posts:read`, `posts:write`
   och `assets:write`.
4. Spara den i Vercel som `BUFFER_API_KEY` och publicera en gång till.
5. Öppna *Källor* i panelen, tryck på *Kontrollera igen* och välj konton. Sajten byter aldrig konto på egen hand.

### Sökningar, besök och sidor i Google

Under *Google* i panelen står vad folk söker på, hur sajten används och vilka av våra sidor som finns i Google. Det
kommer från Search Console och Google Analytics, som är gratis. Panelen sparar sökningarna vecka för vecka, eftersom
Google glömmer dem efter 16 månader.

Så här kopplar du. Panelen visar samma steg, vilka som är klara och vad som är fel om något inte fungerar:

1. Gör ett [servicekonto](https://console.cloud.google.com/iam-admin/serviceaccounts) hos Google och en nyckel till det, i
   formatet JSON.
2. Spara hela filen i Vercel som `GOOGLE_SERVICE_ACCOUNT_JSON` och publicera en gång till.
3. Öppna *Google* i panelen. Där står kontots adress. Lägg till den i Search Console med behörigheten *Begränsad*, och i
   Analytics med rollen *Läsbehörig*.
4. Skriv in egendomens nummer från Analytics i panelen.

Kontot kan bara läsa. På en testadress frågar panelen inte om sidorna, eftersom sökmotorerna inte får visa dem där.

Har besökaren sagt ja till kakor räknas också att den söker efter ett lag, filtrerar tabellen, öppnar ett lag, jämför
två lag, börjar följa ett lag eller delar en sida. Sajten skickar det med `tellGoogle` i `frontend/lib/consent.ts`, och
panelens namn på händelserna är `EVENTS` i `backend/google_numbers.py`. Ett test säger till om de inte stämmer överens.

Google får bara räkna besöken. Sajten säger nej till annonserna, även om de är påslagna i Analytics. En sak går bara att
stänga av där, under *Datainsamling*: *Insamling av data som tillhandahålls av användaren*. Annars får Google en kod av
e-postadressen för den som är inloggad.

### Personuppgifter

Sidan `/personuppgifter` berättar vad som sparas om besökarna, varför och hur länge. Texten ligger i
`frontend/app/personuppgifter.tsx`. Ändra den när sajten börjar spara något nytt, eller när ett nytt företag får se
uppgifterna. Den säger inget om notiserna än, och det måste den göra innan apparna släpps.

### Resultaten i `backend/data/`

En fil per säsong, som sajten utgår från. När en säsong har uppdaterats av automationen gäller databasens version. Så här
hämtas säsongen 2026 igen:

```bash
cd backend
python import_season.py 2026
```

Skriptet skriver ingenting om siffrorna inte går ihop, och det säger nej till säsongerna efter 2026. Hämta inte 2025 igen,
där är några lagnamn rättade för hand. Låset och vikterna står i samma fil och ligger kvar när säsongen hämtas igen.

Sajtens sidor är färdiga redan när de skickas, så att Google kan läsa dem och besökaren slipper vänta. Siffrorna i dem
kommer från `frontend/data/pages.json`, och när sidan har öppnats hämtar den nyare från servern. Skapa om filen när något
i `backend/data/` har ändrats. Ett test säger till om du glömmer det:

```bash
cd backend
python page_data.py
```

## Kom igång med Docker

Du behöver Docker med Compose 2.24 eller senare.

```bash
docker compose up --build
```

Öppna http://localhost:8080. För panelen kopierar du först `backend/.env.example` till `backend/.env` och fyller i
`ADMIN_SETUP_CODE`.

## Kom igång utan Docker

Du behöver Python 3.13, Node 22 och Yarn 1. MongoDB behövs för panelen, automationerna och konton.

Backend, på http://localhost:8001:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn server:app --reload --port 8001
```

Frontend, i ett nytt terminalfönster:

```bash
cd frontend
yarn install
cp .env.example .env
yarn web
```

Öppna http://localhost:8081. Panelen finns på http://localhost:8001/admin.

### På en telefon

Skriv datorns IP-adress i `frontend/.env`, starta backend med `--host 0.0.0.0` och kör `yarn start`, som visar en
QR-kod. Projektet använder Expo SDK 54, men Expo Go i butikerna fungerar bara med den senaste versionen:

- **Android:** installera Expo Go för SDK 54 från https://expo.dev/go.
- **iPhone:** bygg en testversion med profilen `preview`, se [Mobilapparna](#mobilapparna).

## Miljövariabler

Mallar finns i `backend/.env.example` och `frontend/.env.example`. Själva `.env`-filerna ska aldrig in i git.

| Variabel | Var | Beskrivning |
| --- | --- | --- |
| `MONGO_URL` | backend | MongoDB. `MONGODB_URI`, som MongoDB Atlas lägger in på Vercel, går lika bra |
| `DB_NAME` | backend | Databasens namn. Förval: `fotbollsliv` |
| `CRON_SECRET` | backend | Hemlig nyckel för schemat som väcker automationerna. Vercel skickar med den av sig själv. Utan den körs inget |
| `ADMIN_SETUP_CODE` | backend | Engångskod för att skapa ägarens konto. Minst 16 tecken. Kan tas bort när kontot finns |
| `BUFFER_API_KEY` | backend | Nyckel från Buffer, som skickar [inläggen](#inläggen-till-instagram-och-x). Utan den planeras de, men inget skickas |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | backend | Nyckel till ett servicekonto hos Google, hela JSON-filen. Utan den visar panelen inget om [sökningar och besök](#sökningar-besök-och-sidor-i-google) |
| `CORS_ORIGINS` | backend | Webbadresser som får anropa API:et från en annan domän. Förval: alla |
| `SITE_URL` | backend | Sajtens adress, till `sitemap.xml` och `robots.txt`. Behövs inte på Vercel. I `docker-compose.yml` gäller den båda delarna |
| `PORT` | båda Docker-bilderna | Porten. Förval: 8001 för backend, 80 för webben |
| `BACKEND_URL` | webbens Docker-bild | Dit `/api` och `/admin` skickas vidare, utan snedstreck på slutet. Förval: `http://backend:8001` |
| `EXPO_PUBLIC_BACKEND_URL` | frontend | Backendens adress, utan `/api`. Krävs för mobilapparna. Tom på webben när sidan och `/api` delar adress. Byggs in i appen, så den är aldrig hemlig |
| `EXPO_PUBLIC_SITE_URL` | frontend | Sajtens adress, till sökmotorerna och delade länkar. Tom: samma som `EXPO_PUBLIC_BACKEND_URL`. Vercel fyller i den av sig själv |

## Tester

```bash
cd backend
python -m pytest
```

```bash
cd frontend
yarn typecheck
yarn lint
```

Backendtesterna behöver varken internet eller databas. Sätt `TEST_MONGO_URL=mongodb://localhost:27017` för att köra dem
mot en riktig MongoDB.

Kontrollera en installation som är i drift. Testet läser bara, det ändrar ingenting:

```bash
python backend/smoke_test.py https://din-adress.se
```

## Driftsättning

### Vercel

Sajten är ett projekt på Vercel, kopplat till det här repot. `vercel.json` beskriver båda delarna: webben blir statiska
filer och backend blir en funktion i Stockholm.

- **Publicera:** en push till `main` publicerar sajten.
- **Förhandsvisa:** en push till en annan gren ger en egen adress, som bara medlemmar i Vercel-teamet kan öppna.

Sajten ligger på https://fotbollsliv.com. Samma sajt svarar på https://fotbollsliv.vercel.app. Den gamla koden finns
kvar i historiken, till och med `550eb34`.

Adresser som slutar på `.vercel.app` ber sökmotorerna att hålla sig borta, och besöken där räknas inte. På den riktiga
adressen börjar mätningen först när besökaren har sagt ja till kakor. Mät-id:n från Google och Meta, och om frågan ska
ställas alls, väljs under *Inställningar* i panelen.

Ett inlägg i bloggen kan vara nyare än sajtens färdiga sidor. Därför får Facebook, X och andra som visar ett kort för en
delad länk svaret direkt från servern. Reglerna för det står i `vercel.json` och i `frontend/nginx.conf.template`.

Den gamla sajtens adresser, som `/maratontabell` och `/lag/helsingborgs-if-superettan`, skickas vidare till de nya. Reglerna
står i `vercel.json`, och för en egen server i `frontend/nginx.conf.template`.

Kör webbläsartester mot en lokal server. I Claudes molnmiljö går webbläsarens trafik genom en mellanserver, och då tar
Vercels skydd den ibland för en robot och svarar 403 med `x-vercel-mitigated: challenge`. Det beror på testmiljön, inte
på sajten.

### Databasen

På Vercel installerar du [MongoDB Atlas](https://vercel.com/marketplace/mongodbatlas), väljer gratisnivån och kopplar
databasen till projektet. Då läggs `MONGODB_URI` in av sig själv. Publicera sedan en gång till, så börjar den gälla.

Gratisnivån har inga egna säkerhetskopior. Därför sparar en av automationerna en kopia varje natt. Den ligger i samma
databas, så ladda ner en ibland, under *Inställningar* i panelen.

### Domänen

Domänen `fotbollsliv.com` sköts hos GoDaddy. Där pekar två A-poster för `@` på Vercel, med värdena som står under
*Domains* i Vercel-projektet. `www.fotbollsliv.com` följer med genom sin CNAME-post, och Vercel skickar den vidare till
`fotbollsliv.com`. Certifikatet förnyas av sig självt. Rör inte MX- och TXT-posterna, de sköter e-posten.

`fotbollsliv.se` vidarebefordras till `fotbollsliv.com` hos GoDaddy. Lägg inte in den i Vercel.

Byter sajten adress publicerar du en gång till, så att sidorna och delade länkar anger den nya.

### Egen server

Sajten går också att köra på en server med Docker. Klona repot, skapa `backend/.env` från mallen och kör med din egen
adress:

```bash
SITE_URL=https://din-adress.se docker compose up --build -d
```

Lägg en omvänd proxy med HTTPS (till exempel Caddy) framför port 8080. Schemat i `vercel.json` gäller bara på Vercel, så
väck automationerna med en rad i serverns crontab:

```
*/10 * * * * curl -fsS -H "Authorization: Bearer DIN_NYCKEL" https://din-adress.se/api/cron/tick
```

### Mobilapparna

Apparna byggs med [EAS](https://docs.expo.dev/build/introduction/) och kräver ett eget Expo-konto. Kör i `frontend/`:

```bash
npx eas-cli init
```

```bash
npx eas-cli env:create --environment production --name EXPO_PUBLIC_BACKEND_URL --value https://din-adress.se --visibility plaintext
```

```bash
npx eas-cli build --profile production --platform all
```

`init` kopplar appen till ditt konto och skriver ett projekt-id i `app.json`. Utan det fungerar inte push-notiser.
Profilen `preview` ger en testversion att installera direkt på telefonen. Den behöver en egen `EXPO_PUBLIC_BACKEND_URL`,
skapad med `--environment preview`.

För push krävs också [nycklar från Google och Apple](https://docs.expo.dev/push-notifications/push-notifications-setup/),
som du lägger in med `npx eas-cli credentials`.

Högst 5 000 telefoner kan anmälas till notiserna, så att ingen kan fylla databasen. Panelen säger till när det börjar bli
fullt. Gränsen heter `MAX_PHONES` i `backend/notifications.py`.

## Kvar hos Emergent

Koden, tabellerna, driften och domänen är fria från Emergent. Kvar där finns bara de gamla blogginläggen, kontona och
annonserna, i databasen. Hämta det du vill behålla innan du stänger appen.
