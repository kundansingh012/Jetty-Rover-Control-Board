"""Produce every output of the board in ../export.

Run with KiCad's Python after route.py:
  schematic PDF, board PDF, Gerbers + drill (zipped), JLCPCB BOM and CPL,
  test-point coordinates, STEP and GLB 3D models, renders.
"""
import csv
import json
import os
import shutil
import subprocess
import zipfile
from collections import OrderedDict

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
EXP = os.path.join(OUT, "export")
NAME = "jetty-control-board"
PCB = os.path.join(OUT, NAME + ".kicad_pcb")
SCH = os.path.join(OUT, NAME + ".kicad_sch")
CLI = "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
OX, OY = 50.0, 50.0


def cli(*args):
    r = subprocess.run([CLI, *args], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout, r.stderr)
        raise SystemExit("kicad-cli failed: " + " ".join(args[:3]))
    return r.stdout


def main():
    os.makedirs(EXP, exist_ok=True)
    gdir = os.path.join(EXP, "gerbers")
    os.makedirs(gdir, exist_ok=True)              # empty it in place (OneDrive can hold a deleted folder)
    for f in os.listdir(gdir):
        os.remove(os.path.join(gdir, f))

    cli("sch", "export", "pdf", "-o", os.path.join(EXP, NAME + "-schematic.pdf"), SCH)
    cli("pcb", "export", "pdf", "--mode-multipage", "--layers", "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Silkscreen,F.Fab,B.Fab", "--common-layers", "Edge.Cuts",
        "--include-border-title", "-o", os.path.join(EXP, NAME + "-layout.pdf"), PCB)
    cli("pcb", "export", "gerbers", "--layers",
        "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts",
        "--subtract-soldermask", "-o", gdir + "/", PCB)
    cli("pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th", "-o", gdir + "/", PCB)
    zpath = os.path.join(EXP, NAME + "-gerbers.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(gdir)):
            z.write(os.path.join(gdir, f), f)

    # BOM and CPL in JLCPCB's column format
    nl = json.load(open(os.path.join(HERE, "netlist.json")))
    board = pcbnew.LoadBoard(PCB)
    groups = OrderedDict()
    for p in nl:
        if p["ref"].startswith(("H", "TP")):
            continue
        key = (p["value"], p["fp"].split(":")[1], p["props"].get("MPN", ""))
        groups.setdefault(key, []).append(p["ref"])
    with open(os.path.join(EXP, NAME + "-bom-jlc.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "MPN", "Quantity", "LCSC Part #"])
        for (val, fp, mpn), refs in groups.items():
            w.writerow([val, ",".join(refs), fp, mpn, len(refs), ""])
    smt = {p["ref"] for p in nl}
    with open(os.path.join(EXP, NAME + "-cpl-jlc.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for fp in sorted(board.GetFootprints(), key=lambda x: x.GetReference()):
            ref = fp.GetReference()
            if ref not in smt or ref.startswith(("H", "TP", "A")) or not fp.GetAttributes() & pcbnew.FP_SMD:
                continue
            pos = fp.GetPosition()
            w.writerow([ref, f"{pcbnew.ToMM(pos.x) - OX:.3f}mm", f"{-(pcbnew.ToMM(pos.y) - OY):.3f}mm",
                        "Top", f"{fp.GetOrientationDegrees() % 360:.0f}"])
    with open(os.path.join(EXP, "test-points.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["TP", "Net", "X_mm", "Y_mm", "Side", "Pad_mm"])
        tps = [fp for fp in board.GetFootprints() if fp.GetReference().startswith("TP")]
        for fp in sorted(tps, key=lambda x: int(x.GetReference()[2:])):
            pos = fp.GetPosition()
            w.writerow([fp.GetReference(), fp.GetValue(), f"{pcbnew.ToMM(pos.x) - OX:.2f}",
                        f"{pcbnew.ToMM(pos.y) - OY:.2f}", "top", "1.5"])
    shutil.copy(os.path.join(EXP, "test-points.csv"), os.path.join(OUT, "docs", "test-points.csv"))
    # footprint positions in page mm (same frame as the GLB), for the website's 3D labels
    posmap = {fp.GetReference(): [round(pcbnew.ToMM(fp.GetPosition().x), 2), round(pcbnew.ToMM(fp.GetPosition().y), 2)]
              for fp in board.GetFootprints()}
    json.dump(posmap, open(os.path.join(EXP, "positions.json"), "w"))

    cli("pcb", "export", "step", "--subst-models", "--include-tracks", "--include-zones", "--include-silkscreen", "-f",
        "-o", os.path.join(EXP, NAME + ".step"), PCB)
    cli("pcb", "export", "glb", "--subst-models", "--include-tracks", "--include-pads", "--include-zones",
        "--include-silkscreen", "--include-soldermask", "-f", "-o", os.path.join(EXP, NAME + ".glb"), PCB)

    rdir = os.path.join(EXP, "renders")
    os.makedirs(rdir, exist_ok=True)
    for name, extra in [("top", ["--side", "top"]), ("bottom", ["--side", "bottom"]),
                        ("iso", ["--rotate", "-40,0,30", "--perspective", "--zoom", "0.9"])]:
        cli("pcb", "render", "--quality", "high", "--width", "2400", "--height", "1600", "--floor",
            *extra, "-o", os.path.join(rdir, f"{NAME}-{name}.png"), PCB)
    print("exports done:", sorted(os.listdir(EXP)))


if __name__ == "__main__":
    main()
