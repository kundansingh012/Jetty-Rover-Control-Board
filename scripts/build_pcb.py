"""Build the board from netlist.json (written by gen_sch.py) with KiCad's pcbnew.

Run with KiCad's Python:  "C:/Program Files/KiCad/10.0/bin/python.exe" build_pcb.py
Places every footprint (fixed positions for connectors and ICs, block packing
for passives), assigns nets, draws the outline, pours and silkscreen notes.
Routing is done afterwards (route.py).
"""
import json
import os

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
PCB = os.path.join(OUT, "jetty-control-board.kicad_pcb")
FPDIR = "C:/Program Files/KiCad/10.0/share/kicad/footprints"
W, H = 150.0, 100.0
OX, OY = 50.0, 50.0  # board origin on the page


def mm(x, y):
    return pcbnew.VECTOR2I_MM(OX + x, OY + y)


# Fixed positions: ref -> (x, y, rotation)
FIXED = {
    "A1": (3.0, 97.0, 0),
    "H1": (4.0, 4.0, 0), "H2": (146.0, 18.0, 0), "H3": (146.0, 96.0, 0), "H4": (4.0, 40.0, 0),
    # motor connectors on the top edge, A B C D left to right
    "J3": (12.0, 4.5, 0), "J4": (38.0, 4.5, 0), "J5": (64.0, 4.5, 0), "J6": (90.0, 4.5, 0),
    "U4": (18.25, 19.0, 0), "U5": (44.25, 19.0, 0), "U6": (70.25, 19.0, 0), "U7": (96.25, 19.0, 0),
    # power entry, top right
    "J1": (132.5, 8.0, 0), "F1": (114.0, 8.0, 0),
    "Q1": (127.0, 20.0, 0), "C1": (128.5, 30.5, 0), "C2": (142.5, 30.5, 0),
    # Jetson buck
    "U1": (121.0, 44.0, 0), "L1": (138.0, 46.0, 0), "D4": (127.0, 52.0, 90),
    "J2": (144.5, 59.0, 270),
    # logic buck and LDO
    "U2": (121.0, 70.0, 0), "L2": (137.0, 72.0, 0), "U3": (122.0, 91.0, 0),
    # Mega area
    "U8": (56.0, 72.0, 0), "U9": (78.0, 66.0, 0), "U10": (74.0, 82.0, 0), "U11": (84.0, 82.0, 0),
    "J17": (60.0, 51.5, 0), "J19": (68.0, 51.5, 0), "J18": (6.0, 76.0, 270),
    "SW1": (12.0, 48.0, 0),
}
for i in range(10):
    FIXED[f"J{7 + i}"] = (22.0 + 3.81 * i, 51.5, 0)

# Packing rectangles for the remaining parts of each block: (x0, y0, x1, y1)
BLOCK_RECT = {
    "mA": (8.0, 10.5, 33.0, 31.0), "mB": (34.0, 10.5, 59.0, 31.0), "mC": (60.0, 10.5, 85.0, 31.0),
    "mD": (86.0, 10.5, 109.0, 31.0),
    "shared": (24.0, 64.0, 46.0, 72.0),
    "input": (110.0, 14.0, 136.0, 37.0),
    "jetson": (110.0, 38.0, 150.0, 63.0),
    "logic": (110.0, 64.0, 150.0, 86.0),
    "ldo": (110.0, 86.0, 141.0, 99.0),
    "imu": (48.0, 66.0, 64.0, 80.0),
    "i2c": (72.0, 60.0, 92.0, 76.0),
    "shift": (70.0, 77.0, 92.0, 90.0),
    "holes": (0, 0, 0, 0),
    "misc": (24.0, 60.0, 46.0, 70.0),
}

# Test point arrays: block -> (x0, y0, columns, pitch)
TP_GRID = {"power": (106.5, 44.0, 1, 3.5), "sensors": (24.0, 88.0, 10, 3.5), "mcu": (12.0, 54.0, 1, 3.5)}
MOTOR_TP_X = {"A": 6.0, "B": 32.0, "C": 58.0, "D": 84.0}


def load_fp(fpid):
    lib, name = fpid.split(":")
    d = os.path.join(OUT, "lib/rover.pretty") if lib == "rover" else f"{FPDIR}/{lib}.pretty"
    fp = pcbnew.FootprintLoad(d, name)
    if fp is None:
        raise SystemExit(f"footprint not found: {fpid}")
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def courtyard_box(fp):
    bb = fp.GetBoundingBox(False)
    return pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight()), bb


