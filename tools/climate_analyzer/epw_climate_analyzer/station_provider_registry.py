"""Provider-neutral discovery contract; unqualified adapters are never admitted."""
from dataclasses import dataclass
from typing import Protocol, Iterable
import math
from hashlib import sha256
from .engine.point_interpolation import PointRequest, PointDonor, distance_km, qualify_donor

@dataclass(frozen=True)
class StationCandidate:
    provider: str
    station_id: str
    physical_id: str
    latitude: float
    longitude: float
    elevation_m: float

class StationProvider(Protocol):
    provider_id: str
    qualified: bool
    def discover(self, request: PointRequest) -> Iterable[StationCandidate]: ...
    def acquire(self, candidate: StationCandidate, request: PointRequest) -> tuple[PointDonor, bytes]: ...

def discover_candidates(request, providers):
    """Global distance ordering; provider failures remain explicit."""
    candidates, census = [], []
    for provider in providers:
        if not provider.qualified:
            census.append((provider.provider_id, "PROVIDER_NOT_QUALIFIED"))
            continue
        try:
            rows = list(provider.discover(request))
        except Exception as exc:
            census.append((provider.provider_id, "DISCOVERY_FAILED", str(exc)))
            continue
        for row in rows:
            if row.provider != provider.provider_id or not row.physical_id:
                continue
            if not all(math.isfinite(v) for v in (row.latitude,row.longitude,row.elevation_m)):
                continue
            if not (-90 <= row.latitude <= 90 and -180 <= row.longitude <= 180):
                continue
            d = distance_km(request.latitude,request.longitude,row.latitude,row.longitude)
            if d <= 100 and abs(row.elevation_m-request.elevation_m) <= 1500:
                candidates.append((d,row,provider))
    candidates.sort(key=lambda x:(x[0],x[1].provider,x[1].station_id))
    return candidates, census

def acquire_candidates(request, candidates, census):
    """Bound acquisition; deduplicate admitted physical sites, not failed attempts."""
    donors, packets, seen = [], {}, set()
    admitted_sites = []
    for _, row, provider in candidates[:20]:
        if row.physical_id in seen or any(distance_km(row.latitude, row.longitude, lat, lon) < 0.25 and abs(row.elevation_m-z) < 30 for lat, lon, z in admitted_sites):
            census.append((row.provider, row.station_id, 'POTENTIAL_DUPLICATE_PHYSICAL_SITE'))
            continue
        try:
            donor, packet = provider.acquire(row,request)
            if not isinstance(packet,bytes) or not packet:
                raise ValueError("ORIGINAL_SOURCE_PACKET_REQUIRED")
            if donor.source_sha256 != sha256(packet).hexdigest():
                raise ValueError("SOURCE_PACKET_HASH_MISMATCH")
            if distance_km(row.latitude, row.longitude, donor.location.latitude, donor.location.longitude) > 0.01 or abs(row.elevation_m-donor.location.elevation_m) > 1:
                raise ValueError("DONOR_METADATA_IDENTITY_MISMATCH")
            admission = qualify_donor(request,donor)
        except Exception as exc:
            census.append((row.provider,row.station_id,"ACQUISITION_FAILED",str(exc)))
            continue
        census.append((row.provider,row.station_id,admission))
        if not admission["eligible"]:
            continue
        key = (row.provider,row.station_id)
        packets[key] = packet
        donors.append(donor)
        seen.add(row.physical_id)
        admitted_sites.append((row.latitude, row.longitude, row.elevation_m))
        if len(donors) == 4:
            break
    return donors, packets, census
