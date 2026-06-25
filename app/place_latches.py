"""Interactive latch placement.

    python place_latches.py

Drag the RED sphere handles to slide each latch around the door face. The latch
follows the handle (X/Y; it stays on the door plane). The readout shows live
positions. Press:
    S  - snap both latches to clean dimensions (X to 1/4", Y to 1/2", symmetric)
    P  - print the current latch_x / latch_ys to the console (to bake into model)

Get them close, hit S, and read off the snapped values.
"""
import os, tempfile
import numpy as np
from build123d import Compound, export_stl
from enrichbox_model import EnrichBoxParams, build_groups, _load_latch
from view_enrichbox import STYLE
import pyvista as pv


def main():
    p = EnrichBoxParams()
    groups = build_groups(EnrichBoxParams(with_latch=False))   # box+door, no baked latches
    tmp = tempfile.mkdtemp(prefix="placelatch_")

    pl = pv.Plotter(title="Place latches - drag red handles | S=snap  P=print")
    for name, bodies in groups.items():
        if not bodies:
            continue
        color, smooth, edges = STYLE[name]
        fp = os.path.join(tmp, f"{name}.stl")
        export_stl(Compound(children=bodies), fp, tolerance=0.006, angular_tolerance=0.05)
        m = pv.read(fp)
        pl.add_mesh(m, color=color, smooth_shading=smooth, ambient=0.3, diffuse=0.93)
        if edges:
            pl.add_mesh(m.extract_feature_edges(feature_angle=30), color="#23262a",
                        line_width=1.1, render_lines_as_tubes=True)

    # latch base mesh in LOCAL coords (anchor: plate-center X=0, bolt line Y=0)
    base = _load_latch()
    z0 = -base.bounding_box().max.Z                # sits on the door front
    lf = os.path.join(tmp, "latch.stl")
    export_stl(base, lf, tolerance=0.006, angular_tolerance=0.05)
    latch_src = pv.read(lf)

    pos = [[p.latch_x, p.latch_ys[0]], [p.latch_x, p.latch_ys[1]]]
    actors = []
    for x, y in pos:
        a = pl.add_mesh(latch_src.copy(), color="#202020", smooth_shading=True, specular=0.3)
        a.position = (x, y, z0)
        actors.append(a)

    def readout():
        (x0, y0), (x1, y1) = pos
        pl.add_text(f"LATCH placement\n top:    x={x0:+.2f}  y={y0:+.2f}\n bottom: x={x1:+.2f}  y={y1:+.2f}",
                    position="upper_left", font_size=13, color="#102a54", name="ro")

    def move(i, x, y):
        pos[i] = [x, y]
        actors[i].position = (x, y, z0)
        readout()
        pl.render()

    widgets = []
    for i, (x, y) in enumerate(pos):
        cb = (lambda idx: (lambda point: move(idx, float(point[0]), float(point[1]))))(i)
        widgets.append(pl.add_sphere_widget(cb, center=(x, y, z0), radius=0.7, color="red"))

    def snap():
        # X: shared, nearest 1/4"; Y: symmetric, nearest 1/2"
        xs = round(np.mean([pos[0][0], pos[1][0]]) / 0.25) * 0.25
        spread = round(np.mean([abs(pos[0][1]), abs(pos[1][1])]) / 0.5) * 0.5
        pos[0], pos[1] = [xs, spread], [xs, -spread]
        for i, (x, y) in enumerate(pos):
            actors[i].position = (x, y, z0)
            try:
                widgets[i].GetSphereProperty()           # touch to ensure alive
                widgets[i].SetCenter(x, y, z0)
            except Exception:
                pass
        readout()
        print(f"SNAPPED ->  latch_x = {xs:g}   latch_ys = ({spread:g}, {-spread:g})")
        pl.render()

    def dump():
        (x0, y0), (x1, y1) = pos
        print(f"current  ->  latch_x ~ {np.mean([x0,x1]):.3f}   "
              f"latch_ys = ({y0:.3f}, {y1:.3f})")

    pl.add_key_event("s", snap)
    pl.add_key_event("p", dump)

    pl.add_axes(line_width=3)
    pl.add_text("Drag the RED handles to place each latch.  S = snap to clean dims,  P = print values\n"
                "LEFT-drag orbit | scroll zoom | right-drag pan",
                font_size=9, position="upper_edge")
    pl.set_background("#e9edf2")
    readout()
    pl.camera_position = "xy"
    pl.show()


if __name__ == "__main__":
    main()
