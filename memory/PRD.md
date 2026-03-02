# Fotbollsliv App

## Original Problem Statement
Build a mobile application for Swedish football statistics, mirroring fotbollsliv.com.

## Architecture
- **Frontend**: React Native (Expo) with expo-router, TypeScript, React Context API
- **Backend**: FastAPI (Python) caching proxy for fotbollsliv.com API
- **Database**: MongoDB (push tokens, team snapshots)
- **Auth**: Proxied to fotbollsliv.com
- **Notifications**: Expo Push Notifications + local notifications

## Implemented Features

### Core
- Home, Marathon Table, Top Scorers, News, Team Details, Compare Teams
- Blog, About Us, Contact, Search, Real ads from API
- Dynamic stats from ALL 690 teams (no hardcoded values)
- Division 4 support across all features

### Auth & User Features
- Login/Register (proxied), Follow/Unfollow Team, Auth-aware UI

### Push Notifications (Mar 2026)
- Backend: /api/notifications/register, update-teams, check-updates, send-push
- Frontend: NotificationProvider context, toggle in Mer tab
- Detects stat changes (= matches played) via MongoDB snapshots
- Expo Push API for native iOS/Android delivery
- Web: UI renders but push not supported (Expo limitation)

### App Store Ready (Mar 2026)
- app.json: "Fotbollsliv", bundle ID com.fotbollsliv.app
- eas.json: Build profiles for development, preview, production
- Custom app icon and splash screen (navy + gold branding)
- Google Analytics 4 (G-YF6Y4F8S4R)

## Testing
- Backend: 26/26 tests passed (iteration 2)
- Frontend: 100% - all pages verified
- Reports: /app/test_reports/iteration_1.json, iteration_2.json

## Known API Limitation
Website: 1044 scorers, API: 994. ~50 players in website DB not accessible via API.

## Backlog
- P2: Notification settings granularity
- P3: Backend caching review
