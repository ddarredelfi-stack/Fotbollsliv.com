# Fotbollsliv

App för svensk herrfotboll: en gemensam super-maratontabell för alla divisioner, skytteliga, nyheter, lagsidor och
lagjämförelse. Samma kod blir webbplats, iPhone-app och Android-app.

## Arkitektur

```
Webb / iPhone / Android  ──>  Backend (FastAPI)  ──>  Datakällan (www.fotbollsliv.com/api)
      frontend/                   backend/       ──>  MongoDB (bara notiser)
                                                 ──>  Expo Push (notiser till telefoner)
```

- **`frontend/`** – Expo (React Native) med TypeScript. Skärmarna ligger i `app/`, där filnamnet är adressen:
  `app/(tabs)/tabell.tsx` är `/tabell`. Gemensam kod ligger i `lib/` och `components/`.
- **`backend/`** – hela API:et ligger i `server.py`. Det hämtar data från datakällan, mellanlagrar den i minnet, räknar
  fram statistik och sköter notiser. När datakällan är nere visas det senast hämtade.
- **Datakällan** – ett separat projekt hos Emergent med egen kod och egen databas, som **inte finns i det här repot**.
  Därifrån kommer lag, resultat, skyttar, nyheter, blogg, annonser och användarkonton. Utan den startar appen, men
  visar "Datakällan svarar inte just nu".

Vad appen ska kunna beskrivs i [docs/PRD.md](docs/PRD.md).

## Kom igång med Docker

Du behöver Docker med Compose 2.24 eller senare.

```bash
docker compose up --build
```

Öppna http://localhost:8080. Vill du köra med påhittad data, till exempel när datakällan är nere:

```bash
docker compose -f docker-compose.yml -f docker-compose.demo.yml up --build
```

## Kom igång utan Docker

Du behöver Python 3.13, Node 22 och Yarn 1. MongoDB behövs bara om du ska arbeta med notiser.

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

Öppna http://localhost:8081.

Påhittad data utan Docker: sätt `UPSTREAM_API_URL=http://localhost:8002/api` i `backend/.env` och starta testkällan i
ett eget terminalfönster:

```bash
cd backend
source .venv/bin/activate
uvicorn --app-dir tests fake_source:app --port 8002
```

### På en telefon

Skriv datorns IP-adress i `frontend/.env`, starta backend med `--host 0.0.0.0` och kör `yarn start`, som visar en
QR-kod. Projektet använder Expo SDK 54, men Expo Go i butikerna fungerar bara med den senaste versionen:

- **Android:** installera Expo Go för SDK 54 från https://expo.dev/go.
- **iPhone:** bygg en testversion med profilen `preview`, se [Mobilapparna](#mobilapparna).

## Miljövariabler

Mallar finns i `backend/.env.example` och `frontend/.env.example`. Själva `.env`-filerna ska aldrig in i git.

| Variabel | Var | Beskrivning |
| --- | --- | --- |
| `UPSTREAM_API_URL` | backend | Datakällans adress. Förval: `https://www.fotbollsliv.com/api` |
| `MONGO_URL` | backend | MongoDB. Utan den är notiser avstängda, allt annat fungerar |
| `DB_NAME` | backend | Databasens namn. Förval: `fotbollsliv` |
| `CRON_SECRET` | backend | Hemlig nyckel för jobbet som skickar push-notiser. Utan den är jobbet avstängt |
| `CORS_ORIGINS` | backend | Webbadresser som får anropa API:et från en annan domän. Förval: alla |
| `PORT` | båda Docker-bilderna | Porten. Förval: 8001 för backend, 80 för webben |
| `BACKEND_URL` | webbens Docker-bild | Dit `/api` skickas vidare, utan snedstreck på slutet. Förval: `http://backend:8001` |
| `EXPO_PUBLIC_BACKEND_URL` | frontend | Backendens adress, utan `/api`. Krävs för mobilapparna. Tom på webben när sidan och `/api` delar adress. Byggs in i appen, så den är aldrig hemlig |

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

Backendtesterna använder den påhittade datakällan och behöver varken internet eller databas. Sätt
`TEST_MONGO_URL=mongodb://localhost:27017` för att köra dem mot en riktig MongoDB.

Kontrollera en installation som är i drift. Testet läser bara, det ändrar ingenting:

```bash
python backend/smoke_test.py https://din-adress.se
```

## Driftsättning

### Webb och backend

På en server med Docker: klona repot, skapa `backend/.env` från mallen, fyll i `CRON_SECRET` och kör

```bash
docker compose up --build -d
```

Lägg en omvänd proxy med HTTPS (till exempel Caddy) framför port 8080.

Delarna går också att lägga hos olika leverantörer:

- **Backend:** bygg `backend/Dockerfile` hos valfri containervärd. MongoDB kan vara en hanterad tjänst som Atlas.
- **Webb:** bygg `frontend/Dockerfile` och sätt `BACKEND_URL`. Eller kör `npx expo export --platform web` med
  `EXPO_PUBLIC_BACKEND_URL` satt och lägg `frontend/dist` hos en värd för statiska filer som öppnar `tabell.html` på
  adressen `/tabell`.

### Domänen

`www.fotbollsliv.com` är i dag datakällans adress. Peka inte om domänen hit förrän datakällan har fått en annan adress
och `UPSTREAM_API_URL` är ändrad, annars anropar appen sig själv. Använd till exempel `app.fotbollsliv.com` så länge.

### Push-notiser

Inget skickas av sig självt. Schemalägg ett anrop om dagen, här med cron klockan 08:00. Datakällan uppdateras på kvällen,
så då är gårdagens matcher med. Den första körningen sparar bara utgångsläget och skickar inget.

```bash
0 8 * * * curl -fsS -X POST -H "X-Cron-Secret: DIN_NYCKEL" https://din-adress.se/api/notifications/send-push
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

## Kvar hos Emergent

Koden i det här repot är fri från Emergent. Två saker utanför repot är det inte:

1. **Datakällan**, alltså koden och databasen bakom `www.fotbollsliv.com/api`.
2. **Domänens DNS**, som pekar på Emergents servrar.
