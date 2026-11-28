#!/usr/bin/env python3
"""
Synchronize downloads-ledger.json with live GitHub Releases asset download counts.

Guarantees:
1. Monotonic per-asset high-water mark keyed by GitHub asset.id (never loses counts
   when an asset or old release is deleted or replaced).
2. Zero double-counting: live assets update their own asset.id entry using max(existing, live).
3. Transparent separation between legacy historicalBaseline and per-asset counts.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER_PATH = ROOT / "downloads-ledger.json"
REPO = os.environ.get("EZTUBE_RELEASES_REPO", "ezappsofficial-bit/eztube-releases")
API_URL = f"https://api.github.com/repos/{REPO}/releases?per_page=100"


def fetch_releases() -> list[dict]:
    headers = {
        "User-Agent": "EZTube-Ledger-Sync/1.0",
        "Accept": "application/vnd.github+json",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(API_URL, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def compute_total(ledger: dict) -> int:
    base = int(ledger.get("historicalBaseline", 0))
    asset_sum = sum(int(item.get("count", 0)) for item in (ledger.get("assets") or {}).values())
    return base + asset_sum


def main() -> int:
    if LEDGER_PATH.exists():
        ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    else:
        ledger = {
            "schemaVersion": 1,
            "updatedAt": "",
            "historicalBaseline": 135,
            "historicalNote": "Documented cumulative downloads from legacy repository prior to commit 600c482.",
            "assets": {},
        }

    assets_map: dict[str, dict] = ledger.setdefault("assets", {})
    before_total = compute_total(ledger)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    releases = fetch_releases()
    live_ids: set[str] = set()

    for rel in releases:
        tag = rel.get("tag_name") or "unknown"
        for asset in rel.get("assets") or []:
            asset_id = str(asset.get("id") or "")
            if not asset_id:
                continue
            live_ids.add(asset_id)
            live_count = int(asset.get("download_count") or 0)
            prev = assets_map.get(asset_id) or {}
            prev_count = int(prev.get("count") or 0)
            assets_map[asset_id] = {
                **prev,
                "tag": tag,
                "name": asset.get("name") or prev.get("name") or "unknown",
                "count": max(prev_count, live_count),
                "active": True,
                "updatedAt": now_iso,
            }

    # Mark previously tracked numeric asset IDs that are no longer live as archived (preserving their count!)
    for key, entry in assets_map.items():
        if key.isdigit() and key not in live_ids:
            entry["active"] = False

    after_total = compute_total(ledger)
    changed = after_total != before_total or any(
        key.isdigit() and assets_map[key].get("active") != (key in live_ids) for key in assets_map
    )

    if changed or not LEDGER_PATH.exists():
        ledger["updatedAt"] = now_iso
        LEDGER_PATH.write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Updated downloads-ledger.json: {before_total} -> {after_total} ({len(live_ids)} live asset(s))")
    else:
        print(f"downloads-ledger.json already up to date (total={after_total}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
