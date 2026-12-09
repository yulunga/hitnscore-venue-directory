#!/usr/bin/env python3
"""Fetch bounded OpenStreetMap data and update the static directory."""
import argparse
import json
import os

import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from import_venues import SPORTS, normalise, write_json

ROOT = Path(__file__).resolve().parents[1]
WEST = ("West Yorkshire", 88079)
YORKSHIRE = (WEST, ("South Yorkshire", 88078), ("North Yorkshire", 3123501),
             ("East Riding of Yorkshire", 3125734))
ENDPOINT = "https://overpass-api.de/api/interpreter"


def request_overpass(request):
    for attempt, delay in enumerate((0, 10, 20), start=1):
        if delay:
            time.sleep(delay)
        try:
            with urlopen(request, timeout=45) as response:
                return json.load(response)
        except (URLError, TimeoutError) as error:
            if isinstance(error, HTTPError) and error.code not in {500, 502, 503, 504}:
                raise
            if attempt == 3:
                raise RuntimeError(f"Overpass unavailable after {attempt} attempts: {error}") from error
            print(f"Overpass attempt {attempt} failed: {error}. Retrying.", flush=True)


def fetch_area(relation_id):
    sport_filter = "|".join(sorted(SPORTS))
    query = f"""
[out:json][timeout:35];
relation({relation_id})->.boundary;
.boundary map_to_area ->.region;
.boundary out tags;
.region out ids;
nwr(area.region)["sport"~"(^|;) *({sport_filter}) *(;|$)"];
out center;
"""
    request = Request(ENDPOINT, data=urlencode({"data": query}).encode(),
                      headers={"User-Agent": "HitnScore-Yorkshire-Venue-Directory/1.0 (https://hitnscore.com)"})
    payload = request_overpass(request)
    if payload.get("remark"):
        raise RuntimeError(f"Overpass did not complete: {payload['remark']}")
    elements = payload["elements"]
    area_id = relation_id + 3_600_000_000
    if not any(item["type"] == "area" and item["id"] == area_id for item in elements):
        raise RuntimeError(f"Boundary area unavailable for relation {relation_id}")
    return elements


def venue(item, area_name):
    tags = item.get("tags", {})
    if item["type"] not in {"node", "way", "relation"}:
        return
    if not (tags.get("name") or tags.get("official_name") or tags.get("operator")):
        return
    center = item.get("center", item)
    if "lat" not in center or "lon" not in center:
        return
    record = normalise({
        "geometry": {"type": "Point", "coordinates": [center["lon"], center["lat"]]},
        "properties": {**tags, "@type": item["type"], "@id": item["id"]},
    }, "GB")
    if record:
        leisure = tags.get("leisure")
        record.update({
            "region": area_name,
            "kind": "club" if tags.get("club") == "sport" else "court" if leisure == "pitch" else "facility",
            "approximate": item["type"] != "node",
        })
    return record


def summary(label, stats, totals):
    results = ", ".join(f"{sport.replace('_', ' ')} {count}" for sport, count in totals.items())
    return (
        f"### {label}\n\n"
        f"- **Added** {stats['added']:,}\n"
        f"- **Updated** {stats['updated']:,}\n"
        f"- **Unchanged this run** {stats['unchanged']:,}\n"
        f"- **Previously saved, absent from this response** {stats['retained']:,}\n"
        f"- **Saved venue records** {stats['total']:,}\n"
        f"- **With source address data** {stats['addressed']:,}\n"
        f"- **Records by sport** {results}\n"
    )


