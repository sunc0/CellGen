"""Streamlit interface for CellGen.

Three modes: Cellular, Turing, Coral.
Preview modes: Manual, Hybrid (default), Live.
Layout: settings left | preview middle | settings right.
"""

import hashlib
import inspect
import json
import random

import streamlit as st
import streamlit.components.v1 as components

from engine import generate_svg
from turing import turing_svg
from coral import coral_svg


st.set_page_config(page_title="CellGen", layout="wide")

st.markdown("""
<style>
.block-container {
    padding: 3rem 1rem 0.5rem 1rem !important;
}
h1 {
    font-size: 2.0rem !important;
    margin: 0 0 0.4rem 0 !important;
    padding: 0.4 !important;
}
[data-testid="stVerticalBlock"] {
    gap: 0.22rem !important;
}
.stSlider {
    padding-top: 0 !important;
    padding-bottom: 0 !important;
}
label {
    font-size: 0.8rem !important;
    margin-bottom: 0.1rem !important;
}
[data-testid="stTextInput"] input {
    aspect-ratio: 1 / 1;
    width: 100% !important;
    max-width: 44px !important;
    max-height: 44px !important;
    padding: 0 !important;
    text-align: center !important;
    font-size: 0.72rem !important;
    box-sizing: border-box !important;
}
.seed-field input,
[data-testid="stTextInput"] input[aria-label="Seed"] {
    max-width: 90px !important;
}
[data-testid="stButton"]:has(button[key="dice_seed"])::before {
    content: "\00a0";
    display: block;
    font-size: 0.8rem;
    line-height: 1.15;
    margin-bottom: 0.1rem;
}
[data-testid="stTextInput"] {
    margin-bottom: 0 !important;
}
/* Widen the seed text field only, so the seed row reads as one block */
.seed-field [data-testid="stTextInput"] input {
    aspect-ratio: auto;
    max-width: none !important;
    max-height: none !important;
    text-align: left !important;
    font-size: 0.85rem !important;
    padding: 0 0.5rem !important;
}
</style>
""", unsafe_allow_html=True)


# ===========================================================================
# Defaults
# ===========================================================================

DEFAULTS = {
    "mode": "Cellular",
    "preview_mode": "Hybrid",
    "width": 800,
    "height": 800,
    "seed": 1,
    "stroke": "#222222",
    "background": "#ffffff",
    "transparent": False,
    "stroke_width": 2.0,

    "mechanism": "Cluster growth",
    "count": 180,
    "cluster_strength": 0.5,
    "size_variation": 0.4,
    "relax": 1,
    "deformation": 0.15,
    "edge_smoothness": 0.9,
    "edge_detail": 9,
    "cell_fill_mode": "Fill ring",

    "morph_enabled": True,
    "morph_inset": 0.3,
    "morph_corner_rounding": 0.65,

    "feed": 0.0540,
    "auto_ratio": False,
    "ratio": 1.2,
    "kill": 0.0620,
    "threshold": 0.50,
    "turing_scale": 4,
    "turing_steps": 1200,
    "turing_mode": "fill",
    "turing_smoothing": 0.20,
    "turing_spatial_variation": 0.05,
    "turing_spatial_mode": "Radial",
    "turing_spatial_period": 0.5,

    "coral_max_nodes": 2000,
    "coral_start_nodes": 24,
    "coral_start_radius": 0.30,
    "coral_iterations": 250,
    "coral_segment_length": 5.0,
    "coral_repel_radius": 25.0,
    "coral_repulsion": 0.9,
    "coral_attraction": 0.5,
    "coral_alignment": 0.5,
    "coral_step_size": 0.25,
    "coral_randomness": 0.25,
    "coral_centering": 0.1,
    "coral_boundary": "Rectangle",
    "coral_margin": 30,
    "coral_boundary_strength": 1.0,
    "coral_fill_mode": "Fill",
}

CHOICES = {
    "mode": ["Cellular", "Turing", "Coral"],
    "preview_mode": ["Manual", "Hybrid", "Live"],
    "mechanism": ["Voronoi", "Random packing", "Cluster growth"],
    "turing_mode": ["fill", "stroke"],
    "turing_spatial_mode": ["Horizontal", "Radial", "Sinusoidal"],
    "coral_boundary": ["Ellipse", "Rectangle"],
    "cell_fill_mode": ["Outline", "Fill ring"],
    "coral_fill_mode": ["Outline", "Fill"],
}

