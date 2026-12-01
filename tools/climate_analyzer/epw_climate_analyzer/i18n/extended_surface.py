"""Explicit presentation contracts for residual public analysis and source routes."""
from . import tr,get_locale
from .public_surface import shown as public_label
from .formatting import format_number,format_datetime
from .temperature_specific import mark_specific
from .chart_identity import freeze_chart_identity
from .humidity import quantity_with_unit
from .explorer import calendar_label
import numpy as np

LABELS = {
    "Joint probability density": "humidity.relation.density",
    "Threshold": "humidity.persistence.threshold",
    "Chart type": "explorer.chart_type",
    "Climate anomalies": "nav.anomalies",
    "Field": "historical.field",
    "Value": "explorer.value",
    "Country": "compare.country",
    "Region": "historical.region",
    "Dataset": "historical.dataset",
    "Station ID": "historical.station_id",
    "Latitude": "report.stats.latitude",
    "Longitude": "report.stats.longitude",
    "Elevation": "report.stats.elevation",
    "Mean": "stat.mean",
    "Median": "explorer.median",
    "Minimum": "stat.minimum",
    "Maximum": "stat.maximum",
    "Month": "explorer.month",
    "Year": "explorer.year",
    "Count": "solar.explorer.count",
    "Hours": "explorer.hours",
    "Records": "public.rows",
    "Two observable quantities are required.": "extended.two_quantities",
    "Correlation matrix": "extended.correlation",
    "Paired scatter": "extended.paired_scatter",
    "Quantities": "extended.quantities",
    "Select at least two quantities.": "extended.select_two",
    "Pairwise observed correlation": "extended.correlation_title",
    "Paired records": "extended.paired_records",
    "Pairwise Pearson correlation measures the direction and strength of linear association across at least three coincident observations. Each cell reports its own paired-record count.": "extended.correlation_method",
    "The selected quantities contain insufficient variation or coincident observations for a finite off-diagonal correlation.": "extended.correlation_undefined",
    "No coincident valid observations.": "extended.no_coincident",
    "No observable variables.": "extended.no_observable",
    "Event governing quantity": "extended.event_quantity",
    "No valid values.": "extended.no_valid_values",
    "Event type": "extended.event_type",
    "High": "extended.high",
    "Low": "extended.low",
    "Minimum event duration [h]": "extended.event_minimum",
    "No qualifying events.": "extended.no_events",
    "Event": "extended.event",
    "Context before and after [h]": "extended.event_context",
    "Coincident quantities": "extended.coincident_quantities",
    "Critical event · coincident source conditions": "extended.critical_title",
    "All displayed quantities retain their coincident observed timestamps; missing slots are not interpolated. Event ranked by integrated excess relative to the selected threshold.": "extended.critical_note",
    "Start": "extended.event_start",
    "End": "extended.event_end",
    "Duration [h]": "extended.event_duration",
    "Peak": "extended.event_peak",
    "Integrated threshold excess": "extended.event_excess",
    "Probability mass": "extended.probability_mass",
    "% of paired hours": "extended.paired_hours_pct",
    "% of paired records": "extended.paired_records_pct",
    "Load a real multi-year historical observation archive from Climate source to establish a reference climatology.": "extended.anomaly_load",
    "Load at least three historical years for a short-period reference; a 30-year reference is preferable.": "extended.anomaly_short",
    "The global Data filter selects target observations. The reference interval uses the full loaded archive at the same station, quality policy, source resolution and analysis clock.": "extended.anomaly_scope",
    "Climate quantity": "extended.climate_quantity",
    "Historical reference years": "extended.reference_years",
    "Select at least three reference years.": "extended.minimum_reference",
    "No target years remain in the Data filter.": "extended.no_target_years",
    "Target year": "extended.target_year",
    "Anomaly representation": "extended.anomaly_representation",
    "Absolute difference": "extended.absolute_difference",
    "Relative difference [%]": "extended.relative_difference",
    "Monthly anomaly bars": "extended.anomaly_bars",
    "Reference envelope": "extended.anomaly_envelope",
    "Year × month anomaly heat map": "extended.anomaly_heatmap",
    "Annual anomaly series": "extended.anomaly_annual",
    "Reference climatology and coverage": "extended.reference_coverage",
    "Reference sample counts count valid year-month aggregates. Hourly months require complete coverage; provider-native monthly records retain their published semantics. Annual values require all twelve months.": "extended.reference_counts",
    "Download absolute monthly anomalies CSV": "extended.download_anomalies",
    "percentage points": "extended.percentage_points",
    "g/kg dry air": "extended.dry_air_unit",
    "Reference P05–P95": "extended.reference_band",
    "Reference median": "extended.reference_median",
    "Reference mean": "extended.reference_mean",
    "Provider-native monthly values retain their published semantics.": "extended.anomaly_native",
    "Hourly months require full valid observation coverage, including leap days and the analysis clock.": "extended.anomaly_hourly",
    "Relative departure is 100 × (target − reference)/reference for positive reference totals.": "extended.anomaly_relative_method",
    "This is a selected short-period reference climatology.": "extended.anomaly_short_method",
    "Reference sample counts are retained for each calendar month; the selected interval does not by itself establish a certified standard climatological normal.": "extended.anomaly_normal_method",
    "Annual departures use the mean of complete annual reference aggregates; state means are weighted by calendar duration and totals are summed.": "extended.anomaly_annual_method",
    "Target years within the reference interval contribute to that reference.": "extended.anomaly_overlap",
    "Reference samples": "extended.sample_count",
    "A typical-year EPW represents a reference weather year. Load a multi-year historical observation archive to calculate historical climate anomalies.": "extended.anomaly_typical",
    "Select a reference interval spanning at least three years.": "extended.anomaly_err_reference",
    "No comparable complete target months in the selected year.": "extended.anomaly_err_month",
    "No comparable target months.": "extended.anomaly_err_no_months",
    "Annual anomalies require 12 valid months in each target year and at least three complete reference years.": "extended.anomaly_err_annual",
    "No reference month has at least three valid annual samples.": "extended.anomaly_err_no_ref",
    "The reference interval must lie within the loaded archive.": "extended.anomaly_err_bounds",
    "Search or zoom to a station, choose one of its available climate datasets, then load the EPW for analysis.": "extended.catalog_intro",
    "The versioned station catalog is empty. A reviewed catalog update is required before online station selection can be used.": "extended.catalog_empty",
    "No grouped station records are available for the current filters.": "extended.catalog_no_groups",
    "The clustered overview remains visible at lower zoom levels. At this zoom level or closer, Leaflet disables clustering and shows clickable violet station bubbles. This is handled inside one stable map, not by switching between two Streamlit map components.": "extended.catalog_zoom_help",
    "Maximum station groups rendered on map": "extended.catalog_max_groups",
    "The map renders one browser-side clustered marker per physical station group. If the filtered catalog is larger than this limit, refine the country, dataset, or search filters.": "extended.catalog_max_help",
    "Name": "extended.station_name",
    "Datasets": "extended.datasets",
    "Available climates": "extended.available_climates",
    "Source": "extended.source",
    "Catalog version": "extended.catalog_version",
    "Catalog snapshot": "extended.catalog_snapshot",
    "Download URL": "extended.download_url",
    "No downloadable climates were found for this station.": "extended.no_downloads",
    "Select and download this climate EPW": "extended.select_download",
    "Downloading and extracting EPW file...": "extended.downloading",
    "Search-result station groups": "extended.station_groups",
    "Use station group from list": "extended.use_group",
    "Source note: the public app reads a reviewed, versioned station catalog bundled with this release. Catalog crawling and refresh are maintenance operations outside user sessions. Selected EPW files are downloaded on demand from Climate.OneBuilding and are not bundled with this repository.": "extended.catalog_source_note",
    "GeoSphere metadata contain no selectable stations after normalization.": "extended.geosphere_no_selectable",
    "The station validity interval does not overlap the available historical date range.": "extended.station_validity_empty",
    "Data quality and EPW diagnostics": "extended.quality_epw",
    "EPW location header": "extended.epw_location",
    "Diagnostics": "extended.diagnostics",
    "Data-quality issue counts": "extended.quality_count_title",
    "Missing values by field": "extended.missing_field",
    "Header lines": "extended.header_lines",
    "City": "extended.city",
    "State": "extended.state",
    "UTC offset": "extended.utc_offset",
    "Elevation [m]": "extended.elevation_m",
    "Issue": "extended.issue",
    "Severity": "extended.severity",
    "warning": "extended.warning",
    "error": "extended.error",
    "Missing or EPW sentinel values": "extended.missing_issue",
    "Dew point above dry-bulb temperature": "extended.dew_issue",
    "Relative humidity outside 0...100%": "extended.rh_issue",
    "Wind direction outside 0...360 degrees": "extended.wind_issue",
    "Positive night-time GHI proxy check": "extended.ghi_issue",
    "No common EPW data-quality issues were detected by the built-in checks.": "extended.no_quality_issue",
    "Calculated climate statistics": "extended.calculated_statistics",
    "Source-neutral statistics below are calculated from the canonical hourly analysis frame and respect the active Data filter.": "extended.statistics_scope",
    "Overview statistic variable": "extended.statistic_variable",
    "Hottest days": "extended.hottest_days",
    "Coldest days": "extended.coldest_days",
    "Sum": "extended.sum_op",
    "field": "historical.field",
    "count": "solar.explorer.count",
    "missing_count": "historical.missing_count",
    "issue": "extended.issue",
    "severity": "extended.severity",
    "mean": "stat.mean",
    "min": "stat.minimum",
    "max": "stat.maximum",
    "median": "explorer.median"
}

