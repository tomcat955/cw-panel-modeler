"""Interactive 3D viewer for a generated panel.

Run as a standalone process (the app launches it):  python view3d.py params.json
Opens a VTK window: LEFT-drag = orbit, SCROLL = zoom, RIGHT-drag/SHIFT-drag = pan.
Frame is steel-gray, mesh is rust-orange.
"""
import sys, os, json, tempfile

from build123d import Compound, export_stl
from panel_model import PanelParams, SideHoles, build_panel
import pyvista as pv


def load_params(path) -> PanelParams:
    d = json.load(open(path))
    for k in ("left", "right", "top", "bottom"):
        d[k] = SideHoles(**d[k])
    return PanelParams(**d)


def render_iso_png(p: PanelParams, path: str, size=(760, 600)):
    """Off-screen isometric render of the panel to a PNG (for the shop drawing)."""
    panel = build_panel(p)
    kids = list(panel.children)
    tmp = tempfile.mkdtemp(prefix="iso_")
    fp = os.path.join(tmp, "f.stl")
    export_stl(kids[0], fp, tolerance=0.01)
    pl = pv.Plotter(off_screen=True, window_size=list(size))
    fm = pv.read(fp)
    pl.add_mesh(fm, color="#8b929b", smooth_shading=False, specular=0.05,
                ambient=0.3, diffuse=0.95, roughness=0.85)
    pl.add_mesh(fm.extract_feature_edges(feature_angle=30), color="#23262a",
                line_width=1.2, render_lines_as_tubes=True)
    if len(kids) > 1:
        wp = os.path.join(tmp, "w.stl")
        export_stl(Compound(children=kids[1:]), wp, tolerance=0.006, angular_tolerance=0.05)
        pl.add_mesh(pv.read(wp), color="#b0542f", smooth_shading=True,
                    specular=0.1, ambient=0.3, diffuse=0.9)
    pl.enable_anti_aliasing("ssaa")
    pl.set_background("white")
    pl.camera_position = "iso"
    pl.screenshot(path)
    return path


def main(json_path):
    p = load_params(json_path)
    panel = build_panel(p)
    kids = list(panel.children)
    frame = kids[0]
    wires = Compound(children=kids[1:]) if len(kids) > 1 else None

    tmp = tempfile.mkdtemp(prefix="panel3d_")
    fp = os.path.join(tmp, "frame.stl")
    export_stl(frame, fp, tolerance=0.005)

    pl = pv.Plotter(title=f"{p.name}   {p.width:g}\" x {p.height:g}\" x {p.depth:g}\"")

    # Frame: FLAT shading (keeps the angle's sharp faces crisp, not warped) +
    # matte steel + a crisp feature-edge outline so it reads like solid steel.
    fm = pv.read(fp)
    pl.add_mesh(fm, color="#8b929b", smooth_shading=False, specular=0.05,
                ambient=0.28, diffuse=0.95, metallic=0.0, roughness=0.85)
    pl.add_mesh(fm.extract_feature_edges(feature_angle=30), color="#23262a",
                line_width=1.5, render_lines_as_tubes=True)

    # Mesh wires: round, so smooth shading reads fine; keep matte too.
    if wires is not None:
        wp = os.path.join(tmp, "wires.stl")
        export_stl(wires, wp, tolerance=0.004, angular_tolerance=0.05)
        pl.add_mesh(pv.read(wp), color="#b0542f", smooth_shading=True,
                    specular=0.1, ambient=0.3, diffuse=0.9)

    pl.enable_anti_aliasing("ssaa")
    pl.add_axes(line_width=3)
    pl.add_text(f"{p.name}  -  2x2x1/4 angle frame, 2x2x1/4 mesh\n"
                "LEFT-drag orbit  |  scroll zoom  |  right-drag pan",
                font_size=9, position="upper_edge")
    pl.set_background("#e9edf2")
    pl.camera_position = "iso"
    pl.show()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: python view3d.py params.json"); sys.exit(1)
    main(sys.argv[1])
