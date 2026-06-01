"""Core sync logic: reconcile MMS lessons with Google Calendar events."""

import logging
from datetime import datetime, timedelta, timezone

import config
import gcal_client
import mms_client

logger = logging.getLogger(__name__)


def run_sync() -> None:
    """
    Fetch all MMS lessons in the sync window and mirror them to Google Calendar.

    Strategy:
      • Create events that exist in MMS but not in Google Calendar.
      • Update events whose fields have changed.
      • Delete events that were created by this service but no longer exist in MMS
        (i.e. the lesson was cancelled or removed).
    """
    now = datetime.now(timezone.utc)
    # Look one day back so late attendance edits / same-day cancellations are caught.
    start = now - timedelta(days=1)
    end = now + timedelta(days=config.SYNC_WINDOW_DAYS)

    logger.info("Syncing %s → %s", start.date(), end.date())

    try:
        service = gcal_client.get_service()
    except Exception as exc:
        logger.error("Could not connect to Google Calendar: %s", exc)
        raise

    try:
        mms_lessons = mms_client.get_lessons(start, end)
    except Exception as exc:
        logger.error("Could not fetch MMS lessons: %s", exc)
        raise

    try:
        existing = gcal_client.get_synced_events(service, start, end)
    except Exception as exc:
        logger.error("Could not read Google Calendar events: %s", exc)
        raise

    logger.info(
        "MMS: %d lessons | Google Calendar: %d synced events",
        len(mms_lessons),
        len(existing),
    )

    mms_ids = {lesson["id"] for lesson in mms_lessons}
    created = updated = deleted = skipped = 0

    # ── create / update ──────────────────────────────────────────────────────
    for lesson in mms_lessons:
        if not lesson["id"]:
            logger.warning("Skipping lesson with no ID: %s", lesson.get("title"))
            skipped += 1
            continue

        if lesson["id"] in existing:
            gcal_event = existing[lesson["id"]]
            if gcal_client.event_changed(lesson, gcal_event):
                try:
                    gcal_client.update_event(service, gcal_event["id"], lesson)
                    updated += 1
                    logger.info("Updated  : %s on %s", lesson["title"], lesson["start"].date())
                except Exception as exc:
                    logger.error("Failed to update %s: %s", lesson["id"], exc)
            else:
                skipped += 1
        else:
            try:
                gcal_client.create_event(service, lesson)
                created += 1
                logger.info("Created  : %s on %s", lesson["title"], lesson["start"].date())
            except Exception as exc:
                logger.error("Failed to create %s: %s", lesson["id"], exc)

    # ── delete orphans ───────────────────────────────────────────────────────
    for mms_id, gcal_event in existing.items():
        if mms_id not in mms_ids:
            try:
                gcal_client.delete_event(service, gcal_event["id"])
                deleted += 1
                logger.info(
                    "Deleted  : %s (MMS ID %s no longer exists)",
                    gcal_event.get("summary"),
                    mms_id,
                )
            except Exception as exc:
                logger.error("Failed to delete %s: %s", gcal_event["id"], exc)

    logger.info(
        "Done — created: %d, updated: %d, deleted: %d, unchanged: %d",
        created,
        updated,
        deleted,
        skipped,
    )
