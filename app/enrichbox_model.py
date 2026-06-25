"""
Enrichment Box - parametric 3D model -> STEP

Replicates the TCB / WDM enrichment box on sheet Z503 (the keeper access box on a
typical cagework mesh panel). It is a DEEP CHAMBER that PROJECTS OUT THE KEEPER
SIDE of the cagework panel: a 2x2x3/16 steel angle box skinned in welded-wire
mesh. The keeper loads enrichment through a lockable door at the outer (keeper)
end; the animal reaches the barrier at the cage-face end. (It replaced an
18"-deep Diebold package receiver.)

Frame construction (per the shop): TWO mitered 2x2 angle rectangles (the keeper
end and the cage end) joined by FOUR straight 2x2 angle connectors at the
corners - so the steel butts, it never overlaps itself.

Mesh uses the SAME rules as the CW1 panel generator (panel_model.axis_layout):
the grid laps a weld land onto the flat angle legs and phases mid-gap so the cut
clears the wires - it does not overrun the frame edges.

Dimensions from Z503 (every number traces to a printed callout):
  * projection / DEPTH  = 1'-8"  (20")     - Detail 7 SIDE view
  * frame cross-section = 2'-1"  (25") sq  - Detail 4, opening + 2" border each side
  * clear OPENING       = 1'-9"  (21") sq  - Detail 4
  * door / insert       = 2'-0"  (24")     - Details 6 & 7
  * frame stock = 2x2x3/16 angle; mesh = typ cagework 2x2

Coordinates: cross-section in XY, centered. Depth runs +Z. KEEPER end (door) is
the FRONT face z=0; CAGE end (mounts to panel) is z=+depth. All units INCHES.
"""
import os
from dataclasses import dataclass, field
from functools import reduce
from operator import add

from build123d import (Box, Cylinder, Pos, Rot, Compound, export_step, import_step)
from panel_model import axis_layout          # reuse the CW1 mesh weld-land/phasing rule

F16 = 3.0 / 16.0

# bought-out McMaster 10635A65 lift-and-drop barrel padlockable latch (STEP, mm).
# Prefer the project-local copy (portable); fall back to the original Downloads path.
LATCH_STEP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "latch_10635A65.STEP")
if not os.path.exists(LATCH_STEP):
    LATCH_STEP = r"C:\Users\thirt\Downloads\10635A65_Lift-and-Drop Barrel Padlockable Latch.STEP"
_latch_cache = None


def _load_latch():
    """Import the latch STEP once; keep only the latch itself (mounting plate +
    bolt = the two largest solids), dropping the angle tab and door tab (we fab
    those from steel). Scale to inches, flip so the bolt throws -X."""
    global _latch_cache
    if _latch_cache is None:
        if not os.path.exists(LATCH_STEP):
            return None
        solids = sorted(import_step(LATCH_STEP).solids(), key=lambda s: s.volume, reverse=True)
        latch_only = Compound(children=solids[:2])   # plate + bolt
        _latch_cache = Rot(0, 180, 0) * latch_only.scale(1 / 25.4)
    return _latch_cache


@dataclass
class EnrichBoxParams:
    # cross-section ----------------------------------------------------------
    opening_w: float = 21.0       # 1'-9"
    opening_h: float = 21.0       # 1'-9"
    border: float = 2.0           # angle leg -> outer = opening + 2*border = 25"
    depth: float = 21.0           # 20" (Z503) + 1" (the L3x2 back leg runs lengthwise)
    # steel ------------------------------------------------------------------
    angle_leg: float = 2.0        # 2x2x3/16 angle
    angle_thk: float = F16
    # mesh (CW1 rules) -------------------------------------------------------
    mesh_pitch: float = 2.0
    wire_dia: float = 0.25
    mesh_overhang: float = 1.25       # weld land target (1" floor, 1-1/2" ceiling)
    mesh_overhang_min: float = 1.0
    mesh_overhang_max: float = 1.5
    # optional bits (off for now) -------------------------------------------
    with_perf: bool = False           # 3/16" PL3 perf-plate barrier at cage end
    perf_thk: float = F16
    perf_overlap: float = 1.0
    bolt_dia: float = 0.375           # 3/8" thru-bolts to the cagework panel
    # door at the keeper end (3/8 x 1-3/4 flat-bar frame + 2 bullet hinges) ---
    with_door: bool = True
    door_clearance: float = 0.25      # 1/4" gap per side within the front opening
    door_bar_w: float = 1.75          # 3/8 x 1-3/4 flat bar: 1-3/4" face (in-plane)
    door_bar_thk: float = 0.375       # 3/8" thick (door depth, +Z)
    hinge_count: int = 2              # two bullet hinges
    hinge_edge: str = "right"         # vertical edge the hinges sit on
    hinge_inset: float = 4.0          # hinge center distance from top/bottom
    hinge_barrel_dia: float = 0.375   # 3/8" dia bullet hinge
    hinge_barrel_len: float = 2.5     # 2-1/2" long, two-piece (no exposed pin)
    # stop plate (opposite the hinges, arrests the door at flush) -------------
    with_stop: bool = True
    stop_len: float = 8.0             # 8" tall
    stop_w: float = 3.0               # 3" wide
    stop_thk: float = F16             # 3/16"
    stop_overhang: float = 1.5        # overhangs the door edge to lap the box frame
    with_door_mesh: bool = True       # 2x2 mesh welded to the door's backside (Detail 7)
    # bought-out latches (McMaster lift-and-drop barrel bolt), two T&B ---------
    with_latch: bool = True
    latch_x: float = -8.75            # plate X (placed in viewer, snapped)
    latch_ys: tuple = (9.5, -9.5)     # top & bottom latch heights (placed, snapped)
    # guillotine track frame: extend the back (cage-end) verticals up + header -
    with_track_frame: bool = True
    track_factor: float = 2.0         # extend back verticals to this x box height
    back_depth_leg: float = 3.0       # back frame + track verts = L3x2, 3" leg in DEPTH
    # meta -------------------------------------------------------------------
    finish: str = "MILL"
    name: str = "ENRICH-BOX"

    @property
    def frame_w(self):
        return self.opening_w + 2 * self.border

    @property
    def frame_h(self):
        return self.opening_h + 2 * self.border


