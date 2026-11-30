"""Reload-safe final guidance patch for the composed GeoSphere source selector.

The contract-closure selector is intentionally the outermost source UI layer.
It must therefore be able to receive the raw variable table directly instead of
assuming that the older monthly-cleanup data-editor wrapper has already added
Category/Statistic/Notes columns. This patch makes the final layer own monthly
table decoration, the Core/Additional/All parameter-set selector, and the final
provider-facing presentation cleanup shared by the 10-minute/hourly resources.
"""
from __future__ import annotations
from .i18n.provider import provider_text

from contextlib import nullcontext
from typing import Any, Callable, Iterable

import pandas as pd

from . import source_parity_contract_closure as contract
from . import source_parity_monthly_cleanup as monthly_cleanup
from .climate_model import CANONICAL_VARIABLES
from .geosphere import GEOSPHERE_RESOURCES
from .geosphere_monthly import (
    MONTHLY_DATASET_PAGE,
    MONTHLY_DOI,
    MONTHLY_OFFICIAL_CONTEXT_EN,
    MONTHLY_RESOURCE_ID,
)


PARAMETER_SET_OPTIONS = (
    "Core variables",
    "Core + additional statistics",
    "All provider parameters",
)
PARAMETER_SET_KEY = "geosphere_monthly_parameter_catalogue_v2"
_RESOURCE_KEY = "geosphere_resource_id"
_RESOURCE_WIDGET_KEY = "_geosphere_resource_selector_widget_v1"
_TEN_MIN_RESOURCE_ID = "klima-v2-10min"
_HOURLY_RESOURCE_ID = "klima-v2-1h"
_ENGLISH_MEASURED_RESOURCE_IDS = frozenset({_TEN_MIN_RESOURCE_ID, _HOURLY_RESOURCE_ID})
_HOURLY_CONTEXT_PREFIX = "Official GeoSphere Austria availability context"
_HOURLY_SOURCE_PREFIX = "Authoritative source: GeoSphere Austria Stationsdaten-v2 (1 h)"
_MANUAL_STATION_HEADING = "#### Manual station selection"


def _english_measured_variable_table(data: Any, resource_id: str) -> Any:
    """Replace provider-language display labels with canonical English labels.

    Provider IDs, canonical IDs, units, selection state and row order are left
    untouched.  Only the human-facing ``Measured variable`` column is replaced.
    This keeps transport/scientific identity independent from UI language and is
    the contract needed by the future multilingual presentation layer.
    """
    if (
        str(resource_id) not in _ENGLISH_MEASURED_RESOURCE_IDS
        or not isinstance(data, pd.DataFrame)
        or not {"Provider", "Measured variable"}.issubset(data.columns)
    ):
        return data

    spec = GEOSPHERE_RESOURCES.get(str(resource_id))
    if spec is None:
        return data
    field_by_provider = spec.field_by_provider
    out = data.copy()
    for index, row in out.iterrows():
        provider = str(row.get("Provider", "") or "").strip()
        field = field_by_provider.get(provider)
        canonical = CANONICAL_VARIABLES.get(str(getattr(field, "canonical_name", "") or "")) if field else None
        if canonical is not None and str(canonical.description).strip():
            out.at[index, "Measured variable"] = str(canonical.description)
    return out


