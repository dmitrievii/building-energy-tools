# IGE F2.6A — offline CMIP6 tiles

Research source lane only. Existing F1 acquisition, admission, morphing and
public application routing are unchanged. This is not a populated global
database and does not qualify independent local climate accuracy.

## Storage and provenance

Each immutable content-addressed NPZ stores all nine decoded F1 operands as
little-endian float64, on 365 no-leap daily noon labels and a contiguous
quarter-degree rectangular grid of at most 32 × 32 cells. No quantization,
monthly-only compression, extrapolation or new model is introduced. Physical
admission uses the existing F2.6 operators including F1 midrange closure.
Coordinates, calendar, annual identity, units, array hashes, original file
hashes, exact NASA catalogue paths and catalogue hashes are in the manifest.
A pinned index hash plus per-tile hashes are required for reading. Source
NetCDF bytes/catalogues remain separate retained evidence: tile checksums
alone cannot establish the authenticity of the source manifest. Trust the
manifest only when independently acquired and retained.

The builder reads a bounded spatial hyperslab per variable; CDF1/2 is
supported with SciPy, NetCDF4 with the optional offline dependency. Each
annual rectangle must pass physical admission for every cell; split a
rectangle containing invalid/missing cells into smaller valid rectangles.
There is no gap filling. Longitude is normalized to [-180,180), and a
rectangle cannot wrap an axis seam. Nearest-cell queries refuse exact grid
boundaries, missing years and overlapping matching receipts. Reference
years after 2014 use the requested SSP, as in F1.

## Usage (from tools/climate_analyzer)

Install the normal requirements plus `requirements-offline-cmip6.txt` on
the offline builder, not the Streamlit runtime.

1. Retain the nine original versioned annual NetCDFs, the corresponding
   `catalog_<scenario>_<variable>.xml` files, and a trusted JSON source
   manifest mapping each F1 variable to its `sha256` and `catalog_sha256`.
   Every catalogue must advertise the exact F1 model/member/version path.
2. Build one annual spatial rectangle:

```sh
python scripts/ige_f26a_database.py build-year \
  --source-directory /data/annual --source-manifest /data/annual/source.json \
  --year 2002 --scenario historical --latitude-start 47.125 --longitude-start 15.375 \
  --latitude-count 8 --longitude-count 8 --tiles /data/tiles --output /data/index-2002.json
```

3. Repeat for other grid rectangles and requested years. The command prints
   the index SHA-256. Combine independently pinned indexes using repeated
   `--index PATH SHA256` arguments:

```sh
python scripts/ige_f26a_database.py combine --index index-2002.json SHA256 \
  --index index-2003.json SHA256 --output index.json
```

4. Query a complete 10–30 year reference and future window using a JSON
   serialized F1 SignalRequest, the pinned combined index and tile directory:

```sh
python scripts/ige_f26a_database.py query --tiles /data/tiles --index index.json \
  --index-sha256 SHA256 --request request.json --output signals.json
```

The `import-point` operation also supports the original F1 NCSS packet,
with its exact request and original packet hash, creating one-cell tiles.
The CLI never fetches a network resource. Index files are exclusively
created, so reruns need an unused output path.

## Qualification

The local benchmark receipt was obtained from the pinned original Graz
packet (33 years, 297 annual point subsets, 108,405 daily operands).
It reports exact monthly signal equality, five retained-packet versus
tile query timings and actual file sizes. The tests independently check
each daily operand, a 2×2 spatial NetCDF fixture assembled from original
daily values, rejection of corrupted inputs and exact 8,760-hour morph
and EPW equivalence using real Graz signals with a synthetic admitted
base/reference. The dedicated workflow requires NetCDF4 tests and runs
the existing real Graz application replay twice, once sourcing signals
through the tile reader, checking exact hourly and EPW equivalence against
the original path. It uploads the benchmark receipt. The replay's original
F1 packet provenance remains unchanged and tile receipts are reported
separately. No new production routing is activated.

```sh
python -m unittest discover -s tests -p test_ige_f26a_database.py -v
python scripts/ige_f26a_database.py benchmark --real-replay --output f26a-evidence/report.json
```

The initial local environment lacked NetCDF4 and full application runtime
dependencies. Those gates are required in GitHub CI. The measured local
speedup excludes network acquisition, tiles for other points, and global
ingestion. Full global ingestion, original spatial NetCDF availability,
batch hashing efficiency (the current single-rectangle builder verifies
the full source file before and after each read), persistent deployment
storage, sparse missing-cell handling and production admission remain
separate qualifications.
