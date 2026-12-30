"""Create public badges from GitHub release assets and HA's opt-in aggregates."""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

DOMAIN = "storage_assistant"


def snapshot(releases, analytics):
    """Count only Marketplace ZIPs. Missing analytics means unknown, even at launch."""
    if not isinstance(analytics, dict) or not analytics:
        raise ValueError("Expected the Home Assistant custom integrations dataset")
    downloads = {}
    for release in releases:
        if release["draft"] or release["prerelease"]:
            continue
        for asset in release["assets"]:
            if asset["name"] == f"{DOMAIN}.zip" and asset["state"] == "uploaded":
                downloads[release["tag_name"]] = asset["download_count"]
    reports = analytics.get(DOMAIN)
    return {
        "updated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "marketplace_zip_downloads": sum(downloads.values()),
        "downloads_by_release": downloads,
        "reported_installations": reports["total"] if reports else None,
        "installations_by_version": reports["versions"] if reports else None,
    }


def badge(label, count, colour):
    """Render fixed labels and numeric counts. No external fonts or scripts."""
    value = f"{count:,d}" if count is not None else "awaiting data"
    if count is None:
        colour = "#526478"
    left = len(label) * 7 + 16
    right = len(value) * 8 + 16
    width = left + right
    text = f"{label} · {value}"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="24"
  role="img" aria-label="{text}">
  <title>{text}</title>
  <rect width="{width}" height="24" rx="5" fill="{colour}"/>
  <path d="M5 0H{left}V24H5Q0 24 0 19V5Q0 0 5 0" fill="#183f3e"/>
  <g fill="white" font-family="Verdana,DejaVu Sans,sans-serif" font-size="12" text-anchor="middle">
    <text x="{left / 2}" y="16">{label}</text>
    <text x="{left + right / 2}" y="16" font-weight="bold">{value}</text>
  </g>
</svg>
"""


def publish(pages, analytics, site):
    # gh api --paginate --slurp returns one array for each page of releases.
    releases = (release for page in pages for release in page)
    data = snapshot(releases, analytics)
    (site / "stats.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8"
    )
    for name, label, key, colour in (
        (
            "downloads",
            "Marketplace ZIP downloads",
            "marketplace_zip_downloads",
            "#146956",
        ),
        (
            "installations",
            "Reported installations",
            "reported_installations",
            "#126888",
        ),
    ):
        (site / f"{name}.svg").write_text(
            badge(label, data[key], colour), encoding="utf-8"
        )


if __name__ == "__main__":
    releases_file, analytics_file, destination = map(Path, sys.argv[1:])
    publish(
        json.loads(releases_file.read_bytes()),
        json.loads(analytics_file.read_bytes()),
        destination,
    )