def _decorate_monthly_table(parity: Any, data: pd.DataFrame) -> pd.DataFrame:
    """Return the final human-readable monthly selector table from raw or decorated input."""
    try:
        decorated = monthly_cleanup._decorate_parameter_table(parity, data)
    except Exception:
        decorated = data.copy()

    out = decorated.copy()
    descriptors: list[Any] = []
    for _, row in out.iterrows():
        provider = str(row.get("Provider", "") or "")
        original_name = str(
            row.get("Original GeoSphere name", row.get("Measured variable", provider)) or provider
        )
        descriptor = monthly_cleanup._metadata_descriptor(
            parity,
            provider,
            original_name,
            str(row.get("Unit", "") or ""),
        )
        descriptors.append(descriptor)

    if "Category" not in out.columns:
        out["Category"] = [item.category for item in descriptors]
    if "Statistic" not in out.columns:
        out["Statistic"] = [item.statistic for item in descriptors]
    if "Notes" not in out.columns:
        out["Notes"] = [item.note for item in descriptors]
    if "Original GeoSphere name" not in out.columns:
        out["Original GeoSphere name"] = data["Measured variable"].astype(str)

    out["Role"] = [contract.monthly_catalogue_role(item) for item in descriptors]
    order = {"Core variable": 0, "Additional statistic": 1, "Other provider parameter": 2}
    out["_role"] = out["Role"].map(order).fillna(9)
    sort_columns = [column for column in ("_role", "Category", "Measured variable") if column in out.columns]
    if sort_columns:
        out = out.sort_values(sort_columns, kind="stable")
    return out.drop(columns=["_role", "_recommended"], errors="ignore")


