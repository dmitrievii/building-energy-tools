"""Global presentation settings for every Plotly chart in Climate Analyzer.

Scientific chart builders own data, traces and scientific semantics. This module
owns only presentation: chart canvas, font sizing and browser image-export
settings. The Streamlit ``plotly_chart`` entrypoint is wrapped once so existing
and future charts inherit the same presentation contract without page-specific
patches.
"""

from __future__ import annotations
from hashlib import sha256 as _legend_source_sha256
from pathlib import Path as _LegendSourcePath
_RUNTIME_SOURCE_SHA256 = _legend_source_sha256(_LegendSourcePath(__file__).read_bytes()).hexdigest()
from .i18n.settings import setting_text, setting_message
from .i18n.widgets import localized_selectbox, localized_scalar

from dataclasses import dataclass, replace
import math
from contextlib import contextmanager
import textwrap
from typing import Any, Mapping, MutableMapping


RUNTIME_PRESENTATION_SCHEMA="MEM-PERF-R11-TURNTABLE"

CANVAS_AUTO = "Auto"
CANVAS_WIDE = "16:9 — Wide"
CANVAS_PRESENTATION = "4:3 — Presentation"
CANVAS_SQUARE = "1:1 — Square"
CANVAS_PORTRAIT = "3:4 — Portrait"
CANVAS_CUSTOM = "Custom"

CANVAS_OPTIONS = (
    CANVAS_AUTO,
    CANVAS_WIDE,
    CANVAS_PRESENTATION,
    CANVAS_SQUARE,
    CANVAS_PORTRAIT,
    CANVAS_CUSTOM,
)

# Dimensions define the deterministic presentation/export canvas. The display
# width control scales these dimensions; changing the browser width no longer
# needs to be used as a chart-composition tool.
CANVAS_DIMENSIONS: dict[str, tuple[int, int]] = {
    CANVAS_WIDE: (1280, 720),
    CANVAS_PRESENTATION: (1200, 900),
    CANVAS_SQUARE: (900, 900),
    CANVAS_PORTRAIT: (900, 1200),
}

BACKGROUND_WHITE = "White"
BACKGROUND_TRANSPARENT = "Transparent"
BACKGROUND_OPTIONS = (BACKGROUND_WHITE, BACKGROUND_TRANSPARENT)
DEFAULT_BACKGROUND = BACKGROUND_WHITE
TRANSPARENT_COLOR = "rgba(0,0,0,0)"

DEFAULT_CANVAS = CANVAS_AUTO
DEFAULT_WIDTH_PERCENT = 100
DEFAULT_HEIGHT_PERCENT = 115
DEFAULT_FONT_SIZE = 18
DEFAULT_EXPORT_SCALE = 2
DEFAULT_CUSTOM_WIDTH = 1200
DEFAULT_CUSTOM_HEIGHT = 800

KEY_CANVAS = "chart_presentation_canvas"
KEY_WIDTH = "chart_presentation_width_percent"
KEY_HEIGHT = "chart_presentation_height_percent"
KEY_FONT = "chart_presentation_font_size"
KEY_BACKGROUND = "chart_presentation_background"
KEY_EXPORT_SCALE = "chart_presentation_export_scale"
KEY_CUSTOM_WIDTH = "chart_presentation_custom_width"
KEY_CUSTOM_HEIGHT = "chart_presentation_custom_height"
EXTRA_DEFAULTS = {"show_title": True, "show_legend": True, "legend_position": "Auto", "show_grid": True,
                  "line_scale": 1.0, "export_format": "PNG", "north_rotation": 0,
                  "axis_title": "", "axis_min": 0.0, "axis_max": 100.0,
                  "heatmap_mode":"Tiles","contour_interval":0.0,"contour_labels":True,
                  "contour_width":0.25,"contour_contrast":"Auto"}

def _key(name):
    return "chart_presentation_" + name


@dataclass(frozen=True)
class ChartPresentationSettings:
    canvas: str = DEFAULT_CANVAS
    width_percent: int = DEFAULT_WIDTH_PERCENT
    font_size: int = DEFAULT_FONT_SIZE
    export_scale: int = DEFAULT_EXPORT_SCALE
    custom_width: int = DEFAULT_CUSTOM_WIDTH
    custom_height: int = DEFAULT_CUSTOM_HEIGHT
    background: str = DEFAULT_BACKGROUND
    show_title: bool = True
    show_legend: bool = True
    show_grid: bool = True
    line_scale: float = 1.0
    export_format: str = "PNG"
    north_rotation: int = 0
    axis_title: str = ""
    axis_min: float = 0.0
    axis_max: float = 100.0
    heatmap_geometry: str = "Cartesian"
    heatmap_arrangement: str = "Calendar angle"
    heatmap_mode: str = "Tiles"
    contour_interval: float = 0.0
    contour_labels: bool = True
    contour_width: float = 0.25
    contour_contrast: str = "Auto"
    boundary_guides: bool = True
    height_percent: int = DEFAULT_HEIGHT_PERCENT
    legend_position: str = "Auto"

    @property
    def transparent(self) -> bool:
        return self.background == BACKGROUND_TRANSPARENT

    @property
    def is_auto(self) -> bool:
        return self.canvas == CANVAS_AUTO

    def base_dimensions(self) -> tuple[int, int] | None:
        if self.canvas == CANVAS_AUTO:
            return None
        if self.canvas == CANVAS_CUSTOM:
            return max(320, int(self.custom_width)), max(240, int(self.custom_height))
        return CANVAS_DIMENSIONS[self.canvas]

    def display_dimensions(self) -> tuple[int, int] | None:
        base = self.base_dimensions()
        if base is None:
            return None
        factor = max(0.5, min(1.0, float(self.width_percent) / 100.0))
        return max(320, round(base[0] * factor)), max(240, round(base[1] * factor))

    def export_dimensions(self) -> tuple[int, int] | None:
        """Return the unscaled target canvas used by Plotly image export."""
        return self.base_dimensions()


def settings_from_state(state: Mapping[str, Any]) -> ChartPresentationSettings:
    canvas = str(state.get(KEY_CANVAS, DEFAULT_CANVAS))
    if canvas not in CANVAS_OPTIONS:
        canvas = DEFAULT_CANVAS
    background = state.get(KEY_BACKGROUND, DEFAULT_BACKGROUND)
    if background not in BACKGROUND_OPTIONS:
        background = DEFAULT_BACKGROUND
    return ChartPresentationSettings(
        canvas=canvas,
        background=background,
        width_percent=int(state.get(KEY_WIDTH, DEFAULT_WIDTH_PERCENT)),
        height_percent=int(state.get(KEY_HEIGHT, DEFAULT_HEIGHT_PERCENT)),
        font_size=int(state.get(KEY_FONT, DEFAULT_FONT_SIZE)),
        export_scale=int(state.get(KEY_EXPORT_SCALE, DEFAULT_EXPORT_SCALE)),
        custom_width=int(state.get(KEY_CUSTOM_WIDTH, DEFAULT_CUSTOM_WIDTH)),
        custom_height=int(state.get(KEY_CUSTOM_HEIGHT, DEFAULT_CUSTOM_HEIGHT)),
        **{name: (default if name in ("axis_title","axis_min","axis_max") else state.get(_key(name), default))
           for name, default in EXTRA_DEFAULTS.items()},
    )


