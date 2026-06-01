# music-calendar

Syncs piano lessons from **MyMusicStaff** into **Google Calendar** every 15 minutes.  
Because his Samsung Galaxy already has a Google account linked, Samsung Calendar picks up
the changes automatically — no app needed on his phone.

```
MyMusicStaff ──(API/iCal)──► sync service ──(Google Calendar API)──► Google Calendar
                                                                              │
                                                                    Samsung Calendar
                                                                    (auto-syncs via
                                                                     linked account)
```

---

## Quick start

### 1 — Clone & install

```bash
git clone https://github.com/rolyntrotter/music-calendar
cd music-calendar
pip install -r requirements.txt
```

### 2 — Copy and fill in `.env`

```bash
cp .env.example .env
```

Edit `.env`:

| Variable | Where to find it |
|---|---|
| `MY_MUSIC_STAFF_API` | MyMusicStaff → Account → API Keys |
| `MMS_ICAL_URL` | MyMusicStaff → Calendar → ⚙ → Sync Calendar → copy the iCal link *(optional but recommended — more reliable than REST API)* |
| `GOOGLE_CALENDAR_ID` | `primary` for his main calendar, or a specific calendar's address |
| `GOOGLE_CREDENTIALS_FILE` | Path to your Google credentials JSON (see step 3) |

### 3 — Set up Google Calendar access

#### Option A — Service account (best for unattended servers / Railway)

1. Go to [console.cloud.google.com](https://console.cloud.google.com) → create or select a project.
2. Enable the **Google Calendar API**.
3. IAM & Admin → Service Accounts → Create service account → download the JSON key.
4. Save the key as `credentials.json` in this folder.
5. Open Google Calendar on the web → find the target calendar → Settings → Share with specific people → add the service account's email (ends in `@...iam.gserviceaccount.com`) with **"Make changes to events"** permission.

#### Option B — OAuth (easiest for running on your own machine)

1. Go to [console.cloud.google.com](https://console.cloud.google.com) → create a project.
2. Enable the **Google Calendar API**.
3. APIs & Services → Credentials → Create Credentials → **OAuth client ID** → Desktop app → download JSON → save as `credentials.json`.
4. Run the one-time auth setup:
   ```bash
   python setup_google_auth.py
   ```
   A browser window will open; sign in with the Google account linked to his Samsung phone.  
   This saves `token.json`; subsequent runs use it automatically.

### 4 — Run

```bash
python main.py
```

Logs show each sync result.  The service polls every 15 minutes by default.

---

## Getting the MMS iCal URL (recommended)

Using the iCal feed is simpler and more reliable than the REST API for read-only sync.

1. Log into MyMusicStaff.
2. Open **Calendar**.
3. Click the ⚙ (gear) icon → **Sync Calendar**.
4. Copy the **iCal link** shown there.
5. Paste it as `MMS_ICAL_URL` in `.env`.

When `MMS_ICAL_URL` is set, the service fetches the iCal feed instead of the REST API.

---

## Deploy to Railway (free — no server needed)

Railway's free tier is plenty for a background worker that runs every 15 minutes.

1. Push this repo to GitHub (it's already there at `rolyntrotter/music-calendar`).
2. Go to [railway.app](https://railway.app) → New Project → Deploy from GitHub repo.
3. Add environment variables (everything from your `.env`) in Railway's dashboard under **Variables**.
4. For `credentials.json` / `token.json`: Railway doesn't support file uploads directly.
   - **Service account**: paste the entire JSON content into a variable called `GOOGLE_CREDENTIALS_JSON` — see note below.
   - **OAuth token**: run `setup_google_auth.py` locally first, then paste `token.json` content into `GOOGLE_TOKEN_JSON`.
5. Deploy — Railway will run `python main.py` as a persistent worker.

> **Credentials as environment variables**: If you store credentials as JSON strings in Railway
> variables, add a startup shim — see the `railway_credentials_shim.py` note in the repo or
> simply use a service account and store the JSON file in a Railway volume.

---

## Environment variables reference

| Variable | Default | Description |
|---|---|---|
| `MY_MUSIC_STAFF_API` | *(required)* | MMS API key |
| `MMS_ICAL_URL` | *(empty)* | iCal feed URL from MMS; if set, skips REST API |
| `MMS_BASE_URL` | `https://app.mymusicstaff.com/api/v2` | REST API base (change if MMS updates their URL) |
| `GOOGLE_CALENDAR_ID` | `primary` | Target Google Calendar |
| `GOOGLE_CREDENTIALS_FILE` | `credentials.json` | Path to Google credentials |
| `GOOGLE_TOKEN_FILE` | `token.json` | OAuth token cache (auto-created) |
| `SYNC_INTERVAL_MINUTES` | `15` | How often to poll |
| `SYNC_WINDOW_DAYS` | `90` | How many days ahead to sync |
| `EVENT_PREFIX` | *(empty)* | Optional prefix for event titles, e.g. `🎹 ` |

---

## How it works

Each sync run:
1. Fetches all MMS lessons in a window (yesterday → 90 days ahead).
2. Fetches all Google Calendar events **created by this service** (tagged with a private metadata field so it never touches manually-created events).
3. Creates, updates, or deletes events to match MMS.
4. Samsung Calendar syncs with Google automatically via his linked account.

Lessons cancelled or removed in MMS are deleted from Google Calendar on the next poll.
