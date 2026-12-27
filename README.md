# Fotbollsliv

Sajt och app för svensk herrfotboll: en gemensam super-maratontabell för alla divisioner, skytteliga, nyheter, lagsidor
och lagjämförelse. Samma kod blir webbplats, iPhone-app och Android-app.

## Arkitektur

```
Webb / iPhone / Android  ──>  Backend (FastAPI)  ──>  backend/data/ (tabeller, skytteliga, blogg och annonser)
      frontend/                   backend/       ──>  Fotbolldirekt, Bollsvenskan och SVT (nyheter via RSS)
                                                 ──>  MongoDB (konton och notiser)
                                                 ──>  Expo Push (notiser till telefoner)
```

- **`frontend/`** – Expo (React Native) med TypeScript. Skärmarna ligger i `app/`, där filnamnet är adressen:
  `app/(tabs)/tabell.tsx` är `/tabell`. Gemensam kod ligger i `lib/` och `components/`.
- **`backend/`** – hela API:et ligger i `server.py`. När servern startar läser den filerna i `data/` och räknar fram
  poäng, placeringar och statistik. Utan databas fungerar allt utom konton och notiser.
- **Tabellerna** kommer från svenska Wikipedia och täcker Allsvenskan, Superettan, Ettan (Division 1) och Division 2.
  Skytteligan har de främsta i varje serie. Division 3 och nedåt saknas, eftersom Svenska Fotbollförbundets data
  kräver ett avtal med dem.

Vad appen ska kunna beskrivs i [docs/PRD.md](docs/PRD.md).

## Sköta innehållet

Allt innehåll är filer i `backend/data/`. Kör [testerna](#tester) efter varje ändring, de kontrollerar filerna också. En
ändring syns när den är [publicerad](#driftsättning).

### Resultat och nya säsonger

```bash
cd backend
python import_season.py 2027
```

Skriptet hämtar säsongens tabeller och skytteligor och skriver `data/seasons/2027.json`. Det skriver ingenting om
siffrorna inte går ihop. Titta igenom ändringen i git efteråt.

- Listar skriptet lag utan län (`county`) fyller du i dem i filen. Wikipedia har inte länen för Division 2.
- Är ett gammalt lag stavat på ett nytt sätt, ändra till namnet i den tidigare säsongen. Annars räknas det som ett nytt
  lag. För 2025 är det redan gjort, så hämta inte den säsongen igen.

### Bloggen

Lägg inlägget i `data/blog.json`. Texten är ren text och `\n\n` ger ett nytt stycke. `category` kan utelämnas.

```json
[
  {
    "id": "infor-2027",
    "title": "Inför säsongen 2027",
    "excerpt": "En mening som syns i listan.",
    "content": "Första stycket.\n\nAndra stycket.",
    "category": "Analys",
    "published_at": "2027-03-28"
  }
]
```

### Annonser

Lägg bilden i `frontend/public/annonser/` och annonsen i `data/ads.json`. Båda adresserna ska vara fullständiga. Bildens
adress börjar med `https://fotbollsliv.vercel.app` tills domänen är flyttad.

```json
[
  {
    "id": "annonsor-var-2027",
    "image_url": "https://www.fotbollsliv.com/annonser/annonsor.png",
    "link_url": "https://annonsor.se"
  }
]
```

## Kom igång med Docker

Du behöver Docker med Compose 2.24 eller senare.

```bash
docker compose up --build
```

Öppna http://localhost:8080.

## Kom igång utan Docker

Du behöver Python 3.13, Node 22 och Yarn 1. MongoDB behövs bara om du ska arbeta med konton eller notiser.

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

### På en telefon

Skriv datorns IP-adress i `frontend/.env`, starta backend med `--host 0.0.0.0` och kör `yarn start`, som visar en
QR-kod. Projektet använder Expo SDK 54, men Expo Go i butikerna fungerar bara med den senaste versionen:

- **Android:** installera Expo Go för SDK 54 från https://expo.dev/go.
- **iPhone:** bygg en testversion med profilen `preview`, se [Mobilapparna](#mobilapparna).

## Miljövariabler

Mallar finns i `backend/.env.example` och `frontend/.env.example`. Själva `.env`-filerna ska aldrig in i git.

| Variabel | Var | Beskrivning |
| --- | --- | --- |
| `MONGO_URL` | backend | MongoDB. Utan den är konton och notiser avstängda, allt annat fungerar. `MONGODB_URI`, som MongoDB Atlas lägger in på Vercel, går lika bra |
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

`main` har fortfarande den gamla koden. Den hoppar Vercel över, eftersom `vercel.json` saknas där. Tills grenarna är
sammanslagna publiceras testsajten, https://fotbollsliv.vercel.app, från `claude/overtagande-fran-emergent` som en
driftsättning med målet `production`.

Adresser som slutar på `.vercel.app` ber sökmotorerna att hålla sig borta och räknas inte i Google Analytics.

Kör webbläsartester mot en lokal server. I Claudes molnmiljö går webbläsarens trafik genom en mellanserver, och då tar
Vercels skydd den ibland för en robot och svarar 403 med `x-vercel-mitigated: challenge`. Det beror på testmiljön, inte
på sajten.

### Databasen

Konton och notiser behöver MongoDB. På Vercel installerar du [MongoDB Atlas](https://vercel.com/marketplace/mongodbatlas),
väljer gratisnivån och kopplar databasen till projektet. Då läggs `MONGODB_URI` in av sig själv. Publicera sedan en gång
till, så börjar den gälla.

### Domänen

`www.fotbollsliv.com` pekar fortfarande på den gamla sajten. När domänen ska flyttas lägger du till den i Vercel-projektet
och ändrar A- och CNAME-posterna till värdena som Vercel visar. Rör inte MX- och TXT-posterna, de sköter e-posten.

### Egen server

Sajten går också att köra på en server med Docker. Klona repot, skapa `backend/.env` från mallen och kör

```bash
docker compose up --build -d
```

Lägg en omvänd proxy med HTTPS (till exempel Caddy) framför port 8080.

### Push-notiser

Inget skickas av sig självt. Gör det här anropet när nya resultat är publicerade. Det första anropet sparar bara
utgångsläget och skickar inget.

```bash
curl -fsS -X POST -H "X-Cron-Secret: DIN_NYCKEL" https://din-adress.se/api/notifications/send-push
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

Koden, tabellerna och driften är fria från Emergent. Två saker finns kvar där:

1. **Domänens DNS**, som pekar på Emergents servrar tills domänen flyttas.
2. **Gamla konton, blogginlägg och annonser.** Exportera det du vill behålla innan du stänger kontot där.
