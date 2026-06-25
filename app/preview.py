"""Multi-angle render of the generated panel solid.

`build_figure(params)` returns a matplotlib Figure (used both by the CLI here and
by the live Preview window in app.py). `render(params, png)` saves it to a file.
"""
import os, sys, struct, tempfile
import numpy as np
from matplotlib.figure import Figure
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from build123d import Compound, export_stl
from panel_model import build_panel, PanelParams


def _stl_tris(path):
    with open(path, "rb") as f:
        f.read(80)
        n = struct.unpack("<I", f.read(4))[0]
        if n == 0:
            return np.zeros((0, 3, 3), np.float32)
        data = np.frombuffer(f.read(n * 50), dtype=np.uint8).reshape(n, 50)
    verts = np.zeros((n, 3, 3), np.float32)
    for i in range(3):
        verts[:, i, :] = data[:, 12 + i * 12:24 + i * 12].copy().view(np.float32).reshape(n, 3)
    return verts


def _meshes(p: PanelParams, tol=0.02):
    panel = build_panel(p)
    kids = list(panel.children)
    frame = kids[0]
    wires = Compound(children=kids[1:]) if len(kids) > 1 else None
    d = tempfile.mkdtemp(prefix="panelprev_")
    fp = os.path.join(d, "f.stl")
    export_stl(frame, fp, tolerance=tol)
    ftri = _stl_tris(fp)
    if wires is not None:
        wp = os.path.join(d, "w.stl")
        export_stl(wires, wp, tolerance=tol)
        wtri = _stl_tris(wp)
    else:
        wtri = np.zeros((0, 3, 3), np.float32)
    return ftri, wtri


def build_figure(p: PanelParams) -> Figure:
    ftri, wtri = _meshes(p)
    W, H, D = p.width, p.height, p.depth
    z = max(W, H)
    corner = min(16, W / 2, H / 2)
    # title, elev, azim, (xlim, ylim, zlim, aspect), draw_mesh
    views = [
        ("ISOMETRIC", 26, -55, ((0, W), (0, H), (0, z), (W, H, D)), True),
        ("FRONT  (mesh face)", 62, -90, ((0, W), (0, H), (0, z), (W, H, D)), True),
        ("EDGE  (shows 2\" depth)", 3, -90, ((0, W), (0, H), (0, z), (W, H, D * 8)), True),
        ("CORNER, FRAME ONLY  (1/2\" holes @ corner)", 20, -128,
         ((0, corner), (0, corner), (0, D), (corner, corner, D * 3)), False),
    ]
    fig = Figure(figsize=(11, 8))
    fig.suptitle(f"{p.name}   {W:g}\" x {H:g}\" x {D:g}\"  "
                 f"-  frame 2x2x1/4 angle, 2x2x1/4 mesh",
                 fontsize=12, fontweight="bold")
    for k, (title, elev, azim, (xl, yl, zl, asp), draw_mesh) in enumerate(views, 1):
        ax = fig.add_subplot(2, 2, k, projection="3d")
        ax.add_collection3d(Poly3DCollection(ftri, facecolor="#9aa3ad",
                            edgecolor="#3a3f44", linewidths=0.2))
        if draw_mesh and len(wtri):
            ax.add_collection3d(Poly3DCollection(wtri, facecolor="#c45b3a",
                                edgecolor="none"))
        ax.set_xlim(*xl); ax.set_ylim(*yl); ax.set_zlim(*zl)
        ax.set_box_aspect(asp)
        ax.view_init(elev=elev, azim=azim)
        ax.set_title(title, fontsize=9)
        ax.set_axis_off()
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    return fig


def render(p: PanelParams, out_png: str):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    fig = build_figure(p)
    FigureCanvasAgg(fig).print_png(out_png)
    print("Wrote", out_png)


if __name__ == "__main__":
    render(PanelParams(), sys.argv[1] if len(sys.argv) > 1 else "panel_preview.png")
