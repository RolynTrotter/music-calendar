"""
MyMusicStaff client.

Supports two modes (configured via .env):
  1. iCal feed  – set MMS_ICAL_URL to the feed URL from MMS calendar settings.
                  Simplest option; no REST API needed.
  2. REST API   – uses MY_MUSIC_STAFF_API key against the v2 REST API.
                  Enables faster / more precise syncing.

The public iCal URL for a teacher's calendar is found in MyMusicStaff under:
  Calendar → (gear icon) → Sync Calendar → copy the iCal link
"""

import logging
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import requests
from icalendar import Calendar

import config

logger = logging.getLogger(__name__)

_SESSION = requests.Session()
_SESSION.headers.update({
    "Authorization": f"Bearer {config.MMS_API_KEY}",
    "Accept": "application/json",
    "Content-Type": "application/json",
})


# ── iCal approach ─────────────────────────────────────────────────────────────

def _to_aware_dt(value) -> datetime:
    """Coerce a date or naive datetime to a UTC-aware datetime."""
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
    # plain date object → midnight UTC
    return datetime(value.year, value.month, value.day, tzinfo=timezone.utc)


def _get_lessons_ical(start: datetime, end: datetime) -> list[dict]:
    resp = _SESSION.get(config.MMS_ICAL_URL, timeout=30)
    resp.raise_for_status()

    cal = Calendar.from_ical(resp.content)
    lessons = []

    for component in cal.walk():
        if component.name != "VEVENT":
            continue

        evt_start = _to_aware_dt(component.get("dtstart").dt)
        evt_end_raw = component.get("dtend")
        evt_end = _to_aware_dt(evt_end_raw.dt) if evt_end_raw else evt_start

        if not (start <= evt_start <= end):
            continue

        uid = str(component.get("uid", ""))
        summary = str(component.get("summary", "Lesson"))
        description = str(component.get("description", ""))
        location = str(component.get("location", ""))

        lessons.append({
            "id": uid,
            "title": f"{config.EVENT_PREFIX}{summary}".strip(),
            "start": evt_start,
            "end": evt_end,
            "description": description,
            "location": location,
        })

    return lessons


# ── REST API approach ──────────────────────────────────────────────────────────

def _normalise_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        logger.warning("Could not parse datetime: %s", value)
        return None


def _get_lessons_api(start: datetime, end: datetime) -> list[dict]:
    params = {
        "startDate": start.strftime("%Y-%m-%d"),
        "endDate": end.strftime("%Y-%m-%d"),
    }

    # MMS may paginate; follow until exhausted.
    lessons: list[dict] = []
    url = f"{config.MMS_BASE_URL}/lessons"

    while url:
        resp = _SESSION.get(url, params=params, timeout=30)
        if resp.status_code == 401:
            raise RuntimeError(
                "MyMusicStaff API returned 401 Unauthorized. "
                "Check MY_MUSIC_STAFF_API in your .env."
            )
        resp.raise_for_status()

        body = resp.json()
        # Handle both {"data": [...]} envelope and plain list responses.
        items = body.get("data", body) if isinstance(body, dict) else body

        for item in items:
            evt_start = _normalise_dt(
                item.get("startDateTime") or item.get("startTime") or item.get("start")
            )
            evt_end = _normalise_dt(
                item.get("endDateTime") or item.get("endTime") or item.get("end")
            )
            if not evt_start:
                continue

            # Flatten student names from however MMS returns them.
            raw_students = item.get("students", [])
            if isinstance(raw_students, list):
                student_names = ", ".join(
                    s.get("name") or s.get("fullName") or s.get("firstName", "")
                    for s in raw_students
                    if isinstance(s, dict)
                )
            else:
                student_names = str(raw_students)

            title = (
                item.get("title")
                or item.get("name")
                or (f"Lesson – {student_names}" if student_names else "Lesson")
            )

            description_parts = []
            if student_names:
                description_parts.append(f"Students: {student_names}")
            if item.get("notes"):
                description_parts.append(item["notes"])
            if item.get("description"):
                description_parts.append(item["description"])

            lesson_id = str(
                item.get("id") or item.get("eventId") or item.get("lessonId") or ""
            )

            lessons.append({
                "id": lesson_id,
                "title": f"{config.EVENT_PREFIX}{title}".strip(),
                "start": evt_start,
                "end": evt_end or evt_start,
                "description": "\n".join(description_parts),
                "location": item.get("location") or item.get("studio") or "",
            })

        # Move to next page if present.
        url = body.get("next") or body.get("nextPage") if isinstance(body, dict) else None
        params = {}  # pagination URL already has params baked in

    return lessons


# ── Public interface ───────────────────────────────────────────────────────────

def get_lessons(start: datetime, end: datetime) -> list[dict]:
    """Return MMS lessons in [start, end], normalised to dicts."""
    if config.MMS_ICAL_URL:
        logger.debug("Fetching lessons via iCal feed")
        return _get_lessons_ical(start, end)
    logger.debug("Fetching lessons via REST API")
    return _get_lessons_api(start, end)
