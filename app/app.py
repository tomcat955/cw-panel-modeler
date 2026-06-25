"""
CW Mesh Panel Generator - desktop form.

Type the outer size and the per-side mounting holes, pick what to make, and it
writes a STEP solid and/or a dimensioned PDF shop print. Run:  python app.py
"""
import os
import traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from panel_model import PanelParams, SideHoles, export as export_step, check_warnings
from shop_print import make_print

DEFAULT_OUT = os.path.join(os.path.expanduser("~"), "Downloads")
SIDES = ("left", "right", "top", "bottom")


def _f(entry, name):
    try:
        return float(entry.get())
    except ValueError:
        raise ValueError(f"{name}: '{entry.get()}' is not a number")


def _i(entry, name):
    try:
        return int(float(entry.get()))
    except ValueError:
        raise ValueError(f"{name}: '{entry.get()}' is not a whole number")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("TCB Mesh Panel Generator")
        self.resizable(False, False)
        pad = dict(padx=6, pady=3)

        # --- panel name + outer size ---------------------------------------
        top = ttk.LabelFrame(self, text="Panel")
        top.grid(row=0, column=0, sticky="ew", padx=8, pady=6)
        ttk.Label(top, text="Name").grid(row=0, column=0, sticky="e", **pad)
        self.name = ttk.Entry(top, width=16); self.name.insert(0, "CW1-TYP")
        self.name.grid(row=0, column=1, **pad)
        ttk.Label(top, text="Width (in)").grid(row=0, column=2, sticky="e", **pad)
        self.width = ttk.Entry(top, width=8); self.width.insert(0, "48")
        self.width.grid(row=0, column=3, **pad)
        ttk.Label(top, text="Height (in)").grid(row=0, column=4, sticky="e", **pad)
        self.height = ttk.Entry(top, width=8); self.height.insert(0, "48")
        self.height.grid(row=0, column=5, **pad)
        ttk.Label(top, text="Finish").grid(row=1, column=0, sticky="e", **pad)
        self.finish = ttk.Combobox(top, width=18, values=[
            "MILL", "HOT-DIP GALV", "POWDER COAT", "PAINT", "PRIME ONLY"])
        self.finish.set("MILL")
        self.finish.grid(row=1, column=1, columnspan=2, sticky="w", **pad)
        # title-block / job fields
        ttk.Label(top, text="Customer").grid(row=2, column=0, sticky="e", **pad)
        self.customer = ttk.Entry(top, width=22); self.customer.grid(row=2, column=1, columnspan=3, sticky="w", **pad)
        ttk.Label(top, text="Dwg No").grid(row=2, column=4, sticky="e", **pad)
        self.dwg_no = ttk.Entry(top, width=10); self.dwg_no.grid(row=2, column=5, sticky="w", **pad)
        ttk.Label(top, text="Project").grid(row=3, column=0, sticky="e", **pad)
        self.project = ttk.Entry(top, width=22); self.project.grid(row=3, column=1, columnspan=3, sticky="w", **pad)
        ttk.Label(top, text="Drawn by").grid(row=3, column=4, sticky="e", **pad)
        self.drawn_by = ttk.Entry(top, width=10); self.drawn_by.grid(row=3, column=5, sticky="w", **pad)

        # --- per-side mounting holes ---------------------------------------
        hf = ttk.LabelFrame(self, text="Mounting holes (per side)")
        hf.grid(row=1, column=0, sticky="ew", padx=8, pady=6)
        for c, h in enumerate(("Side", "Qty", "Dia (in)", "From end (in)")):
            ttk.Label(hf, text=h, font=("", 9, "bold")).grid(row=0, column=c, **pad)
        self.holes = {}
        for r, side in enumerate(SIDES, start=1):
            ttk.Label(hf, text=side.capitalize()).grid(row=r, column=0, sticky="w", **pad)
            qty = ttk.Entry(hf, width=6); qty.insert(0, "2"); qty.grid(row=r, column=1, **pad)
            dia = ttk.Entry(hf, width=6); dia.insert(0, "0.5"); dia.grid(row=r, column=2, **pad)
            edge = ttk.Entry(hf, width=6); edge.insert(0, "12"); edge.grid(row=r, column=3, **pad)
            self.holes[side] = (qty, dia, edge)

        # --- output --------------------------------------------------------
        of = ttk.LabelFrame(self, text="Output")
        of.grid(row=2, column=0, sticky="ew", padx=8, pady=6)
        ttk.Label(of, text="Folder").grid(row=0, column=0, sticky="e", **pad)
        self.outdir = ttk.Entry(of, width=40); self.outdir.insert(0, DEFAULT_OUT)
        self.outdir.grid(row=0, column=1, **pad)
        ttk.Button(of, text="Browse...", command=self._browse).grid(row=0, column=2, **pad)

        # --- buttons -------------------------------------------------------
        bf = ttk.Frame(self); bf.grid(row=3, column=0, pady=8)
        self.btn_prev = ttk.Button(bf, text="Preview 3D", command=self._preview)
        self.btn_prev.grid(row=0, column=0, padx=6)
        ttk.Button(bf, text="STEP only", command=lambda: self._go(True, False)).grid(row=0, column=1, padx=6)
        ttk.Button(bf, text="Print only", command=lambda: self._go(False, True)).grid(row=0, column=2, padx=6)
        b = ttk.Button(bf, text="Generate both", command=lambda: self._go(True, True))
        b.grid(row=0, column=3, padx=6)

        self.status = tk.Text(self, width=64, height=7, wrap="word", state="disabled",
                              bg="#f4f4f4", relief="flat")
        self.status.grid(row=4, column=0, sticky="ew", padx=8, pady=(0, 8))

    def _browse(self):
        d = filedialog.askdirectory(initialdir=self.outdir.get() or DEFAULT_OUT)
        if d:
            self.outdir.delete(0, tk.END); self.outdir.insert(0, d)

    def _log(self, msg, clear=False):
        self.status.configure(state="normal")
        if clear:
            self.status.delete("1.0", tk.END)
        self.status.insert(tk.END, msg + "\n")
        self.status.configure(state="disabled")
        self.update_idletasks()

    def _params(self):
        p = PanelParams(
            name=self.name.get().strip() or "PANEL",
            width=_f(self.width, "Width"),
            height=_f(self.height, "Height"),
            finish=self.finish.get().strip() or "MILL",
            customer=self.customer.get().strip(),
            project=self.project.get().strip(),
            dwg_no=self.dwg_no.get().strip(),
            drawn_by=self.drawn_by.get().strip(),
        )
        for side in SIDES:
            qty, dia, edge = self.holes[side]
            setattr(p, side, SideHoles(
                count=_i(qty, f"{side} qty"),
                dia=_f(dia, f"{side} dia"),
                edge=_f(edge, f"{side} from-end"),
            ))
        return p

    def _launch_viewer(self, p):
        """Open the panel in the interactive VTK viewer (separate process)."""
        import json
        import subprocess
        import sys
        import tempfile
        import dataclasses
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        json.dump(dataclasses.asdict(p), f); f.close()
        here = os.path.dirname(os.path.abspath(__file__))
        subprocess.Popen([sys.executable, os.path.join(here, "view3d.py"), f.name], cwd=here)

    def _show_pdf(self, path):
        """Built-in zoomable PDF viewer (renders with PyMuPDF, no system app)."""
        import numpy as np
        import fitz
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_tkagg import (
            FigureCanvasTkAgg, NavigationToolbar2Tk)
        doc = fitz.open(path)
        pix = doc[0].get_pixmap(matrix=fitz.Matrix(3, 3))
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
        doc.close()
        win = tk.Toplevel(self)
        win.title("Shop Drawing  -  " + os.path.basename(path) + "   (scroll = zoom, drag = pan)")
        fig = Figure(figsize=(13, 8.5))
        ax = fig.add_axes([0, 0, 1, 1]); ax.axis("off"); ax.imshow(img)
        ax.set_xlim(0, img.shape[1]); ax.set_ylim(img.shape[0], 0)
        canvas = FigureCanvasTkAgg(fig, master=win); canvas.draw()
        canvas.get_tk_widget().pack(side="top", fill="both", expand=True)
        NavigationToolbar2Tk(canvas, win).update()   # rubber-band zoom / pan / save

        def on_scroll(event):                          # cursor-centered scroll zoom
            if event.inaxes is not ax or event.xdata is None:
                return
            f = 0.8 if event.button == "up" else 1.25
            x, y = event.xdata, event.ydata
            x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
            ax.set_xlim(x - (x - x0) * f, x + (x1 - x) * f)
            ax.set_ylim(y - (y - y0) * f, y + (y1 - y) * f)
            canvas.draw_idle()
        canvas.mpl_connect("scroll_event", on_scroll)

    def _preview(self):
        """Launch the interactive VTK viewer for current inputs."""
        try:
            p = self._params()
        except ValueError as e:
            messagebox.showerror("Check your inputs", str(e)); return
        try:
            self._launch_viewer(p)
            self._log("Opening interactive 3D viewer in a new window...\n"
                      "LEFT-drag = orbit, scroll = zoom, right-drag = pan.\n"
                      "(Takes a couple seconds to build.)", clear=True)
        except Exception:
            self._log("PREVIEW ERROR:\n" + traceback.format_exc(), clear=True)
            messagebox.showerror("Preview failed", "See status box for details.")

    def _safe_write(self, write_fn, path):
        """Write to `path`; if it's locked (open in another program) fall back to
        a free numbered name so Generate never crashes on a file lock."""
        import itertools
        base, ext = os.path.splitext(path)
        for i in itertools.count(1):
            cand = path if i == 1 else f"{base} ({i}){ext}"
            try:
                write_fn(cand)
                if cand != path:
                    self._log(f"(\"{os.path.basename(path)}\" was open/locked - "
                              f"wrote {os.path.basename(cand)} instead)")
                self._log("Wrote " + cand)
                return cand
            except PermissionError:
                if i >= 6:
                    raise

    def _go(self, do_step, do_print):
        try:
            p = self._params()
        except ValueError as e:
            messagebox.showerror("Check your inputs", str(e)); return

        outdir = self.outdir.get().strip() or DEFAULT_OUT
        os.makedirs(outdir, exist_ok=True)
        base = f"{p.name}_{p.width:g}x{p.height:g}".replace(" ", "")
        self._log(f"Generating {base} ...", clear=True)

        warns = check_warnings(p)
        for w in warns:
            self._log("WARNING: " + w)

        try:
            made = []
            if do_step:
                made.append(self._safe_write(lambda c: export_step(p, c),
                                             os.path.join(outdir, base + ".step")))
            if do_print:
                made.append(self._safe_write(lambda c: make_print(p, c),
                                             os.path.join(outdir, base + "_print.pdf")))
        except Exception:
            self._log("ERROR:\n" + traceback.format_exc())
            messagebox.showerror("Generation failed", "See status box for details.")
            return

        # open the outputs: PDF in its viewer, STEP in our own 3D viewer
        # (Windows often mis-associates .step, so we don't os.startfile it).
        for fp in made:
            try:
                if fp.lower().endswith(".step"):
                    self._launch_viewer(p)
                    self._log("Opened STEP in 3D viewer")
                else:
                    try:
                        self._show_pdf(fp)               # built-in PDF viewer
                        self._log("Opened " + os.path.basename(fp) + " in viewer")
                    except Exception:
                        os.startfile(fp)                 # fallback to system app
                        self._log("Opened " + os.path.basename(fp))
            except Exception as e:
                self._log(f"Couldn't open {os.path.basename(fp)}: {e}")

        # only interrupt with a popup when there's something to flag
        if warns:
            messagebox.showwarning("Done - with warnings",
                                   "\n".join(made) + "\n\n" + "\n".join("⚠ " + w for w in warns))


if __name__ == "__main__":
    App().mainloop()