RANGES = {
    "width": (100, 3000), "height": (100, 3000),
    "seed": (0, 999_999_999), "stroke_width": (0.4, 5.0),
    "count": (20, 600), "cluster_strength": (0.0, 1.0),
    "size_variation": (0.0, 1.0), "relax": (0, 5),
    "deformation": (0.0, 1.0), "edge_smoothness": (0.0, 1.0),
    "edge_detail": (3, 18),
    "morph_inset": (0.05, 0.70), "morph_corner_rounding": (0.0, 1.0),
    "feed": (0.014, 0.080), "ratio": (0.70, 4.00),
    "kill": (0.045, 0.070), "threshold": (0.10, 0.90),
    "turing_scale": (2, 8), "turing_steps": (500, 8000),
    "turing_smoothing": (0.0, 2.0),
    "turing_spatial_variation": (0.0, 0.9),
    "turing_spatial_period": (0.05, 2.0),
    "coral_max_nodes": (40, 3000), "coral_start_nodes": (8, 200),
    "coral_start_radius": (0.05, 0.45),
    "coral_iterations": (10, 3000),
    "coral_segment_length": (0.1, 10.0),
    "coral_repel_radius": (5.0, 100.0),
    "coral_repulsion": (0.0, 3.0),
    "coral_attraction": (0.0, 1.5),
    "coral_alignment": (0.0, 1.5),
    "coral_step_size": (0.01, 1.0),
    "coral_randomness": (0.0, 1.0),
    "coral_centering": (0.0, 1.0),
    "coral_margin": (0, 150),
    "coral_boundary_strength": (0.0, 3.0),
}

INT_KEYS = {
    "width", "height", "seed", "count", "relax", "edge_detail",
    "turing_scale", "turing_steps",
    "coral_max_nodes", "coral_start_nodes",
    "coral_iterations", "coral_margin",
}
BOOL_KEYS = {"transparent", "auto_ratio", "morph_enabled"}


# ===========================================================================
# State
# ===========================================================================

def _rerun():
    try:
        st.rerun()
    except AttributeError:
        st.experimental_rerun()


def _sanitize_config(cfg):
    clean = {}
    for key, value in cfg.items():
        if key not in DEFAULTS:
            continue
        if key in CHOICES:
            if value not in CHOICES[key]:
                value = CHOICES[key][0]
            clean[key] = value
            continue
        if key in BOOL_KEYS:
            clean[key] = bool(value)
            continue
        if key in RANGES:
            lo, hi = RANGES[key]
            try:
                value = float(value)
            except (TypeError, ValueError):
                continue
            value = max(lo, min(hi, value))
            if key in INT_KEYS:
                value = int(round(value))
            clean[key] = value
    return clean


for _k, _v in DEFAULTS.items():
    if f"inp_{_k}" not in st.session_state:
        st.session_state[f"inp_{_k}"] = _v

if "pending_config" in st.session_state:
    _cfg = _sanitize_config(st.session_state.pop("pending_config"))
    for _k, _v in _cfg.items():
        st.session_state[f"inp_{_k}"] = _v

for _k, _vals in CHOICES.items():
    if st.session_state[f"inp_{_k}"] not in _vals:
        st.session_state[f"inp_{_k}"] = _vals[0]

for _k in ("svg_result", "last_info", "last_hash", "svg_is_preview"):
    if _k not in st.session_state:
        st.session_state[_k] = None

if "seed__txt" not in st.session_state:
    st.session_state["seed__txt"] = str(st.session_state["inp_seed"])


# ===========================================================================
# Paired slider + square field
# ===========================================================================

def _format_value(value, fmt):
    if fmt:
        return fmt % value
    if isinstance(value, int):
        return str(value)
    return f"{value:g}"


