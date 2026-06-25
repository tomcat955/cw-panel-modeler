"""Export the enrichment box assembly to STEP for Fusion 360.

    python export_box.py [out.step]

The model is built in INCH values; STEP/Fusion default to mm, so we scale x25.4
to true physical size. Fusion then shows correct dimensions (set document units
to inches to read 25", 22", etc.). Imports as solid bodies (not a parametric
timeline) - editable with direct-edit / push-pull.
"""
import sys
from build123d import export_step
from enrichbox_model import EnrichBoxParams, build_box


def main(path, unit="INCH"):
    # model is in INCH values. For an INCH-declared STEP, write the raw values and
    # label them INCH. For MM, scale the inch values x25.4 to true millimetres.
    box = build_box(EnrichBoxParams())
    unit = unit.upper()
    if unit == "INCH":
        try:
            from OCP.Interface import Interface_Static
            Interface_Static.SetCVal_s("write.step.unit", "INCH")
        except Exception as e:
            print("WARN: could not set INCH unit, exporting mm:", e)
            unit = "MM"
    if unit == "MM":
        box = box.scale(25.4)
    export_step(box, path)
    print(f"Wrote {path}  (units: {unit})")


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\thirt\Downloads\enrichment_box.step"
    main(out)
