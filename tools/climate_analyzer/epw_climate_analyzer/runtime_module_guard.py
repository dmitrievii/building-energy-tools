"""Runtime compatibility guards for Streamlit hot-reload module state.

Streamlit can rerun a freshly updated ``app.py`` in a long-lived Python process
while package modules imported by the previous release remain in ``sys.modules``.
When a release changes a function call contract across files, that can leave the
new caller bound to an older callee implementation until the process restarts.

This module keeps that deployment concern separate from the scientific code. It
reloads only when the currently imported psychrometric modules do not expose the
API required by the current application source.
"""

from __future__ import annotations

import importlib
import inspect
from hashlib import sha256
from pathlib import Path
from types import ModuleType
from threading import RLock

_RUNTIME_GUARD_SOURCE_SHA256=sha256(Path(__file__).read_bytes()).hexdigest()


_REQUIRED_DISTRIBUTION_API = frozenset(
    {
        "add_climate_zone_traces",
        "psychrometric_axis_ranges",
    }
)
_REQUIRED_DISTRIBUTION_PARAMETERS = frozenset({"additional_coverages", "pressure_pa"})
_REQUIRED_COMPARISON_PARAMETERS = frozenset({"additional_contour_coverages", "show_givoni_overlay", "show_heat_index_overlay"})

_REQUIRED_CHART_PARAMETERS = frozenset(
    {
        "zone_coverage",
        "zone_interior_style",
        "show_core_zone",
        "additional_contour_coverages",
        "year_mode",
        "selected_years",
    }
)


def _missing_attributes(module: ModuleType, names: frozenset[str]) -> set[str]:
    return {name for name in names if not hasattr(module, name)}


def _missing_callable_parameters(module: ModuleType, name: str, required: frozenset[str]) -> set[str]:
    callable_object = getattr(module, name, None)
    if callable_object is None:
        return set(required)
    try:
        parameters = inspect.signature(callable_object).parameters
    except (TypeError, ValueError):
        return set(required)
    return set(required).difference(parameters)


def _missing_psychrometric_chart_parameters(module: ModuleType) -> set[str]:
    return _missing_callable_parameters(module, "psychrometric_chart", _REQUIRED_CHART_PARAMETERS)


def _missing_distribution_helper_parameters(module: ModuleType) -> set[str]:
    return _missing_callable_parameters(
        module,
        "add_climate_zone_traces",
        _REQUIRED_DISTRIBUTION_PARAMETERS,
    )


def _stale_source(module: ModuleType) -> bool:
    """Check the source on disk against the source loaded into this process."""
    source_path = getattr(module, "__file__", None)
    if not source_path:
        raise RuntimeError(f"Missing source path for required module {module.__name__}.")
    disk_hash = sha256(Path(source_path).read_bytes()).hexdigest()
    return getattr(module, "_RUNTIME_SOURCE_SHA256", None) != disk_hash


def _refresh_physical_core() -> bool:
    """Refresh changed psychrometrics + historical bindings once per deploy.

    Reload historical *only* when its source or the imported psychrometric
    callable changes, preserving canonical-hourly caches during normal reruns.
    """
    # The consistency module owns the independent ASHRAE saturation helper.
    # Refresh it *before* psychrometrics: the latter imports the helper by
    # value, so simply reloading the owner would leave an old callable bound.
    consistency = importlib.import_module("epw_climate_analyzer.psychrometric_consistency")
    consistency_changed = _stale_source(consistency)
    if consistency_changed:
        importlib.reload(consistency)

    psychrometrics = importlib.import_module("epw_climate_analyzer.psychrometrics")
    psychrometrics_changed = consistency_changed or _stale_source(psychrometrics)
    if psychrometrics_changed:
        psychrometrics = importlib.reload(psychrometrics)
    historical = importlib.import_module("epw_climate_analyzer.historical")
    if psychrometrics_changed or _stale_source(historical):
        importlib.reload(historical)
    return psychrometrics_changed


