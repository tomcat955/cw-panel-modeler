"""
CW Mesh Panel - parametric 3D model -> STEP

Builds a 2x2x1/4 angle frame with 2x2x1/4 welded mesh infill and parametric
mounting holes. Geometry is faithful to TCB's cw1typpanel.step: a front flange
leg (in the panel face) + a perimeter wall leg (the 2" depth), holes through the
wall leg at mid-depth.

Coordinates: panel face in XY, centered on origin. Depth runs +Z (front face z=0).
All units are INCHES.
"""
from dataclasses import dataclass, field
from functools import reduce
from operator import add

from build123d import Box, Cylinder, Pos, Rot, Compound, export_step


# ---- the rule for how many / where the mounting holes land on one side -------
def hole_positions(side_length, count, edge):
    """Coordinates (centered on 0) of holes along a side of given length.

    count==1 -> centered. count>=2 -> one at `edge` from each end, the rest
    spread evenly between. Matches the default: 2 per side, 12" from each end.
    """
    if count <= 0:
        return []
    if count == 1:
        return [0.0]
    a = -side_length / 2 + edge
    b = side_length / 2 - edge
    step = (b - a) / (count - 1)
    return [a + i * step for i in range(count)]


def mesh_lines(span, pitch):
    """Centered wire coordinates across an opening of width `span` at `pitch`."""
    if span <= 0:
        return []
    n = int(span // pitch)          # number of full pitches that fit
    total = n * pitch
    start = -total / 2.0
    return [start + i * pitch for i in range(n + 1)]


@dataclass
class AxisLayout:
    """How the mesh sits along ONE axis (the locked weld-land rule).

    positions  : centered coords of the parallel wires that run along this axis
    overhang   : how far the PERPENDICULAR cross-wires lap past this axis's toe
                 onto the angle leg (the weld land)
    inset      : how far the outermost parallel wire sits inside the opening toe
    feasible   : True if we kept the >=1" weld land with the cut clear of any wire
    suggest    : nearest outer dimension that phases cleanly (for the flag)
    """
    positions: list
    overhang: float
    inset: float
    feasible: bool
    suggest: float


def axis_layout(opening, outer, leg, pitch, wire, oh_t, oh_min, oh_max, max_outer=None):
    """Solve one axis: phase the grid mid-gap and size the weld-land overhang.

    The mesh is a fixed `pitch` grid, so the outermost parallel wire can only
    land at integer-ish positions inside the opening. We anchor it as close to
    the toe as the grid allows (inset d), then lap the cross-wires `overhang`
    past the toe onto the leg. The cut must clear the NEXT parallel wire
    (at toe-d+pitch), which caps the overhang at pitch - d - wire/2.
    """
    import math
    h = opening / 2.0
    if h <= 0:
        return AxisLayout([], 0.0, 0.0, False, outer)
    clr = wire / 2.0                      # keep the cut at least a wire-radius off
    w_out = math.floor(h + 1e-9)          # outermost parallel wire inside the toe
    while w_out > h:
        w_out -= pitch
    d = h - w_out                         # inset of that wire from the toe
    n = int(round(2 * w_out / pitch))
    positions = [round(-w_out + i * pitch, 4) for i in range(n + 1)] if w_out > 0 else [0.0]

    oh_cap = pitch - d - clr              # overhang ceiling so the cut clears next wire
    feasible = oh_cap >= oh_min - 1e-9
    overhang = max(oh_min, min(oh_t, oh_max, oh_cap)) if feasible else oh_min

    # nearest clean outer size: want inset d = 1/4" -> h = m + 1/4 -> opening = 2m+1/2
    m = round(h - 0.25)
    suggest = (2 * m + 0.5) + 2 * leg
    if max_outer is not None:            # don't suggest a size whose blank won't fit stock
        while suggest > max_outer and m > 0:
            m -= 1
            suggest = (2 * m + 0.5) + 2 * leg
    return AxisLayout(positions, round(overhang, 4), round(d, 4), feasible, round(suggest, 3))


def mesh_plan(p):
    """Return (width-axis, height-axis) AxisLayout for a panel.

    Width is the stock-limited direction (mesh sheet sold up to MESH_STOCK_MAX
    wide); height runs along the unlimited sheet length. So only the width
    suggestion is capped to a size whose mesh blank fits the sheet.
    """
    # widest panel whose width-blank still fits stock at full weld land
    width_cap = MESH_STOCK_MAX - 2 * p.mesh_overhang + 2 * p.angle_leg
    lx = axis_layout(p.width - 2 * p.angle_leg, p.width, p.angle_leg, p.mesh_pitch,
                     p.wire_dia, p.mesh_overhang, p.mesh_overhang_min, p.mesh_overhang_max,
                     max_outer=width_cap)
    ly = axis_layout(p.height - 2 * p.angle_leg, p.height, p.angle_leg, p.mesh_pitch,
                     p.wire_dia, p.mesh_overhang, p.mesh_overhang_min, p.mesh_overhang_max)
    return lx, ly


@dataclass
class SideHoles:
    count: int = 2
    dia: float = 0.5
    edge: float = 12.0              # distance from each end (inches)


@dataclass
class PanelParams:
    width: float = 48.0            # outer, inches
    height: float = 48.0          # outer, inches
    depth: float = 2.0            # angle leg / frame depth
    angle_leg: float = 2.0
    angle_thk: float = 0.25
    mesh_pitch: float = 2.0
    wire_dia: float = 0.25
    # weld land: how far the mesh cross-wires lap onto the angle's flat leg.
    # Locked rule: 1-1/4" target, 1" hard floor, 1-1/2" ceiling, mid-gap phasing.
    mesh_overhang: float = 1.25
    mesh_overhang_min: float = 1.0
    mesh_overhang_max: float = 1.5
    weld_size: float = 0.1875        # frame corner fillet (3/16")
    mesh_weld_size: float = 0.1875   # 3/16" fillet, each wire to leg
    mesh_weld_len: float = 1.0       # min weld length per wire, BOTH sides
    finish: str = "MILL"             # per job: MILL / HDG / POWDER COAT ...
    name: str = "CW1-TYP"
    # title-block / job fields (per job; blank = fill-in box on the sheet)
    dwg_no: str = ""
    project: str = ""
    customer: str = ""
    drawn_by: str = ""
    checked_by: str = ""
    hardware: str = "BY OTHERS"      # mounting hardware
    # per-side holes: left/right run along height; top/bottom run along width
    left: SideHoles = field(default_factory=SideHoles)
    right: SideHoles = field(default_factory=SideHoles)
    top: SideHoles = field(default_factory=SideHoles)
    bottom: SideHoles = field(default_factory=SideHoles)


MESH_STOCK_MAX = 48.25   # max width the mesh sheet is sold in (length unlimited)


def check_warnings(p: PanelParams):
    """Return a list of warning strings (oversize mesh, geometry sanity)."""
    w = []
    opening_w = p.width - 2 * p.angle_leg
    opening_h = p.height - 2 * p.angle_leg
    if opening_w <= 0 or opening_h <= 0:
        w.append("Panel is too small for a 2\" frame on each side - no opening.")
        return w

    lx, ly = mesh_plan(p)
    # Stock check is on the MESH BLANK width (opening + the two weld lands you
    # cut), NOT the panel size. Blank = panel width - 1.5" at full weld land.
    blank_w = opening_w + 2 * lx.overhang
    if blank_w > MESH_STOCK_MAX:
        w.append(
            f"OVERSIZE MESH: blank is {blank_w:g}\" wide ({opening_w:g}\" opening + two "
            f"{lx.overhang:g}\" weld lands) - exceeds {MESH_STOCK_MAX:g}\" sheet stock. "
            f"Splice, or keep panel width <= {MESH_STOCK_MAX - 2*lx.overhang + 2*p.angle_leg:g}\". "
            f"(Length unrestricted.)"
        )
    # mesh phasing: flag a size that can't hold the >=1" weld land without the
    # mesh edge landing on a wire (would need a hand-trim).
    for nm, dim, ax in (("width", p.width, lx), ("height", p.height, ly)):
        if not ax.feasible:
            w.append(
                f"MESH PHASING ({nm} {dim:g}\"): can't keep a {p.mesh_overhang_min:g}\" "
                f"weld land without the mesh edge landing on a wire - needs a hand-trim. "
                f"Nearest clean {nm}: {ax.suggest:g}\"."
            )
        elif ax.overhang < p.mesh_overhang - 1e-6:
            w.append(
                f"MESH ({nm} {dim:g}\"): weld land trimmed to {ax.overhang:g}\" "
                f"(target {p.mesh_overhang:g}\") to clear the wires. Nearest full-land "
                f"{nm}: {ax.suggest:g}\"."
            )
    for nm, side, length in (("left", p.left, p.height), ("right", p.right, p.height),
                             ("top", p.top, p.width), ("bottom", p.bottom, p.width)):
        if side.count >= 2 and 2 * side.edge > length:
            w.append(f"{nm} side: 2x edge distance ({2*side.edge:g}\") "
                     f">= side length ({length:g}\") - holes would cross over.")
    return w


def build_panel(p: PanelParams) -> Compound:
    """Return a Compound: [frame-with-holes, mesh wires...] welded assembly."""
    W, H, D = p.width, p.height, p.depth
    leg, thk = p.angle_leg, p.angle_thk

    # --- angle frame = front flange ring + perimeter wall ring (auto-mitered) --
    flange = (Pos(0, 0, thk / 2) * Box(W, H, thk)
              - Pos(0, 0, thk / 2) * Box(W - 2 * leg, H - 2 * leg, thk))
    wall = (Pos(0, 0, D / 2) * Box(W, H, D)
            - Pos(0, 0, D / 2) * Box(W - 2 * thk, H - 2 * thk, D))
    frame = flange + wall

    # --- mounting holes through the perimeter wall leg, at mid-depth ----------
    zc = D / 2.0
    cutters = []
    L = thk * 4  # cylinder long enough to fully pierce the 1/4" wall

    # left / right walls: hole axis along X, located across the height (Y)
    xw = W / 2 - thk / 2
    for s, xpos in ((p.left, -xw), (p.right, xw)):
        for y in hole_positions(H, s.count, s.edge):
            cutters.append(Pos(xpos, y, zc) * Rot(0, 90, 0)
                           * Cylinder(radius=s.dia / 2, height=L))
    # top / bottom walls: hole axis along Y, located across the width (X)
    yw = H / 2 - thk / 2
    for s, ypos in ((p.bottom, -yw), (p.top, yw)):
        for x in hole_positions(W, s.count, s.edge):
            cutters.append(Pos(x, ypos, zc) * Rot(90, 0, 0)
                           * Cylinder(radius=s.dia / 2, height=L))

    if cutters:
        frame = frame - reduce(add, cutters)

    # --- 2x2x1/4 welded mesh, lapped onto the flat leg for a weld land --------
    # Phasing + overhang per the locked rule (see axis_layout). Cross-wires lap
    # onto the perpendicular legs; the cut clears every parallel wire.
    overlap = 0.0625
    mz = thk + p.wire_dia / 2 - overlap        # embeds slightly into flange
    r = p.wire_dia / 2
    lx, ly = mesh_plan(p)
    hx = (W - 2 * leg) / 2.0                    # opening half-width  (X toe)
    hy = (H - 2 * leg) / 2.0                    # opening half-height (Y toe)
    vy_half = hy + ly.overhang                  # vertical wires lap ly.overhang onto T/B legs
    hx_half = hx + lx.overhang                  # horizontal wires lap lx.overhang onto L/R legs
    wires = []
    # vertical wires (run in Y): X from the width layout, lapped onto T/B legs
    for x in lx.positions:
        wires.append(Pos(x, 0, mz) * Rot(90, 0, 0)
                     * Cylinder(radius=r, height=2 * vy_half))
    # horizontal wires (run in X): Y from the height layout, lapped onto L/R legs
    for y in ly.positions:
        wires.append(Pos(0, y, mz) * Rot(0, 90, 0)
                     * Cylinder(radius=r, height=2 * hx_half))

    return Compound(children=[frame] + wires)


STEEL_DENSITY = 0.284   # lb / in^3


def frame_pieces(p: PanelParams):
    """Cut list for the 4 mitered angle pieces, identical pieces merged.

    Each dict: sides (which edges), qty, lp (long-point length, in),
    holes (distances from ONE end), dia. The fabricator cuts to `lp` with 45deg
    both ends and drills `holes` from one end - no math.
    """
    import math
    specs = []
    for nm, length, side in (("TOP", p.width, p.top), ("BOTTOM", p.width, p.bottom),
                             ("LEFT", p.height, p.left), ("RIGHT", p.height, p.right)):
        holes = sorted(round(length / 2 + c, 4)
                       for c in hole_positions(length, side.count, side.edge))
        specs.append((nm, round(length, 4), tuple(holes), side.dia))
    merged, order = {}, []
    for nm, length, holes, dia in specs:
        key = (length, holes, dia)
        if key not in merged:
            merged[key] = []
            order.append(key)
        merged[key].append(nm)
    out = []
    for key in order:
        length, holes, dia = key
        out.append(dict(sides=merged[key], qty=len(merged[key]), lp=length,
                        holes=list(holes), dia=dia))
    return out


def frame_weight(p: PanelParams):
    """Weight of the angle frame (lb)."""
    area = p.angle_leg * p.angle_thk + (p.angle_leg - p.angle_thk) * p.angle_thk
    return area * STEEL_DENSITY * 2 * (p.width + p.height)


def mesh_weight(p: PanelParams):
    """Weight of the welded mesh infill (lb), from the actual wire geometry."""
    import math
    lx, ly = mesh_plan(p)
    hx, hy = (p.width - 2 * p.angle_leg) / 2, (p.height - 2 * p.angle_leg) / 2
    vlen = 2 * (hy + ly.overhang) * len(lx.positions)
    hlen = 2 * (hx + lx.overhang) * len(ly.positions)
    area = math.pi * (p.wire_dia / 2) ** 2
    return (vlen + hlen) * area * STEEL_DENSITY


def mesh_blank(p: PanelParams):
    """(width, length) of the mesh blank to cut, inches."""
    lx, ly = mesh_plan(p)
    return ((p.width - 2 * p.angle_leg) + 2 * lx.overhang,
            (p.height - 2 * p.angle_leg) + 2 * ly.overhang)


def export(p: PanelParams, path: str) -> list:
    """Build and write the STEP file. Returns warnings (also written separately)."""
    warns = check_warnings(p)
    panel = build_panel(p)
    export_step(panel, path)
    return warns


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "cw1typpanel_gen.step"
    w = export(PanelParams(), out)
    print("Wrote", out)
    for line in w:
        print("WARNING:", line)
