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
- Home page with dynamic stats from /api/stats (no hardcoded values)
- Marathon Table with search, pagination, division/season filters, pull-to-refresh
- Top Scorers (Skytteliga) with search, Division 4 filter, computed stats, pull-to-refresh
- News feed, Team detail pages, Compare Teams, Blog, About Us, Contact
- Real advertisements from API, Google Analytics 4 (G-YF6Y4F8S4R)

### Authentication & User Features (Complete)
- Login/Register proxied to fotbollsliv.com
- Follow/Unfollow Team on team detail pages
- Auth-aware "Mer" tab with profile/logout

### Data Accuracy (Complete - Mar 2026)
- All stats computed from ALL teams (690) and ALL scorers (994)
- Top-scorers uses limit=2000 for full dataset
- Skytteliga shows: Skyttar, Totala mål, Divisioner, Unika lag
- Search in skytteliga ("Sök spelare eller lag...")
- Division 4 added to all filters

## Known API Limitation
Website: 1044 scorers, API: 994. ~50 players with fewer goals exist in website database but not API.

## Prioritized Backlog
- P2: Notification settings
- P3: Backend caching review
