"""Conservative EPW header evidence; never infer a climatic normal from row years."""
from __future__ import annotations

import csv
import io
import re
from hashlib import sha256

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def inspect_reference(epw: bytes):
    """Report source-attested period only when header and row evidence agree.

    Provider metadata is evidence of the declared sampling period, not an
    independent validation of the provider's climate statistics.
    """
    if len(epw) > 12*1024**2:
        raise ValueError("F1_BASE_EPW_SIZE_LIMIT")
    rows = list(csv.reader(io.StringIO(epw.decode("utf-8-sig"))))
    if len(rows) < 8:
        raise ValueError("F1_EPW_EIGHT_HEADER_CONTRACT")
    comments = " ".join(" ".join(row[1:]) for row in rows[5:7]
                        if row and row[0] in ("COMMENTS 1", "COMMENTS 2"))
    descriptor = " ".join(" ".join(r) for r in rows[:8])
    representative = bool(re.search(r"\b(?:TMY\w*|TRY|IWEC\w*|CWEC\w*|Meteonorm)\b", descriptor, re.I))
    periods = re.findall(r"\bPeriod of Record\s*=\s*(\d{4})\s*[-–]\s*(\d{4})\b", comments, re.I)
    counts = re.findall(r"#years\s*=\s*\[?(\d+)\]?", comments, re.I)
    selected = re.findall(r"\b("+"|".join(MONTHS)+r")\s*=\s*(\d{4})\b", comments, re.I)
    monthly = {m.title(): int(y) for m,y in selected}
    onebuilding = "climate.onebuilding.org" in comments.lower() and "NCEI ISD" in comments
    if onebuilding and selected:
        representative = True
    result = {"representative": representative, "reference_window": None}
    if not representative or not periods:
        return result
    if len(set(periods)) != 1 or len(set(counts)) > 1:
        raise ValueError("F26_EPW_CONFLICTING_REFERENCE_METADATA")
    first,last = map(int,periods[0])
    if not 10 <= last-first+1 <= 30 or not 1950 <= first <= last <= 2025:
        raise ValueError("F26_EPW_REFERENCE_PERIOD_OUTSIDE_F1_DOMAIN")
    if counts and int(counts[0]) != last-first+1:
        raise ValueError("F26_EPW_REFERENCE_YEAR_COUNT_MISMATCH")
    if selected or onebuilding:
        if len(selected) != 12 or set(monthly) != set(MONTHS):
            raise ValueError("F26_EPW_MONTH_SELECTION_INCOMPLETE_OR_DUPLICATE")
        if any(not first <= y <= last for y in monthly.values()):
            raise ValueError("F26_EPW_MONTH_SELECTION_OUTSIDE_REFERENCE")
        for number,row in enumerate(rows[8:],9):
            try:
                consistent = int(row[0]) == monthly[MONTHS[int(row[1])-1]] and 1 <= int(row[1]) <= 12
            except (ValueError,IndexError,KeyError):
                consistent = False
            if not consistent:
                raise ValueError(f"F26_EPW_MONTH_SELECTION_ROW_MISMATCH line={number}")
    result.update(reference_window=[first,last], period_evidence=comments,
                  source_reference_kind="EPW_HEADER_DECLARED_PERIOD",
                  reference_header_sha256=sha256(comments.encode()).hexdigest())
    if selected: result["selected_month_years"] = monthly
    return result