def _angle_rect(W, H, face_leg, depth_leg, thk, zstart, zdir):
    """Mitered angle rectangle: flange (width `face_leg`, in the XY face plane at
    zstart) + outer wall running `depth_leg` in zdir. Equal -> 2x2; unequal -> L4x2."""
    fz = zstart + zdir * thk / 2
    flange = (Pos(0, 0, fz) * Box(W, H, thk)
              - Pos(0, 0, fz) * Box(W - 2 * face_leg, H - 2 * face_leg, thk))
    wz = zstart + zdir * depth_leg / 2
    wall = (Pos(0, 0, wz) * Box(W, H, depth_leg)
            - Pos(0, 0, wz) * Box(W - 2 * thk, H - 2 * thk, depth_leg))
    return flange + wall


def _corner_connectors(W, H, leg, thk, z0, z1):
    """Four straight 2x2 angle posts joining the two end frames, spanning the
    clear depth z0..z1 (between the front and back wall inner faces) so they
    butt the end frames without overlap."""
    clen = z1 - z0
    zc = (z0 + z1) / 2
    hx, hy = W / 2, H / 2
    posts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            legA = Pos(sx * (hx - leg / 2), sy * (hy - thk / 2), zc) * Box(leg, thk, clen)
            legB = Pos(sx * (hx - thk / 2), sy * (hy - leg / 2), zc) * Box(thk, leg, clen)
            posts.append(legA + legB)
    return posts


def _face_mesh(p, axis, z0, z1):
    """Welded-wire mesh on one long face, using the CW1 weld-land/phasing rule.

    Each face is a framed panel: the cross-section opening on one in-plane axis,
    the depth opening (z0..z1, between the front and back wall inner faces) on the
    other. Wires lap the frame legs by the solved overhang and phase mid-gap.
    """
    leg, thk, pitch, wire = p.angle_leg, p.angle_thk, p.mesh_pitch, p.wire_dia
    r = wire / 2
    # cross axis = the cross-section opening (framed by the corner connectors)
    if axis in ("top", "bottom"):
        cross_open, cross_outer = p.opening_w, p.frame_w
        plane = p.frame_h / 2 - thk - r
        const = ("y", plane if axis == "top" else -plane)
    else:
        cross_open, cross_outer = p.opening_h, p.frame_h
        plane = p.frame_w / 2 - thk - r
        const = ("x", plane if axis == "right" else -plane)
    lC = axis_layout(cross_open, cross_outer, leg, pitch, wire,
                     p.mesh_overhang, p.mesh_overhang_min, p.mesh_overhang_max)
    depth_open = z1 - z0
    lD = axis_layout(depth_open, p.depth, leg, pitch, wire,
                     p.mesh_overhang, p.mesh_overhang_min, p.mesh_overhang_max)

    zc = (z0 + z1) / 2
    long_half = depth_open / 2 + lD.overhang       # long wires (run in Z) lap onto end frames
    cross_half = cross_open / 2 + lC.overhang       # cross wires lap onto corner connectors
    wires = []
    axc, cval = const
    for c in lC.positions:                          # long wires, run in Z
        if axc == "y":
            wires.append(Pos(c, cval, zc) * Cylinder(radius=r, height=2 * long_half))
        else:
            wires.append(Pos(cval, c, zc) * Cylinder(radius=r, height=2 * long_half))
    for d in lD.positions:                           # cross wires, run across the cross axis
        if axc == "y":
            wires.append(Pos(0, cval, zc + d) * Rot(0, 90, 0)
                         * Cylinder(radius=r, height=2 * cross_half))
        else:
            wires.append(Pos(cval, 0, zc + d) * Rot(90, 0, 0)
                         * Cylinder(radius=r, height=2 * cross_half))
    return wires