_REQUIRED_SOLAR_API = frozenset({
    "albedo_source_diagnostics",
    "source_ground_albedo",
    "surface_irradiance_components",
    "surface_irradiance_series",
    "orientation_annual_radiation",
    "orientation_tilt_matrix",
    "monthly_orientation_radiation",
})
_REQUIRED_SOLAR_ALBEDO_PARAMETERS = frozenset({"albedo"})


def ensure_current_solar_runtime() -> ModuleType:
    """Refresh an old, in-process solar implementation after a Streamlit deploy.

    The installed `app.py` can be newer than the cached `solar.py` module in
    Streamlit's long-lived Python worker. Validate both source fingerprint and
    the albedo-enabled function contract before using the module. Reload at
    most once if stale, then fail closed on a still-incompatible deployment.
    """
    solar = importlib.import_module("epw_climate_analyzer.solar")
    missing = _missing_attributes(solar, _REQUIRED_SOLAR_API)
    call_names = (
        "surface_irradiance_components",
        "surface_irradiance_series",
        "orientation_annual_radiation",
        "orientation_tilt_matrix",
        "monthly_orientation_radiation",
    )
    missing_signatures = {
        name: _missing_callable_parameters(solar, name, _REQUIRED_SOLAR_ALBEDO_PARAMETERS)
        for name in call_names
    }
    missing_signatures = {name: value for name, value in missing_signatures.items() if value}
    if _stale_source(solar) or missing or missing_signatures:
        solar = importlib.reload(solar)
        missing = _missing_attributes(solar, _REQUIRED_SOLAR_API)
        missing_signatures = {
            name: _missing_callable_parameters(solar, name, _REQUIRED_SOLAR_ALBEDO_PARAMETERS)
            for name in call_names
        }
        missing_signatures = {name: value for name, value in missing_signatures.items() if value}
    if _stale_source(solar) or missing or missing_signatures:
        raise RuntimeError(
            "Solar module runtime remains incompatible after reload: "
            f"missing={sorted(missing)}; signatures={missing_signatures}. "
            "Restart the Streamlit worker or redeploy the application."
        )
    return solar


def ensure_current_psychrometric_runtime() -> tuple[ModuleType, ModuleType]:
    """Return distribution/charts modules compatible with the current app call API.

    The dependency module is checked first because current ``charts.py`` imports
    the climate-zone helpers at module import time. If an older in-process
    ``psychrometric_distribution`` is retained, it must be refreshed before
    reloading ``charts``.

    No reload occurs during a normal fresh process. A reload is performed only
    when the imported module is demonstrably missing the API introduced by the
    current psychrometric integration release. Attribute presence alone is not
    sufficient: helper signatures are validated as well, because an older helper
    can keep the same name while lacking newly required keyword parameters. If
    the distribution dependency is refreshed, ``charts`` is refreshed as well
    so its imported helper references cannot remain bound to the previous
    distribution module implementation. The function fails closed if the
    expected API is still unavailable after reload.
    """
    physical_core_was_reloaded = _refresh_physical_core()

    distribution = importlib.import_module("epw_climate_analyzer.psychrometric_distribution")
    missing_distribution = _missing_attributes(distribution, _REQUIRED_DISTRIBUTION_API)
    missing_distribution_parameters = _missing_distribution_helper_parameters(distribution)
    distribution_was_reloaded = False
    if missing_distribution or missing_distribution_parameters:
        distribution = importlib.reload(distribution)
        distribution_was_reloaded = True
        missing_distribution = _missing_attributes(distribution, _REQUIRED_DISTRIBUTION_API)
        missing_distribution_parameters = _missing_distribution_helper_parameters(distribution)
    if missing_distribution or missing_distribution_parameters:
        details: list[str] = []
        if missing_distribution:
            details.append("missing attributes: " + ", ".join(sorted(missing_distribution)))
        if missing_distribution_parameters:
            details.append(
                "add_climate_zone_traces missing parameters: "
                + ", ".join(sorted(missing_distribution_parameters))
            )
        raise RuntimeError("Psychrometric distribution runtime API is stale after reload; " + "; ".join(details))

    charts = importlib.import_module("epw_climate_analyzer.charts")
    missing_parameters = _missing_psychrometric_chart_parameters(charts)
    charts_was_reloaded = False
    if physical_core_was_reloaded or distribution_was_reloaded or missing_parameters:
        charts = importlib.reload(charts)
        charts_was_reloaded = True
        missing_parameters = _missing_psychrometric_chart_parameters(charts)
    if missing_parameters:
        raise RuntimeError(
            "Psychrometric chart runtime API is stale after reload; missing parameters: "
            + ", ".join(sorted(missing_parameters))
        )

    comparison = importlib.import_module("epw_climate_analyzer.comparison")
    missing_compare = _missing_callable_parameters(
        comparison,
        "psychrometric_comparison_chart",
        _REQUIRED_COMPARISON_PARAMETERS,
    )
    if physical_core_was_reloaded or distribution_was_reloaded or charts_was_reloaded or missing_compare:
        comparison = importlib.reload(comparison)
        missing_compare = _missing_callable_parameters(
            comparison,
            "psychrometric_comparison_chart",
            _REQUIRED_COMPARISON_PARAMETERS,
        )
    if missing_compare:
        raise RuntimeError(
            "Psychrometric comparison runtime API is stale after reload; missing parameters: "
            + ", ".join(sorted(missing_compare))
        )

    return distribution, charts


