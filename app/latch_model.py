"""
Slide-bolt gate latch (spring barrel bolt) - parametric 3D model.

Models the bought-out latch in the product photo: a base plate + raised housing
carrying a round sliding bolt with a spring knob, plus a separate keeper/staple
the bolt shoots into. Used as the door latch on the enrichment box.

DIMENSIONED off the product photo (exact):
  overall length        4.65"
  base plate            1.74" wide x 2.38" tall
  bolt-housing span     2.68"  (knob to plate's right end)
  keeper                1.2"  wide
NOT dimensioned on the photo -> ESTIMATED, flagged (confirm if it matters):
  bolt rod dia, plate/keeper thickness, knob size, housing dia, screw dia, standoff.

Local coords: bolt slides along X (0 = keeper's far-left end, +X to the plate's
right end at overall_len). Mount face is the XY plane (Z=0); parts build in +Z.
Bolt centerline at Y=0. Units INCHES.
"""
from dataclasses import dataclass
from functools import reduce
from operator import add

from build123d import Box, Cylinder, Pos, Rot, Compound, export_step

EST = "EST"   # marks an estimated (non-dimensioned) value


@dataclass
class LatchParams:
    # dimensioned (from photo) ----------------------------------------------
    overall_len: float = 4.65
    plate_w: float = 1.74
    plate_h: float = 2.38
    bolt_span: float = 2.68          # knob -> plate right end
    keeper_w: float = 1.2
    # estimated (not on photo) ----------------------------------------------
    plate_thk: float = 0.125         # EST 1/8" stamped plate
    bolt_dia: float = 0.375          # EST 3/8" rod
    standoff: float = 0.30           # EST bolt centerline above the plate face
    housing_dia: float = 0.66        # EST raised barrel OD
    housing_len: float = 1.1         # EST
    knob_dia: float = 0.34           # EST spring-knob grip
    knob_len: float = 0.85           # EST grip length (sticks out +Z)
    collar_dia: float = 0.55         # EST collar/spring seat on the rod
    collar_len: float = 0.45         # EST
    keeper_barrel_dia: float = 0.66  # EST staple OD
    screw_dia: float = 0.17          # EST (~#8)
    up_from_bolt: float = 0.78       # EST bolt sits this far below the plate top

    @property
    def bolt_cl(self):               # bolt centerline height (Z)
        return self.plate_thk + self.standoff


def build_latch(p: LatchParams, extended: bool = True) -> Compound:
    """Return the latch assembly as a Compound: base plate+housing+bolt+knob, keeper."""
    bodies = []
    zc = p.bolt_cl
    L = p.overall_len

    # --- base plate (right end), with two screw holes ------------------------
    px_right = L
    px_left = L - p.plate_w
    pcx = (px_left + px_right) / 2
    top = p.up_from_bolt
    bot = top - p.plate_h
    pcy = (top + bot) / 2
    plate = Pos(pcx, pcy, p.plate_thk / 2) * Box(p.plate_w, p.plate_h, p.plate_thk)
    holes = []
    for hx, hy in ((px_right - 0.4, top - 0.45), (px_left + 0.55, bot + 0.5)):
        holes.append(Pos(hx, hy, p.plate_thk / 2) * Cylinder(radius=p.screw_dia / 2,
                                                             height=p.plate_thk * 4))
    plate = plate - reduce(add, holes)
    bodies.append(plate)

    # --- raised housing/barrel that the bolt slides through ------------------
    hx0 = L - p.plate_w + 0.1
    bodies.append(Pos(hx0 + p.housing_len / 2, 0, zc) * Rot(0, 90, 0)
                  * Cylinder(radius=p.housing_dia / 2, height=p.housing_len))

    # --- sliding bolt (round rod along X) ------------------------------------
    knob_x = p.keeper_w + (L - p.keeper_w - p.bolt_span)     # 1.97 from left
    throw = 0.0 if extended else 0.6                          # retract toward plate
    bolt_left = (p.keeper_w * 0.45) + throw                   # tip seated in keeper
    bolt_right = hx0 + p.housing_len
    blen = bolt_right - bolt_left
    bodies.append(Pos((bolt_left + bolt_right) / 2, 0, zc) * Rot(0, 90, 0)
                  * Cylinder(radius=p.bolt_dia / 2, height=blen))

    # --- collar (spring seat) + knob grip on the rod -------------------------
    cx = knob_x + throw
    bodies.append(Pos(cx, 0, zc) * Rot(0, 90, 0)
                  * Cylinder(radius=p.collar_dia / 2, height=p.collar_len))
    bodies.append(Pos(cx, 0, zc + p.knob_len / 2)
                  * Cylinder(radius=p.knob_dia / 2, height=p.knob_len))

    # --- keeper / staple (far left): little plate + barrel the bolt enters ---
    kcx = p.keeper_w / 2
    bodies.append(Pos(kcx, 0, p.plate_thk / 2) * Box(p.keeper_w, p.keeper_barrel_dia + 0.5,
                                                     p.plate_thk))
    keeper = (Pos(kcx, 0, zc) * Rot(0, 90, 0)
              * Cylinder(radius=p.keeper_barrel_dia / 2, height=p.keeper_w * 0.8)
              - Pos(kcx, 0, zc) * Rot(0, 90, 0)
              * Cylinder(radius=(p.bolt_dia + 0.06) / 2, height=p.keeper_w))
    bodies.append(keeper)

    return Compound(children=bodies)


def export(p: LatchParams, path: str):
    export_step(build_latch(p), path)


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "latch_gen.step"
    export(LatchParams(), out)
    print("Wrote", out)
