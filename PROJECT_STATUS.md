# CellGen — Organic Cellular Pattern Generator

## Current milestone
Step 11: compact layout, circle-morph corner rounding, fill modes,
Corral right-column split, mouse-wheel sliders, load JSON dialog.

## Files
- `app.py`: Streamlit interface
- `engine.py`: cellular geometry engine with fill-ring mode
- `morphology.py`: inset + circle-morph corner rounding
- `turing.py`: Gray-Scott reaction-diffusion (unchanged)
- `corral.py`: differential line growth with fill mode
- `PROJECT_STATUS.md`: this file
- `requirements.txt`: dependencies

## Changes in this version

### Layout
- Top padding increased so title and "Canvas" subtitle are not cropped.
- Middle column widened: `[0.85, 3, 1.15]`. Preview cap raised to
  700 px.
- Generate, Download, Seed + dice centered in the middle column.
- Dice button visible in all modes next to the seed field.
- Canvas (Width, Height) moved below mode-specific settings and
  appearance, above configuration.
- Configuration title removed.
- Stroke width is now a plain number input on the same row as
  background and stroke colour pickers.
- Save JSON / Load JSON on one row. Load JSON is a button that opens
  a file dialog (Streamlit `st.dialog`) in recent versions.
- Width and Height are square text fields (matching the paired
  slider fields). Seed is not square.
- Corral Forces section moved to the right column.

### Corner rounding (morphology.py)
- Real shape interpolation from polygon (0) through smooth curve (0.5)
  to near-circle (1). Radial pull toward mean radius + Chaikin corner
  cutting. Independent of the inset distance.

### Fill modes
- Cellular: `Outline` (previous behaviour) or `Fill ring` — combined
  single SVG `<path>` with `fill-rule="evenodd"`, inner shapes become
  holes, the region between outer wall and inner shape is filled.
- Corral: `Outline` or `Fill` — the closed loop path is filled.
- Turing: existing `fill` / `stroke` render mode unchanged.

### Interaction
- Sliders respond to mouse wheel via injected JS. Cross-frame
  scripting requires same-origin (localhost qualifies). If the
  environment blocks it, the wheel listener silently does nothing.
- Top padding increased.

## Dependencies
- Required: Python 3.12, Streamlit, NumPy
- Required for Turing: `scikit-image`
- Recommended for morphology: `shapely`

## Deferred
- Presets.
- Corral enclosure detection.
- Advanced Turing controls (connectivity, irregularity).
- DLA and Laplacian growth placeholders as code.
- JSON schema versioning.