def _door_mesh(p):
    """2x2 welded-wire mesh in the door opening, welded to the BACKSIDE (inside,
    +Z) of the flat-bar frame, using the CW1 weld-land/phasing rule."""
    ow = p.opening_w - 2 * p.door_clearance
    oh = p.opening_h - 2 * p.door_clearance
    bw = p.door_bar_w                            # flat bar acts as the "leg"
    open_w, open_h = ow - 2 * bw, oh - 2 * bw    # 17" door opening
    lx = axis_layout(open_w, ow, bw, p.mesh_pitch, p.wire_dia,
                     p.mesh_overhang, p.mesh_overhang_min, p.mesh_overhang_max)
    ly = axis_layout(open_h, oh, bw, p.mesh_pitch, p.wire_dia,
                     p.mesh_overhang, p.mesh_overhang_min, p.mesh_overhang_max)
    r = p.wire_dia / 2
    mz = p.door_bar_thk + r - 0.0625             # just behind the door back face
    hx, hy = open_w / 2, open_h / 2
    vy_half, hx_half = hy + ly.overhang, hx + lx.overhang
    wires = []
    for x in lx.positions:                        # vertical wires (run in Y)
        wires.append(Pos(x, 0, mz) * Rot(90, 0, 0) * Cylinder(radius=r, height=2 * vy_half))
    for y in ly.positions:                        # horizontal wires (run in X)
        wires.append(Pos(0, y, mz) * Rot(0, 90, 0) * Cylinder(radius=r, height=2 * hx_half))
    return wires


def _build_door(p):
    """Keeper-end door. Returns (steel_bodies, mesh_bodies).

    Steel = 3/8x1-3/4 flat-bar mitered frame + bullet hinges + stop plate. Sized
    1/2" under the front opening for 1/4" clearance all around; front face flush
    with the box front (z=0). Mesh = 2x2 welded to the backside.
    """
    ow = p.opening_w - 2 * p.door_clearance      # 20.5"
    oh = p.opening_h - 2 * p.door_clearance
    t, bw = p.door_bar_thk, p.door_bar_w
    zc = t / 2                                   # front face at z=0
    frame = (Pos(0, 0, zc) * Box(ow, oh, t)
             - Pos(0, 0, zc) * Box(ow - 2 * bw, oh - 2 * bw, t))
    steel = [frame]

    # bullet hinges: two-piece (no exposed pin), SURFACE-MOUNTED on the keeper
    # front face, barrel axis vertical, straddling the 1/4" gap to the opening.
    sgn = 1 if p.hinge_edge == "right" else -1
    cx = sgn * (ow / 2 + p.opening_w / 2) / 2
    zf = -p.hinge_barrel_dia / 2                  # sits on the front (z=0), protrudes to keeper
    half = oh / 2 - p.hinge_inset
    ys = [half, -half] if p.hinge_count >= 2 else [0.0]
    for y in ys[:p.hinge_count]:
        steel.append(Pos(cx, y, zf) * Rot(90, 0, 0)
                     * Cylinder(radius=p.hinge_barrel_dia / 2, height=p.hinge_barrel_len))

    # stop plate welded to the front of the latch-side bar (opposite hinges),
    # overhanging the edge so it laps the box front frame and stops over-close.
    if p.with_stop:
        s_sgn = -sgn
        edge_x = s_sgn * ow / 2
        cx_stop = edge_x + s_sgn * (p.stop_overhang - p.stop_w / 2)
        steel.append(Pos(cx_stop, 0, -p.stop_thk / 2)
                     * Box(p.stop_w, p.stop_len, p.stop_thk))

    mesh = _door_mesh(p) if p.with_door_mesh else []
    return steel, mesh