def num_slider(label, key, min_v, max_v, step, fmt=None, help=None):
    txt_key = f"{key}__txt"
    if key not in st.session_state:
        st.session_state[key] = min_v

    def _txt_changed():
        raw = st.session_state.get(txt_key, "")
        try:
            value = float(raw)
        except (TypeError, ValueError):
            value = st.session_state[key]
            st.session_state[txt_key] = _format_value(value, fmt)
            return
        value = max(min_v, min(max_v, value))
        if isinstance(min_v, int) and isinstance(max_v, int):
            value = int(round(value))
        else:
            value = round(value, 10)
        st.session_state[key] = value
        st.session_state[txt_key] = _format_value(value, fmt)

    slider_col, num_col = st.columns([0.80, 0.20])
    with slider_col:
        st.slider(label, min_value=min_v, max_value=max_v,
                  step=step, key=key, help=help)
    with num_col:
        st.session_state[txt_key] = _format_value(
            st.session_state[key], fmt
        )
        st.text_input(label, key=txt_key,
                      label_visibility="collapsed",
                      on_change=_txt_changed, max_chars=12)


def square_number(label, state_key, min_v, max_v):
    txt_key = f"{state_key}__txt"
    if txt_key not in st.session_state:
        st.session_state[txt_key] = str(st.session_state[state_key])

    def _changed():
        raw = st.session_state.get(txt_key, "")
        try:
            value = int(float(raw))
        except (TypeError, ValueError):
            st.session_state[txt_key] = str(
                st.session_state[state_key]
            )
            return
        value = max(min_v, min(max_v, value))
        st.session_state[state_key] = value
        st.session_state[txt_key] = str(value)

    st.session_state[txt_key] = str(st.session_state[state_key])
    st.text_input(label, key=txt_key, on_change=_changed, max_chars=8)


# ===========================================================================
# Cached generation
# ===========================================================================

@st.cache_data(show_spinner=False, max_entries=64)
def _cached_cellular(**kwargs):
    return generate_svg(**kwargs)


@st.cache_data(show_spinner=False, max_entries=64)
def _cached_turing(**kwargs):
    return turing_svg(return_info=True, **kwargs)


@st.cache_data(show_spinner=False, max_entries=64)
def _cached_coral(**kwargs):
    return coral_svg(return_info=True, **kwargs)


def _dispatch(mode, params):
    if mode == "Cellular":
        svg = _cached_cellular(**params)
        return svg, {"ok": True, "message": ""}
    if mode == "Turing":
        return _cached_turing(**params)
    return _cached_coral(**params)


# ===========================================================================
# Config
# ===========================================================================

