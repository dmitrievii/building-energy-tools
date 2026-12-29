# IGE F2.6B — Production database source routing

The future application first checks a configured immutable local database for
all nine variables and every annual operand at the unique nearest NASA grid
cell. Explicit original source packets still take precedence. No model,
scenario, reference period, grid cell or year is substituted. A missing year,
uncovered point or nearest-cell tie uses the existing original NASA acquisition
route (visible progress diagnostic); corrupt or conflicting configured data
fails closed. Local historical reference acquisition is separate. HF2 EPW,
precipitation, humidity and pressure admission is unchanged. The UI reports
index coverage before Build; payload hashes are rechecked on generation.

## Deployment and coverage

The repository includes a SHA-pinned precomputed seed (604,739 bytes,
33 annual tiles, 297 original NCSS daily subsets) from the retained Graz City
source packet, grid center 47.125° N, 15.375° E. Historical 2002–2014 and
SSP2-4.5 2040–2059 only; any request must have complete annual coverage. This
does NOT cover the Graz Airport TMYx 2004–2018 request or Dubai. No other model
or SSP is represented. The shipped seed is immutable and survives application
restarts. Original seed source packet remains in research/ige_cmip6.

For additional coverage, mount a durable read-only data directory (independent
of the Streamlit process and its ephemeral filesystem), and configure:
- IGE_F26_DATABASE_DIR=/path/to/tiles
- IGE_F26_DATABASE_SHA256=<published catalogue SHA256>

Both are required together; configured catalogue takes precedence over seed.
The root contains content-addressed tiles (.npz), annual manifests (.json) and
one root catalogue (.json), with each year/scenario manifest individually
hash-pinned. A new complete catalogue can be deployed atomically by changing
the configured pin. Historical years use the historical branch only, not copies
per future scenario. Identical receipts deduplicate; overlaps between distinct
receipts refuse publication. Only an operator may extend the immutable store;
runtime does not silently mutate or trust downloaded data.

## Offline commissioning

Retain original versioned NASA annual NetCDFs and their catalog XMLs in a
separate durable archive, with independently recorded SHA256 files (F2.6A
manifest format: nine variable keys with sha256 and catalog_sha256). No
downloads occur in the builder. From tools/climate_analyzer:

    python scripts/ige_f26b_database.py build-global-year --source-directory /raw --source-manifest /raw/historical_2002.json --manifest-sha256 HASH --tiles /db --scenario historical --year 2002 --output /indices/historical_2002.json
    python scripts/ige_f26b_database.py publish --tiles /db --index /indices/historical_2002.json HASH --index /indices/another_year.json HASH
    python scripts/ige_f26b_database.py coverage --tiles /db --catalog-sha256 HASH --request request.json
    python scripts/ige_f26b_database.py estimate

Repeat the annual build for each unique historical/scenario year; publish all
pinned annual indices together. The global builder opens nine files,
checks each source hash once before and once after reading, and processes
bounded spatial hyperslabs (default 32×32 cells; smaller tile side configurable).
An error leaves only unreferenced content-addressed tiles, never a published
partial annual manifest. The existing F2.6A import-point/build-year commands
also produce compatible annual indices, allowing regional commissioning.
Native noleap calendar, daily midrange operator, units, physical bounds and
source hashes are checked by the existing F2.6A admission functions.
No interpolation or lossy quantization is performed.

## Portable evidence

Local route exports an independently replayable NASA_NEX_F26B_point.sources.zip
containing exact decoded daily float64 point operands, source metadata and
hashes, parent tile hashes, catalogue pin, complete request and annual census.
It deliberately does NOT claim to include original global NetCDF bytes.
Keep source archive separately to independently audit ingest. Original F1
packet exports/replay remain supported, and cannot be mixed with tile packets.
Replaying a local packet does not require the database or network.

## Size and qualification

Full admitted NASA domain: 600×1440 = 864,000 cells. CanESM5/member r1i1p1f1,
1950–2014 and four scenarios 2015–2100: 409 unique branch-years, 3,681 annual
variable objects (rather than 4× duplicating history); 1,160,840,160,000 values.
At 8 bytes per decoded operand, 9.2867 TB uncompressed tiles; at 4 bytes per
source value, 4.6434 TB uncompressed source payload before metadata or
compression. Actual compressed size, acquisition bandwidth, disk throughput
and builder CPU time need measurement on full production infrastructure.
These are capacity estimates, not actual installed coverage. Even at an
ideal sustained 100 MB/s, the 4.64 TB raw-equivalent transfer alone is about
13 hours; real compressed downloads and network overhead may differ.
Existing Streamlit hosting has no provisioned multi-terabyte persistent
database in this change. Deploy the independent data volume before promising
global instant generation. Seed and synthetic regional tests do not qualify
global ingestion, global latency or independent local accuracy.
