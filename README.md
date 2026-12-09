# Around the World in 80 Balls

Static HitnScore globe with five sourced sample venues covering all six sports. The samples are already usable, and approximate sample pins are labelled. The map uses MapLibre's demo basemap. The page still offers a list when the basemap is unavailable.

## Preview

From the globe folder, run `python3 -m http.server 8000` and open http://localhost:8000/. The globe loads MapLibre and its basemap over HTTPS.

## Build a venue dataset from an OpenStreetMap extract

1. Install Python 3 and osmium-tool. Download a country or regional PBF from https://download.geofabrik.de/.
2. Run `./tools/import_extract.sh /path/to/england-latest.osm.pbf england "England · OpenStreetMap" GB`.
3. Repeat using a unique slug for each region. Each import writes a static JSON file and updates the manifest. New imports appear first in the dataset dropdown. The map and list show the selected dataset's venues.
4. Spot-check the dataset before publishing. The importer selects named sports facilities, pitches and clubs tagged for one or more of the six sports. It preserves available address tags and source URLs. It collapses repeat geometries of the same OSM object. Separate objects representing the same venue still need matching and review. Untagged or unmapped clubs need data from other authorised sources.

The import runs off-site before deployment and needs local disk for the source and intermediate files. Start with smaller extracts. Sources without street addresses stay usable through coordinate-based directions. A point derived from an area is approximate. OSM-derived datasets are subject to ODbL and are credited in the footer. Keep source and licence information when adding partner data.

## Upload to the existing S3 site

Upload the contents of this folder under the existing `aroundtheworldin80balls/` prefix, preserving folder structure. The browser needs `index.html`, `app.js`, `styles.css` and `data/`. The `tools/` folder and this README are for offline use.

Verify `/aroundtheworldin80balls/index.html` and the clean URL through CloudFront. Invalidate affected changed paths if the distribution serves old files. The HTML is marked noindex and contains no site navigation. Search and click pulses are local to this page. Demo activity is opt-in.

Optional photos can be added to each record with an HTTPS `photo` URL and visible `photoCredit`. Add licensed photos only. The workbook-style verification editor and a worldwide import are outside this package.
