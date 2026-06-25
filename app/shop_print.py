"""
CW Mesh Panel - SHOP DRAWING -> PDF (single sheet, fab-ready).

Design rule: the floor never does math. Every number is pre-computed and
absolute - cut lengths, miters, hole locations (from one end), weld sizes.
One 11x17 sheet carries: front elevation, isometric, a TYP frame section,
a cut list / BOM, weld callouts, notes, and a title + revision block. Driven by
the same PanelParams as the STEP, so the drawing and the model can't disagree.
"""
import os
import tempfile
import textwrap
from fractions import Fraction

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
from matplotlib.backends.backend_pdf import PdfPages

from panel_model import (PanelParams, mesh_plan, check_warnings, frame_pieces,
                         frame_weight, mesh_weight, mesh_blank, MESH_STOCK_MAX)

try:
    from view3d import render_iso_png
except Exception:
    render_iso_png = None

from datetime import date as _date
DATE = _date.today().isoformat()
DRAWN_BY = "TCB Metalworks"
LINE = dict(color="black", lw=1.2)
THIN = dict(color="0.55", lw=0.5)
MESHLN = dict(color="0.8", lw=0.35)        # faint: mesh reads as texture, recedes
DIMC = "#0040a0"


def _hole(ax, cx, cy, r, cl):
    """Drilled-hole symbol: white knockout + circle + center-mark cross."""
    ax.add_patch(plt.Circle((cx, cy), cl, facecolor="white", edgecolor="none", zorder=4))
    ax.add_patch(plt.Circle((cx, cy), r, fill=False, color="black", lw=1.1, zorder=6))
    ax.plot([cx - cl, cx + cl], [cy, cy], color="black", lw=0.5, zorder=6)
    ax.plot([cx, cx], [cy - cl, cy + cl], color="black", lw=0.5, zorder=6)


def _proj_symbol(ax, cx, cy, s=0.045):
    """Third-angle projection symbol: end-view circles LEFT of the cone frustum."""
    ax.add_patch(plt.Polygon([(cx + 0.4 * s, cy - 0.6 * s), (cx + 1.9 * s, cy - 1.0 * s),
                              (cx + 1.9 * s, cy + 1.0 * s), (cx + 0.4 * s, cy + 0.6 * s)],
                             closed=True, fill=False, lw=0.7))
    ax.add_patch(plt.Circle((cx - 1.1 * s, cy), 1.0 * s, fill=False, lw=0.7))
    ax.add_patch(plt.Circle((cx - 1.1 * s, cy), 0.55 * s, fill=False, lw=0.7))


def _breakline(ax, x0, y0, x1, y1, amp=0.55, n=25):
    """Zigzag break line from (x0,y0) to (x1,y1) for broken-out views."""
    import numpy as np
    t = np.linspace(0, 1, n)
    xs, ys = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
    dx, dy = x1 - x0, y1 - y0
    L = (dx * dx + dy * dy) ** 0.5 or 1.0
    nx, ny = -dy / L, dx / L
    off = amp * np.array([0, 1, 0, -1] * n)[:n]
    ax.plot(xs + nx * off, ys + ny * off, color="black", lw=0.7, zorder=4)


def _frac(v, denom=16):
    neg = v < 0
    v = abs(v)
    whole = int(round(v * denom)) // denom
    f = Fraction(int(round(v * denom)) - whole * denom, denom)
    if f == 0:
        s = str(whole)
    elif whole == 0:
        s = f"{f.numerator}/{f.denominator}"
    else:
        s = f"{whole}-{f.numerator}/{f.denominator}"
    return ("-" if neg else "") + s


def _fmt(v):
    return _frac(v) + "\""


def _hl(v):
    return ", ".join(_fmt(x) for x in v)


