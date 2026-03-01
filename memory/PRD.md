# Skytteliga Stats - PRD

## Projektöversikt
Mobilapp för svensk fotbollsstatistik baserad på data från www.fotbollsliv.com. Visar Super-Maratontabell, Skytteliga, Nyheter, Blogg och mer med riktiga data.

## Teknikstack
- **Frontend**: React Native / Expo (expo-router), TypeScript, @tanstack/react-query, axios
- **Backend**: FastAPI (Python) — proxar data från fotbollsliv.com API
- **Databas**: MongoDB (för användarhantering)
- **Datakälla**: www.fotbollsliv.com/api (verklig data, 400+ lag)

## Arkitektur
```
/app
├── backend/
│   ├── server.py          # FastAPI proxy till fotbollsliv.com + auth
│   └── requirements.txt
└── frontend/
    ├── app/
    │   ├── (tabs)/          # Flikbaserad navigering
    │   │   ├── index.tsx    # Hem (hero, stats, top10, annonser)
    │   │   ├── tabell.tsx   # Maratontabell (pagination, division-filter)
    │   │   ├── skytteliga.tsx # Skytteligan
    │   │   ├── nyheter.tsx  # Nyheter (live från sportmedier)
    │   │   └── mer.tsx      # Mer-meny
    │   ├── jamfor.tsx       # Jämför lag
    │   ├── blogg.tsx        # Blogg (från API)
    │   ├── kontakt.tsx      # Kontakt & FAQ
    │   └── login.tsx        # Login/Registrera
    └── package.json
```

## API-endpoints (proxy till fotbollsliv.com)
- `GET /api/marathon-table?season=&page=&per_page=&division=`
- `GET /api/top-scorers?season=&division=`
- `GET /api/ads` - Riktiga annonser (Vampli, Kvittad)
- `GET /api/seasons` - [2026, 2025]
- `GET /api/divisions?season=`
- `GET /api/news` - Live-nyheter (Fotbolldirekt, Bollsvenskan, SVT)
- `GET /api/blog` - Blogginlägg
- `GET /api/stats?season=` - Aggregerad statistik

## Egna endpoints
- `GET /api/teams-list?season=` - Lagnamn (för jämförelse)
- `GET /api/compare-teams?team1=&team2=&season=` - Jämför lag
- `POST /api/auth/login` - Inloggning (MongoDB)
- `POST /api/auth/register` - Registrering (MongoDB)

## Implementerat ✅
- [x] 5-flikars navigering (Hem, Tabell, Skytteliga, Nyheter, Mer)
- [x] **Verklig data** från fotbollsliv.com (400 lag 2025, 656 lag 2026)
- [x] Maratontabell med division-filter och pagination
- [x] Skytteligan med riktiga spelare (August Priske Flyger #1)
- [x] Live-nyheter från Fotbolldirekt, Bollsvenskan, SVT Fotboll
- [x] Riktiga annonser (Vampli, Kvittad)
- [x] Säsongsväljare (2025, 2026)
- [x] Jämför lag-funktion
- [x] Blogg (från API)
- [x] Kontakt-sida med FAQ
- [x] Login/Registrera med MongoDB

## Backlog (P2)
- [ ] Persistent autentisering (spara state)
- [ ] Följ lag-funktion (favoriter)
- [ ] Sökfunktion i tabellen
- [ ] Delningsfunktion

## Backlog (P3)
- [ ] Push-notifikationer
- [ ] Caching av API-svar
- [ ] Offline-stöd
