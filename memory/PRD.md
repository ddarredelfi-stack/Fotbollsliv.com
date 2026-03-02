# Skytteliga Stats - Fotbollsliv.com App

## Original Problem Statement
Build a mobile application for Swedish football statistics, "Skytteliga Stats", that mirrors the content and functionality of www.fotbollsliv.com.

## Architecture
- **Frontend**: React Native (Expo) with expo-router, TypeScript, React Context API
- **Backend**: FastAPI (Python) acting as caching proxy for fotbollsliv.com API
- **Data Source**: Live API proxy from www.fotbollsliv.com
- **Auth**: Proxied to fotbollsliv.com backend

## App Store Configuration (Complete - Mar 2026)
- App name: **Fotbollsliv**
- Bundle ID: **com.fotbollsliv.app** (iOS & Android)
- Custom app icon & splash screen generated (navy #0F172A + gold #FECC00)
- EAS build profiles: development, preview, production
- `app.json` and `eas.json` configured

### Steps for user to publish:
1. Create account at expo.dev
2. Run `npx eas-cli login`
3. Run `npx eas build --platform all`
4. For iOS: Apple Developer ($99/yr), then `npx eas submit -p ios`
5. For Android: Google Play ($25), then `npx eas submit -p android`
6. Replace placeholder values in eas.json (Apple ID, Team ID, etc.)

## Implemented Features
- Home page with dynamic stats from ALL 690 teams
- Marathon Table with search, pagination, pull-to-refresh
- Top Scorers with search, Division 4 filter, 994 players
- Auth (login/register/follow team) proxied to fotbollsliv.com
- Google Analytics 4 (G-YF6Y4F8S4R)
- News, Blog, Team details, Compare teams, Contact, About Us

## Known API Limitation
Website: 1044 scorers, API: 994. ~50 players exist in website DB but not API.

## Backlog
- P2: Notification settings
- P3: Backend caching review