def add_published_venues(directory, received, stored, scope):
    evidence = json.loads((directory / "west-yorkshire-sources.json").read_text())
    if scope == "yorkshire":
        evidence += json.loads((directory / "yorkshire-squash-sources.json").read_text())
    postcodes = sorted({row["postcode"] for row in evidence if row["id"] not in stored and row["id"] not in received})
    locations = {}
    if postcodes:
        request = Request(
            "https://api.postcodes.io/postcodes",
            data=json.dumps({"postcodes": postcodes}).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=20) as response:
                results = json.load(response)["result"]
            locations = {row["query"]: row["result"] for row in results if row["result"]}
        except (OSError, ValueError, KeyError) as error:
            print(f"Postcode lookup unavailable: {error}", flush=True)
    applied = 0
    for row in evidence:
        venue_id = row["id"]
        current = received.get(venue_id) or stored.get(venue_id)
        if current:
            record = dict(current)
        elif location := locations.get(row["postcode"]):
            record = {
                "id": venue_id, "name": row["name"], "lat": location["latitude"],
                "lon": location["longitude"], "locality": row["locality"], "country": "GB",
                "region": row.get("region", "West Yorkshire"), "status": "unverified", "approximate": True,
                "coordinateSource": "https://postcodes.io/", "kind": row["kind"],
                "source": row["source"], "sports": [],
            }
        else:
            continue
        record["sports"] = sorted(set(record["sports"]) | set(row["sports"]))
        record["address"] = row["address"]
        record["addressSource"] = row["source"]
        record["sportSource"] = row["source"]
        received[venue_id] = record
        applied += 1
    return applied, len(evidence) - applied


def collect(scope):
    areas = (WEST,) if scope == "west-yorkshire" else YORKSHIRE
    directory = ROOT / "data"
    destination = directory / "yorkshire.json"
    existing = json.loads(destination.read_text()) if destination.exists() else {"venues": []}
    stored = {record["id"]: record for record in existing["venues"]}
    if scope == "west-yorkshire" and existing.get("scope") == "yorkshire":
        raise RuntimeError("The full Yorkshire dataset is active. Select yorkshire for subsequent runs.")
    received = {}
    failures = []
    for index, (name, relation_id) in enumerate(areas):
        if index:
            time.sleep(5)
        try:
            rows = [record for item in fetch_area(relation_id) if (record := venue(item, name))]
            if not rows:
                raise RuntimeError("No named venues returned")
        except (OSError, RuntimeError, ValueError) as error:
            failures.append(name)
            print(f"{name}: collection unavailable, keeping saved records. {error}", flush=True)
            continue
        print(f"{name}: {len(rows)} matched source objects", flush=True)
        for record in rows:
            received.setdefault(record["id"], record)
    osm_count = len(received)
    applied, pending = add_published_venues(directory, received, stored, scope)
    if not received:
        raise RuntimeError("No sources returned usable records; the saved directory was preserved.")
    stats = dict(added=0, updated=0, unchanged=0, retained=len(stored.keys() - received.keys()))
    for venue_id, record in received.items():
        old = stored.get(venue_id)
        merged = {**(old or {}), **record}
        if old:
            merged["status"] = old["status"]
            if not record["address"] and old.get("address"):
                merged["address"] = old["address"]
        if not old:
            stats["added"] += 1
            merged["firstSeen"] = datetime.now(timezone.utc).date().isoformat()
        elif old != merged:
            stats["updated"] += 1
        else:
            stats["unchanged"] += 1
        stored[venue_id] = merged
    records = sorted(stored.values(), key=lambda row: (row["name"].casefold(), row["id"]))
    stats.update(total=len(records), addressed=sum(bool(row.get("address")) for row in records))
    label = "West Yorkshire - Venue Directory" if scope == "west-yorkshire" else "Yorkshire - Venue Directory"
    manifest = json.loads((directory / "manifest.json").read_text())
    entries = [d for d in manifest["datasets"] if d["file"] != destination.name]
    write_json(destination, {"label": label, "scope": scope, "venues": records})
    write_json(directory / "manifest.json", {"datasets": [{"label": label, "file": destination.name}, *entries]})
    totals = {sport: sum(sport in row["sports"] for row in records) for sport in sorted(SPORTS)}
    report = summary(label, stats, totals)
    report += f"- **OpenStreetMap records returned** {osm_count}\n"
    report += f"- **Published venue references applied** {applied}; awaiting postcode lookup {pending}\n"
    if failures:
        report += f"\n**Partial coverage this run.** OpenStreetMap unavailable for: {', '.join(failures)}. Saved records retained.\n"
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scope", choices=("west-yorkshire", "yorkshire"))
    report = collect(parser.parse_args().scope)
    print(report)
    Path(os.environ.get("VENUE_RUN_REPORT", "venue-run.md")).write_text(report, encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as output:
            output.write(report)


if __name__ == "__main__":
    main()