def _track_frame(p):
    """Extend the back (cage-end) two vertical angles up to `track_factor` x the
    box height and tie them with a top header - the structure the vertical
    slide-plate (guillotine) track gets built on. Same 2x2 angle profile as the
    cage-end frame (flange in the z=depth plane, wall on the outer perimeter)."""
    W, H, D = p.frame_w, p.frame_h, p.depth
    leg, thk = p.angle_leg, p.angle_thk
    bdl = p.back_depth_leg                   # verticals match the back frame (L4x2 in depth)
    ext = H * (p.track_factor - 1)          # how far the verticals grow (25" for x2)
    y0, y1 = H / 2, H / 2 + ext             # current top -> new top
    ymid = (y0 + y1) / 2
    bodies = []
    for sx in (-1, 1):                       # left & right vertical extensions (4" deep wall)
        bodies.append(Pos(sx * (W / 2 - leg / 2), ymid, D - thk / 2) * Box(leg, ext, thk))
        bodies.append(Pos(sx * (W / 2 - thk / 2), ymid, D - bdl / 2) * Box(thk, ext, bdl))
    # top header (stays 2x2), butting between the two verticals' inner faces
    span = W - 2 * leg
    bodies.append(Pos(0, y1 - leg / 2, D - thk / 2) * Box(span, leg, thk))
    bodies.append(Pos(0, y1 - thk / 2, D - leg / 2) * Box(span, thk, leg))
    return bodies


def _place_latches(p):
    """Two bought-out latches on the keeper face at the latch-side top & bottom."""
    base = _load_latch()
    if base is None:
        return []
    z0 = -base.bounding_box().max.Z          # sit in front of the door (keeper side)
    return [Pos(p.latch_x, y, z0) * base for y in p.latch_ys]


GROUP_ORDER = ("steel", "track", "box_mesh", "perf", "door_steel", "door_mesh", "latch")


def build_groups(p: EnrichBoxParams) -> dict:
    """Build the box as named groups (for per-part coloring / counting).

    Keys: steel (frames + connectors), box_mesh, perf, door_steel, door_mesh.
    """
    W, H, D = p.frame_w, p.frame_h, p.depth
    leg, thk = p.angle_leg, p.angle_thk
    g = {k: [] for k in GROUP_ORDER}

    # front = 2x2; back (cage end) = L4x2 with the 4" leg in the DEPTH (deeper
    # wall = more mesh weld land + 2" longer box). 2" face flange -> 21" opening.
    bdl = p.back_depth_leg
    z_fi, z_bi = leg, D - bdl              # front / back wall inner-face z planes
    front = _angle_rect(W, H, leg, leg, thk, 0, +1)
    back = _angle_rect(W, H, leg, bdl, thk, D, -1)
    cutters, L = [], thk * 6
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (W / 2 - leg / 2), sy * (H / 2 - leg / 2)   # centered in the 2" flange
            cutters.append(Pos(x, y, D - thk / 2) * Cylinder(radius=p.bolt_dia / 2, height=L))
    back = back - reduce(add, cutters)
    g["steel"] = [front, back] + _corner_connectors(W, H, leg, thk, z_fi, z_bi)

    # guillotine track frame (extended back verticals + header) ---------------
    if p.with_track_frame:
        g["track"] = _track_frame(p)

    # welded-wire mesh on the four long faces (CW1 rules) ----------------------
    for axis in ("top", "bottom", "left", "right"):
        g["box_mesh"] += _face_mesh(p, axis, z_fi, z_bi)

    # optional perf-plate barrier (off for now) -------------------------------
    if p.with_perf:
        g["perf"] = [Pos(0, 0, D - thk - p.perf_thk / 2)
                     * Box(p.opening_w + 2 * p.perf_overlap,
                           p.opening_h + 2 * p.perf_overlap, p.perf_thk)]

    # keeper-end door ---------------------------------------------------------
    if p.with_door:
        g["door_steel"], g["door_mesh"] = _build_door(p)

    # bought-out latches ------------------------------------------------------
    if p.with_latch:
        g["latch"] = _place_latches(p)

    return g


def build_box(p: EnrichBoxParams) -> Compound:
    """Welded enrichment-box chamber as one Compound (groups flattened in order)."""
    g = build_groups(p)
    bodies = [b for k in GROUP_ORDER for b in g[k]]
    return Compound(children=bodies)


def check_warnings(p: EnrichBoxParams):
    w = []
    if p.opening_w <= 0 or p.opening_h <= 0:
        w.append("Opening must be positive.")
    w.append("RFI: long faces assumed welded-wire mesh (per Detail 7 side view); "
             "confirm vs solid/perf. Depth 1'-8\" (20\"), projects keeper side.")
    return w


def export(p: EnrichBoxParams, path: str) -> list:
    warns = check_warnings(p)
    export_step(build_box(p), path)
    return warns


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "enrichbox_gen.step"
    for line in export(EnrichBoxParams(), out):
        print("WARNING:", line)
    print("Wrote", out)
