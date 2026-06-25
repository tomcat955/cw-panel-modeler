"""Click-to-select part viewer - point at the parts you mean.

    python select_parts.py

LEFT-CLICK a part to select/deselect it (it turns yellow). The readout (top-left)
lists what's selected; the selection also prints to the console. Then just tell me
the names, e.g. "make back_frame + track_vert_L + track_vert_R 4x2".
    C - clear selection
    R - reprint the current selection
LEFT-drag orbit | scroll zoom | right-drag pan
"""
import os, tempfile
from build123d import Compound, export_stl
from enrichbox_model import EnrichBoxParams, build_groups
from view_enrichbox import STYLE
import pyvista as pv

HILITE = "#ffd400"


def named_parts(p):
    """Ordered [(name, bodies, base_color)] - structural parts individually, mesh merged."""
    g = build_groups(p)
    out, sc = [], STYLE["steel"][0]
    for nm, b in zip(["front_frame", "back_frame", "connector_BL", "connector_TL",
                      "connector_BR", "connector_TR"], g["steel"]):
        out.append((nm, [b], sc))
    if g["track"]:
        tc = STYLE["track"][0]
        out += [("track_vert_L", g["track"][0:2], tc),
                ("track_vert_R", g["track"][2:4], tc),
                ("track_header", g["track"][4:6], tc)]
    if g["box_mesh"]:
        out.append(("box_mesh", g["box_mesh"], STYLE["box_mesh"][0]))
    if g["door_steel"]:
        dc = STYLE["door_steel"][0]
        for nm, b in zip(["door_frame", "door_hinge_top", "door_hinge_bottom", "door_stop"],
                         g["door_steel"]):
            out.append((nm, [b], dc))
    if g["door_mesh"]:
        out.append(("door_mesh", g["door_mesh"], STYLE["door_mesh"][0]))
    for i, lat in enumerate(g["latch"]):
        out.append((["latch_top", "latch_bottom"][i] if i < 2 else f"latch_{i}",
                    [lat], STYLE["latch"][0]))
    return out


def main():
    p = EnrichBoxParams()
    parts = named_parts(p)
    tmp = tempfile.mkdtemp(prefix="selparts_")

    pl = pv.Plotter(title="Select parts - LEFT-CLICK to select | C=clear  R=report")
    actors, base = {}, {}
    for name, bodies, color in parts:
        fp = os.path.join(tmp, f"{name}.stl")
        export_stl(Compound(children=bodies), fp, tolerance=0.01, angular_tolerance=0.08)
        a = pl.add_mesh(pv.read(fp), color=color, smooth_shading=False,
                        ambient=0.3, diffuse=0.92, name=name)
        actors[name], base[name] = a, color

    sel = set()

    def readout():
        txt = "SELECTED:\n" + ("\n".join(f"  {s}" for s in sorted(sel)) if sel else "  (none)")
        pl.add_text(txt, position="upper_left", font_size=12, color="#102a54", name="sel_ro")

    def on_pick(actor):
        nm = getattr(actor, "name", None)
        if nm is None or nm not in actors:
            return
        if nm in sel:
            sel.discard(nm)
            actors[nm].prop.color = base[nm]
        else:
            sel.add(nm)
            actors[nm].prop.color = HILITE
        readout()
        print("SELECTED:", sorted(sel))
        pl.render()

    pl.enable_mesh_picking(on_pick, use_actor=True, left_clicking=True, show=False)

    def clear():
        for nm in list(sel):
            actors[nm].prop.color = base[nm]
        sel.clear()
        readout()
        pl.render()

    pl.add_key_event("c", clear)
    pl.add_key_event("r", lambda: print("CURRENT SELECTION:", sorted(sel)))

    pl.add_axes(line_width=3)
    pl.add_text("LEFT-CLICK parts to select (turn yellow).  C = clear,  R = print selection\n"
                "Tell me the selected names and what to change.\n"
                "LEFT-drag orbit | scroll zoom | right-drag pan",
                font_size=9, position="upper_edge")
    pl.set_background("#e9edf2")
    readout()
    pl.camera_position = "iso"
    pl.show()


if __name__ == "__main__":
    main()