def _full_params():
    mode = st.session_state.inp_mode
    bg = (None if st.session_state.inp_transparent
          else st.session_state.inp_background)
    common = dict(
        width=int(st.session_state.inp_width),
        height=int(st.session_state.inp_height),
        seed=int(st.session_state.inp_seed),
    )

    if mode == "Cellular":
        morph = dict(
            enabled=bool(st.session_state.inp_morph_enabled),
            inset=float(st.session_state.inp_morph_inset),
            corner_rounding=float(
                st.session_state.inp_morph_corner_rounding
            ),
        )
        fill = ("ring"
                if st.session_state.inp_cell_fill_mode == "Fill ring"
                else "none")
        return dict(
            **common,
            count=int(st.session_state.inp_count),
            mechanism=st.session_state.inp_mechanism,
            cluster_strength=float(st.session_state.inp_cluster_strength),
            size_variation=float(st.session_state.inp_size_variation),
            relax=int(st.session_state.inp_relax),
            stroke=st.session_state.inp_stroke,
            stroke_width=float(st.session_state.inp_stroke_width),
            background=bg,
            deformation=float(st.session_state.inp_deformation),
            edge_detail=int(st.session_state.inp_edge_detail),
            edge_smoothness=float(st.session_state.inp_edge_smoothness),
            morphology=morph,
            fill_mode=fill,
        )

    if mode == "Turing":
        if st.session_state.inp_auto_ratio:
            raw = (st.session_state.inp_feed
                   * st.session_state.inp_ratio)
            kill = max(0.045, min(0.070, raw))
        else:
            kill = float(st.session_state.inp_kill)
        return dict(
            **common,
            scale=int(st.session_state.inp_turing_scale),
            steps=int(st.session_state.inp_turing_steps),
            feed=float(st.session_state.inp_feed),
            kill=kill,
            threshold=float(st.session_state.inp_threshold),
            smoothing=float(st.session_state.inp_turing_smoothing),
            spatial_variation=float(
                st.session_state.inp_turing_spatial_variation
            ),
            spatial_mode=st.session_state.inp_turing_spatial_mode,
            spatial_period=float(
                st.session_state.inp_turing_spatial_period
            ),
            foreground=st.session_state.inp_stroke,
            background=bg,
            mode=st.session_state.inp_turing_mode,
            stroke_width=float(st.session_state.inp_stroke_width),
        )

    fill = ("fill"
            if st.session_state.inp_coral_fill_mode == "Fill"
            else "none")
    return dict(
        **common,
        max_nodes=int(st.session_state.inp_coral_max_nodes),
        start_nodes=int(st.session_state.inp_coral_start_nodes),
        start_radius=float(st.session_state.inp_coral_start_radius),
        iterations=int(st.session_state.inp_coral_iterations),
        segment_length=float(st.session_state.inp_coral_segment_length),
        repel_radius=float(st.session_state.inp_coral_repel_radius),
        repulsion=float(st.session_state.inp_coral_repulsion),
        attraction=float(st.session_state.inp_coral_attraction),
        alignment=float(st.session_state.inp_coral_alignment),
        step_size=float(st.session_state.inp_coral_step_size),
        randomness=float(st.session_state.inp_coral_randomness),
        centering=float(st.session_state.inp_coral_centering),
        boundary=st.session_state.inp_coral_boundary,
        margin=float(st.session_state.inp_coral_margin),
        boundary_strength=float(
            st.session_state.inp_coral_boundary_strength
        ),
        stroke=st.session_state.inp_stroke,
        stroke_width=float(st.session_state.inp_stroke_width),
        background=bg,
        fill_mode=fill,
    )


def _preview_params(full_params):
    if st.session_state.inp_mode == "Cellular":
        preview = dict(full_params)
        preview["edge_detail"] = max(
            3, full_params["edge_detail"] // 2
        )
        return preview
    return dict(full_params)


def _config_hash(params):
    payload = json.dumps(params, sort_keys=True, default=str)
    return hashlib.md5(payload.encode()).hexdigest()


# ===========================================================================
# Helpers
# ===========================================================================

def _render_html(html, height):
    if hasattr(st, "iframe"):
        st.iframe(html, height=height)
        return
    try:
        components.html(html, height=height, scrolling=False)
    except Exception:
        st.html(html)


def _randomize_seed():
    new_seed = random.randint(0, 999_999_999)
    st.session_state.inp_seed = new_seed
    st.session_state["seed__txt"] = str(new_seed)


_BUTTON_KWARGS = {}
try:
    if "shortcut" in inspect.signature(st.button).parameters:
        _BUTTON_KWARGS["shortcut"] = "Space"
except Exception:
    pass


if hasattr(st, "dialog"):
    @st.dialog("Load JSON config")
    def _load_dialog():
        uploaded = st.file_uploader(
            "Choose a JSON file", type="json", key="dialog_upload"
        )
        if uploaded is not None:
            try:
                cfg = json.loads(uploaded.getvalue().decode("utf-8"))
                if not isinstance(cfg, dict):
                    raise ValueError(
                        "Config root must be a JSON object."
                    )
                st.session_state.pending_config = _sanitize_config(cfg)
                st.rerun()
            except Exception as exc:
                st.error(f"Could not load: {exc}")
else:
    _load_dialog = None


# ===========================================================================
# Page
# ===========================================================================

st.title("CellGen")

left, middle, right = st.columns([1, 3, 1], gap="medium")


# --- LEFT -----------------------------------------------------------------

