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
- Home, Marathon Table, Top Scorers, News, Team Details, Compare Teams, My Teams
- Blog, About Us, Contact, Search, Ads
- Dynamic stats from all teams (no hardcoded values)
- A season to choose, and how many places a team has climbed or dropped in a year
- Allsvenskan, Superettan, Division 1 and Division 2 for the seasons 2025 and 2026

### Look (Dec 2026)
- Every team is a shirt in its own colours, and the number on the back is its place in the table. The colours can be
  changed in the admin panel
- One look for the site and the apps, from a small phone to a large computer
- Accessible: real links, buttons, headings and tables, contrast, and targets that are large enough for a finger

### Search Engines and Sharing (Dec 2026)
- Finished HTML for every page and team, with a title, a description and a picture of its own
- /lag/<team>, sitemap.xml, robots.txt, schema.org, and redirects from the addresses of the old site
- Google Analytics only after a yes in the box about cookies. The visitor can change it at the end of every page

### Auth & User Features
- Login/Register, Follow/Unfollow Team, Auth-aware UI
- Teams can be followed without an account. They are saved on the device and follow along to the account at login
- New accounts are closed until the owner opens for them in the admin panel

### Admin Panel and Automations (Dec 2026)
- One list with everything that waits for a person, also shown as numbers in the menu
- Approvals: results that look wrong wait for a yes, and the old ones stay on the site
- Every automation has a switch, a schedule, a history and a button to run it now. An emergency stop for all of them
- Results with the ten latest versions, team names, counties and colours, news sources, blog, ads, division weights
- Two roles, a log of all changes, and a backup to download

### Push Notifications (Mar 2026)
- Backend: /api/notifications/register, update-teams, check-updates. An automation sends them every day
- Frontend: NotificationProvider context, toggle in the tab Mitt lag
- Detects stat changes (= matches played) via MongoDB snapshots
- Expo Push API for native iOS/Android delivery
- Web: push is not supported (Expo limitation), so the site has a button to see what is new instead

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
