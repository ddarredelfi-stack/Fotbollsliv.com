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
- Auth context (AuthContext) with token persistence via AsyncStorage
- Profile page showing user info and followed teams count
- "Follow/Unfollow Team" button on team detail pages
- Login prompt for non-authenticated users on team pages
- Auth-aware "Mer" (More) tab showing user profile or login button
- Logout functionality

### Data Freshness (Complete - Feb 2026)
- Pull-to-refresh on Home, Tabell, and Skytteliga screens
- Server-side caching with configurable TTL per endpoint

### Data Accuracy Fix (Complete - Mar 2026)
- All stats (Flest mål, Bäst försvar, Bäst målskillnad) computed from ALL 690 teams via /api/stats
- Dynamic overall stats (total goals, matches, divisions) - no more hardcoded values
- Dynamic division counts in "Lag per division" section
- Enhanced /api/stats endpoint returns top team, most goals, best defense, best goal diff, best win pct, division counts

### Analytics (Complete - Feb 2026)
- Google Analytics 4 integrated with Measurement ID G-YF6Y4F8S4R

## Prioritized Backlog

### P1 - Pending User Decision
- Skytteliga count: website shows 395 (5 divisions), app shows 994 (6 divisions). Awaiting user decision on whether to filter Division 4.

### P2 - Future
- Notification settings from API (user profile page)
- Backend caching strategy review (consider Redis for production)

## Key Files
- `backend/server.py` - All API proxy logic, caching, auth endpoints, stats endpoint
- `frontend/lib/auth.tsx` - AuthContext provider
- `frontend/lib/config.ts` - Platform-aware API URL
- `frontend/app/(tabs)/index.tsx` - Home with dynamic stats from /api/stats
- `frontend/app/(tabs)/tabell.tsx` - Marathon table with search & pull-to-refresh
- `frontend/app/(tabs)/skytteliga.tsx` - Top scorers with pull-to-refresh
- `frontend/app/(tabs)/mer.tsx` - Auth-aware menu
- `frontend/app/team.tsx` - Team detail with follow button
- `frontend/app/login.tsx` - Login/Register page
- `frontend/app/+html.tsx` - HTML template with GA4

## Testing
- Backend: 18/18 API tests passing
- Frontend: All pages verified with screenshots
- Test report: /app/test_reports/iteration_1.json
