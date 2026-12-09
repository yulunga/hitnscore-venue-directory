#!/usr/bin/env python3
"""Convert an osmium GeoJSON sequence into a static venue dataset."""
import argparse
import json
import re
from pathlib import Path

SPORTS = {"squash", "tennis", "badminton", "table_tennis", "padel", "pickleball"}
FACILITIES = {"sports_centre", "sports_hall", "stadium", "sports_complex", "pitch"}


def coordinates(values):
    if values and isinstance(values[0], (int, float)):
        yield values[:2]
    else:
        for child in values:
            yield from coordinates(child)


def normalise(feature, country):
    tags = feature.get("properties") or {}
    sports = sorted(SPORTS.intersection(s.strip() for s in tags.get("sport", "").split(";")))
    name = tags.get("name") or tags.get("official_name") or tags.get("operator")
    if not sports or not name:
        return
    if tags.get("club") != "sport" and tags.get("leisure") not in FACILITIES and tags.get("building") != "sports_hall":
        return
    geometry = feature.get("geometry") or {}
    points = list(coordinates(geometry.get("coordinates") or []))
    if not points:
        return
    xs, ys = zip(*points)
    lon = round((min(xs) + max(xs)) / 2, 6)
    lat = round((min(ys) + max(ys)) / 2, 6)
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        return
    kind, number = tags.get("@type"), tags.get("@id")
    if kind not in {"node", "way", "relation"} or not isinstance(number, int):
        raise ValueError("Missing OSM attributes. Export with --attributes=type,id.")
    street = " ".join(filter(None, (tags.get("addr:housenumber"), tags.get("addr:street") or tags.get("addr:place"))))
    locality = tags.get("addr:city") or tags.get("addr:town") or tags.get("addr:village") or ""
    postcode = tags.get("addr:postcode")
    address = ", ".join(filter(None, (street, locality, tags.get("addr:state"), postcode))) if street or postcode else ""
    return {
        "id": f"osm-{kind}-{number}", "name": name, "lat": lat, "lon": lon,
        "locality": locality, "country": tags.get("addr:country") or country,
        "address": address, "sports": sports, "status": "unverified",
        "approximate": geometry.get("type") != "Point",
        "source": f"https://www.openstreetmap.org/{kind}/{number}",
        "website": tags.get("contact:website") or tags.get("website") or "",
    }


def write_json(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    temp.replace(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("slug")
    parser.add_argument("label")
    parser.add_argument("--country", default="", help="ISO alpha-2 code for single-country extracts")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9-]+", args.slug) or args.slug in {"manifest", "venues"}:
        parser.error("Use a unique lowercase dataset slug, e.g. england.")
    if args.country and not re.fullmatch(r"[A-Za-z]{2}", args.country):
        parser.error("--country must be a two-letter code")
    venues = {}
    with args.input.open(encoding="utf-8") as source:
        for line in source:
            line = line.strip().lstrip("\x1e").strip()
            if line:
                record = normalise(json.loads(line), args.country.upper())
                if record:
                    previous = venues.get(record["id"])
                    if previous is None or (record["address"] and not previous["address"]):
                        venues[record["id"]] = record
    if not venues:
        parser.error("No named racket-sport facilities matched. Existing data was preserved.")
    directory = Path(__file__).resolve().parents[1] / "data"
    filename = args.slug + ".json"
    write_json(directory / filename, {"label": args.label, "venues": sorted(venues.values(), key=lambda v: (v["name"].casefold(), v["id"]))})
    manifest_path = directory / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    datasets = [d for d in manifest["datasets"] if d["file"] != filename]
    write_json(manifest_path, {"datasets": [{"file": filename, "label": args.label}, *datasets]})
    print(f"Wrote {len(venues):,} venues to {filename}")


if __name__ == "__main__":
    main()