def _dim_h(ax, x1, x2, y, text, tick=0.6):
    ax.annotate("", xy=(x1, y), xytext=(x2, y),
                arrowprops=dict(arrowstyle="<|-|>", color=DIMC, lw=0.8, mutation_scale=8))
    ax.text((x1 + x2) / 2, y + 0.3, text, ha="center", va="bottom", fontsize=7.5, color=DIMC)
    for x in (x1, x2):
        ax.plot([x, x], [y - tick, y + tick], color=DIMC, lw=0.4)


def _dim_v(ax, y1, y2, x, text, tick=0.6):
    ax.annotate("", xy=(x, y1), xytext=(x, y2),
                arrowprops=dict(arrowstyle="<|-|>", color=DIMC, lw=0.8, mutation_scale=8))
    ax.text(x - 0.3, (y1 + y2) / 2, text, ha="right", va="center", rotation=90,
            fontsize=7.5, color=DIMC)
    for y in (y1, y2):
        ax.plot([x - tick, x + tick], [y, y], color=DIMC, lw=0.4)


def _fillet_symbol(ax, jx, jy, ex, ey, size_text, tri=0.18, note=""):
    """Simplified AWS fillet weld symbol: arrow leader to joint, ref line, triangle."""
    sign = 1 if ex >= jx else -1
    ax.annotate("", xy=(jx, jy), xytext=(ex, ey),
                arrowprops=dict(arrowstyle="-|>", color="black", lw=1.0, mutation_scale=9))
    rx2 = ex + sign * tri * 6
    ax.plot([ex, rx2], [ey, ey], color="black", lw=1.0)
    t0 = ex + sign * tri * 0.4
    ax.add_patch(plt.Polygon([(t0, ey), (t0, ey + tri), (t0 + sign * tri, ey)], color="black"))
    ax.text(t0 + sign * tri * 1.4, ey + tri * 0.2, size_text, fontsize=7, va="bottom",
            ha="left" if sign > 0 else "right")
    if note:
        ax.text(rx2, ey + tri * 1.4, note, fontsize=6.5, va="bottom",
                ha="left" if sign > 0 else "right")


def _section(ax, p):
    """TYP frame section A-A: angle profile + mesh lap + weld + mounting hole."""
    leg, thk, D, pitch, wire = p.angle_leg, p.angle_thk, p.depth, p.mesh_pitch, p.wire_dia
    lx, _ = mesh_plan(p)
    oh = lx.overhang
    hole_dia = max(p.left.dia, p.right.dia, p.top.dia, p.bottom.dia)
    ax.set_aspect("equal"); ax.axis("off")

    # angle L: heel at origin, flat leg +x (points to opening), standing leg +y (depth)
    Lshape = [(0, 0), (leg, 0), (leg, thk), (thk, thk), (thk, D), (0, D)]
    ax.add_patch(plt.Polygon(Lshape, closed=True, facecolor="#c8ccd2", edgecolor="black", lw=1.3))

    # mesh wires laid on the flat leg, lapping `oh` from the toe (x=leg) inward
    wy = thk + wire / 2
    x = leg - oh + wire / 2
    while x < leg + 2.3 * pitch:
        ax.add_patch(plt.Circle((x, wy), wire / 2, facecolor="#b0542f", edgecolor="#7a3a20", lw=0.6))
        x += pitch
    ax.plot([leg - oh, leg + 2.3 * pitch], [wy, wy], color="#b0542f", lw=1.2, alpha=0.55)

    # mounting hole in the standing leg at mid-depth
    ax.add_patch(plt.Circle((thk / 2, D / 2), hole_dia / 2, facecolor="white",
                            edgecolor="black", lw=1.0, ls=(0, (3, 2))))

    # dimensions
    _dim_v(ax, 0, D, -0.6, _fmt(D), tick=0.12)             # depth
    _dim_h(ax, 0, leg, -0.7, _fmt(leg), tick=0.12)         # leg width
    _dim_h(ax, leg - oh, leg, D + 0.5, _fmt(oh) + " LAP", tick=0.12)
    ax.annotate(_fmt(thk) + " THK", xy=(thk, D * 0.78), xytext=(thk + 0.7, D * 0.85),
                fontsize=6.5, ha="left", arrowprops=dict(arrowstyle="-", lw=0.5))
    ax.annotate("Ø" + _fmt(wire) + " WIRE", xy=(leg + pitch, wy), xytext=(leg + pitch, wy + 1.0),
                fontsize=6.5, ha="center", arrowprops=dict(arrowstyle="-", lw=0.6))
    ax.annotate("Ø" + _fmt(hole_dia) + " THRU,\nCENTERED ON " + _fmt(leg) + " LEG",
                xy=(thk / 2, D / 2), xytext=(-2.9, D + 0.2), fontsize=6.5, ha="left",
                va="bottom", arrowprops=dict(arrowstyle="-|>", lw=0.6, mutation_scale=7))
    # mesh-to-leg weld: real callout (3/16 fillet, 1" min, both sides, ea wire)
    _fillet_symbol(ax, leg - oh + 0.12, thk, leg + 0.5, D + 0.1, _fmt(p.mesh_weld_size), tri=0.12,
                   note=f"{_fmt(p.mesh_weld_size)} FIL x {_fmt(p.mesh_weld_len)} MIN,\n"
                        "EA WIRE BOTH SIDES (TYP)")

    ax.set_xlim(-3.1, leg + 1.9 * pitch + 0.3)
    ax.set_ylim(-1.5, D + 1.5)
    ax.set_title("SECTION  A-A   (TYP. ALL SIDES)", fontsize=8, fontweight="bold")