def reset_state(state: MutableMapping[str, Any]) -> None:
    state[KEY_CANVAS] = DEFAULT_CANVAS
    state[KEY_WIDTH] = DEFAULT_WIDTH_PERCENT
    state[KEY_HEIGHT] = DEFAULT_HEIGHT_PERCENT
    state[KEY_FONT] = DEFAULT_FONT_SIZE
    state[KEY_BACKGROUND] = DEFAULT_BACKGROUND
    state[KEY_EXPORT_SCALE] = DEFAULT_EXPORT_SCALE
    state[KEY_CUSTOM_WIDTH] = DEFAULT_CUSTOM_WIDTH
    state[KEY_CUSTOM_HEIGHT] = DEFAULT_CUSTOM_HEIGHT
    for name, default in EXTRA_DEFAULTS.items():
        state[_key(name)] = default
    state[_key("underlay_enabled")] = False


def reset_appearance(state):
    """Reset only the global appearance; retain background and chart-local state."""
    for key,value in ((KEY_CANVAS,DEFAULT_CANVAS),(KEY_WIDTH,DEFAULT_WIDTH_PERCENT),
                      (KEY_HEIGHT,DEFAULT_HEIGHT_PERCENT),(KEY_FONT,DEFAULT_FONT_SIZE),(KEY_BACKGROUND,DEFAULT_BACKGROUND),
                      (KEY_CUSTOM_WIDTH,DEFAULT_CUSTOM_WIDTH),(KEY_CUSTOM_HEIGHT,DEFAULT_CUSTOM_HEIGHT)):
        state[key]=value
    for name in ("show_title","show_legend","legend_position","show_grid","line_scale","north_rotation","axis_title","axis_min","axis_max"):
        state[_key(name)]=EXTRA_DEFAULTS[name]

def reset_underlay_position(state):
    for name,value in (("underlay_scale",1.),("underlay_x",0.),("underlay_y",0.),("underlay_rotation",0),("underlay_opacity",.75)):
        state[_key(name)]=value

def ensure_default_state(state: MutableMapping[str, Any]) -> None:
    """Seed widget state once so controls never fight explicit widget defaults."""
    state.setdefault(KEY_CANVAS, DEFAULT_CANVAS)
    state.setdefault(KEY_WIDTH, DEFAULT_WIDTH_PERCENT)
    state.setdefault(KEY_HEIGHT, DEFAULT_HEIGHT_PERCENT)
    state.setdefault(KEY_FONT, DEFAULT_FONT_SIZE)
    state.setdefault(KEY_BACKGROUND, DEFAULT_BACKGROUND)
    state.setdefault(KEY_EXPORT_SCALE, DEFAULT_EXPORT_SCALE)
    state.setdefault(KEY_CUSTOM_WIDTH, DEFAULT_CUSTOM_WIDTH)
    state.setdefault(KEY_CUSTOM_HEIGHT, DEFAULT_CUSTOM_HEIGHT)
    for name, default in EXTRA_DEFAULTS.items():
        state.setdefault(_key(name), default)
    for name,value in (("underlay_enabled",False),("underlay_scale",1.),
                       ("underlay_x",0.),("underlay_y",0.),("underlay_rotation",0),
                       ("underlay_opacity",.75)):
        state.setdefault(_key(name),value)


def _set_font_size(font: Any, size: int) -> None:
    if font is None:
        return
    try:
        font.size = size
    except Exception:
        pass


def _set_axis_font(axis: Any, size: int) -> None:
    if axis is None:
        return
    _set_font_size(getattr(axis, "tickfont", None), size)
    title = getattr(axis, "title", None)
    _set_font_size(getattr(title, "font", None), size)


def _set_colorbar_font(colorbar: Any, size: int) -> None:
    if colorbar is None:
        return
    _set_font_size(getattr(colorbar, "tickfont", None), size)
    title = getattr(colorbar, "title", None)
    _set_font_size(getattr(title, "font", None), size)


def _apply_legend_position(fig, settings):
    """Move a single active categorical legend without changing trace grouping."""
    position = settings.legend_position
    layout = fig.layout
    if position == "Auto" or layout.showlegend is False:
        return
    active = {getattr(t, "legend", None) or "legend" for t in fig.data
              if getattr(t, "showlegend", None) is not False
              and getattr(t, "visible", None) is not False
              and "showlegend" in getattr(t, "_valid_props", ())}
    if len(active) != 1:
        return
    legend = getattr(layout, next(iter(active)))
    positions = {
        "Top": dict(orientation="h", x=.5, y=1.02, xanchor="center", yanchor="bottom"),
        "Bottom": dict(orientation="h", x=.5, y=-.15, xanchor="center", yanchor="top"),
        "Left": dict(orientation="v", x=-.02, y=1, xanchor="right", yanchor="top"),
        "Right": dict(orientation="v", x=1.02, y=1, xanchor="left", yanchor="top"),
        "Inside": dict(orientation="v", x=.98, y=.98, xanchor="right", yanchor="top"),
    }
    if position not in positions:
        return
    legend.update(xref="paper", yref="paper", **positions[position])
    layout.margin.autoexpand = True
    if position == "Top":
        layout.title.automargin = True
        layout.margin.t = max(layout.margin.t or 0, 3 * settings.font_size + 45)


def _space_external_legends(fig: Any, settings: ChartPresentationSettings, size: int) -> None:
    """One external horizontal legend must not compete with a Cartesian title.

    Preserve intentional internal/side legends and multiple independently
    positioned legends. Reuse the below-plot spacing contract for the ordinary
    title/above-plot-legend collision.
    """
    layout=fig.layout
    props=getattr(layout,"_props",{}) or {}
    legends=[getattr(layout,k) for k in props if str(k).startswith("legend")
             and getattr(getattr(layout,k),"orientation",None)=="h"]
    if settings.legend_position == "Auto" and layout.showlegend is not False and layout.title.text and "xaxis" in props and len(legends)==1:
        legend=legends[0]
        if legend.yref!="container" and legend.y is not None and legend.y>=1:
            legend.y=-.15
            legend.yanchor="top"
            layout.title.automargin=True
    _space_bottom_legends(fig,settings,size)


