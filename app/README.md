# CW Mesh Panel Generator

Parametric generator for TCB mesh panels (the `cw1typpanel` family): a
2×2×¼ angle frame with 2×2×¼ welded mesh infill and parametric mounting holes.
Give it the outer size and the per-side holes; it writes a **STEP solid** and a
**dimensioned PDF shop print** that are guaranteed to match (same parameters
drive both).

## Run

```
python app.py
```

Fill in Width/Height and the per-side hole boxes, then:

- **Preview 3D** — opens a fully interactive solid-shaded viewer in its own window:
  **left-drag = orbit, scroll = zoom, right-drag = pan.** Frame is gray, mesh is
  orange. Re-reads the form each time, so tweak a number and preview again.
- **Generate both** — writes `NAME_WxH.step` and a single-sheet **shop drawing**
  `NAME_WxH_print.pdf`: front elevation (dims from one datum), isometric, a TYP
  frame **section A-A** (mesh-on-leg + weld), a **cut list / BOM** (angle pieces
  with exact lengths, 45° miters, drill-from-one-end; mesh blank size; weights),
  weld callouts, notes, and a title + revision block. Built so the floor does
  **no math** — measure, cut, drill, weld.

Set **Finish** (per job) in the form; it flows to the BOM, notes, and title block.

Command line (defaults = 48×48, 2 holes/side @ 12″ from each end):

```
python panel_model.py  out.step      # STEP only
python shop_print.py   out.pdf       # print only
```

## Defaults (all editable in the form)

| Thing | Default |
|---|---|
| Frame | 2×2×¼ angle, mitered & welded, 2″ deep |
| Mesh | 2×2×¼ welded wire, fixed 2″ pitch |
| Holes | 2 per side, ½″ dia, 12″ in from each end |
| Weld land | mesh laps **1¼″** onto the leg (1″ floor, 1½″ ceiling); grid phased mid-gap so the cut never lands on a wire |
| Oversize warning | fires when the **mesh blank** (opening + both 1¼″ weld lands ≈ panel − 1.5″) exceeds **48.25″** stock width; still generates. `MESH_STOCK_MAX` in `panel_model.py` |

## Files

- `panel_model.py` — geometry → STEP (build123d). `PanelParams` is the spec object.
- `shop_print.py` — dimensioned elevation + notes + hole schedule + title block → PDF (matplotlib).
- `view3d.py` — interactive solid viewer (pyvista/VTK). The **Preview 3D** button launches it as a separate process.
- `preview.py` — static multi-angle PNG render (matplotlib); handy for documentation. Run standalone to save a PNG.
- `app.py` — tkinter form.

Requires: `build123d`, `matplotlib`, `pyvista` (+`vtk`). Install: `pip install build123d matplotlib pyvista`.

## Notes / next steps

- Mesh-blank width > 48.25″ only warns (length is unrestricted). Change `MESH_STOCK_MAX` in `panel_model.py`.
- Hole rule: `count==1` centers; `count>=2` puts one at `edge` from each end and
  spreads the rest evenly. Edit `hole_positions()` to change that logic.
- The STEP keeps the frame and each mesh wire as separate welded bodies (faithful
  to a real welded assembly), so it opens cleanly in Fusion for tweaks.
