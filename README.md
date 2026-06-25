# CW Panel Modeler

Parametric generator for TCB-style welded-wire mesh panels and the enrichment-box
assembly. Give it dimensions and it writes **STEP solids**, **dimensioned PDF shop
prints**, and opens **interactive 3D viewers** — model and drawing always match
because the same parameters drive both.

This repository is **self-contained**: every Python dependency is bundled in
`wheels/`, so it installs **offline** with no internet and nothing to hunt down.

---

## Install & run (Windows)

**You need one thing first:** **Python 3.12 (64-bit)** — download from
<https://www.python.org/downloads/> and, in the installer, **check
"Add python.exe to PATH"**. (That's the only thing not bundled; it includes
tkinter, which the form needs.)

Then:

1. **Download this repo** — green **Code** button → **Download ZIP** → unzip it
   (or unzip to your Desktop). Running from a real folder on `C:` is faster than
   off a flash drive.
2. Double-click **`install.bat`** — creates a local `venv` and installs every
   dependency from `wheels\` (offline).
3. Double-click **`run.bat`** — opens the panel generator form.

That's it. If `install.bat` ever fails, it prints exactly what to do.

### Other tools (run from a command prompt in this folder)
```
venv\Scripts\python app\view_enrichbox.py     enrichment-box 3D viewer + snap-to-corner measure
venv\Scripts\python app\select_parts.py       click-to-select parts viewer
venv\Scripts\python app\place_latches.py       drag-to-place the latches
venv\Scripts\python app\export_box.py out.step  export a STEP (English units) for Fusion/CAD
```

---

## What's in here
| Folder / file | What |
|---|---|
| `app\` | the source code + the latch STEP it uses |
| `wheels\` | every Python dependency as an offline wheel (Windows x64 / Python 3.12) |
| `install.bat` | one-click offline install |
| `run.bat` | launch the panel form |
| `requirements.txt`, `INSTALL.txt` | pinned versions + detailed notes |

## Requirements / notes
- **Windows 64-bit + Python 3.12** — the bundled wheels are platform-specific to
  this combo. On a different OS or Python version the offline install won't match;
  `INSTALL.txt` has an online fallback (`pip install -r requirements.txt`).
- Outputs (STEP / PDF / STL) are written next to where you run the tools.

## Credits
Built with [build123d](https://github.com/gumyr/build123d) (geometry → STEP),
[matplotlib](https://matplotlib.org/) (shop prints), and
[PyVista](https://pyvista.org/) (3D viewers).