with left:
    st.radio(
        "Generation mode",
        CHOICES["mode"],
        key="inp_mode",
        horizontal=True,
    )

    mode = st.session_state.inp_mode

    if mode == "Cellular":
        st.selectbox("Mechanism", CHOICES["mechanism"],
                     key="inp_mechanism")
        num_slider("Cell count", "inp_count", 20, 600, 10)

        if st.session_state.inp_mechanism == "Cluster growth":
            num_slider("Cluster strength", "inp_cluster_strength",
                       0.0, 1.0, 0.05, fmt="%.2f")
        if st.session_state.inp_mechanism == "Random packing":
            num_slider("Size variation", "inp_size_variation",
                       0.0, 1.0, 0.05, fmt="%.2f")

        num_slider("Relaxation iterations", "inp_relax", 0, 5, 1)
        num_slider("Edge deformation", "inp_deformation",
                   0.0, 1.0, 0.05, fmt="%.2f")
        num_slider("Smoothness", "inp_edge_smoothness",
                   0.0, 1.0, 0.05, fmt="%.2f")
        num_slider("Edge detail", "inp_edge_detail", 3, 18, 1)

        st.checkbox("Enable inner shape", key="inp_morph_enabled")

        if st.session_state.inp_morph_enabled:
            num_slider("Inset from wall", "inp_morph_inset",
                       0.05, 0.70, 0.01, fmt="%.2f",
                       help="Fraction of the cell's inradius.")
            num_slider("Corner rounding", "inp_morph_corner_rounding",
                       0.0, 1.0, 0.05, fmt="%.2f",
                       help=("0 = polygon following the wall. "
                             "0.5 = smooth closed curve. "
                             "1 = almost a circle."))

    elif mode == "Turing":
        num_slider("Feed", "inp_feed",
                   0.014, 0.080, 0.0005, fmt="%.4f")
        st.checkbox("Auto kill = feed × ratio", key="inp_auto_ratio")

        if st.session_state.inp_auto_ratio:
            num_slider("Kill / feed ratio", "inp_ratio",
                       0.70, 4.00, 0.001, fmt="%.3f")
            raw = (st.session_state.inp_feed
                   * st.session_state.inp_ratio)
            kv = max(0.045, min(0.070, raw))
            st.caption(
                f"→ kill = {kv:.4f}"
                + ("  (clamped)" if abs(kv - raw) > 1e-9 else "")
            )
        else:
            num_slider("Kill", "inp_kill",
                       0.045, 0.070, 0.0005, fmt="%.4f")

        num_slider("Threshold fraction", "inp_threshold",
                   0.10, 0.90, 0.01, fmt="%.2f")
        num_slider("Spatial variation",
                   "inp_turing_spatial_variation",
                   0.0, 0.9, 0.02, fmt="%.2f")

        st.radio(
            "Spatial mode",
            CHOICES["turing_spatial_mode"],
            key="inp_turing_spatial_mode",
            horizontal=True,
            help=(
                "Horizontal: linear gradient left → right. "
                "Radial: concentric rings from the centre. "
                "Sinusoidal: horizontal wave bands."
            ),
        )

        if st.session_state.inp_turing_spatial_mode == "Sinusoidal":
            num_slider(
                "Spatial period",
                "inp_turing_spatial_period",
                0.05, 2.0, 0.05, fmt="%.2f",
                help=(
                    "Fraction of canvas width per full cycle. "
                    "0.5 = two cycles across the width. "
                    "0.05 = very fine bands. 2.0 = half a cycle."
                ),
            )

        st.markdown(
            "**Gray-Scott corridor**\n\n"
            "| Regime  | Feed   | Kill   | Kill/feed |\n"
            "|---------|--------|--------|-----------|\n"
            "| Coral   | 0.0545 | 0.0620 | 1.14      |\n"
            "| Mitosis | 0.0367 | 0.0649 | 1.77      |\n"
            "| Spots   | 0.0300 | 0.0620 | 2.07      |\n"
            "| Worms   | 0.0780 | 0.0610 | 0.78      |\n"
            "| Waves   | 0.0140 | 0.0540 | 3.86      |\n"
        )

    else:
        num_slider("Max nodes", "inp_coral_max_nodes", 40, 3000, 10)
        num_slider("Start nodes", "inp_coral_start_nodes", 8, 200, 1)
        num_slider("Start radius", "inp_coral_start_radius",
                   0.05, 0.45, 0.01, fmt="%.2f")
        num_slider("Iterations", "inp_coral_iterations",
                   10, 3000, 10)
        num_slider("Segment length", "inp_coral_segment_length",
                   0.1, 10.0, 0.1, fmt="%.1f")
        st.selectbox("Boundary shape", CHOICES["coral_boundary"],
                     key="inp_coral_boundary")
        num_slider("Margin", "inp_coral_margin", 0, 150, 5)
        num_slider("Boundary repulsion",
                   "inp_coral_boundary_strength",
                   0.0, 3.0, 0.05, fmt="%.2f")


