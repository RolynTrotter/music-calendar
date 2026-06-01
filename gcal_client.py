"""
Google Calendar client.

Authentication supports two modes (auto-detected from credentials.json):
  • Service account  – download a service account JSON key from Google Cloud
                        Console and share the target calendar with the service
                        account email.  Best for unattended server deployments.
  • OAuth 2.0        – download an OAuth "Desktop app" client_secret JSON.
                        First run opens a browser to authorise; subsequent runs
                        use the cached token.json.

All events managed by this service are tagged with
  extendedProperties.private.source = "mms-sync"
so they can be identified and cleaned up later.
"""

import json
import logging
import os
from datetime import datetime

import google.auth
from google.auth.transport.requests import Request
from google.oauth2 import service_account
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

import config

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/calendar"]
_MMS_SOURCE_TAG = "mms-sync"


def _is_service_account(creds_path: str) -> bool:
    try:
        with open(creds_path) as f:
            data = json.load(f)
        return data.get("type") == "service_account"
    except Exception:
        return False


def get_service():
    """Return an authenticated Google Calendar API service object."""
    creds_file = config.GOOGLE_CREDENTIALS_FILE

    if _is_service_account(creds_file):
        creds = service_account.Credentials.from_service_account_file(
            creds_file, scopes=SCOPES
        )
        logger.debug("Using service account credentials")
    else:
        # OAuth 2.0 flow
        creds = None
        if os.path.exists(config.GOOGLE_TOKEN_FILE):
            creds = Credentials.from_authorized_user_file(config.GOOGLE_TOKEN_FILE, SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(creds_file, SCOPES)
                creds = flow.run_local_server(port=0)

            with open(config.GOOGLE_TOKEN_FILE, "w") as f:
                f.write(creds.to_json())

        logger.debug("Using OAuth credentials")

    return build("calendar", "v3", credentials=creds)


# ── Read ───────────────────────────────────────────────────────────────────────

def get_synced_events(service, start: datetime, end: datetime) -> dict[str, dict]:
    """
    Return a dict of {mms_id: gcal_event} for all events in the window
    that were created by this sync service.
    """
    events: dict[str, dict] = {}
    page_token = None

    while True:
        result = (
            service.events()
            .list(
                calendarId=config.GOOGLE_CALENDAR_ID,
                timeMin=start.isoformat(),
                timeMax=end.isoformat(),
                privateExtendedProperty=f"source={_MMS_SOURCE_TAG}",
                singleEvents=True,
                maxResults=2500,
                pageToken=page_token,
            )
            .execute()
        )

        for event in result.get("items", []):
            mms_id = (
                event.get("extendedProperties", {})
                .get("private", {})
                .get("mms_id")
            )
            if mms_id:
                events[mms_id] = event

        page_token = result.get("nextPageToken")
        if not page_token:
            break

    return events


# ── Write ──────────────────────────────────────────────────────────────────────

def _lesson_to_body(lesson: dict) -> dict:
    start = lesson["start"]
    end = lesson["end"]
    return {
        "summary": lesson["title"],
        "description": lesson.get("description", ""),
        "location": lesson.get("location", ""),
        "start": {"dateTime": start.isoformat(), "timeZone": "UTC"},
        "end": {"dateTime": end.isoformat(), "timeZone": "UTC"},
        "extendedProperties": {
            "private": {
                "mms_id": lesson["id"],
                "source": _MMS_SOURCE_TAG,
            }
        },
    }


def create_event(service, lesson: dict) -> dict:
    return (
        service.events()
        .insert(calendarId=config.GOOGLE_CALENDAR_ID, body=_lesson_to_body(lesson))
        .execute()
    )


def update_event(service, gcal_event_id: str, lesson: dict) -> dict:
    return (
        service.events()
        .update(
            calendarId=config.GOOGLE_CALENDAR_ID,
            eventId=gcal_event_id,
            body=_lesson_to_body(lesson),
        )
        .execute()
    )


def delete_event(service, gcal_event_id: str) -> None:
    service.events().delete(
        calendarId=config.GOOGLE_CALENDAR_ID, eventId=gcal_event_id
    ).execute()


# ── Diff helper ────────────────────────────────────────────────────────────────

def event_changed(lesson: dict, gcal_event: dict) -> bool:
    """True if the lesson differs from what's already in Google Calendar."""
    private = gcal_event.get("extendedProperties", {}).get("private", {})
    gcal_start = gcal_event.get("start", {}).get("dateTime", "")
    gcal_end = gcal_event.get("end", {}).get("dateTime", "")

    # Compare ISO strings truncated to seconds (ignore sub-second and tz offset differences)
    def iso_seconds(dt: datetime) -> str:
        return dt.isoformat()[:19]

    return (
        gcal_event.get("summary", "") != lesson["title"]
        or gcal_event.get("description", "") != lesson.get("description", "")
        or gcal_event.get("location", "") != lesson.get("location", "")
        or gcal_start[:19] != iso_seconds(lesson["start"])
        or gcal_end[:19] != iso_seconds(lesson["end"])
    )
