#!/usr/bin/env python3
"""Convert portal crawl and probe events into OCEL 2.0-style telemetry."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def crawl_events_to_ocel(
    events: Iterable[dict[str, Any]],
    *,
    source: str = "aegisarchive",
) -> dict[str, Any]:
    """Map crawl/probe events (including HTTP 431 and login redirects) to OCEL."""
    ocel_events: list[dict[str, Any]] = []
    objects: dict[str, dict[str, Any]] = {}
    event_types: set[str] = set()
    summary = {"total": 0, "http_431": 0, "auth_handoff_required": 0, "failed": 0}

    for idx, raw in enumerate(events, start=1):
        kind = str(raw.get("event") or raw.get("kind") or "unknown")
        url = str(raw.get("url") or "")
        status = raw.get("status")
        elapsed_ms = raw.get("elapsed_ms")
        event_types.add(kind)
        summary["total"] += 1
        if status == 431:
            summary["http_431"] += 1
        if kind == "auth_handoff_required":
            summary["auth_handoff_required"] += 1
        if kind == "failed":
            summary["failed"] += 1

        relationships: list[dict[str, str]] = []
        if url:
            obj_id = f"url:{url}"
            if obj_id not in objects:
                objects[obj_id] = {
                    "id": obj_id,
                    "type": "portal_resource",
                    "attributes": [{"name": "url", "value": url}],
                }
            relationships.append({"objectId": obj_id, "qualifier": "target"})

        attrs: list[dict[str, Any]] = [{"name": "source", "value": source}]
        if status is not None:
            attrs.append({"name": "http_status", "value": int(status)})
        if elapsed_ms is not None:
            attrs.append({"name": "elapsed_ms", "value": int(elapsed_ms)})
        if raw.get("reason"):
            attrs.append({"name": "reason", "value": str(raw["reason"])})

        ocel_events.append(
            {
                "id": f"evt:{idx}",
                "type": kind,
                "time": str(raw.get("timestamp") or raw.get("time") or ""),
                "attributes": attrs,
                "relationships": relationships,
            }
        )

    return {
        "ocel_version": "2.0",
        "source": source,
        "summary": summary,
        "objectTypes": [{"name": "portal_resource", "attributes": [{"name": "url", "type": "string"}]}],
        "eventTypes": [{"name": name, "attributes": []} for name in sorted(event_types)],
        "objects": list(objects.values()),
        "events": ocel_events,
    }
