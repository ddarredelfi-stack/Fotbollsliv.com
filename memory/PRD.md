# Skytteliga Stats - PRD

## Projektöversikt
En mobilapplikation för svensk fotbollsstatistik som speglar innehållet och strukturen från www.fotbollsliv.com. Appen visar Super-Maratontabell, Skytteliga, Nyheter och mer.

## Teknikstack
- **Frontend**: React Native / Expo (expo-router), TypeScript, @tanstack/react-query, axios
- **Backend**: FastAPI (Python), statisk data (ingen databas krävs för statistik)
- **Databas**: MongoDB (för användarhantering)

## Arkitektur
```
/app
├── backend/
│   ├── server.py          # FastAPI med all data & endpoints
│   └── requirements.txt
└── frontend/
    ├── app/
    │   ├── (tabs)/          # Flikbaserad navigering
    │   │   ├── _layout.tsx  # Tab-navigator
    │   │   ├── index.tsx    # Hem-skärm
    │   │   ├── tabell.tsx   # Maratontabell
    │   │   ├── skytteliga.tsx # Skytteligan
    │   │   ├── nyheter.tsx  # Nyheter
    │   │   └── mer.tsx      # Mer-meny
    │   ├── jamfor.tsx       # Jämför lag-sida
    │   └── _layout.tsx      # Root layout
    └── package.json
```

## API-endpoints
- `GET /api/` - API info
- `GET /api/marathon-table?season=&page=&per_page=&division=` - Maratontabell
- `GET /api/top-scorers?season=&division=` - Skytteligan
- `GET /api/ads` - Annonser
- `GET /api/seasons` - Tillgängliga säsonger
- `GET /api/stats?season=` - Övergripande statistik
- `GET /api/teams-list?season=` - Lista över lagnamn
- `GET /api/compare-teams?team1=&team2=&season=` - Jämför lag
- `POST /api/auth/login` - Inloggning
- `POST /api/auth/register` - Registrering

## Implementerat (Klart)
- [x] 5-flikars navigation (Hem, Tabell, Skytteliga, Nyheter, Mer)
- [x] Hemsida med hero-sektion, statistikkort, Topp 10-tabell
- [x] Maratontabell med divisionsfilter och sidnavigering
- [x] Skytteligan med divisionsfilter
- [x] Nyhetssida med källfilter
- [x] Mer-sida med menylänkar
- [x] Säsongsväljare (2020-2026) på alla relevanta skärmar
- [x] 2026 säsongsdata (ej startad, 0 matcher)
- [x] Annonsbanner (Vampli) på hemsidan
- [x] Jämför lag-funktion med sökbar lagväljare och statistikjämförelse
- [x] Backend API med statisk data för 2025 & 2026

## Backlog (P1)
- [ ] Blogg- och Kontakt-sidor (nu externa länkar)
- [ ] Användarautentisering i frontend (backend finns)
- [ ] Fler lag i datasetet (nu ~79 av 400 utlovade)

## Backlog (P2)
- [ ] Nyhets-API istället för hårdkodad data
- [ ] Refaktorering av backend (separera routes/data)
- [ ] Scrollning-buggar i web preview

## Backlog (P3)
- [ ] Fler annonser/annonspositioner
- [ ] Delningsfunktion för statistik
- [ ] Push-notifikationer för matchresultat
