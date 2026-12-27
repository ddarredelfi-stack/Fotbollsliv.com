# Fotbollsliv App

## Original Problem Statement
Build a mobile application for Swedish football statistics, mirroring fotbollsliv.com.

## Architecture
- **Frontend**: React Native (Expo) with expo-router, TypeScript, React Context API
- **Backend**: FastAPI (Python) with its own data in `backend/data/`: seasons from Swedish Wikipedia, blog and ads
- **News**: RSS from Fotbolldirekt, Bollsvenskan and SVT
- **Database**: MongoDB (accounts, sessions, push tokens, team snapshots)
- **Notifications**: Expo Push Notifications + local notifications

## Implemented Features

### Core
- Home, Marathon Table, Top Scorers, News, Team Details, Compare Teams
- Blog, About Us, Contact, Search, Ads
- Dynamic stats from all teams (no hardcoded values)
- Allsvenskan, Superettan, Division 1 and Division 2 for the seasons 2025 and 2026

### Auth & User Features
- Login/Register, Follow/Unfollow Team, Auth-aware UI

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

## Known Data Limitations
- Division 3 and below are missing. Svenska Fotbollförbundet requires an agreement for its data.
- Only the leading scorers of each league, without their number of matches. None for Division 2.

## Backlog
- P1: Division 3 and below, when there is a source that we may use
- P1: Reset a forgotten password
- P2: Import results and send push notifications every night during the season
- P2: Notification settings granularity