def _space_bottom_legends(fig: Any, settings: ChartPresentationSettings, size: int) -> None:
    """Separate below-plot horizontal legends from scientific axis labels.

    Explicitly anchored in-plot/side legends are left alone. Moving a legend
    from negative paper coordinates to the bottom of its container decouples
    its position from changes in the plot-area height. Reserve rows in pixels
    for the active font when canvas dimensions are known.
    """
    layout = fig.layout
    if layout.showlegend is False:
        return
    props = getattr(layout, "_props", {}) or {}
    bottom = []
    for key in props:
        if not str(key).startswith("legend"):
            continue
        legend = getattr(layout, key, None)
        if legend is None or legend.orientation != "h" or getattr(legend, "visible", None) is False:
            continue
        y = legend.y
        is_bottom = (legend.yref == "container" and y is not None and y <= 0.10
                     or legend.yref != "container" and y is not None
                     and (y < 0 or (y == 0 and legend.yanchor == "top")))
        if is_bottom:
            bottom.append((key, legend))
    # Multiple independently positioned bottom legends are intentional;
    # avoid collapsing their distinct positions into one.
    if len(bottom) != 1:
        return
    key, legend = bottom[0]
    traces = [t for t in fig.data
              if getattr(t, "showlegend", None) is not False
              and getattr(t, "visible", None) is not False
              and (getattr(t, "legend", None) or "legend") == key]
    if not traces:
        return

    tick_lines = 1
    titled = False
    for name in props:
        if not str(name).startswith("xaxis"):
            continue
        axis = getattr(layout, name, None)
        if axis is None or axis.visible is False or axis.side == "top":
            continue
        axis.automargin = True
        if axis.title.text:
            axis.title.standoff = max(int(axis.title.standoff or 0), 14, size)
            titled = True
        if axis.ticktext is not None:
            tick_lines = max(tick_lines, max((str(t).count("<br>") + 1 for t in axis.ticktext), default=1))
    dimensions = settings.display_dimensions()
    # For unknown width reserve the worst-case one-entry-per-row legend
    # without inventing a viewport width. Native legend overflow remains active.
    width = dimensions[0] if dimensions else layout.width
    height = dimensions[1] if dimensions else int(layout.height or 450)
    margin = layout.margin
    usable_width = max(160, width - int(margin.l or 65) - int(margin.r or 35)) if width else None
    title = legend.title.text or ""
    widths = [42 + math.ceil(len(str(t.name or "")) * size * 0.60)
              for t in traces]
    if title:
        widths.insert(0, 25 + math.ceil(len(title) * size * 0.60))
    rows, occupied = 1, 0
    for item in widths:
        if occupied and (usable_width is None or occupied + item > usable_width):
            rows += 1
            occupied = 0
        occupied += item
    axis_room = tick_lines * (size + 6) + (2 * size + 14 if titled else 8)
    legend_room = rows * (size + 12) + 18
    # Very dense legends must not consume the entire fixed canvas. Plotly's
    # legend overflow handling remains available for those cases.
    reserve = min(axis_room + legend_room, max(axis_room + size + 12, int(height * 0.46)))
    margin.b = max(int(margin.b or 0), int(reserve))
    legend.yref = "container"
    legend.y = 0.01
    legend.yanchor = "bottom"


@contextmanager
def responsive_external_labels(fig, settings, *, wrap_title=True):
    """Publication-only wrapping for the single external horizontal legend.

    Responsive legends use a conservative entry budget; explicit
    canvases use their actual width. Titles are independent. Preserve complete names, font sizes,
    data, hover payloads, and the original figure for report/export capture.
    Plotly's native scrolling remains available for exceptionally dense
    legends; never grow the canvas in proportion to an unbounded trace count.
    """
    layout=fig.layout
    props=getattr(layout,"_props",{}) or {}
    legends=[(k,getattr(layout,k)) for k in props if str(k).startswith("legend")
             and getattr(getattr(layout,k),"orientation",None)=="h"]
    if layout.showlegend is False or len(legends)!=1 or "xaxis" not in props:
        yield fig
        return
    key,legend=legends[0]
    if legend.yref!="container" or legend.y is None or legend.y>.1:
        yield fig
        return
    dims=settings.display_dimensions()
    # Unknown-width legends need a portable entry budget because Plotly 5.24
    # cannot wrap individual SVG legend entries at browser resize. This budget
    # applies only to legend labels, never to chart titles or plot width.
    width=int(dims[0] if dims else layout.width or 320)
    size=max(8,min(26,int(settings.font_size)))
    def wrap(value,font,padding):
        # Existing rich text is owned by its builder/user, not reinterpreted.
        if not value or "<" in value or ">" in value:return value
        limit=max(8,int((width-padding)/(font*.80)))
        if len(value)<=limit:return value
        return "<br>".join(textwrap.wrap(value,width=limit,break_long_words=True,
                          break_on_hyphens=False,replace_whitespace=False))
    traces=[t for t in fig.data if getattr(t,"showlegend",None) is not False
            and getattr(t,"visible",None) is not False
            and (getattr(t,"legend",None) or "legend")==key]
    originals=[(t,t.name) for t in traces]
    old_title=layout.title.to_plotly_json()
    old_margin=layout.margin.to_plotly_json()
    old_legend=legend.to_plotly_json()
    old_height=layout.height
    title=wrap(layout.title.text,size+3,48) if wrap_title else layout.title.text
    names=[wrap(t.name,size,60) for t in traces]
    legend_title=wrap(legend.title.text,size,60)
    if dims is not None and title==layout.title.text and legend_title==legend.title.text and all(n==t.name for t,n in zip(traces,names)):
        yield fig
        return
    try:
        for t,n in zip(traces,names):t.name=n
        legend.title.text=legend_title
        layout.title.text=title
        lines=lambda value: str(value or "").count("<br>")+1
        title_lines=lines(title) if title else 0
        # Reserve complete wrapped rows for ordinary legends; use Plotly's
        # scrolling rather than an arbitrarily enormous canvas for dense ones.
        label_lines=sum(lines(n) for n in names)+(lines(legend_title) if legend_title else 0)
        legend_room=min(label_lines*(size+10)+25, max(320,int(old_height or 450)*2))
        axis_room=3*size+42
        title_room=title_lines*(size+11)+42 if title_lines else 0
        if settings.is_auto:
            layout.height=max(int(old_height or 450),title_room+legend_room+axis_room+220)
        height=int(layout.height or 450)
        legend_room=min(legend_room,max(40,height-title_room-axis_room-140))
        layout.margin.b=max(int(layout.margin.b or 0),legend_room+axis_room)
        # Plotly 5.24 computes bottom-anchor translation from an incomplete
        # single-line legend height. A top anchor at our reserved pixel band
        # is stable for both wrapped and unwrapped rows and all viewport widths.
        legend.yref="container"
        legend.yanchor="top"
        legend.y=min(.95,(legend_room+12)/height)
        if title_lines>1:
            layout.margin.t=max(int(layout.margin.t or 0),title_room)
            layout.title.update(automargin=True, y=1-(size+12)/height, yanchor="top", yref="container")
        yield fig
    finally:
        for t,n in originals:t.name=n
        layout.title=old_title
        layout.margin=old_margin
        setattr(layout,key,old_legend)
        layout.height=old_height


def _apply_background(layout: Any, color: str, traces=()) -> None:
    """Change only canvas and subplot backgrounds, not analytical fills.

    Discover both explicit layout subplots and implicit trace references, so
    bare polar/3D figures and multiple subplot figures inherit the same setting.
    """
    layout.paper_bgcolor = color
    layout.plot_bgcolor = color
    names = set(getattr(layout, "_props", {}) or {})
    names.add("legend")
    for trace in traces:
        props = getattr(trace, "_props", {}) or {}
        kind = getattr(trace, "type", "")
        if kind in {"scatterpolar", "scatterpolargl", "barpolar"}:
            names.add(props.get("subplot") or "polar")
        elif kind in {"scatter3d", "mesh3d", "surface", "cone", "streamtube",
                      "volume", "isosurface"}:
            names.add(props.get("scene") or "scene")
        elif kind in {"scatterternary"}:
            names.add(props.get("subplot") or "ternary")
        if props.get("legend"):
            names.add(props["legend"])
        # Only modify existing colourbars; no new scales on ordinary traces.
        if isinstance(props.get("marker"), Mapping) and "colorbar" in props["marker"]:
            trace.marker.colorbar.bgcolor = color
        if "colorbar" in props:
            trace.colorbar.bgcolor = color
    for name in sorted(names):
        # Plotly compound getters can lazily instantiate objects/validators.
        # Do not access layout properties this pass cannot modify.
        if not name.startswith(("polar", "ternary", "scene", "legend", "geo", "coloraxis")):
            continue
        item = getattr(layout, name, None)
        if item is None:
            continue
        if name.startswith(("polar", "ternary", "scene", "legend", "geo")):
            if hasattr(item, "bgcolor"):
                item.bgcolor = color
            if name.startswith("scene"):
                for axis_name in ("xaxis", "yaxis", "zaxis"):
                    getattr(item, axis_name).backgroundcolor = color
        elif name.startswith("coloraxis"):
            item.colorbar.bgcolor = color