# --- MIDDLE ---------------------------------------------------------------

with middle:
    preview_mode = st.radio(
        "Preview behaviour",
        CHOICES["preview_mode"],
        key="inp_preview_mode",
        horizontal=True,
    )

    full_params = _full_params()
    current_hash = _config_hash(full_params)
    did_generate = False
    generate_clicked = False

    if preview_mode != "Manual":
        if current_hash != st.session_state.last_hash:
            if preview_mode == "Live":
                dispatch_params = full_params
                spinner = "Generating live..."
            else:
                dispatch_params = _preview_params(full_params)
                spinner = "Generating preview..."
            with st.spinner(spinner):
                try:
                    svg, info = _dispatch(mode, dispatch_params)
                except Exception as exc:
                    svg = None
                    info = {"ok": False, "message": str(exc)}
            st.session_state.svg_result = svg
            st.session_state.last_info = info
            st.session_state.last_hash = current_hash
            st.session_state.svg_is_preview = (
                preview_mode == "Hybrid"
            )
            did_generate = True

    info = st.session_state.last_info or {}
    has_error = bool(info) and not info.get("ok", True)

    if has_error:
        st.error(
            f"Generation failed: {info.get('message', 'unknown error')}"
        )
    elif info.get("message"):
        st.info(info["message"])

    if (not did_generate
            and st.session_state.svg_result is None
            and not has_error):
        st.info("Adjust controls to generate a pattern, or click "
                "**Generate full quality**.")

    if st.session_state.svg_result:

        width = int(st.session_state.inp_width)
        height = int(st.session_state.inp_height)
        max_preview = 700
        if width >= height:
            preview_height = max(250, int(max_preview * height / width))
        else:
            preview_height = max_preview

        svg_html = f"""
        <!DOCTYPE html>
        <html>
        <head>
        <style>
          html, body {{
            margin: 0; padding: 0; height: 100%;
            background: transparent; overflow: hidden;
          }}
          svg {{
            max-width: 100%; max-height: 100%;
            width: auto; height: auto;
            display: block; margin: 0 auto;
          }}
        </style>
        </head>
        <body>{st.session_state.svg_result}</body>
        </html>
        """
        _render_html(svg_html, preview_height)
        st.markdown(
            "<div style='height:1.5rem;'></div>",
            unsafe_allow_html=True,
        )

    # ---- One horizontal row: Generate | Download | Seed + dice -------
    _, c_gen, c_dl, c_seed, c_dice, _ = st.columns(
        [0.8, 0.9, 0.9, 1.2, 0.3, 0.8]
    )

    with c_gen:
        generate_clicked = st.button(
            "Generate full quality",
            type="primary",
            use_container_width=True,
            key="generate_button",
            **_BUTTON_KWARGS,
        )

    with c_dl:
        st.download_button(
            "Download SVG",
            data=st.session_state.svg_result or "",
            file_name="cellgen_pattern.svg",
            mime="image/svg+xml",
            use_container_width=True,
            disabled=st.session_state.svg_result is None,
        )

    with c_seed:
        def _seed_changed():
            raw = st.session_state.get("seed__txt", "")
            try:
                value = int(float(raw))
            except (TypeError, ValueError):
                st.session_state["seed__txt"] = str(
                    st.session_state.inp_seed
                )
                return
            value = max(0, min(999_999_999, value))
            st.session_state.inp_seed = value
            st.session_state["seed__txt"] = str(value)

        st.session_state["seed__txt"] = str(st.session_state.inp_seed)

        col_lbl, col_val = st.columns([0.6, 0.4])
        with col_lbl:
            st.markdown(
                "<div style='padding-top:0.55rem; font-size:0.85rem; "
                "text-align:right; padding-right:0.3rem;'>"
                "Seed</div>",
                unsafe_allow_html=True,
            )
        with col_val:
            st.text_input(
                "Seed",
                key="seed__txt",
                label_visibility="collapsed",
                on_change=_seed_changed,
                max_chars=10,
            )

    with c_dice:
        st.button(
            "🎲",
            on_click=_randomize_seed,
            key="dice_seed",
            use_container_width=True,
            help="New random seed.",
        )

    if generate_clicked:
        with st.spinner("Generating full quality..."):
            try:
                svg, info = _dispatch(mode, full_params)
            except Exception as exc:
                svg = None
                info = {"ok": False, "message": str(exc)}
        st.session_state.svg_result = svg
        st.session_state.last_info = info
        st.session_state.last_hash = current_hash
        st.session_state.svg_is_preview = False
        st.rerun()