def message(state,key,**values):
    return tr("extended."+key,locale=get_locale(state),**values)

def shown(state,value):
    if not isinstance(value,str):return value
    locale=get_locale(state)
    if locale=="en":return value
    key=LABELS.get(value)
    return tr(key,locale=locale) if key else public_label(state,value)

def table_display(state,table,*,label_columns=()):
    """Translate only known presentation headings and explicitly labelled cells."""
    out=table.copy()
    for col in label_columns:
        if col in out.columns:out[col]=out[col].map(lambda v:shown(state,v))
    return out.rename(columns=lambda c:shown(state,c))

def number(value,locale,decimals=0):
    return format_number(float(value),locale=locale,decimals=decimals,grouping=True)

def known_error(state,error):
    """Known application message grammar; opaque external errors remain intact."""
    return shown(state,str(error))

def correlation_display(fig,labels,r,n,pairs,locale):
    freeze_chart_identity(fig)
    state={"_ige_i18n_locale":locale}
    labels_shown=[quantity_with_unit(v,locale) for v in labels]
    fig.update_xaxes(tickmode="array",tickvals=labels,ticktext=labels_shown)
    fig.update_yaxes(tickmode="array",tickvals=labels,ticktext=labels_shown)
    trace=fig.data[0]
    # Display-only hover coordinates. r, counts and x/y categories stay canonical.
    trace.text=[[y+" / "+x for x in labels_shown] for y in labels_shown]
    trace.hovertemplate="%{text}<br>r %{z:.3f}<br>"+message(state,"paired_records")+" %{customdata}<extra></extra>"
    note=message(state,"correlation_method")
    if pairs:
        _,i,j=max(pairs)
        note+=" "+message(state,"correlation_strongest",x=labels_shown[i],y=labels_shown[j],r=number(r.iloc[i,j],locale,3),count=number(n.iloc[i,j],locale))
    else:note+=" "+message(state,"correlation_undefined")
    return mark_specific(fig,locale=locale,title_key="extended.correlation_title"),note

