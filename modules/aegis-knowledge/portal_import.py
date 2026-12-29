#!/usr/bin/env python3
"""Versioned portal graph snapshot importer for Aegis Knowledge."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def build_portal_snapshot(
    graph_records: dict[str, Any],
    *,
    snapshot_id: str,
    previous_snapshot: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Wrap portal graph nodes/edges into a versioned, checksummed tranche."""
    nodes = list(graph_records.get("nodes") or [])
    edges = list(graph_records.get("edges") or [])
    canonical = json.dumps({"nodes": nodes, "edges": edges}, sort_keys=True).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()

    prev_ids = {str(n.get("id")) for n in (previous_snapshot or {}).get("nodes", [])}
    curr_ids = {str(n.get("id")) for n in nodes}

    return {
        "kind": "portal_graph_snapshot",
        "snapshot_id": snapshot_id,
        "previous_snapshot_id": (previous_snapshot or {}).get("snapshot_id"),
        "source": graph_records.get("source"),
        "sha256": digest,
        "node_count": len(nodes),
        "edge_count": len(edges),
        "added_node_ids": sorted(curr_ids - prev_ids) if previous_snapshot else sorted(curr_ids),
        "removed_node_ids": sorted(prev_ids - curr_ids) if previous_snapshot else [],
        "nodes": nodes,
        "edges": edges,
    }


def write_portal_snapshot(snapshot: dict[str, Any], output_path: str | Path) -> Path:
    """Persist a portal graph snapshot deterministically as JSON."""
    dest = Path(output_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(snapshot, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return dest