def _apply_extra_presentation(fig: Any, settings: ChartPresentationSettings) -> None:
    """Opt-in styling; scientific axes, geometry and data are not transformed."""
    layout = fig.layout
    if not settings.show_title:
        layout.title.text = ""
    if not settings.show_legend:
        layout.showlegend = False
    names = set(getattr(layout, "_props", {}) or {})
    names.update(("xaxis", "yaxis"))
    meta = layout.meta if isinstance(layout.meta, dict) else {}
    target = "" if meta.get("fixed_physical_axis_relationship") else settings.axis_title.strip()
    bounds_valid = (math.isfinite(settings.axis_min) and math.isfinite(settings.axis_max)
                    and settings.axis_min < settings.axis_max)
    for name in sorted(names):
        if not name.startswith(("xaxis", "yaxis", "polar", "scene")):
            continue
        # Default grid and no explicit range/rotation require no access.
        if settings.show_grid and not (
            (target and bounds_valid and name.startswith(("xaxis", "yaxis")))
            or (settings.north_rotation and meta.get("compass_polar") is True and name.startswith("polar"))
        ):
            continue
        item = getattr(layout, name, None)
        if item is None:
            continue
        if name.startswith(("xaxis", "yaxis")):
            if not settings.show_grid:
                item.showgrid = False
            # Only an explicitly matching numeric axis is eligible. Exclude
            # date, categorical, log and aspect-constrained physical axes.
            if (target and bounds_valid and item.title.text == target
                and item.type in (None, "linear") and not item.scaleanchor
                and not item.matches and item.autorange != "reversed"
                and not any(getattr(getattr(layout,n,None),"scaleanchor",None)
                            in (name.replace("axis",""),) for n in names
                            if n.startswith(("xaxis","yaxis")))):
                # Implicit axis type can be categorical or date. Inspect the
                # actual coordinates routed to this axis before setting range.
                coord = name[0]
                axisref = name.replace("axis", "")
                traces = [tr for tr in fig.data if
                          (getattr(tr, coord+"axis",None) or coord) == axisref
                          and getattr(tr,coord,None) is not None]
                from itertools import islice
                samples = [v for tr in traces for v in islice(getattr(tr,coord),8) if v is not None]
                from numbers import Real
                if samples and all(isinstance(v,Real) for v in samples):
                    item.range = [settings.axis_min, settings.axis_max]
                    item.autorange = False
        elif name.startswith("polar"):
            if not settings.show_grid:
                item.angularaxis.showgrid = False
                item.radialaxis.showgrid = False
            meta = layout.meta if isinstance(layout.meta, dict) else {}
            # Compass rotations change presentation only. Monthly roses and
            # other non-directional polars retain their calendar reference.
            if settings.north_rotation and meta.get("compass_polar") is True:
                item.angularaxis.rotation = ((item.angularaxis.rotation
                    if item.angularaxis.rotation is not None else 90)
                    - settings.north_rotation) % 360
        elif name.startswith("scene") and not settings.show_grid:
            for axis in (item.xaxis,item.yaxis,item.zaxis):
                axis.showgrid=False
    if settings.line_scale != 1.0:
        for trace in fig.data:
            props = getattr(trace, "_props", {}) or {}
            if trace.type not in {"scatter","scattergl","scatterpolar","scatterpolargl","scatter3d"}:
                continue
            if "lines" not in (getattr(trace,"mode",None) or "lines"):
                continue
            # Retain explicit relative widths, including solar-path halos.
            line = trace.line
            if line.width != 0:
                line.width = max(0.1, min(30., float(line.width if line.width is not None else 2.) * settings.line_scale))


def _apply_3d_rotation(layout: Any, traces: Any) -> None:
    """Use upright turntable rotation for every Cartesian 3D scene.

    Discover implicit scenes from trace types as well as explicit scene
    layouts; leave 2D axes, polar plots and map interactions untouched.
    Preserve the chart builder's camera eye, center, projection and uirevision.
    """
    kinds={"scatter3d","surface","mesh3d","cone","streamtube","volume","isosurface"}
    names={name for name in (getattr(layout,"_props",{}) or {})
           if name=="scene" or (name.startswith("scene") and name[5:].isdigit())}
    for trace in traces:
        if getattr(trace,"type",None) in kinds:
            names.add((getattr(trace,"_props",{}) or {}).get("scene") or "scene")
    for name in sorted(names):
        scene=getattr(layout,name)
        scene.dragmode="turntable"
        scene.camera.up=dict(x=0,y=0,z=1)