def main():
    nl = json.load(open(os.path.join(HERE, "netlist.json")))
    board = pcbnew.NewBoard(PCB)
    board.SetCopperLayerCount(2)
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(pcbnew.FromMM(1.6))

    nets = {}
    for p in nl:
        for n in p["pins"].values():
            if n not in nets:
                ni = pcbnew.NETINFO_ITEM(board, n)
                board.Add(ni)
                nets[n] = ni

    fps = {}
    for p in nl:
        fp = load_fp(p["fp"])
        fp.SetReference(p["ref"])
        fp.SetValue(p["value"])
        try:
            fp.SetPath(pcbnew.KIID_PATH(f"/{p['sheet_uuid']}/{p['uuid']}"))
            fp.SetSheetfile(f"{p['sheet']}.kicad_sch")
        except Exception:
            pass
        for k, v in p["props"].items():
            try:
                fp.SetField(k, v)
                fp.GetField(k).SetVisible(False)
            except Exception as e:
                print("field", k, e)
        for pad in fp.Pads():
            n = p["pins"].get(pad.GetNumber())
            if n:
                pad.SetNet(nets[n])
        ref_t = fp.Reference()
        ref_t.SetTextSize(pcbnew.VECTOR2I_MM(0.8, 0.8))
        ref_t.SetTextThickness(pcbnew.FromMM(0.12))
        fp.Value().SetVisible(False)
        board.Add(fp)
        fps[p["ref"]] = (fp, p)

    # fixed parts
    for ref, (x, y, rot) in FIXED.items():
        fp = fps[ref][0]
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(mm(x, y))

    # test points
    tp_count = {}
    for ref, (fp, p) in fps.items():
        if not ref.startswith("TP"):
            continue
        if p["sheet"] == "motors":
            net = p["value"]
            if net.startswith("DRV_"):
                x0, y0, cols, pitch = 26.0, 41.0, 2, 3.5
                key = "shared"
            else:
                m = net[1] if net.startswith("M") else net[3]
                x0, y0, cols, pitch = MOTOR_TP_X[m] + 4.5, 37.5, 4, 3.5
                key = "m" + m
        else:
            x0, y0, cols, pitch = TP_GRID[p["sheet"]]
            key = p["sheet"]
        i = tp_count.get(key, 0)
        tp_count[key] = i + 1
        fp.SetPosition(mm(x0 + (i % cols) * pitch, y0 + (i // cols) * pitch))

    # pack the rest block by block
    placed = set(FIXED) | {r for r in fps if r.startswith("TP")}
    by_block = {}
    for ref, (fp, p) in fps.items():
        if ref not in placed:
            by_block.setdefault(p["block"], []).append(fp)
    problems = []
    for block, items in by_block.items():
        x0, y0, x1, y1 = BLOCK_RECT[block]
        blockers = []
        for ref, (fp, p) in fps.items():
            if ref == "A1":  # the Mega sits under the board: only its header pads block
                for pad in fp.Pads():
                    bb = pad.GetBoundingBox()
                    blockers.append((pcbnew.ToMM(bb.GetLeft()) - OX - 0.5, pcbnew.ToMM(bb.GetTop()) - OY - 0.5,
                                     pcbnew.ToMM(bb.GetRight()) - OX + 0.5, pcbnew.ToMM(bb.GetBottom()) - OY + 0.5))
            elif ref in placed:
                bb = fp.GetBoundingBox(False)
                blockers.append((pcbnew.ToMM(bb.GetLeft()) - OX, pcbnew.ToMM(bb.GetTop()) - OY,
                                 pcbnew.ToMM(bb.GetRight()) - OX, pcbnew.ToMM(bb.GetBottom()) - OY))
        items.sort(key=lambda f: -courtyard_box(f)[0] * courtyard_box(f)[1])
        for fp in items:
            fp.SetPosition(mm(0, 0))
            w, h, bb = courtyard_box(fp)
            offx = pcbnew.ToMM(fp.GetPosition().x - bb.GetLeft())
            offy = pcbnew.ToMM(fp.GetPosition().y - bb.GetTop())
            ok = False
            y = y0
            while y + h <= y1 + 0.01 and not ok:
                x = x0
                while x + w <= x1 + 0.01:
                    r = (x, y, x + w, y + h)
                    hit = next((b for b in blockers if r[0] < b[2] + 0.3 and r[2] > b[0] - 0.3 and r[1] < b[3] + 0.3 and r[3] > b[1] - 0.3), None)
                    if not hit:
                        ok = True
                        break
                    x = hit[2] + 0.3
                if not ok:
                    y += 0.5
            if not ok:
                problems.append((block, fp.GetReference()))
                x, y = x0, y1 + 2
            fp.SetPosition(mm(x + offx, y + offy))
            blockers.append((x, y, x + w, y + h))
    if problems:
        print("did not fit:", problems)

    # outline: rounded rectangle, 3 mm corners, drawn as one closed polygon
    import math
    r = 3.0
    pts = []
    for cx, cy, a0 in ((W - r, r, -90), (W - r, H - r, 0), (r, H - r, 90), (r, r, 180)):
        for i in range(10):
            a = math.radians(a0 + 90 * i / 9)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    poly = pcbnew.PCB_SHAPE(board)
    poly.SetShape(pcbnew.SHAPE_T_POLY)
    chain = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in pts:
        chain.Append(mm(x, y))
    chain.SetClosed(True)
    poly.GetPolyShape().AddOutline(chain)
    poly.SetFilled(False)
    poly.SetLayer(pcbnew.Edge_Cuts)
    poly.SetWidth(pcbnew.FromMM(0.1))
    board.Add(poly)

    # silkscreen notes
    def text(s, x, y, size=1.2, layer=pcbnew.F_SilkS, bold=False):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(s); t.SetPosition(mm(x, y)); t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I_MM(size, size)); t.SetTextThickness(pcbnew.FromMM(size * 0.15))
        t.SetBold(bold)
        board.Add(t)
    text("JETTY CONTROL BOARD  rev A", 75.0, 97.5, 1.5, bold=True)
    text("BAT 4S 12.8-16.8V", 136.0, 13.0, 1.0)
    text("JETSON 5V 5A", 141.0, 66.5, 1.0)
    for m, x in MOTOR_TP_X.items():
        text(f"M{m}", x + 1.0, 10.0, 1.2, bold=True)

    pcbnew.SaveBoard(PCB, board)
    print("saved", PCB, len(fps), "footprints", len(nets), "nets")


if __name__ == "__main__":
    main()
