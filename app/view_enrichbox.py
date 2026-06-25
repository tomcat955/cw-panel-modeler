"""Interactive 3D viewer for the enrichment box (deep mesh chamber + keeper door),
with a snap-to-corner MEASURE tool so you can verify dimensions yourself.

    python view_enrichbox.py

VIEW:    LEFT-drag orbit | scroll zoom | right-drag pan
MEASURE: hover a point and press  P  to drop it (snaps to the nearest corner -
         marker turns GREEN when snapped, yellow if free). Press P on a second
         point and it draws the line + distance (inches and feet-inches). A third
         P starts fresh. Distances also print to console, and a readout box sits
         at the top-left.
"""
import os, tempfile
import numpy as np
from build123d import Compound, export_stl
from enrichbox_model import EnrichBoxParams, build_groups
import pyvista as pv
from scipy.spatial import cKDTree

SNAP_TOL = 0.75   # inches: click within this of a corner/vertex and it snaps exactly

# per-group: (color, smooth_shading, draw_feature_edges)
STYLE = {
    "steel":      ("#8b929b", False, True),
    "track":      ("#5d7a9e", False, True),
    "box_mesh":   ("#b0542f", True,  False),
    "perf":       ("#4f93c8", False, True),
    "door_steel": ("#c9912b", False, True),
    "door_mesh":  ("#9c4a28", True,  False),
    "latch":      ("#202020", True,  False),
}


def _fmt(d):
    f = int(d // 12)
    i = d - 12 * f
    return f'{d:.3f}"' + (f"  ({f}'-{i:.3f}\")" if f else "")


def main():
    p = EnrichBoxParams()
    groups = build_groups(p)
    tmp = tempfile.mkdtemp(prefix="enrichbox3d_")

    pl = pv.Plotter(title=f"{p.name}  -  {p.frame_w:g}x{p.frame_h:g} x {p.depth:g}\" deep "
                          f"(projects keeper side)")
    snap_list = []
    for name, bodies in groups.items():
        if not bodies:
            continue
        color, smooth, edges = STYLE[name]
        fp = os.path.join(tmp, f"{name}.stl")
        export_stl(Compound(children=bodies), fp, tolerance=0.005, angular_tolerance=0.05)
        m = pv.read(fp)
        pl.add_mesh(m, color=color, smooth_shading=smooth, specular=0.08,
                    ambient=0.30, diffuse=0.93, roughness=0.8)
        if edges:
            pl.add_mesh(m.extract_feature_edges(feature_angle=30), color="#23262a",
                        line_width=1.2, render_lines_as_tubes=True)
        snap_list.append(m.points)

    # ---- snap-to-corner measurement ----------------------------------------
    snap_pts = np.vstack(snap_list)
    tree = cKDTree(snap_pts)
    state = {"picks": [], "actors": []}

    def snap(pt):
        d, i = tree.query(pt)
        return (snap_pts[i], True) if d <= SNAP_TOL else (np.asarray(pt, float), False)

    def readout(msg, color="black"):
        pl.add_text(msg, position="upper_left", font_size=14, color=color,
                    name="measure_readout")

    def clear():
        for a in state["actors"]:
            pl.remove_actor(a)
        state["actors"].clear()
        state["picks"].clear()

    def on_pick(pt, *_):
        if pt is None:
            return
        if len(state["picks"]) >= 2:
            clear()
        q, snapped = snap(np.asarray(pt, float))
        state["picks"].append(q)
        state["actors"].append(
            pl.add_mesh(pv.Sphere(radius=0.3, center=q),
                        color="lime" if snapped else "yellow"))
        if len(state["picks"]) == 1:
            readout(f"MEASURE  -  1st point set ({'corner' if snapped else 'free point'}); "
                    "press P on the 2nd point", "#1457b0")
        else:
            a, b = state["picks"]
            d = float(np.linalg.norm(a - b))
            state["actors"].append(pl.add_mesh(pv.Line(a, b), color="red", line_width=5))
            readout(f"MEASURE  =  {_fmt(d)}", "#b01414")
            print(f"MEASURE  {np.round(a,3)} -> {np.round(b,3)}   =  {_fmt(d)}")
        pl.render()

    pl.enable_surface_point_picking(callback=on_pick, show_point=False,
                                    show_message=False, tolerance=0.01)

    pl.enable_anti_aliasing("ssaa")
    pl.add_axes(line_width=3)
    pl.add_text(
        f"{p.name}  -  Z503 enrichment box (20\"-deep mesh chamber + keeper door)\n"
        "MEASURE: hover a point, press P (green = snapped to corner); 2nd P = distance; 3rd P resets\n"
        "LEFT-drag orbit  |  scroll zoom  |  right-drag pan",
        font_size=9, position="upper_edge")
    pl.set_background("#e9edf2")
    readout("MEASURE  -  press P on a corner to start", "#1457b0")
    pl.camera_position = "iso"
    pl.show()


if __name__ == "__main__":
    main()
