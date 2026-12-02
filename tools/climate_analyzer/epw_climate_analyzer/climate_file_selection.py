"""Canonical Climate.OneBuilding selection and compact, unique native labels."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import PurePosixPath
import re
from urllib.parse import unquote, urlsplit

from .i18n.locale import get_locale

_PERIOD = re.compile(r"(?<!\d)(\d{4})[-–](\d{4})(?!\d)")
_FAMILY = re.compile(r"(?:^|[_\.\-])(TMYx|TMY[23]?|IWEC2?|SWERA|CWEC|TRY|ETMY|AMY|CTMY|CSWD)(?=$|[_\.\-])", re.I)


def compact_dataset_label(row, identity, url, *, include_station=False):
    """Use provider filename evidence, not inferred meteorological years."""
    archive = PurePosixPath(unquote(urlsplit(url).path)).stem
    dataset = str(row.get("dataset", "")).strip()
    if dataset in ("nan", "<NA>"):
        dataset = ""
    match = _FAMILY.search(archive) or _FAMILY.search(identity)
    if match:
        family = match.group(1).upper()
        if family == "TMYX":
            family = "TMYx"
    else:
        family = dataset or archive or identity
    period = _PERIOD.search(archive) or _PERIOD.search(identity) or _PERIOD.search(dataset)
    if period:
        # Do not repeat a period already present in an unknown dataset label.
        family = _PERIOD.sub("", family).strip(" ._-·") or archive
        family += " · " + period.group(1) + "–" + period.group(2)
    if include_station:
        # Put the climatological period first even in the unrestricted list.
        family += f" · {row.get('name', '')} — {row.get('country', '')}"
    return family


def file_options(catalog, *, include_station=False):
    """Return ID -> (position, URL, label), never use labels as identity."""
    options = {}
    groups = defaultdict(list)
    for pos, (_, row) in enumerate(catalog.iterrows()):
        identity = str(row["station_id"]).strip()
        url = str(row["download_url"]).strip()
        if not identity or not url or identity in ("<NA>", "nan") or url in ("<NA>", "nan"):
            raise ValueError("Climate file identity or download URL is missing.")
        if identity in options:
            if options[identity][1] != url:
                raise ValueError("Ambiguous climate file ID: " + identity)
            continue
        label = compact_dataset_label(row, identity, url, include_station=include_station)
        options[identity] = (pos, url, label)
        groups[label].append(identity)
    # Disambiguate only real collisions; stable ordering of the suffix is
    # independent of catalogue row order. Full ID remains visible below.
    reserved = set(groups)
    used = set()
    for label, identities in groups.items():
        for number, identity in enumerate(sorted(identities), 1):
            pos, url, _ = options[identity]
            resolved = label
            if len(identities) > 1:
                resolved = f"{label} · #{number}"
                while resolved in reserved or resolved in used:
                    resolved += "#"
            if resolved in used:
                raise ValueError("Ambiguous climate file label.")
            used.add(resolved)
            options[identity] = (pos, url, resolved)
    return options


def clear_file_selection(state, key):
    state.pop(key, None)
    state.pop(key + "_view_token", None)
    state.pop(key + "_view_signature", None)


def commit_file_selection(state, key, view_key, token, allowed):
    """Reject callbacks from stale native registrations and disallowed IDs."""
    if state.get(key + "_view_token") != token:
        return False
    if not view_key.endswith("__i18n_" + get_locale(state)):
        return False
    value = state.get(view_key)
    if value not in allowed:
        return False
    state[key] = value
    return True


def select_climate_file(area, state, label, catalog, *, key, include_station=False):
    """Render a native selector, return exactly the committed catalogue row."""
    if catalog.empty:
        clear_file_selection(state, key)
        return None
    options = file_options(catalog, include_station=include_station)
    choices = tuple(options)
    if not choices:
        clear_file_selection(state, key)
        return None
    current = state.get(key)
    if current not in options:
        current = choices[0]
    locale = get_locale(state)
    signature = sha256(json.dumps([locale, [(i, options[i][1], options[i][2]) for i in choices]],
                                  ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    new_generation = signature != state.get(key + "_view_signature")
    if new_generation:
        generation = int(state.get(key + "_generation", 0)) + 1
        state[key + "_generation"] = generation
        state[key + "_view_signature"] = signature
        state[key + "_view_token"] = sha256(f"{signature}:{generation}".encode()).hexdigest()
    token = state[key + "_view_token"]
    view_key = f"{key}_{token[:20]}__i18n_{locale}"
    state[key] = current
    if new_generation or state.get(view_key) != current:
        state[view_key] = current
    labels = {identity: options[identity][2] for identity in choices}
    area.selectbox(label, list(choices), index=choices.index(current), key=view_key,
                   format_func=labels.__getitem__, on_change=commit_file_selection,
                   args=(state, key, view_key, token, frozenset(choices)))
    # An independently rendered receipt exposes the exact server-owned ID;
    # neither a truncated native label nor its DOM text is authority.
    return catalog.iloc[options[current][0]]


def show_file_receipt(area, row, *, key):
    """Expose the selected ID separately from the compact dropdown."""
    with area.container(key=key + "_receipt"):
        area.caption("ID: " + str(row["station_id"]))
