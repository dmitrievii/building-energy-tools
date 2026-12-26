"""Resolve declared climate periods without inferring them from hourly years."""
from dataclasses import dataclass
import re
import io

@dataclass(frozen=True)
class ReferenceMetadata:
    representative: bool
    period: tuple[int, int] | None
    evidence: str = ""
    conflict: bool = False

def resolve_reference_metadata(body, *, provider_period=None, provider_evidence=""):
    if not body:
        return ReferenceMetadata(False, None)
    stream = io.BytesIO(body)
    header = b"".join(stream.readline() for _ in range(8)).decode("utf-8-sig", errors="replace")
    representative = bool(re.search(r"\b(?:TMY\w*|TRY|IWEC\w*|CWEC\w*|Meteonorm)\b", header, re.I))
    candidates = {}
    pattern = r"(?:reference|baseline|climatological|climate normal|source data|weather data)\s+period\s*[:=]?\s*((?:19|20)\d{2})\s*[-–—/]\s*((?:19|20)\d{2})"
    for match in re.finditer(pattern, header, re.I):
        period = tuple(map(int, match.groups()))
        candidates[period] = "EPW header: " + match.group(0)
    if provider_period is not None and provider_evidence.strip():
        candidates[tuple(provider_period)] = provider_evidence
    if len(candidates) > 1:
        return ReferenceMetadata(representative, None, conflict=True)
    if representative and candidates:
        period, evidence = next(iter(candidates.items()))
        if 1950 <= period[0] <= period[1] <= 2025 and 10 <= period[1]-period[0]+1 <= 30:
            return ReferenceMetadata(True, period, evidence)
    return ReferenceMetadata(representative, None)
