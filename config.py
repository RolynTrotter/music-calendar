import os
from dotenv import load_dotenv

load_dotenv()

MMS_API_KEY: str = os.environ["MY_MUSIC_STAFF_API"]
MMS_BASE_URL: str = os.getenv("MMS_BASE_URL", "https://app.mymusicstaff.com/api/v2")
MMS_ICAL_URL: str = os.getenv("MMS_ICAL_URL", "")

GOOGLE_CALENDAR_ID: str = os.getenv("GOOGLE_CALENDAR_ID", "primary")
GOOGLE_CREDENTIALS_FILE: str = os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials.json")
GOOGLE_TOKEN_FILE: str = os.getenv("GOOGLE_TOKEN_FILE", "token.json")

SYNC_INTERVAL_MINUTES: int = int(os.getenv("SYNC_INTERVAL_MINUTES", "15"))
SYNC_WINDOW_DAYS: int = int(os.getenv("SYNC_WINDOW_DAYS", "90"))
EVENT_PREFIX: str = os.getenv("EVENT_PREFIX", "")
