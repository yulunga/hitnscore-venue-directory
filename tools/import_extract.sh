#!/usr/bin/env bash
# Preprocess an OSM extract locally. No importer is needed on the web server.
set -euo pipefail
if [[ $# -lt 3 || $# -gt 4 ]]; then
  echo "Usage: $0 EXTRACT.osm.pbf SLUG LABEL [COUNTRY_CODE]" >&2
  exit 2
fi
script_dir="$(cd "$(dirname "$0")" && pwd)"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
osmium tags-filter "$1" nwr/sport -o "$scratch/sports.osm.pbf"
osmium export "$scratch/sports.osm.pbf" --attributes=type,id -f geojsonseq -o "$scratch/sports.geojsonl"
python3 "$script_dir/import_venues.py" "$scratch/sports.geojsonl" "$2" "$3" --country "${4:-}"
