"""R2.23 D1: degree-metric presentation only. Canonical calculation and chart data stay unchanged."""
from .translator import tr
from .formatting import format_number

ANALYSIS_KEYS = {
    "Temperature variable explorer": "temperature.analysis.variable",
    "Ground temperature": "temperature.analysis.ground",
    "Threshold conditions": "temperature.analysis.threshold",
    "Degree days": "temperature.analysis.degree_days",
    "Extreme days": "temperature.analysis.extreme",
}
METRIC_KEYS = {"Degree-hours": "temperature.degree.hours", "Degree-days": "temperature.degree.days"}
REPRESENTATION_KEYS = {"Period totals": "temperature.degree.totals", "Cumulative annual profile": "temperature.degree.cumulative"}
TRACE_KEYS = {
    "Heating degree-hours (HGT)": "temperature.degree.trace_hh",
    "Cooling degree-hours (KGT)": "temperature.degree.trace_ch",
    "Heating degree-days (HGT)": "temperature.degree.trace_hd",
    "Cooling degree-days (KGT)": "temperature.degree.trace_cd",
}
IDENTITY_META = "ige_i18n_chart_identity"
LOCALE_META = "ige_i18n_capture_locale"


def analysis_label(value, locale):
    return tr(ANALYSIS_KEYS[value], locale=locale)


def period_label(value, locale):
    return tr("period." + value.lower(), locale=locale)


def metric_label(value, locale):
    return tr(METRIC_KEYS[value], locale=locale)


def representation_label(value, locale):
    return tr(REPRESENTATION_KEYS[value], locale=locale)


def degree_values(h, hl, c, cl, locale):
    def fmt(x):
        text = f"{x:g}"
        return text if locale == "en" else text.replace(".", ",")
    return dict(h=fmt(h), hl=fmt(hl), c=fmt(c), cl=fmt(cl))


def localized_degree_finding(table, *, heating, cooling, metric, locale, h, hl, c, cl):
    values = degree_values(h, hl, c, cl, locale)
    method = ("method_hours" if metric == "Degree-hours" else
              "method_complete_days" if table.attrs.get("method") == "complete-daily-mean" else "method_days")
    unit = str(table.attrs.get("unit", "K·h" if metric == "Degree-hours" else "K·d"))
    text = tr("temperature.degree.finding", locale=locale, **values,
              heat=format_number(heating, locale=locale, grouping=True),
              cool=format_number(cooling, locale=locale, grouping=True), unit=unit,
              method=tr("temperature.degree." + method, locale=locale))
    if cl < c:
        text += tr("temperature.degree.negative", locale=locale, c=values["c"], cl=values["cl"])
    return text


def localize_degree_figure(fig, *, locale, aggregation, metric, h, hl, c, cl):
    if locale == "en":
        return fig
    meta = dict(fig.layout.meta or {})
    if LOCALE_META in meta:
        raise ValueError("Degree figure already localized")
    # Keep the canonical chart editor key (same title/trace/axes tuple as EN).
    meta[IDENTITY_META] = {
        "title": str(fig.layout.title.text or ""),
        "trace_names": [str(t.name or "") for t in fig.data],
        "axis_titles": {k: str(getattr(fig.layout, k).title.text or "")
                        for k in fig.layout._props if k in ("xaxis", "yaxis")},
    }
    meta[LOCALE_META] = locale
    fig.update_layout(meta=meta, title_text=tr("temperature.degree.title", locale=locale,
        aggregation=period_label(aggregation, locale), metric=metric_label(metric, locale),
        **degree_values(h, hl, c, cl, locale)),
        xaxis_title=tr("temperature.degree.period", locale=locale))
    for trace in fig.data:
        old = str(trace.name or "")
        if old not in TRACE_KEYS:
            raise ValueError("Unexpected degree trace: " + old)
        new = tr(TRACE_KEYS[old], locale=locale)
        trace.name = new
        # The canonical legendgroup remains untouched. Translate the known
        # Plotly Express hover labels, not the coordinates or customdata.
        if trace.hovertemplate:
            old_hover = str(trace.hovertemplate)
            trace.hovertemplate = old_hover.replace("Series="+old, tr("temperature.degree.series", locale=locale)+"="+new).replace("Period=", tr("temperature.degree.period", locale=locale)+"=").replace("Value=", tr("temperature.degree.value", locale=locale)+"=")
    return fig
