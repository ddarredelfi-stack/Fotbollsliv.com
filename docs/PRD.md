# Fotbollsliv App

## Original Problem Statement
Build a mobile application for Swedish football statistics, mirroring fotbollsliv.com.

## Architecture
- **Frontend**: React Native (Expo) with expo-router, TypeScript, React Context API
- **Backend**: FastAPI (Python). The seasons in `backend/data/` come from Swedish Wikipedia. The seasons after 2026 need
  another source, and until there is one the site shows 2026
- **News**: RSS from Fotbolldirekt, Bollsvenskan and SVT
- **Database**: MongoDB (what the automations and the admin panel have changed, accounts, push tokens)
- **Automations**: results, news, notifications, posts and cleaning, started by a schedule on Vercel
- **Instagram and X**: posts that the server writes and draws, sent through Buffer
- **Admin panel**: `/admin`, in Swedish, for the owner and editors
- **Notifications**: Expo Push Notifications + local notifications

## Implemented Features

### Core
- Home, Marathon Table, Top Scorers, News, Team Details, Compare Teams, My Teams
- Blog, About Us, Contact, Search, Ads
- Dynamic stats from all teams (no hardcoded values)
- A season to choose. An arrow shows how many places a team has climbed or dropped in a week, or in a year when the season
  is over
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

### Change of Seasons (Dec 2026)
- The site shows a new season by itself when the first result has come. A team gets its number after its first match, and
  until then its shirt has none
- The panel shows how far the season has come and when each series begins. It can stop the change, or undo it
- A season is locked with its weights two weeks after its last match, so that nothing moves in an old table

### Posts for Instagram and X (Dec 2026)
- Seven templates with the shirts of the teams: a new leader, a team that passes a rival, the climber of the week, the top
  five, the top scorer, the shirt of the week and the best team of a county
- A picture for the feed, for a story and for X, and a text with the numbers of today
- A queue in the admin panel. From the start every post waits for a yes, and each template can be set to go out by itself
- The site never sends the same post twice on its own. When it cannot tell if a post came out, the panel asks

### Google in the Admin Panel (Dec 2026)
- What people search for, how the site is used and which of our pages are in Google, from Search Console and Analytics
- An automation asks Google every morning. The panel tells when a page disappears, and keeps the searches week by week
- Six things are counted for those who have said yes to cookies: a search, a filter, a team, a comparison, a follow and a
  share. Never what somebody has written
- It takes a key for a service account that may only read. The panel shows the steps, and which of them are done

### Personal Data (Dec 2026)
- /personuppgifter tells what is saved, why and for how long, and which company is responsible. It is linked from the end
  of every page and from the box about cookies

### Push Notifications (Mar 2026)
- Backend: /api/notifications/register, update-teams, check-updates. An automation sends them every day
- Frontend: NotificationProvider context, toggle in the tab Mitt lag
- Detects stat changes (= matches played) via a snapshot in MongoDB. The button on the site and in the apps compares with
  what that phone or browser got the last time, which it remembers by itself
- At most 5,000 phones, so that nobody can fill the database. The admin panel warns before it is full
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
