# Skytteliga Stats - Fotbollsliv.com App

## Original Problem Statement
Build a mobile application for Swedish football statistics, "Skytteliga Stats", that mirrors the content and functionality of www.fotbollsliv.com.

## Architecture
- **Frontend**: React Native (Expo) with expo-router, TypeScript, React Context API
- **Backend**: FastAPI (Python) acting as caching proxy for fotbollsliv.com API
- **Data Source**: Live API proxy from www.fotbollsliv.com (no local DB for app data)
- **Auth**: Proxied to fotbollsliv.com backend via session tokens

## What's Been Implemented

### Core Features (Complete)
- Home page with hero section, season selector, team stats, weekly highlights
- Marathon Table with search, pagination, division/season filters, pull-to-refresh
- Top Scorers (Skytteliga) with division/season filters, pull-to-refresh
- News feed from Swedish sports media
- Team detail pages with full stats (clickable from all lists)
- Compare Teams feature
- Blog, About Us, Contact pages
- Real advertisement display from API
- Search functionality in tables

### Authentication & User Features (Complete - Feb 2026)
- Login/Register with proxied auth to fotbollsliv.com
- Auth context with token persistence via AsyncStorage
- "Follow/Unfollow Team" button on team detail pages
- Auth-aware "Mer" tab with profile/logout
- Login prompt for non-authenticated users

### Data Accuracy (Complete - Mar 2026)
- All home page stats dynamic from /api/stats (no hardcoded values)
- Highlights (Flest mål, Bäst försvar, Bäst målskillnad) computed from ALL 690 teams
- Division counts dynamic from API
- Top-scorers fetches ALL players (994 vs previous 500) via limit=2000
- Skytteliga shows 4 stats: Skyttar, Totala mål, Divisioner, Unika lag
- Division 4 added to skytteliga filter

### Other Features
- Pull-to-refresh on Home, Tabell, Skytteliga
- Google Analytics 4 (G-YF6Y4F8S4R)

## Known API Limitation
Website shows 1044 scorers, API returns 994. Difference (50 players) exists in website database but not accessible via API. App accurately reflects API data.

## Prioritized Backlog
- P2: Notification settings
- P3: Backend caching review

## Key Files
- `backend/server.py` - API proxy with stats endpoint
- `frontend/app/(tabs)/index.tsx` - Home with dynamic stats
- `frontend/app/(tabs)/skytteliga.tsx` - Top scorers with Division 4
- `frontend/app/(tabs)/mer.tsx` - Auth-aware menu
- `frontend/app/team.tsx` - Team detail with follow button
- `frontend/lib/auth.tsx` - AuthContext
