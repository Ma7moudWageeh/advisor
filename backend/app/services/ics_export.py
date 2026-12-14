"""AdVisor Backend — RFC-5545 Compliant iCalendar (.ics) Exporter.

Generates standard iCalendar files for importing into Google Calendar, Apple Calendar, or Outlook.
Reference: docs/04_system_architecture_and_specs.md §3.3.
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List


class IcsExporter:
    """Generates RFC-5545 VCALENDAR payloads for publishing schedules."""

    @classmethod
    def export(
        cls,
        schedule_id: str,
        platform: str,
        timezone_name: str,
        slots: List[Dict[str, Any]],
    ) -> str:
        """Converts schedule slots into an RFC-5545 compliant .ics string."""
        now_str = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//AdVisor//Content Scheduler 1.0//EN",
            "CALSCALE:GREGORIAN",
            "METHOD:PUBLISH",
            f"X-WR-CALNAME:AdVisor - {platform.title()} Publishing Schedule",
            f"X-WR-TIMEZONE:{timezone_name}",
        ]

        for slot in slots:
            slot_id = slot.get("slot_id", "slot")
            fmt = slot.get("format", "post").title()
            score = slot.get("predicted_score", 0.0)
            local_time = slot.get("scheduled_at_local", "")
            utc_str = slot.get("scheduled_at_utc", "")

            # Parse UTC string into datetime
            try:
                # Expecting format YYYY-MM-DDTHH:MM:SSZ or ISO
                clean_utc = utc_str.replace("Z", "+00:00")
                dt_utc = datetime.fromisoformat(clean_utc)
            except Exception:
                dt_utc = datetime.now(timezone.utc)

            dt_start = dt_utc.strftime("%Y%m%dT%H%M%SZ")
            dt_end = (dt_utc + timedelta(minutes=30)).strftime("%Y%m%dT%H%M%SZ")

            blueprint_id = slot.get("blueprint_id")
            bp_note = f"\\nLinked Blueprint: {blueprint_id}" if blueprint_id else ""

            summary = f"[{platform.title()} {fmt}] Publish Post"
            desc = (
                f"AdVisor Scheduled Slot\\n"
                f"Platform: {platform.title()}\\n"
                f"Format: {fmt}\\n"
                f"Predicted Score: {score:.2f}\\n"
                f"Local Time: {local_time}"
                f"{bp_note}"
            )

            lines.extend([
                "BEGIN:VEVENT",
                f"UID:{slot_id}@advisor.ai",
                f"DTSTAMP:{now_str}",
                f"DTSTART:{dt_start}",
                f"DTEND:{dt_end}",
                f"SUMMARY:{summary}",
                f"DESCRIPTION:{desc}",
                "STATUS:CONFIRMED",
                "END:VEVENT",
            ])

        lines.append("END:VCALENDAR")
        return "\r\n".join(lines) + "\r\n"