# --- RIGHT ----------------------------------------------------------------

with right:
    if mode == "Turing":
        num_slider("Resolution scale", "inp_turing_scale", 2, 8, 1)
        num_slider("Simulation steps", "inp_turing_steps",
                   500, 8000, 500)
        num_slider("Contour smoothing", "inp_turing_smoothing",
                   0.0, 2.0, 0.05, fmt="%.2f")
        st.selectbox("Render mode", CHOICES["turing_mode"],
                     key="inp_turing_mode")

    elif mode == "Coral":
        num_slider("Repel radius", "inp_coral_repel_radius",
                   5.0, 100.0, 1.0, fmt="%.0f")
        num_slider("Repulsion", "inp_coral_repulsion",
                   0.0, 3.0, 0.05, fmt="%.2f")
        num_slider("Attraction", "inp_coral_attraction",
                   0.0, 1.5, 0.05, fmt="%.2f")
        num_slider("Alignment", "inp_coral_alignment",
                   0.0, 1.5, 0.05, fmt="%.2f")
        num_slider("Step size", "inp_coral_step_size",
                   0.01, 1.0, 0.01, fmt="%.2f")
        num_slider("Randomness", "inp_coral_randomness",
                   0.0, 1.0, 0.01, fmt="%.2f")
        num_slider("Centering", "inp_coral_centering",
                   0.0, 1.0, 0.05, fmt="%.2f")
        st.selectbox("Fill mode", CHOICES["coral_fill_mode"],
                     key="inp_coral_fill_mode")

    elif mode == "Cellular":
        st.selectbox("Fill mode", CHOICES["cell_fill_mode"],
                     key="inp_cell_fill_mode")

    if not st.session_state.inp_transparent:
        c_bg, c_st, c_sw = st.columns([1, 1, 0.6])
        with c_bg:
            st.color_picker("Background", key="inp_background")
        with c_st:
            st.color_picker("Stroke", key="inp_stroke")
        with c_sw:
            st.number_input(
                "Width",
                min_value=0.4, max_value=5.0, step=0.1,
                key="inp_stroke_width", format="%.1f",
            )
    else:
        c_st, c_sw = st.columns([1.4, 0.6])
        with c_st:
            st.color_picker("Stroke", key="inp_stroke")
        with c_sw:
            st.number_input(
                "Width",
                min_value=0.4, max_value=5.0, step=0.1,
                key="inp_stroke_width", format="%.1f",
            )

    st.checkbox("Transparent background", key="inp_transparent")

    c_w, c_h = st.columns([1, 1])
    with c_w:
        square_number("Width", "inp_width", 100, 3000)
    with c_h:
        square_number("Height", "inp_height", 100, 3000)

    c_save, c_load = st.columns([1, 1])
    with c_save:
        current_config = {
            key: st.session_state[f"inp_{key}"]
            for key in DEFAULTS
        }
        st.download_button(
            "Save JSON",
            data=json.dumps(current_config, indent=2),
            file_name="cellgen_config.json",
            mime="application/json",
            use_container_width=True,
        )
    with c_load:
        if _load_dialog is not None:
            if st.button("Load JSON", use_container_width=True,
                         key="load_json_btn"):
                _load_dialog()
        else:
            st.file_uploader(
                "Load JSON", type="json", key="config_upload",
                label_visibility="collapsed",
            )