def _panel(fig, x, y, w, h):
    a = fig.add_axes([x, y, w, h])
    a.set_xlim(0, 1); a.set_ylim(0, 1); a.axis("off")
    return a


def make_print(p: PanelParams, path: str, date: str = DATE):
    W, H, leg = p.width, p.height, p.angle_leg
    warns = check_warnings(p)
    lx, ly = mesh_plan(p)
    bw, bl = mesh_blank(p)

    # optional iso render (graceful if pyvista/VTK unavailable)
    iso_png = None
    if render_iso_png is not None:
        try:
            iso_png = os.path.join(tempfile.mkdtemp(prefix="prn_"), "iso.png")
            render_iso_png(p, iso_png)
        except Exception:
            iso_png = None

    fig = plt.figure(figsize=(17, 11))
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    fig.add_artist(plt.Rectangle((0.012, 0.018), 0.976, 0.964, fill=False, lw=1.5,
                                 transform=fig.transFigure))

    # ===================== front elevation (left) ============================
    ax = fig.add_axes([0.035, 0.06, 0.42, 0.86]); ax.set_aspect("equal"); ax.axis("off")
    pad = max(W, H) * 0.20 + 7
    ax.set_xlim(-pad, W + pad * 0.45); ax.set_ylim(-pad, H + pad * 0.5)

    ax.add_patch(plt.Rectangle((0, 0), W, H, fill=False, **LINE))
    ax.add_patch(plt.Rectangle((leg, leg), W - 2 * leg, H - 2 * leg, fill=False, **LINE))

    ox, oy = W / 2, H / 2
    hx, hy = (W - 2 * leg) / 2, (H - 2 * leg) / 2

    # ---- mesh: FULL 2x2 field, drawn FAINT so it reads "mesh-filled" but
    # recedes behind the holes/dims/callouts (info hierarchy by weight) ---------
    for xx in lx.positions:
        ax.plot([ox + xx, ox + xx], [oy - (hy + ly.overhang), oy + (hy + ly.overhang)], **MESHLN)
    for yy in ly.positions:
        ax.plot([ox - (hx + lx.overhang), ox + (hx + lx.overhang)], [oy + yy, oy + yy], **MESHLN)
    ax.text(ox, oy, f"{_frac(p.mesh_pitch)}x{_frac(p.mesh_pitch)} WWM, Ø{_frac(p.wire_dia)} WIRE "
            "(DIAGRAMMATIC)\n"
            f"LAP {_fmt(lx.overhang)} ONTO LEG - SEE SECTION A-A & NOTES",
            ha="center", va="center", fontsize=8, color="0.3",
            bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="0.55", alpha=0.93))

    # ---- mounting holes: circle + center mark, dim'd to datum centerlines -----
    from panel_model import hole_positions
    inset = leg / 2
    rdraw = max(W, H) * 0.0075
    cl = rdraw * 1.7
    bot = [ox + d for d in hole_positions(W, p.bottom.count, p.bottom.edge)]
    top = [ox + d for d in hole_positions(W, p.top.count, p.top.edge)]
    lft = [oy + d for d in hole_positions(H, p.left.count, p.left.edge)]
    rgt = [oy + d for d in hole_positions(H, p.right.count, p.right.edge)]
    centers = ([(cx, inset) for cx in bot] + [(cx, H - inset) for cx in top]
               + [(inset, cy) for cy in lft] + [(W - inset, cy) for cy in rgt])
    for cx, cy in centers:
        _hole(ax, cx, cy, rdraw, cl)
    dias = {p.bottom.dia, p.top.dia, p.left.dia, p.right.dia}
    if len(dias) == 1 and centers:
        ref = (top[0], H - inset) if top else (bot[0], inset)
        ax.annotate(f"({len(centers)})  Ø{_frac(dias.pop())} THRU - TYP",
                    xy=ref, xytext=(0, H + pad * 0.14), fontsize=8, ha="left",
                    va="bottom", arrowprops=dict(arrowstyle="-|>", lw=0.7, mutation_scale=8))

    # ---- dims: overall + hole centerlines from datum, with witness lines ------
    _dim_h(ax, 0, W, -pad * 0.42, _fmt(W) + "  OVERALL")
    _dim_v(ax, 0, H, -pad * 0.42, _fmt(H) + "  OVERALL")
    yb = -pad * 0.16
    for cx in bot:
        ax.plot([cx, cx], [inset, yb], color=DIMC, lw=0.35)
        _dim_h(ax, 0, cx, yb, _fmt(cx), tick=0.5)
        yb -= pad * 0.075
    xb = -pad * 0.16
    for cy in lft:
        ax.plot([inset, xb], [cy, cy], color=DIMC, lw=0.35)
        _dim_v(ax, 0, cy, xb, _fmt(cy), tick=0.5)
        xb -= pad * 0.075

    # datum marker
    ax.add_patch(plt.Polygon([(0, 0), (-pad * 0.045, -pad * 0.045), (0, -pad * 0.065)], color="black"))
    ax.text(-pad * 0.05, -pad * 0.10, "DATUM 0,0", fontsize=6.5, ha="left")

    # cutting-plane line A-A across the right rail (clear of all dimensions)
    ys = oy
    ax.plot([W - leg - 3.0, W + 2.0], [ys, ys], color="black", lw=1.5)
    for sx in (W - leg - 3.0, W + 2.0):
        ax.annotate("", xy=(sx - 1.9, ys), xytext=(sx, ys),
                    arrowprops=dict(arrowstyle="-|>", lw=1.5, mutation_scale=12))
        ax.text(sx, ys + 1.1, "A", fontsize=10, fontweight="bold", ha="center", va="bottom")

    # corner weld callout (proper shop note)
    ax.annotate(f"{_fmt(p.weld_size)} FILLET, MITERED CORNER,\nBOTH LEGS - TYP 4 CORNERS",
                xy=(W, H), xytext=(W - pad * 0.02, H + pad * 0.14), fontsize=7,
                ha="right", arrowprops=dict(arrowstyle="-|>", lw=0.7, mutation_scale=8))

    # hole pattern note (explicit, from the actual params)
    sset = {(s.count, s.dia, s.edge) for s in (p.bottom, p.top, p.left, p.right)}
    s0 = p.bottom
    if len(sset) == 1 and s0.count == 2:
        hole_note = (f"Ø{_frac(s0.dia)} THRU, 2 PER SIDE @ {_fmt(s0.edge)} FROM EACH CORNER, "
                     f"TYP 4 SIDES.  CL CENTERED ON {_fmt(leg)} LEG.")
    elif len(sset) == 1:
        hole_note = (f"Ø{_frac(s0.dia)} THRU, {s0.count} PER SIDE, TYP 4 SIDES - "
                     f"LOCATIONS PER CUT LIST.  CL CENTERED ON {_fmt(leg)} LEG.")
    else:
        hole_note = "HOLES PER CUT LIST (QTY / SIZE / LOCATION PER SIDE).  CL CENTERED ON LEG."

    ax.text(ox, H + pad * 0.30, p.name, ha="center", va="bottom", fontsize=16, fontweight="bold")
    ax.text(ox, -pad * 0.53, "FRONT ELEVATION", ha="center", fontsize=9, fontweight="bold")
    ax.text(ox, -pad * 0.62, hole_note, ha="center", fontsize=7.5, style="italic")
    ax.text(ox, -pad * 0.70, "Hole CLs dim'd from datum (outside corner).",
            ha="center", fontsize=7.5, style="italic")

    # ===================== iso (small) + section (right top) =================
    ax_iso = fig.add_axes([0.47, 0.725, 0.185, 0.195]); ax_iso.axis("off")
    if iso_png:
        ax_iso.imshow(mpimg.imread(iso_png))
    ax_iso.set_title("ISOMETRIC", fontsize=7.5, fontweight="bold")

    ax_sec = fig.add_axes([0.655, 0.625, 0.315, 0.315])
    _section(ax_sec, p)

    # ===================== cut list / BOM ====================================
    fig.text(0.47, 0.608, "CUT LIST  /  BOM", fontsize=10, fontweight="bold", va="bottom")
    ax_cl = fig.add_axes([0.47, 0.505, 0.50, 0.095]); ax_cl.axis("off")
    rows = [["MARK", "DESCRIPTION", "QTY", "CUT LENGTH", "ENDS", "DRILL  (from one end)"]]
    for i, fpc in enumerate(frame_pieces(p), 1):
        drill = (f"Ø{_frac(fpc['dia'])} THRU @ " + _hl(fpc["holes"])) if fpc["holes"] else "-"
        rows.append([f"F{i}", f"{_fmt(leg)}x{_fmt(leg)}x{_fmt(p.angle_thk)} ANGLE A36",
                     str(fpc["qty"]), _fmt(fpc["lp"]) + " LP", "45° MITER BOTH", drill])
    rows.append(["M1", f"{_fmt(p.mesh_pitch)}x{_fmt(p.mesh_pitch)} WWM, Ø{_frac(p.wire_dia)} WIRE",
                 "1", f"BLANK {_fmt(bw)} x {_fmt(bl)}", "-",
                 f"LAP {_fmt(lx.overhang)} ONTO LEG; PULL EDGE WIRE"])
    tbl = ax_cl.table(cellText=rows[1:], colLabels=rows[0], loc="upper center", cellLoc="left",
                      colWidths=[0.05, 0.25, 0.05, 0.17, 0.15, 0.33])
    tbl.auto_set_font_size(False); tbl.set_fontsize(7); tbl.scale(1, 1.3)
    for (r, c), cell in tbl.get_celld().items():
        cell.set_edgecolor("#888")
        if r == 0:
            cell.set_facecolor("#333"); cell.set_text_props(color="white", fontweight="bold")
    fig.text(0.47, 0.492, "LP = LONG POINT TO LONG POINT.    MATERIAL: A36.    "
             f"EST WT {frame_weight(p)+mesh_weight(p):.0f} lb "
             f"(frame {frame_weight(p):.0f} + mesh {mesh_weight(p):.0f}).", fontsize=6.8, va="top")

    # ===================== hole schedule =====================================
    total_holes = sum(s.count for s in (p.top, p.bottom, p.left, p.right))
    uni = len({(s.count, s.dia, s.edge) for s in (p.top, p.bottom, p.left, p.right)}) == 1
    ax_hs = fig.add_axes([0.47, 0.40, 0.50, 0.06]); ax_hs.set_xlim(0, 1); ax_hs.set_ylim(0, 1)
    ax_hs.axis("off")
    ax_hs.add_patch(plt.Rectangle((0, 0), 1, 1, fill=False, lw=1.0))
    ax_hs.text(0.012, 0.74, "HOLE SCHEDULE", fontsize=8, fontweight="bold", va="center")
    if uni:
        hs = (f"{total_holes}X  Ø{_frac(p.bottom.dia)} THRU IN {_fmt(leg)} ANGLE FACE; CL 1\" FROM "
              f"OUTSIDE EDGE.\n{p.bottom.count} PER SIDE @ {_fmt(p.bottom.edge)} FROM EACH END, ALL 4 "
              "SIDES.  LOCATE FROM DATUM PER ELEVATION.")
    else:
        hs = (f"{total_holes}X  Ø{_frac(p.bottom.dia)} THRU IN {_fmt(leg)} ANGLE FACE; CL 1\" FROM "
              "OUTSIDE EDGE.\nQTY / LOCATION PER SIDE - SEE CUT LIST & ELEVATION.")
    ax_hs.text(0.012, 0.34, hs, fontsize=6.8, va="center")

    # ===================== notes (lower-left of right column) ================
    ax_n = fig.add_axes([0.47, 0.045, 0.30, 0.345]); ax_n.axis("off")
    fnote = (f"FINISH {p.finish} AFTER FAB PER ASTM A123/A123M;\n     REPAIR PER ASTM A780."
             if "GALV" in p.finish.upper() else f"FINISH: {p.finish}.")
    notes = (
        "NOTES\n"
        f"1.  FRAME {_fmt(leg)}x{_fmt(leg)}x{_fmt(p.angle_thk)} ANGLE A36; {_fmt(p.weld_size)} FILLET,\n"
        "     MITERED CORNERS BOTH LEGS, TYP 4 CORNERS.\n"
        f"2.  INFILL {_fmt(p.mesh_pitch)}x{_fmt(p.mesh_pitch)} WWM, Ø{_frac(p.wire_dia)} WIRE "
        f"({_fmt(p.mesh_pitch)} C/C). CUT\n     {_fmt(bw)}x{_fmt(bl)}; CENTER IN FRAME FOR "
        f"{_fmt(lx.overhang)} LAP ALL SIDES.\n"
        "3.  REMOVE OUTER EDGE WIRE ALL 4 SIDES; NO SHARP\n     STUBS. CUT FLUSH IF STUB < 5/8\".\n"
        f"4.  WELD EACH WIRE END TO LEG, ALL 4 SIDES:\n     {_fmt(p.mesh_weld_size)} FILLET x "
        f"{_fmt(p.mesh_weld_len)} MIN, BOTH SIDES OF WIRE.\n"
        "5.  ALL WELDING PER AWS D1.1.\n"
        f"6.  DRILL Ø{_frac(p.bottom.dia)} THRU PER HOLE SCHEDULE.\n"
        "7.  FRAME SQUARE WITHIN 1/16\" (DIAGONALS EQUAL).\n"
        f"8.  {fnote}\n"
        "9.  DRESS WELDS & WIRE ENDS FLUSH; REMOVE BURRS,\n     SPATTER, SHARP EDGES & ZINC SPIKES "
        "(ANSI B11.19).\n"
        f"10. MOUNTING HARDWARE {p.hardware}.\n"
        "11. UNLESS NOTED: ±1/16\"; HOLE CL ±1/16\".  INCHES.\n"
        "12. DO NOT SCALE DRAWING."
    )
    ax_n.text(0, 1, notes, ha="left", va="top", fontsize=6.5, family="monospace")

    # ===================== title + revision block ============================
    ax_tb = fig.add_axes([0.775, 0.045, 0.20, 0.345]); ax_tb.set_xlim(0, 1); ax_tb.set_ylim(0, 1)
    ax_tb.axis("off")
    ax_tb.add_patch(plt.Rectangle((0, 0), 1, 1, fill=False, lw=1.5))

    def L(x, y, lab, val, vsz=7.5):
        ax_tb.text(x, y, lab, fontsize=5.3, color="0.4", va="top")
        ax_tb.text(x, y - 0.030, str(val), fontsize=vsz, fontweight="bold", va="top")

    ax_tb.text(0.04, 0.975, DRAWN_BY, fontsize=11, fontweight="bold", va="top")
    ax_tb.text(0.04, 0.915, "WELDED MESH PANEL  -  SHOP DRAWING", fontsize=5.3, va="top")
    for yy in (0.88, 0.80, 0.72, 0.64, 0.56, 0.48, 0.40, 0.20):
        ax_tb.plot([0, 1], [yy, yy], color="black", lw=0.6)
    ax_tb.plot([0.5, 0.5], [0.20, 0.72], color="black", lw=0.6)
    L(0.04, 0.865, "CUSTOMER", p.customer or "")
    L(0.04, 0.785, "PROJECT", p.project or "")
    L(0.04, 0.705, "PART", p.name)
    L(0.54, 0.705, "DWG NO", p.dwg_no or p.name)
    L(0.04, 0.625, "SIZE", f"{_fmt(W)}x{_fmt(H)}x{_fmt(p.depth)}", vsz=6.8)
    L(0.54, 0.625, "FINISH", p.finish, vsz=6.8)
    L(0.04, 0.545, "DRAWN", p.drawn_by or "")
    L(0.54, 0.545, "CHK", p.checked_by or "")
    L(0.04, 0.465, "DATE", date, vsz=6.8)
    L(0.54, 0.465, "QTY", "1")
    L(0.04, 0.385, "SCALE", "NTS")
    L(0.54, 0.385, "SHEET", "1 OF 1")
    ax_tb.text(0.05, 0.31, "THIRD ANGLE", fontsize=5.3, color="0.4", va="top")
    _proj_symbol(ax_tb, 0.62, 0.275, s=0.05)
    ax_tb.text(0.03, 0.165, "REV", fontsize=5.3, color="0.4")
    ax_tb.text(0.20, 0.165, "DATE", fontsize=5.3, color="0.4")
    ax_tb.text(0.50, 0.165, "DESCRIPTION", fontsize=5.3, color="0.4")
    ax_tb.text(0.04, 0.05, "0", fontsize=7, va="bottom")
    ax_tb.text(0.20, 0.05, date, fontsize=6, va="bottom")
    ax_tb.text(0.50, 0.05, "ISSUED FOR FAB", fontsize=6.5, va="bottom")

    # ===================== warning banner ====================================
    if warns:
        body = "\n".join(textwrap.fill(w, 64) for w in warns)
        ax_w = fig.add_axes([0.47, 0.945, 0.50, 0.035]); ax_w.axis("off")
        ax_w.add_patch(plt.Rectangle((0, 0), 1, 1, transform=ax_w.transAxes,
                       facecolor="#ffd400", edgecolor="red", lw=2))
        ax_w.text(0.5, 0.5, "⚠  " + body, ha="center", va="center", fontsize=7,
                  fontweight="bold", transform=ax_w.transAxes)

    with PdfPages(path) as pdf:
        pdf.savefig(fig)
    plt.close(fig)
    return warns


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "cw1typpanel_drawing.pdf"
    w = make_print(PanelParams(width=48.5, height=48.5), out)
    print("Wrote", out)
    for line in w:
        print("WARNING:", line)