def apply_chart_presentation(fig: Any, settings: ChartPresentationSettings) -> Any:
    """Apply presentation-only layout changes to a Plotly figure in place."""
    if fig is None or not hasattr(fig, "layout"):
        return fig

    size = max(8, min(26, int(settings.font_size)))
    try:
        fig.update_layout(font=dict(size=size))
    except Exception:
        return fig

    layout = fig.layout
    background = TRANSPARENT_COLOR if settings.transparent else "white"
    _apply_background(layout, background, fig.data)
    _apply_3d_rotation(layout, fig.data)
    for frame in getattr(fig, "frames", ()) or ():
        if getattr(frame, "layout", None) is not None and frame.layout.to_plotly_json():
            _apply_background(frame.layout, background, frame.data)
            _apply_3d_rotation(frame.layout, frame.data)
    try:
        _set_font_size(layout.title.font, size + 3)
    except Exception:
        pass
    try:
        _set_font_size(layout.hoverlabel.font, size)
    except Exception:
        pass

    # Cover ordinary and secondary legends, Cartesian subplots, polar wind
    # roses, 3D scenes and shared Plotly color axes. Most inherit the base layout
    # font, but explicit tick/title fonts need to be updated as well.
    for name in getattr(layout, "_props", {}):
        name_text = str(name)
        if not name_text.startswith(("legend", "xaxis", "yaxis", "polar", "scene", "coloraxis")):
            continue
        item = getattr(layout, name, None)
        if item is None:
            continue
        if name_text.startswith("legend"):
            _set_font_size(getattr(item, "font", None), size)
            title = getattr(item, "title", None)
            _set_font_size(getattr(title, "font", None), size)
        elif name_text.startswith("xaxis") or name_text.startswith("yaxis"):
            _set_axis_font(item, size)
        elif name_text.startswith("polar"):
            _set_axis_font(getattr(item, "angularaxis", None), size)
            _set_axis_font(getattr(item, "radialaxis", None), size)
        elif name_text.startswith("scene"):
            _set_axis_font(getattr(item, "xaxis", None), size)
            _set_axis_font(getattr(item, "yaxis", None), size)
            _set_axis_font(getattr(item, "zaxis", None), size)
        elif name_text.startswith("coloraxis"):
            _set_colorbar_font(getattr(item, "colorbar", None), size)

    for annotation in getattr(layout, "annotations", ()) or ():
        _set_font_size(getattr(annotation, "font", None), size)

    # Trace-local labels and colorbars can override the layout font. Crucially,
    # only touch colorbars that already exist in the serialized trace props.
    # Accessing ``trace.marker.colorbar`` on an ordinary Scatter lazily creates
    # a colorbar object in Plotly and can make a phantom scale appear next to
    # otherwise categorical line/marker charts.
    for trace in getattr(fig, "data", ()) or ():
        for font_name in ("textfont", "insidetextfont", "outsidetextfont"):
            _set_font_size(getattr(trace, font_name, None), size)

        trace_props = getattr(trace, "_props", {}) or {}
        marker_props = trace_props.get("marker") if isinstance(trace_props, Mapping) else None
        if isinstance(marker_props, Mapping) and "colorbar" in marker_props:
            marker = getattr(trace, "marker", None)
            _set_colorbar_font(getattr(marker, "colorbar", None), size)
        if isinstance(trace_props, Mapping) and "colorbar" in trace_props:
            _set_colorbar_font(getattr(trace, "colorbar", None), size)

    _apply_extra_presentation(fig, settings)
    from .calendar_heatmap_axes import apply_calendar_heatmap_axes,apply_monthly_axes
    dims=settings.display_dimensions()
    width=dims[0] if dims else None
    apply_calendar_heatmap_axes(fig,width_px=width)
    apply_monthly_axes(fig,width_px=width)
    from .heatmap_presentation import apply_heatmap_presentation
    apply_heatmap_presentation(fig,settings.heatmap_mode,interval=settings.contour_interval,
        labels=settings.contour_labels,width=settings.contour_width,contrast=settings.contour_contrast,
        geometry=settings.heatmap_geometry,arrangement=settings.heatmap_arrangement,
        boundary_guides=settings.boundary_guides,dynamic_legend=True)
    # Newly materialized axes inherit layout.font. Only override explicit
    # local font sizes, rather than adding redundant tick/title objects.
    for name, props in list((getattr(fig.layout, "_props", {}) or {}).items()):
        if str(name).startswith(("xaxis", "yaxis")) and isinstance(props, Mapping):
            axis=getattr(fig.layout,name)
            if props.get("tickmode") == "array" and props.get("ticktext") is not None:
                _set_font_size(axis.tickfont,size)
            elif "size" in (props.get("tickfont") or {}):
                _set_font_size(axis.tickfont,size)
            if "size" in ((props.get("title") or {}).get("font") or {}):
                _set_font_size(axis.title.font,size)
    _apply_legend_position(fig, settings)
    _space_external_legends(fig, settings, size)

    def reflow_if_diurnal():
        meta=fig.layout.meta
        if isinstance(meta,dict) and meta.get("layout_kind")=="monthly_wind_rose_panel":
            from .directional_climate import reflow_monthly_wind_roses
            width,height=fig.layout.width,fig.layout.height
            columns=4 if width and height and width>height*1.12 else 3
            return reflow_monthly_wind_roses(fig,columns=columns,font_size=size)
        if (isinstance(meta,dict) and meta.get("layout_kind")=="diurnal_small_multiples") or "typical daily profile" in str(fig.layout.title.text or "").lower():
            from .extended_visualization import reflow_diurnal_panels
            return reflow_diurnal_panels(fig,font_size=size)
        return fig
    dimensions = settings.display_dimensions()
    if dimensions is None:
        # Auto deliberately preserves the chart builder's responsive geometry.
        return reflow_if_diurnal()

    width, height = dimensions
    try:
        fig.update_layout(width=width, height=height, autosize=False)
    except Exception:
        pass
    return reflow_if_diurnal()


