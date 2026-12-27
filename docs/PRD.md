# Fotbollsliv App

## Original Problem Statement
Build a mobile application for Swedish football statistics, mirroring fotbollsliv.com.

## Architecture
- **Frontend**: React Native (Expo) with expo-router, TypeScript, React Context API
- **Backend**: FastAPI (Python). The seasons in `backend/data/` come from Swedish Wikipedia
- **News**: RSS from Fotbolldirekt, Bollsvenskan and SVT
- **Database**: MongoDB (what the automations and the admin panel have changed, accounts, push tokens)
- **Automations**: results, news, notifications and cleaning, started by a schedule on Vercel
- **Admin panel**: `/admin`, in Swedish, for the owner and editors
- **Notifications**: Expo Push Notifications + local notifications

## Implemented Features

### Core
- Home, Marathon Table, Top Scorers, News, Team Details, Compare Teams
- Blog, About Us, Contact, Search, Ads
- Dynamic stats from all teams (no hardcoded values)
- Allsvenskan, Superettan, Division 1 and Division 2 for the seasons 2025 and 2026

### Auth & User Features
- Login/Register, Follow/Unfollow Team, Auth-aware UI
- New accounts are closed until the owner opens for them in the admin panel

### Admin Panel and Automations (Dec 2026)
- One list with everything that waits for a person, also shown as numbers in the menu
- Approvals: results that look wrong wait for a yes, and the old ones stay on the site
- Every automation has a switch, a schedule, a history and a button to run it now. An emergency stop for all of them
- Results with the ten latest versions, team names and counties, news sources, blog, ads, division weights
- Two roles, a log of all changes, and a backup to download

### Push Notifications (Mar 2026)
- Backend: /api/notifications/register, update-teams, check-updates. An automation sends them every day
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
- P2: Notification settings granularity