def event_display(fig,state):
    locale=get_locale(state)
    if locale=="en":return fig
    freeze_chart_identity(fig)
    names={str(t.name or ""):quantity_with_unit(str(t.name or ""),locale) for t in fig.data}
    return mark_specific(fig,locale=locale,title_key="extended.critical_title",names=names,labels=names)

def event_option(state,stamp,duration):
    locale=get_locale(state)
    if locale=="en":return f"{stamp} · {duration:g} h"
    return format_datetime(stamp,locale=locale,include_year=True)+" · "+number(duration,locale,1)+" h"

def anomaly_quantity(column,locale):
    from ..climate_anomalies import QUANTITIES
    from .scientific import quantity_label
    return QUANTITIES[column].label if locale=="en" else quantity_label(column,locale)

def anomaly_display(fig,a,column,start,end,view,year,relative,locale):
    """Use the existing result ledger, never re-evaluate the source archive."""
    from ..climate_anomalies import QUANTITIES,VIEWS,MIN_REFERENCE_YEARS,MIN_ENVELOPE_YEARS
    q=QUANTITIES[column];state={"_ige_i18n_locale":locale}
    def m(key,**values):return message(state,key,**values)
    def signed(value):
        return ("+" if value>=0 else "")+number(abs(value) if value==0 else value,locale,2)
    unit=shown(state,"%" if relative else q.anomaly_unit)
    quantity=anomaly_quantity(column,locale)
    ref=a["reference"];an=a["anomalies"]
    if relative:an=an.divide(ref["mean"].where(ref["mean"]>0),axis=1)*100
    if view==VIEWS[0]:
        s=an.loc[year]
        month=int(s.abs().idxmax())
        note=m("anomaly_month_note",year=str(year),count=number(s.notna().sum(),locale),
               value=signed(s.loc[month]),unit=unit,month=tr(f"calendar.month_{month}_long",locale=locale))
    elif view==VIEWS[1]:
        note=m("anomaly_envelope_note",year=str(year),count=number(ref.p05.notna().sum(),locale))
    elif view==VIEWS[2]:
        note=m("anomaly_heat_note",count=number(np.isfinite(an.to_numpy(dtype=float)).sum(),locale),years=number(len(an),locale))
    else:
        s=a["annual_anomalies"]
        if relative:s=s/a["annual_reference"]*100 if a["annual_reference"]>0 else s*np.nan
        note=m("anomaly_year_note",count=number(s.notna().sum(),locale),ref_count=number(a["annual_n"],locale),low=signed(s.min()),high=signed(s.max()),unit=unit)
    note+=" "+m("anomaly_method",start=str(start),end=str(end),minimum=str(MIN_REFERENCE_YEARS))
    note+=" "+m("anomaly_native" if a["native_monthly"] else "anomaly_hourly")
    if view==VIEWS[1]:note+=" "+m("anomaly_band_method",minimum=str(MIN_ENVELOPE_YEARS))
    if relative:note+=" "+m("anomaly_relative_method")
    note+=" "+m("anomaly_short_method" if end-start+1<30 else "anomaly_normal_method")
    if view==VIEWS[3]:note+=" "+m("anomaly_annual_method")
    note+=" "+m("anomaly_overlap")
    freeze_chart_identity(fig)
    raw_unit="%" if relative else q.anomaly_unit
    labels={"Month":shown(state,"Month"),"Year":shown(state,"Year"),
            f"Anomaly [{raw_unit}]":m("anomaly_axis",unit=unit),
            f"Annual anomaly [{raw_unit}]":m("annual_anomaly_axis",unit=unit),
            f"{q.label} [{q.unit}]":quantity+" ["+shown(state,q.unit)+"]"}
    names={str(t.name or ""):shown(state,str(t.name or "")) for t in fig.data}
    if view!=VIEWS[3]:
        import calendar
        months=[calendar.month_abbr[i] for i in range(1,13)]
        fig.update_xaxes(tickmode="array",tickvals=months,ticktext=[calendar_label(v,locale) for v in months])
    for t in fig.data:
        if t.type=="heatmap" and t.colorbar.title.text in labels:t.colorbar.title.text=labels[t.colorbar.title.text]
    return mark_specific(fig,locale=locale,title_key="extended.anomaly_title",title_values={"quantity":quantity,"view":shown(state,view),"start":str(start),"end":str(end)},names=names,labels=labels),note

