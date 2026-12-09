# Nightly Yorkshire venue directory

Use the contents of this folder as the root of a private GitHub repository, for example `hitnscore-venue-directory`. The workflow saves `data/yorkshire.json` and `data/manifest.json` in Git. The existing S3 website can serve these static files. This workflow does not hold AWS access or auto-deploy the live site.

## Set up the West Yorkshire pilot

1. Commit the folder contents, including the hidden `.github/workflows/yorkshire-venues.yml`, to the repository's default branch. In **Settings → Actions → General**, confirm Actions is enabled and the repository policy allows this workflow to write contents. The pilot needs permission to push its data commits to the default branch. An organisation rule or branch protection may require an alternate data branch or pull-request workflow.
2. In **Issues**, create **Yorkshire venue import progress**. Open the issue and choose **Subscribe** to receive comments according to your GitHub notification preferences. In **Settings → Secrets and variables → Actions → Variables**, set `VENUE_PROGRESS_ISSUE` to that issue number, without the #. This is a repository variable, not a secret.
3. In **Actions → Yorkshire venue collector → Run workflow**, choose `west-yorkshire`. Open the finished run and check its summary and the progress issue. The first run should commit a nonempty dataset. Check two or three known clubs, starting with CALSA, and check listings with and without addresses. Review any duplicate facility/court pins instead of assuming that the source record count equals the club count.
4. Run West Yorkshire again. A repeat run should usually add few records. The report distinguishes additions, changes, unchanged records and older listings retained when missing from the response. If a run fails, see its log and report. The previous committed dataset remains available.
5. After accepting the pilot, create repository variables `VENUE_SCOPE=west-yorkshire` and `VENUE_NIGHTLY_ENABLED=true`. The workflow is scheduled at **02:17 UK time** each night. A scheduled run is skipped until the enable variable is set.

## Expand to Yorkshire

Run the workflow manually with scope `yorkshire`. This uses four ceremonial county boundaries: West Yorkshire, South Yorkshire, North Yorkshire and East Riding of Yorkshire, including York and Hull. The report compares the run with the saved West Yorkshire records. After checking the expanded dataset, change `VENUE_SCOPE` to `yorkshire` for future nightly runs. The same JSON file retains the West Yorkshire IDs, and the collector rejects switching back to the smaller coverage by mistake.

## Reuse and publish the data

- The JSON uses source-derived stable IDs such as `osm-way-123`. Store a HitnScore-managed venue ID or an alias mapping before making external IDs permanent league references. Separate OSM objects can represent the same physical venue. A named court or facility is not necessarily a club or league organisation.
- The importer stores source URL, geographic area, type, coordinates, available address and website, sports, and verification status. New entries are unverified. A record disappearing from one response does not delete it or mark it closed. A failed or empty area response stops the import before writing the directory.
- Counts refer to saved venue records. A multi-sport record appears in each applicable sport subtotal. A source may supply only a partial address. Discovery starts with named and tagged OpenStreetMap records, with federation coverage a later expansion.
- Preserve OpenStreetMap source attribution and ODbL information when reusing the dataset. The globe links to each record's source and includes the OpenStreetMap attribution.
- To update the existing S3 globe after a successful run, publish `data/yorkshire.json` before `data/manifest.json`. If the replacement globe code hasn't been deployed, upload the browser files and keep the existing sample JSON too. Refresh the affected CloudFront paths if needed. Configuration in this package deliberately stops at saving a durable Git copy and reporting results.
