# Skytteliga Stats - PRD

## Projektöversikt
En mobilapplikation för svensk fotbollsstatistik som speglar innehållet och strukturen från www.fotbollsliv.com. Appen visar Super-Maratontabell, Skytteliga, Nyheter och mer.

## Teknikstack
- **Frontend**: React Native / Expo (expo-router), TypeScript, @tanstack/react-query, axios
- **Backend**: FastAPI (Python), statisk genererad data via team_data.py
- **Databas**: MongoDB (för användarhantering/autentisering)

## Arkitektur
```
/app
├── backend/
│   ├── server.py          # FastAPI med endpoints
│   ├── team_data.py       # Datagenerering (~398 lag, 6 divisioner)
│   └── requirements.txt
└── frontend/
    ├── app/
    │   ├── (tabs)/          # Flikbaserad navigering
    │   │   ├── _layout.tsx  # Tab-navigator
    │   │   ├── index.tsx    # Hem-skärm (hero, stats, top10, annonser)
    │   │   ├── tabell.tsx   # Maratontabell (pagination, filter)
    │   │   ├── skytteliga.tsx # Skytteligan (50 spelare)
    │   │   ├── nyheter.tsx  # Nyheter
    │   │   └── mer.tsx      # Mer-meny (navigation hub)
    │   ├── jamfor.tsx       # Jämför lag (sökbar, side-by-side stats)
    │   ├── blogg.tsx        # Blogg (expanderbara artiklar)
    │   ├── kontakt.tsx      # Kontakt (info, FAQ)
    │   ├── login.tsx        # Login/Registrera
    │   └── _layout.tsx      # Root layout
    └── package.json
```

## API-endpoints
- `GET /api/` - API info
- `GET /api/marathon-table?season=&page=&per_page=&division=` - Maratontabell
- `GET /api/top-scorers?season=&division=` - Skytteligan
- `GET /api/ads` - Annonser
- `GET /api/seasons` - Tillgängliga säsonger (2020-2026)
- `GET /api/stats?season=` - Övergripande statistik
- `GET /api/teams-list?season=` - Lista över lagnamn
- `GET /api/compare-teams?team1=&team2=&season=` - Jämför lag
- `POST /api/auth/login` - Inloggning
- `POST /api/auth/register` - Registrering

## Implementerat (Klart) ✅
### P0 (Session 1)
- [x] 5-flikars navigation (Hem, Tabell, Skytteliga, Nyheter, Mer)
- [x] Hemsida med hero-sektion, statistikkort, Topp 10-tabell
- [x] Maratontabell med divisionsfilter och sidnavigering
- [x] Skytteligan med divisionsfilter
- [x] Nyhetssida med källfilter
- [x] Mer-sida med menylänkar
- [x] Säsongsväljare (2020-2026) på alla skärmar
- [x] 2026 säsongsdata
- [x] Annonsbanner (Vampli) på hemsidan
- [x] Jämför lag-funktion med sökbar lagväljare

### P1 (Session 2)
- [x] Utökat dataset: 398 lag (16 Allsvenskan, 16 Superettan, 32 Div 1, 84 Div 2, 144 Div 3, 108 Div 4)
- [x] 50 toppskyttar med viktade mål
- [x] Blogg-sida med 4 expanderbara artiklar
- [x] Kontakt-sida med info, kontaktuppgifter och FAQ
- [x] Login/Registrera-sida med MongoDB-backed autentisering
- [x] Uppdaterad Mer-meny med in-app navigering

## Backlog (P2)
- [ ] Persistent autentisering (spara token/state efter inloggning)
- [ ] Användarprofil-sida
- [ ] Fler bloggartiklar / dynamiskt blogg-API
- [ ] Sökfunktion för lag direkt i tabellen

## Backlog (P3)
- [ ] Fler annonser/annonspositioner
- [ ] Delningsfunktion för statistik/jämförelser
- [ ] Push-notifikationer
- [ ] Nyhets-API istället för hårdkodad data