def anomaly_table(state,table):
    if get_locale(state)=="en":return table
    loc=get_locale(state)
    keys={"mean":"stat.mean","median":"explorer.median","n":"extended.sample_count"}
    return table.rename(columns={c:tr(keys[c],locale=loc) for c in table.columns if c in keys})

def quality_note(state,issues,errors):
    if not issues:return message(state,"no_quality_issue")
    locale=get_locale(state)
    return message(state,"quality_issues_note",count=number(issues,locale),errors=number(errors,locale))

def quality_display(fig,state):
    """Translate legend/hover presentation; keep field IDs, counts and colours."""
    locale=get_locale(state)
    if locale=="en":return fig
    freeze_chart_identity(fig)
    names={str(t.name or ""):shown(state,str(t.name or "")) for t in fig.data}
    labels={v:shown(state,v) for v in ("Field","Count","severity","Severity")}
    for t in fig.data:
        old=str(t.name or "")
        if t.hovertemplate:
            t.hovertemplate=t.hovertemplate.replace("severity="+old,""+shown(state,"severity")+"="+names[old]).replace("field=",shown(state,"field")+"=").replace("count=",shown(state,"count")+"=")
    return mark_specific(fig,locale=locale,title_key="extended.quality_count_title",names=names,labels=labels)

def overview_statistic_display(fig,state,quantity,semantics):
    locale=get_locale(state)
    if locale=="en":return fig
    from .scientific import quantity_label
    q=quantity_label(quantity,locale)
    op=shown(state,{"sum":"Sum","min":"Minimum","max":"Maximum"}.get(semantics,"Mean"))
    return mark_specific(fig,locale=locale,title_key="extended.monthly_statistic_title",title_values={"quantity":q},labels={"Month":shown(state,"Month")}),message(state,"monthly_statistic_note",operation=op,quantity=q)