def _install_guidance_safe(parity: Any) -> None:
    st = parity.st
    previous = parity._render_geosphere_resource_selector

    def selector(legacy: Any, original: Callable) -> None:
        real_info = st.info
        real_caption = st.caption
        real_write = st.write
        real_markdown = getattr(st, "markdown", None)
        markdown_available = callable(real_markdown)
        real_expander = st.expander
        real_radio = st.radio
        real_editor = st.data_editor
        real_selectbox = st.selectbox

        # Resolve the dataset widget before entering the older wrapper chain.
        # The visible widget owns a private Streamlit key; the effective resource
        # is copied explicitly into the legacy routing key before any wrapper is
        # entered. Keeping widget state and routing state separate is important:
        # the composed legacy chain still contains a (suppressed) selectbox call
        # using ``geosphere_resource_id``. Reusing that same key for the visible
        # widget allowed a 1m -> 1h browser transition to be rolled back to the
        # default 10-minute resource during the rerun even though the frontend
        # briefly displayed the hourly option.
        specs = list(parity.available_resource_specs())
        resource_ids = [str(spec.resource_id) for spec in specs]
        if not resource_ids:
            raise RuntimeError("GeoSphere resource registry is empty.")

        current_resource = str(st.session_state.get(_RESOURCE_KEY, resource_ids[0]))
        if current_resource not in resource_ids:
            current_resource = resource_ids[0]
        widget_resource = str(st.session_state.get(_RESOURCE_WIDGET_KEY, ""))
        if widget_resource and widget_resource not in resource_ids:
            del st.session_state[_RESOURCE_WIDGET_KEY]
            widget_resource = ""
        initial_resource = widget_resource if widget_resource in resource_ids else current_resource

        # On a widget-triggered rerun the private widget state is already updated
        # before the script starts. Commit it to the legacy routing key *before*
        # rendering any widget so nested wrappers cannot observe the previous
        # resource while the new Streamlit widget tree is being reconciled.
        st.session_state[_RESOURCE_KEY] = initial_resource

        selected_resource = real_selectbox(
            provider_text(st.session_state,"GeoSphere dataset"),
            resource_ids,
            index=resource_ids.index(initial_resource),
            format_func=lambda resource_id: provider_text(st.session_state,parity.resource_spec(resource_id).label),
            key=_RESOURCE_WIDGET_KEY,
            help=provider_text(st.session_state,"10-minute data are best for recent event/detail analysis. The 1-hour resource provides the long-term historical series and enters the same canonical hourly engine without resampling."),
        )
        selected_resource = str(selected_resource)
        # This key is no longer a widget key in this outer layer, so it can be
        # committed synchronously and all older wrappers observe the same route.
        st.session_state[_RESOURCE_KEY] = selected_resource

        seen_info: set[str] = set()
        seen_caption: set[str] = set()
        monthly_context = {"shown": False}
        hourly_context: dict[str, Any] = {"body": "", "shown": False}
        parameter_set_rendered = {"value": False}
        view = {
            "value": str(st.session_state.get(PARAMETER_SET_KEY, "Core variables"))
            if str(st.session_state.get(PARAMETER_SET_KEY, "Core variables")) in PARAMETER_SET_OPTIONS
            else "Core variables"
        }

        def selectbox(label: str, options: Iterable[Any], *args: Any, **kwargs: Any):
            values = list(options)
            if label == "GeoSphere dataset" and str(kwargs.get("key", "")) == _RESOURCE_KEY:
                return selected_resource
            return real_selectbox(label, values, *args, **kwargs)

        def info(body: Any, *args: Any, **kwargs: Any):
            text = str(body)
            if text.strip() == MONTHLY_OFFICIAL_CONTEXT_EN.strip():
                return None
            if text.startswith(_HOURLY_CONTEXT_PREFIX):
                if selected_resource == _HOURLY_RESOURCE_ID:
                    hourly_context["body"] = text
                    # Hourly context is deliberately re-rendered below the map
                    # as a collapsed expander instead of as a blue info panel.
                    return None
                if text in seen_info:
                    return None
                seen_info.add(text)
            return real_info(body, *args, **kwargs)

        def caption(body: Any, *args: Any, **kwargs: Any):
            text = str(body)
            if text.startswith("Official source: GeoSphere Austria Station Data-v2 (1 m)"):
                return None
            if text.startswith(_HOURLY_SOURCE_PREFIX):
                if selected_resource == _HOURLY_RESOURCE_ID:
                    # Rebuilt in English inside the hourly expander below.
                    return None
                if text in seen_caption:
                    return None
                seen_caption.add(text)
            return real_caption(body, *args, **kwargs)

        def render_hourly_context() -> None:
            if selected_resource != _HOURLY_RESOURCE_ID or bool(hourly_context["shown"]):
                return
            spec = GEOSPHERE_RESOURCES[_HOURLY_RESOURCE_ID]
            with real_expander(provider_text(st.session_state,"About this GeoSphere hourly dataset"), expanded=False):
                body = str(hourly_context.get("body", "") or "").strip()
                if body:
                    real_write(body)
                real_caption(
                    f"Official source: GeoSphere Austria Station Data-v2 (1 h) · {spec.doi} · {spec.dataset_page}"
                )
            hourly_context["shown"] = True

        def markdown(body: Any, *args: Any, **kwargs: Any):
            if selected_resource == _HOURLY_RESOURCE_ID and str(body).strip() in (_MANUAL_STATION_HEADING,provider_text(st.session_state,_MANUAL_STATION_HEADING)):
                # Mature UI closes the map/station-detail columns immediately
                # before this heading, so this is the deterministic under-map
                # insertion point requested by the presentation contract.
                render_hourly_context()
            if not callable(real_markdown):
                return None
            return real_markdown(body, *args, **kwargs)

        def write(body: Any, *args: Any, **kwargs: Any):
            if (
                str(st.session_state.get(_RESOURCE_KEY, "")) == MONTHLY_RESOURCE_ID
                and str(body).strip() == MONTHLY_OFFICIAL_CONTEXT_EN.strip()
            ):
                return None
            return real_write(body, *args, **kwargs)

        def expander(label: str, *args: Any, **kwargs: Any):
            if (
                str(st.session_state.get(_RESOURCE_KEY, "")) == MONTHLY_RESOURCE_ID
                and label == "About this GeoSphere monthly dataset"
            ):
                return nullcontext()
            return real_expander(label, *args, **kwargs)

        def render_parameter_set() -> str:
            if parameter_set_rendered["value"]:
                return view["value"]
            current = view["value"] if view["value"] in PARAMETER_SET_OPTIONS else "Core variables"
            selected = real_radio(
                "Parameter set",
                list(PARAMETER_SET_OPTIONS),
                index=list(PARAMETER_SET_OPTIONS).index(current),
                horizontal=True,
                key=PARAMETER_SET_KEY,
                help=(
                    "Core variables are canonical/building-climate quantities. Additional statistics are "
                    "provider-published monthly counts, extrema and indicators. All provider parameters also "
                    "shows fields without normalized Seasonal/Annual semantics."
                ),
            )
            view["value"] = str(selected)
            parameter_set_rendered["value"] = True
            return view["value"]

        def radio(label: str, options: Iterable[Any], *args: Any, **kwargs: Any):
            values = list(options)
            if label == "Parameter catalogue" and values == ["Recommended", "All parameters"]:
                render_parameter_set()
                # The final editor below performs the actual filtering; force the
                # legacy cleanup layer to pass its full vocabulary downstream.
                return "All parameters"
            return real_radio(label, values, *args, **kwargs)

        def editor(data: Any, *args: Any, **kwargs: Any):
            resource_id = str(st.session_state.get(_RESOURCE_KEY, ""))
            if resource_id in _ENGLISH_MEASURED_RESOURCE_IDS:
                translated = _english_measured_variable_table(data, resource_id)
                return real_editor(translated, *args, **kwargs)

            if not (
                resource_id == MONTHLY_RESOURCE_ID
                and isinstance(data, pd.DataFrame)
                and {"Provider", "Measured variable"}.issubset(data.columns)
            ):
                return real_editor(data, *args, **kwargs)

            if not monthly_context["shown"]:
                with real_expander("About this GeoSphere monthly dataset", expanded=False):
                    real_write(MONTHLY_OFFICIAL_CONTEXT_EN)
                    real_caption(
                        f"Official source: GeoSphere Austria Station Data-v2 (1 m) · {MONTHLY_DOI} · {MONTHLY_DATASET_PAGE}"
                    )
                monthly_context["shown"] = True

            selected_view = render_parameter_set()
            out = _decorate_monthly_table(parity, data)
            if selected_view == "Core variables":
                out = out.loc[out["Role"] == "Core variable"].copy()
            elif selected_view == "Core + additional statistics":
                out = out.loc[
                    out["Role"].isin(["Core variable", "Additional statistic"])
                ].copy()

            config = dict(kwargs.get("column_config") or {})
            config["Measured variable"] = st.column_config.TextColumn("Variable", width="large")
            config["Category"] = st.column_config.TextColumn("Category", width="medium")
            config["Statistic"] = st.column_config.TextColumn("Statistic", width="medium")
            config["Notes"] = st.column_config.TextColumn("Interpretation", width="large")
            config["Role"] = st.column_config.TextColumn("Role", width="medium")
            config["Canonical field"] = None
            if selected_view != "All provider parameters":
                config["Provider"] = None
                config["Original GeoSphere name"] = None
            else:
                config["Original GeoSphere name"] = st.column_config.TextColumn(
                    "Original GeoSphere name", width="large"
                )
            kwargs["column_config"] = config

            disabled = list(kwargs.get("disabled") or [])
            for name in ("Category", "Statistic", "Notes", "Role", "Original GeoSphere name"):
                if name not in disabled:
                    disabled.append(name)
            kwargs["disabled"] = disabled
            return real_editor(out, *args, **kwargs)

        st.info = info
        st.caption = caption
        st.write = write
        if markdown_available:
            st.markdown = markdown
        st.expander = expander
        st.radio = radio
        st.data_editor = editor
        st.selectbox = selectbox
        try:
            previous(legacy, original)
        finally:
            st.info = real_info
            st.caption = real_caption
            st.write = real_write
            if markdown_available:
                st.markdown = real_markdown
            st.expander = real_expander
            st.radio = real_radio
            st.data_editor = real_editor
            st.selectbox = real_selectbox

    parity._render_geosphere_resource_selector = selector


def patch_contract_guidance() -> None:
    """Replace the order-sensitive closure guidance installer before runtime installation."""
    contract._install_guidance = _install_guidance_safe