def ensure_current_heatmap_runtime() -> ModuleType:
    """Refresh presentation dependencies before calling the heat-map API.

    Do not retry a failed calculation with an older signature: a derived
    matrix (e.g. energy-weighted shading reduction) cannot be reconstructed
    from the source column alone.
    """
    theme = importlib.import_module("epw_climate_analyzer.chart_theme")
    theme_changed = _stale_source(theme)
    if theme_changed:
        theme = importlib.reload(theme)
    charts = importlib.import_module("epw_climate_analyzer.charts")
    required = frozenset({"matrix_override"})
    missing = _missing_callable_parameters(charts, "temporal_heatmap_chart", required)
    if theme_changed or _stale_source(charts) or missing:
        charts = importlib.reload(charts)
    if _stale_source(theme) or _stale_source(charts) or _missing_callable_parameters(charts, "temporal_heatmap_chart", required):
        raise RuntimeError("Heat-map runtime is incompatible after refresh. Restart the Streamlit worker.")
    return charts


_LEGEND_RUNTIME_LOCK = RLock()
_LEGEND_RUNTIME_MODULES = ("dynamic_heatmap_legend", "heatmap_presentation", "chart_presentation")
_LEGEND_RUNTIME_VERIFIED = {}


def ensure_current_legend_runtime() -> ModuleType:
    """Verify active presentation code, not just files on disk.

    A Streamlit worker can retain pre-release modules and the old global
    plotly_chart closure. Refresh the three presentation-only owners in
    dependency order once per changed source generation. The global wrapper
    installer compares the loaded source identity and rebinds to its original
    Streamlit callable instead of nesting wrappers.
    """
    with _LEGEND_RUNTIME_LOCK:
        for name in _LEGEND_RUNTIME_MODULES:
            module = importlib.import_module("epw_climate_analyzer." + name)
            path = Path(module.__file__)
            st = path.stat()
            token = (st.st_mtime_ns, st.st_size, st.st_ino, getattr(module, "__spec__", None),
                     getattr(module, "_RUNTIME_SOURCE_SHA256", None))
            if _LEGEND_RUNTIME_VERIFIED.get(name) != token:
                if _stale_source(module):
                    module = importlib.reload(module)
                if _stale_source(module):
                    raise RuntimeError("Heatmap legend runtime could not be refreshed: " + name)
                _LEGEND_RUNTIME_VERIFIED[name] = (
                    st.st_mtime_ns, st.st_size, st.st_ino, getattr(module, "__spec__", None),
                    module._RUNTIME_SOURCE_SHA256)
        return module