@contextmanager
def responsive_mobile_geometry(fig, settings, st):
    """Display-only adaptation; preserve the canonical report/export figure."""
    headers = getattr(getattr(st, "context", None), "headers", {}) or {}
    agent = str(headers.get("User-Agent", "")).lower()
    mobile = str(headers.get("Sec-CH-UA-Mobile", "")) == "?1" or any(
        token in agent for token in ("mobile", "iphone", "ipod"))
    dims = settings.display_dimensions()
    width = dims[0] if dims else fig.layout.width
    narrow = (width is not None and width < 600) or (settings.is_auto and mobile)
    if not narrow:
        yield settings
        return
    layout = fig.layout
    old_title = layout.title.to_plotly_json()
    old_margin = layout.margin.to_plotly_json()
    old_height = layout.height
    old_axes = {}
    old_annotations = layout.annotations
    old_colorbars = []
    old_names = []
    active = {getattr(t, "legend", None) or "legend" for t in fig.data
              if getattr(t, "showlegend", None) is not False
              and getattr(t, "visible", None) is not False
              and "showlegend" in getattr(t, "_valid_props", ())}
    old_legends = {key: getattr(layout, key).to_plotly_json() for key in active}
    effective = replace(settings, legend_position="Bottom") if settings.legend_position == "Auto" else settings
    try:
        if settings.legend_position == "Auto":
            _apply_legend_position(fig, effective)
            _space_bottom_legends(fig, effective, settings.font_size)
        # Large reserved side margins can consume the entire mobile canvas.
        # Stack dense categorical legends in separate container-coordinate bands.
        if settings.legend_position == "Auto" and layout.showlegend is not False and active and (len(active) > 1 or (old_margin.get("r") or 0) >= 180 or sum(1 for trace in fig.data if getattr(trace,"showlegend",None) is True) >= 10):
            layout.margin.r = 20
            size = settings.font_size
            layout.margin.l = max(78, 4*size+24)
            for axis_key in list(getattr(layout,"_props",{}) or {}):
                if str(axis_key).startswith("yaxis"):
                    axis = getattr(layout,axis_key)
                    if axis.title.text and axis.side != "right":
                        old_axes[axis_key] = axis.to_plotly_json()
                        axis.title.standoff = 8
                        axis.automargin = False
                        axis.ticklabelposition = "outside"
            # Container-referenced legend uses the full canvas, not plot width.
            budget = max(12, int(((width or 393)-48)/(size*.55)))
            bands = []
            for key in sorted(active):
                traces = [trace for trace in fig.data if (getattr(trace,"legend",None) or "legend")==key and getattr(trace,"showlegend",None) is not False and getattr(trace,"visible",None) is not False and "showlegend" in getattr(trace,"_valid_props",())]
                rows = 1
                for trace in traces:
                    name = trace.name
                    if name and "<" not in name:
                        old_names.append((trace,name))
                        trace.name = "<br>".join(textwrap.wrap(name,width=budget))
                    rows += str(trace.name or "").count("<br>")+1
                bands.append((key, rows*(size+9)+18))
            # Keep a bounded legend band and an independent plot budget.
            # Native vertical legend scrolling handles long lists. Horizontal
            # legend auto-expansion can otherwise consume the entire plot.
            axis_room = 3*size+45
            bands = [(key, min(h, 300)) for key,h in bands]
            room = sum(h for _,h in bands)
            top = max(int(layout.margin.t or 0), 160)
            layout.margin.autoexpand = False
            layout.margin.b = room+axis_room
            layout.height = max(int(old_height or 450), top+420+room+axis_room)
            offset = room
            for key, h in bands:
                legend = getattr(layout,key)
                legend.update(orientation="v",xref="container",yref="container",
                              x=0,xanchor="left",y=offset/layout.height,yanchor="top")
                offset -= h
        # Psychrometric desktop geometry reserves 28% for the zone legend.
        # On narrow screens the legend has moved below; reclaim that space.
        if (layout.meta or {}).get("ige_psychrometric_cartesian") and settings.legend_position == "Auto":
            for key in ("xaxis","yaxis"):
                old_axes.setdefault(key,getattr(layout,key).to_plotly_json())
            layout.xaxis.update(domain=[0.,1.],anchor="y",side="bottom",
                                automargin=True,title_standoff=8)
            layout.yaxis.update(anchor="x",side="left",automargin=True,
                                ticklabelposition="outside",title_standoff=8)
            # Native Plotly title auto-positioning can use the right edge
            # after Streamlit resize. Anchor the localized title explicitly
            # outside the left plot boundary, independent of legend geometry.
            title=layout.yaxis.title.text
            if title:
                font=layout.yaxis.title.font.to_plotly_json()
                font.setdefault("size",settings.font_size)
                layout.yaxis.title.text=""
                fig.add_annotation(text=title,xref="paper",yref="paper",
                    x=0,y=.5,xshift=-max(48,3*settings.font_size+8),
                    xanchor="center",yanchor="middle",textangle=-90,
                    showarrow=False,font=font,name="ige_psych_mobile_y_title")
            layout.margin.l=max(78,4*settings.font_size+22)
            layout.margin.r=16
        # Move only a single continuous scale; multiple scales retain their
        # independent positions. Do not materialize implicit marker colorbars.
        bars = []
        for key, props in list((getattr(layout, "_props", {}) or {}).items()):
            if str(key).startswith("coloraxis") and isinstance(props, Mapping) and props.get("showscale") is not False:
                bars.append(getattr(layout, key).colorbar)
        for trace in fig.data:
            props = getattr(trace, "_props", {}) or {}
            if props.get("showscale") is not False and not props.get("coloraxis") and "colorbar" in props:
                bars.append(trace.colorbar)
            marker = props.get("marker")
            if isinstance(marker, Mapping) and "colorbar" in marker and not marker.get("coloraxis") and marker.get("showscale") is not False:
                bars.append(trace.marker.colorbar)
        if len(bars) == 1 and settings.legend_position == "Auto" and not active:
            bar = bars[0]
            old_colorbars.append((bar, bar.to_plotly_json()))
            bar.update(orientation="h", x=.5, xanchor="center", y=-.30,
                       yanchor="top", len=.85, lenmode="fraction", thickness=14,
                       thicknessmode="pixels")
            layout.margin.b = max(layout.margin.b or 0, 115)
        for key in active:
            legend = getattr(layout, key)
            if legend.title.text == "Series":
                legend.title.text = ""
        for key in list(getattr(layout, "_props", {}) or {}):
            if not str(key).startswith("xaxis"):
                continue
            axis = getattr(layout, key)
            if axis.tickmode == "array" and axis.ticktext is not None and axis.tickvals is not None:
                labels, values = list(axis.ticktext), list(axis.tickvals)
                if len(labels) != len(values) or not labels:
                    continue
                available = max(80, (width or 360) - 100)
                label_width = max(len(str(label)) for label in labels) * settings.font_size * .65 + 8
                capacity = max(2, int(available / max(1, label_width)))
                stride = max(1, (len(labels) + capacity - 1) // capacity)
                # Calendar axes often alternate day numbers and month names.
                # Prefer the month labels rather than sampling mixed tick roles.
                months = [i for i, label in enumerate(labels) if str(label).strip() and not str(label).strip().isdigit()]
                if len(labels) > capacity and len(months) >= 3 and len(months) < len(labels):
                    old_axes[key] = axis.to_plotly_json()
                    step = max(1, (len(months) + capacity - 1) // capacity)
                    indices = months[::step]
                    axis.ticktext = [labels[i] for i in indices]
                    axis.tickvals = [values[i] for i in indices]
                    continue
                if stride > 1:
                    old_axes[key] = axis.to_plotly_json()
                    axis.ticktext = labels[::stride]
                    axis.tickvals = values[::stride]
        if layout.title.text and "<" not in layout.title.text:
            budget = max(12, int(((width or 360)-24)/((settings.font_size+3)*.60)))
            layout.title.text = "<br>".join(textwrap.wrap(layout.title.text, width=budget))
            layout.title.automargin = True
            layout.title.yref = "container"
            layout.title.xref = "container"
            layout.title.x = .02
            layout.title.xanchor = "left"
            layout.title.y = 1 - 32 / max(200, int(layout.height or 450))
            layout.title.yanchor = "top"
            layout.margin.t = 40 + (settings.font_size+8)*(layout.title.text.count("<br>")+1)
        yield effective
    finally:
        layout.title = old_title
        layout.margin = old_margin
        layout.height = old_height
        layout.annotations = old_annotations
        for trace, name in old_names:
            trace.name = name
        for bar, value in old_colorbars:
            for key in list(bar.to_plotly_json()):
                if key not in value:
                    bar[key] = None
            bar.update(value, overwrite=True)
        for key, value in old_axes.items():
            layout[key] = value
        for key, value in old_legends.items():
            layout[key] = value


@contextmanager
def scaled_display_height(fig, settings):
    """Scale responsive Cartesian publication only; restore source geometry."""
    old=fig.layout.height
    props=fig.layout.to_plotly_json()
    circular=any(str(k).startswith(("polar","scene","ternary","geo")) for k in props)
    circular=circular or any(t.type in ("scatterpolar","scatterpolargl","barpolar","scatter3d","surface","mesh3d","pie","scattergeo","scatterternary") for t in fig.data)
    if not settings.is_auto or circular or settings.height_percent==100:
        yield fig
        return
    try:
        fig.layout.height=round((old or 450)*max(.75,min(1.5,settings.height_percent/100)))
        yield fig
    finally:
        fig.layout.height=old


def merge_plotly_config(
    config: Mapping[str, Any] | None,
    settings: ChartPresentationSettings,
) -> dict[str, Any]:
    """Merge global image-export settings without discarding chart-local config."""
    merged = dict(config or {})
    export_options = dict(merged.get("toImageButtonOptions") or {})
    export_options.setdefault("format", "png")
    if settings.export_format == "SVG":
        export_options["format"] = "svg"
    if settings.transparent and export_options["format"] not in ("png", "svg"):
        export_options["format"] = "png"
    export_options["scale"] = max(1, min(3, int(settings.export_scale)))
    dimensions = settings.export_dimensions()
    if dimensions is not None:
        export_options["width"], export_options["height"] = dimensions
    merged["toImageButtonOptions"] = export_options
    return merged


def render_presentation_sidebar(st: Any) -> None:
    """Frequently used global visual controls; separate background and export."""
    ensure_default_state(st.session_state)
    state=st.session_state
    def scalar(area,kind,label,*args,key,default,**kwargs):
        return localized_scalar(area,state,kind,label,*args,key=key,default=default,**kwargs)
    # Separate analysis navigation from the global presentation settings.
    st.sidebar.html(
        '<hr style="border:0;border-top:1px solid currentColor;opacity:0.18;margin:8px 0;" '
        'aria-label="Application settings">'
    )
    with st.sidebar.expander(setting_text(st.session_state,"Appearance"), expanded=False,icon=":material/palette:"):
        localized_selectbox(st,st.session_state,
            setting_text(st.session_state,"Canvas"),
            CANVAS_OPTIONS,
            key=KEY_CANVAS,
            format_func=lambda value:setting_text(st.session_state,value),
            help=setting_text(st.session_state,"Auto keeps the responsive chart geometry. Presets use a deterministic canvas independent of browser width."),
        )
        auto_canvas = st.session_state.get(KEY_CANVAS, DEFAULT_CANVAS) == CANVAS_AUTO
        scalar(st,"slider",
            setting_text(st.session_state,"Display width [%]"),default=DEFAULT_WIDTH_PERCENT,
            min_value=50,
            max_value=100,
            step=5,
            key=KEY_WIDTH,
            disabled=auto_canvas,
            help=setting_text(st.session_state,"Scales a preset/custom canvas for on-screen display. Export keeps the full canvas size."),
        )
        if auto_canvas:
            st.caption(setting_text(st.session_state,"Auto keeps the current responsive chart size. Choose a canvas preset or Custom to control proportions and display width."))
        from .i18n import get_locale
        locale=get_locale(state)
        scalar(st,"slider",{"de":"Diagrammhöhe [%]","ru":"Высота диаграммы [%]","es":"Altura del gráfico [%]"}.get(locale,"Chart height [%]"),
            default=DEFAULT_HEIGHT_PERCENT,min_value=75,max_value=150,step=5,key=KEY_HEIGHT,disabled=not auto_canvas)
        scalar(st,"slider",
            setting_text(st.session_state,"Chart font size [pt]"),default=DEFAULT_FONT_SIZE,
            min_value=8,
            max_value=26,
            step=1,
            key=KEY_FONT,
        )
        localized_selectbox(st,st.session_state,
            setting_text(st.session_state,"Chart background"), BACKGROUND_OPTIONS, key=KEY_BACKGROUND,format_func=lambda value:setting_text(st.session_state,value),
            help=setting_text(st.session_state,"Applies globally to all charts and image exports. Transparent PNG preserves the alpha channel for architectural overlays."),
        )
        scalar(st,"checkbox",setting_text(st.session_state,"Show chart title"),key=_key("show_title"),default=True)
        scalar(st,"checkbox",setting_text(st.session_state,"Show legend"),key=_key("show_legend"),default=True)
        legend_options = ("Auto", "Top", "Bottom", "Left", "Right", "Inside")
        legend_labels = {
            "de": ("Automatisch", "Oben", "Unten", "Links", "Rechts", "Im Diagramm"),
            "ru": ("Автоматически", "Сверху", "Снизу", "Слева", "Справа", "Внутри графика"),
            "es": ("Automático", "Arriba", "Abajo", "Izquierda", "Derecha", "Dentro del gráfico"),
        }
        localized_selectbox(st, state,
            {"de":"Legendenposition","ru":"Положение легенды","es":"Posición de la leyenda"}.get(locale,"Legend position"),
            legend_options, key=_key("legend_position"),
            format_func=lambda value: dict(zip(legend_options, legend_labels.get(locale, legend_options)))[value],
            disabled=not state.get(_key("show_legend"), True))
        scalar(st,"checkbox",setting_text(st.session_state,"Show grid"),key=_key("show_grid"),default=True)
        scalar(st,"slider",setting_text(st.session_state,"Line thickness multiplier"),0.5,3.0,step=0.25,key=_key("line_scale"),default=1.)
        scalar(st,"slider",setting_text(st.session_state,"Compass rotation [deg clockwise]"),-180,180,step=5,key=_key("north_rotation"),default=0,
                  help=setting_text(st.session_state,"Only compass-based polar diagrams. Physical azimuth and north labels rotate together."))
        if st.session_state.get(KEY_CANVAS, DEFAULT_CANVAS) == CANVAS_CUSTOM:
            c1, c2 = st.columns(2)
            scalar(c1,"number_input",
                setting_text(st.session_state,"Width [px]"),default=DEFAULT_CUSTOM_WIDTH,
                min_value=320,
                max_value=3840,
                step=20,
                key=KEY_CUSTOM_WIDTH,
            )
            scalar(c2,"number_input",
                setting_text(st.session_state,"Height [px]"),default=DEFAULT_CUSTOM_HEIGHT,
                min_value=240,
                max_value=3840,
                step=20,
                key=KEY_CUSTOM_HEIGHT,
            )
        st.button(
            setting_text(st.session_state,"Reset chart appearance"),
            key="chart_presentation_reset",
            on_click=reset_appearance,
            args=(st.session_state,),
            use_container_width=True,
        )

    with st.sidebar.expander(setting_text(st.session_state,"Architectural background"),expanded=False,icon=":material/image:"):
        scalar(st,"checkbox",setting_text(st.session_state,"Architectural reference image"),default=False,key=_key("underlay_enabled"),
                    help=setting_text(st.session_state,"Only 2D compass polar charts; image remains local to this session."))
        upload=st.file_uploader(setting_text(st.session_state,"Reference plan / image"),type=["png","jpg","jpeg","webp"],key=_key("underlay_file"))
        enabled=bool(st.session_state.get(_key("underlay_enabled")) and upload is not None)
        scalar(st,"slider",setting_text(st.session_state,"Reference image scale"),.25,2.,step=.05,default=1.,key=_key("underlay_scale"),disabled=not enabled)
        scalar(st,"slider",setting_text(st.session_state,"Reference horizontal offset"),-.75,.75,step=.025,default=0.,key=_key("underlay_x"),disabled=not enabled)
        scalar(st,"slider",setting_text(st.session_state,"Reference vertical offset"),-.75,.75,step=.025,default=0.,key=_key("underlay_y"),disabled=not enabled)
        scalar(st,"slider",setting_text(st.session_state,"Reference rotation [° clockwise]"),-180,180,step=5,default=0,key=_key("underlay_rotation"),disabled=not enabled)
        scalar(st,"slider",setting_text(st.session_state,"Reference opacity"),.1,1.,step=.05,default=.75,key=_key("underlay_opacity"),disabled=not enabled)
        st.button(setting_text(st.session_state,"Reset image position"),key="_r219_reset_underlay",on_click=reset_underlay_position,args=(st.session_state,),disabled=not enabled)
        st.caption(setting_text(st.session_state,"Position, scale and rotate the plan relative to the compass chart."))

    with st.sidebar.expander(setting_text(st.session_state,"Export settings"),expanded=False,icon=":material/download:"):
        localized_selectbox(st,state,setting_text(state,"Image export format"),["PNG","SVG"],key=_key("export_format"))
        scalar(st,"select_slider",
            setting_text(st.session_state,"Export scale"),default=DEFAULT_EXPORT_SCALE,
            options=(1, 2, 3),
            key=KEY_EXPORT_SCALE,
            format_func=lambda value: f"{value}×",
            help=setting_text(st.session_state,"Resolution multiplier used by Plotly's Download plot as PNG action."),
        )


def install_global_chart_presentation(st: Any | None = None) -> None:
    """Install one global Plotly renderer and render its sidebar controls.

    The wrapper sits at the shared ``st.plotly_chart`` boundary. Consequently
    every existing and future Plotly chart inherits presentation settings without
    modifying scientific chart builders or adding local per-chart switches.
    """
    if st is None:
        import streamlit as st  # type: ignore[no-redef]

    render_presentation_sidebar(st)

    original_attr = "_climate_analyzer_original_plotly_chart"
    if not hasattr(st, original_attr):
        setattr(st, original_attr, st.plotly_chart)
    original = getattr(st, original_attr)

    # Per-session ordinal; avoid a fresh process-global wrapper and a shared
    # closure counter every rerun. The original callable remains stable.
    st.session_state["_mem_r5_capture_index"]=0
    st.session_state["_r219_heatmap_occurrences"]={}
    st.session_state["_r220_chart_occurrences"]={}
    if (getattr(st.plotly_chart,"_ige_r5_presentation_wrapper",False) and
            getattr(st.plotly_chart,"_ige_presentation_source_sha256",None)==_RUNTIME_SOURCE_SHA256):
        return

    def global_plotly_chart(fig: Any, *args: Any, **kwargs: Any) -> Any:
        from .chart_performance_probe import clock,record,record_presentation
        presentation_started=clock()
        capture_index=int(st.session_state.get("_mem_r5_capture_index",0))+1
        st.session_state["_mem_r5_capture_index"]=capture_index
        settings = settings_from_state(st.session_state)
        from .chart_overrides import chart_identity,render_chart_editor
        from .i18n.chart_identity import freeze_chart_identity
        freeze_chart_identity(fig)
        edit_key=chart_identity(fig,st.session_state)
        from .calendar_heatmap_axes import set_period_axis_scope
        set_period_axis_scope(fig,context=st.session_state.get("_p6_report_context"))
        from .heatmap_controls import local_heatmap_settings
        local=local_heatmap_settings(st,fig)
        record("heatmap_controls_and_identity",presentation_started)
        geometry_started=clock()
        from . import progressive_heatmap as progressive
        target=progressive.candidate(fig) if local["geometry"]=="Cartesian" else None
        viewport=progressive.controls(st,fig,target,local,edit_key) if target is not None else None
        # The authoritative source/report figure always stays exact daily
        # tiles for progressive publication. Geometry is generated on a bounded
        # display clone, never on the full source matrix.
        source_local={**local,"mode":"Tiles"} if viewport is not None else local
        settings=replace(settings,heatmap_geometry=source_local["geometry"],heatmap_arrangement=source_local["arrangement"],
                         heatmap_mode=source_local["mode"],contour_interval=local["interval"],
                         contour_labels=local["labels"],contour_width=local["width"],contour_contrast=local["contrast"],
                         boundary_guides=local["boundary_guides"])
        apply_chart_presentation(fig, settings)
        record("shared_geometry_and_layout",geometry_started)
        editor_started=clock()
        from .circular_contours import STATUS as CIRCULAR_STATUS
        status=(fig.layout.meta or {}).get(CIRCULAR_STATUS,{}) if isinstance(fig.layout.meta,dict) else {}
        if status.get("reason"):st.caption(setting_message(st.session_state,"circular_fallback",reason=status["reason"]))
        render_chart_editor(st,fig,edit_key)
        if any(t.type=="heatmap" for t in fig.data):
            meta=dict(fig.layout.meta) if isinstance(fig.layout.meta,dict) else {}
            meta["r219_heatmap_presentation"]=source_local
            fig.update_layout(meta=meta)
        meta=fig.layout.meta if isinstance(fig.layout.meta,dict) else {}
        upload=st.session_state.get(_key("underlay_file"))
        if st.session_state.get(_key("underlay_enabled"),False) and upload is not None and meta.get("compass_polar"):
            from .architectural_underlay import prepare_underlay,apply_underlay
            try:
                source=prepare_underlay(upload.getvalue(),st.session_state.get(_key("underlay_rotation"),0))
                apply_underlay(fig,source,scale=st.session_state.get(_key("underlay_scale"),1.),
                    x=st.session_state.get(_key("underlay_x"),0.),y=st.session_state.get(_key("underlay_y"),0.),
                    opacity=st.session_state.get(_key("underlay_opacity"),.75))
            except (ValueError,OSError) as exc:
                st.warning(setting_message(st.session_state,"reference_error",error=exc))
        from .i18n.explorer import apply_explorer_display
        apply_explorer_display(fig)
        # The localized names can be longer than the canonical English ones.
        _space_external_legends(fig,settings,max(8,min(26,int(settings.font_size))))
        # Last rendering boundary: recover a missing legend for canonical
        # continuous explorer charts without changing any source trace.
        from .dynamic_heatmap_legend import ensure_temporal_legend
        ensure_temporal_legend(fig)
        _apply_legend_position(fig, settings)
        _space_external_legends(fig, settings, max(8,min(26,int(settings.font_size))))
        kwargs["config"] = merge_plotly_config(kwargs.get("config"), settings)
        if settings.transparent:
            # Streamlit theme defaults must not substitute an opaque canvas.
            kwargs["theme"] = None
        if not settings.is_auto:
            # A preset/custom canvas is intentionally deterministic.
            kwargs["use_container_width"] = False
        record("chart_editor_localization_and_legend",editor_started)
        from .longterm_heatmap_transport import compact_transport
        enqueue_started=clock()
        # The report/export figure is restored even if Streamlit fails.
        # Compact only the published trace, after all scientific/layout work.
        from .website_performance_probe import publication
        from .i18n import get_locale
        displayed=progressive.display_figure(fig,viewport,local,locale=get_locale(st.session_state)) if viewport is not None else fig
        if viewport is not None and local["mode"]!="Tiles" and not (displayed.layout.meta or {}).get("r247e_progressive",{}).get("contour"):
            st.caption({"de":"Keine zulässigen Konturen im gewählten Zeitraum; exakte Tageskacheln werden angezeigt.",
                        "es":"Sin contornos admisibles en este periodo; se muestran las celdas diarias exactas.",
                        "ru":"В выбранном периоде построение изолиний недоступно; показаны точные дневные ячейки."}.get(get_locale(st.session_state),"No eligible contours in the selected window; exact daily tiles are displayed."))
        with scaled_display_height(displayed,settings), responsive_mobile_geometry(displayed,settings,st) as display_settings, responsive_external_labels(displayed,display_settings,wrap_title=not settings.is_auto), compact_transport(displayed) as transport, publication(displayed):
            record_presentation(displayed,transport,local,source=fig if viewport is not None else None)
            result=original(displayed, *args, **kwargs)
        record("streamlit_enqueue",enqueue_started)
        if st.session_state.get("_p6_report_context"):
            from .p6_report import capture_control
            capture_control(st,fig,capture_index)
        return result

    global_plotly_chart.__name__ = "global_plotly_chart"
    global_plotly_chart._ige_r5_presentation_wrapper=True
    global_plotly_chart._ige_presentation_source_sha256=_RUNTIME_SOURCE_SHA256
    setattr(st, "plotly_chart", global_plotly_chart)
