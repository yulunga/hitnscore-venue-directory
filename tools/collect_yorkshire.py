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
