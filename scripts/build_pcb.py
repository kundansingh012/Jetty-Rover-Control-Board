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
W, H = 130.0, 95.0
OX, OY = 50.0, 50.0  # board origin on the page


def mm(x, y):
    return pcbnew.VECTOR2I_MM(OX + x, OY + y)


# Fixed positions: ref -> (x, y, rotation). Rev B, 130 x 95 mm.
FIXED = {
    "H1": (4.0, 4.0, 0), "H2": (126.0, 18.0, 0), "H3": (126.0, 91.0, 0), "H4": (4.0, 91.0, 0),
    # motor connectors on the top edge, A B C D left to right, driver under each
    "J3": (11.0, 4.5, 0), "J4": (32.0, 4.5, 0), "J5": (53.0, 4.5, 0), "J6": (74.0, 4.5, 0),
    # drivers turned 180 deg: OUT1/OUT2 face the motor connector, IN/nFAULT/IPROPI face the MCU
    "U4": (17.25, 19.0, 180), "U5": (38.25, 19.0, 180), "U6": (59.25, 19.0, 180), "U7": (80.25, 19.0, 180),
    # power entry, top right
    "J1": (113.5, 8.0, 0), "F1": (95.0, 8.0, 0),
    "Q1": (107.0, 20.0, 0), "C1": (108.5, 30.5, 0), "C2": (122.5, 30.5, 0),
    # Jetson buck
    "U1": (101.0, 44.0, 0), "L1": (118.0, 46.0, 0), "D4": (107.0, 52.0, 90),
    "J2": (124.5, 59.0, 270),
    # logic buck; the LDO moves next to the 3.3 V loads
    "U2": (101.0, 70.0, 0), "L2": (117.0, 72.0, 0), "U3": (82.0, 87.0, 0),
    # through-hole headers along the bottom edge, out of the routing channels: IO row, 3.3 V header,
    # Jetson UART, ISP, then the reset button
    "J18": (48.4, 84.6, 0), "J21": (55.2, 85.5, 0), "J7": (59.0, 85.5, 0), "SW1": (68.6, 88.0, 0),
    # MCU, crystal, USB and CH340, IMU and level shifters
    "U8": (40.0, 68.0, 0), "Y1": (41.0, 80.2, 0),
    "J19": (4.2, 64.0, 270), "U10": (17.0, 77.5, 0), "J20": (6.0, 78.5, 270),
    "U11": (63.0, 66.0, 0), "U12": (78.0, 62.0, 0), "U13": (75.0, 77.0, 0), "U14": (84.0, 77.0, 0),
}
for i in range(10):
    FIXED[f"J{8 + i}"] = (10.2 + 3.81 * i, 85.5, 0)

# 2026-12-26 design review (docs/review-notes.md): battery current monitor between the fuse and the
# reverse-polarity FET, its sense divider moved right to make room; expansion headers and two more
# Qwiic connectors in the free bottom-right corner
FIXED.update({
    "R57": (113.9, 16.55, 270),    # 2 mOhm shunt upright beside Q1: pad 1 (VBAT_F) top, pad 2 (VBAT_SH) bottom
    "U15": (119.3, 14.8, 180),     # INA226, its IN+/IN- pins face the shunt
    "C60": (119.3, 17.75, 0),
    "R3": (117.3, 21.6, 90), "R4": (119.1, 21.6, 90), "C3": (120.9, 21.6, 90),   # battery sense divider
    "TP68": (114.0, 22.6, 0),      # VBAT_SH, inside its pour
    "J22": (91.0, 81.5, 90),       # expansion 2x10, pin 1 bottom left
    "J24": (91.0, 88.6, 90),       # analog
    "J23": (104.9, 88.6, 90),      # Serial2
    "J25": (126.3, 80.9, 90),      # Qwiic, opening to the right edge
    "J26": (118.5, 91.0, 0),       # Qwiic, opening to the bottom edge
})

# Decoupling placed at the pins it serves: cap -> (ic, pad, pad, distance outward from the pads in mm)
NEAR = {"C41": ("U8", "10", "11", 2.4), "C42": ("U8", "31", "32", 2.4), "C43": ("U8", "61", "62", 2.4),
        "C44": ("U8", "80", "81", 2.4)}
# AVCC decap across pins 100/99 but shifted left, and the AREF cap upright above pin 98, so AREF has a
# straight channel up from its pin
FIXED.update({"C46": (33.35, 57.94, 0), "C47": (35.0, 55.5, 90)})

# Driver capacitors next to the DRV8874's VM / charge-pump side (pins 11-14, on the left once the
# driver is turned). A 1.1 mm channel is left between the pins and the capacitors so OUT2 can run up
# to the connector. VM 100 nF level with VM; CPH-CPL below it; VCP and the 10 uF bulk in the VBAT pour.
OFFSET = {}
for i, m in enumerate("ABCD"):
    ux = 17.25 + 21.0 * i
    c = 24 + 4 * i
    FIXED.update({f"C{c}": (ux - 5.5, 18.35, 90), f"C{c + 3}": (ux - 5.5, 21.35, 90),
                  f"C{c + 2}": (ux - 5.5, 24.6, 90), f"C{c + 1}": (ux - 1.0, 25.3, 0)})

# Packing rectangles for the remaining parts of each block: (x0, y0, x1, y1)
BLOCK_RECT = {
    "mA": (7.0, 10.5, 28.0, 31.5), "mB": (28.0, 10.5, 49.0, 31.5), "mC": (49.0, 10.5, 70.0, 31.5),
    "mD": (70.0, 10.5, 90.0, 31.5),
    "shared": (73.0, 44.0, 89.0, 50.0),
    "misc": (73.0, 50.0, 89.0, 57.0),
    "input": (90.0, 14.0, 116.0, 37.0),
    "jetson": (90.0, 38.0, 130.0, 63.0),
    "logic": (90.0, 64.0, 130.0, 92.0),
    "ldo": (73.0, 80.0, 89.0, 94.0),
    "mcu": (27.0, 56.0, 53.0, 81.0),
    "clock": (30.0, 77.0, 47.0, 83.6),
    "reset": (46.0, 74.0, 58.0, 83.6),
    "usb": (9.0, 56.0, 24.0, 72.0),
    "ch340": (9.0, 70.0, 28.0, 83.6),
    "imu": (55.0, 57.0, 71.0, 76.0),
    "i2c": (70.0, 56.0, 89.0, 72.0),
    "shift": (68.0, 71.0, 89.0, 83.0),
    "holes": (0, 0, 0, 0),
}

# Test points: motor ones under each driver, the rest in two rows along the bottom edge
BOTTOM_TP = (9.5, 46.0, 17, 3.5)   # two rows above the MCU: top-side pads, so tracks pass under them on B.Cu
MOTOR_TP_X = {"A": 5.0, "B": 26.0, "C": 47.0, "D": 68.0}

# KiCad 10 library footprints whose 3D model file is missing: footprint -> (model, scale)
MODEL_DIR = "C:/Program Files/KiCad/10.0/share/kicad/3dmodels/"
# 3D models the KiCad library footprints name but KiCad 10 does not ship: missing file -> substitute
# (same package body), optional scale. Applied to the saved board file, because changes to a
# footprint's Models() entries do not persist through the Python bindings.
MODEL_FIX = {
    "Package_SO.3dshapes/HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm.step":
        ("Package_SO.3dshapes/HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm.step", None),            # DRV8874
    "Package_SO.3dshapes/Texas_R-PDSO-G8_EP2.95x4.9mm_Mask2.4x3.1mm.step":
        ("Package_SO.3dshapes/Texas_HTSOP-8-1EP_3.9x4.9mm_P1.27mm_EP2.95x4.9mm_Mask2.4x3.1mm_ThermalVias.step", None),
    "Package_SO.3dshapes/HTSOP-8-1EP_3.9x4.9mm_Pitch1.27mm.step":
        ("Package_SO.3dshapes/HTSOP-8-1EP_3.9x4.9mm_P1.27mm.step", None),
    # no SRN8040 model ships with KiCad: the 6 x 6 x 4.5 mm SRN6045 body scaled to 8 x 8 x 4 mm
    "Inductor_SMD.3dshapes/L_Bourns-SRN8040_8x8.15mm.step":
        ("Inductor_SMD.3dshapes/L_Bourns_SRN6045TA.step", (8 / 6, 8 / 6, 4 / 4.5)),
}


def fix_model_paths(path):
    """Point missing 3D models at their substitutes in the saved .kicad_pcb; report any still missing."""
    import re
    txt = open(path, encoding="utf8").read()
    for missing, (sub, scale) in MODEL_FIX.items():
        pat = re.compile(r'\(model "\$\{KICAD10_3DMODEL_DIR\}/' + re.escape(missing) +
                         r'"(\s*\(offset\s*\(xyz[^)]*\)\s*\)\s*)\(scale\s*\(xyz [^)]*\)')
        sc = "%g %g %g" % scale if scale else "1 1 1"
        txt = pat.sub(lambda m: '(model "${KICAD10_3DMODEL_DIR}/' + sub + '"' + m.group(1) + "(scale\n\t\t\t\t(xyz " + sc + ")", txt)
    open(path, "w", encoding="utf8").write(txt)
    for f in sorted(set(re.findall(r'\(model "\$\{KICAD10_3DMODEL_DIR\}/([^"]+)"', txt))):
        full = os.path.join(MODEL_DIR, f)
        if not (os.path.exists(full) or os.path.exists(os.path.splitext(full)[0] + ".wrl")):
            print("3D model still missing:", f)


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
    # rev B: 4 layers. F.Cu / B.Cu carry signals and pours, In1.Cu is a solid GND plane and In2.Cu is
    # split into rail regions; both inner layers are power layers, so the autorouter keeps off them.
    board.SetCopperLayerCount(4)
    board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
    board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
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

    # decoupling at its pins
    for ref, (ic, pa, pb, dist) in NEAR.items():
        icfp = fps[ic][0]
        c = icfp.GetPosition()
        pads = {p.GetNumber(): p.GetPosition() for p in icfp.Pads()}
        mx, my = (pads[pa].x + pads[pb].x) / 2, (pads[pa].y + pads[pb].y) / 2
        dx, dy = mx - c.x, my - c.y
        if abs(dx) > abs(dy):
            nx, ny, rot = (1 if dx > 0 else -1), 0, 90
        else:
            nx, ny, rot = 0, (1 if dy > 0 else -1), 0
        fp = fps[ref][0]
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(pcbnew.VECTOR2I(int(mx + nx * pcbnew.FromMM(dist)), int(my + ny * pcbnew.FromMM(dist))))

    for ref, (ic, pad, dx, dy, rot) in OFFSET.items():
        pp = next(p for p in fps[ic][0].Pads() if p.GetNumber() == pad).GetPosition()
        fp = fps[ref][0]
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(pcbnew.VECTOR2I(pp.x + pcbnew.FromMM(dx), pp.y + pcbnew.FromMM(dy)))

    # test points
    tp_count = {}
    for ref, (fp, p) in fps.items():
        if not ref.startswith("TP") or ref in FIXED:
            continue
        if p["sheet"] == "motors":
            net = p["value"]
            if net.startswith("DRV_"):
                x0, y0, cols, pitch = 22.5, 41.0, 2, 3.5
                key = "shared"
            else:
                m = net[1] if net.startswith("M") else net[3]
                x0, y0, cols, pitch = MOTOR_TP_X[m] + 4.5, 37.5, 4, 3.5
                key = "m" + m
        else:
            x0, y0, cols, pitch = BOTTOM_TP
            key = "bottom"
        i = tp_count.get(key, 0)
        tp_count[key] = i + 1
        fp.SetPosition(mm(x0 + (i % cols) * pitch, y0 + (i // cols) * pitch))

    # pack the rest block by block
    placed = set(FIXED) | set(NEAR) | set(OFFSET) | {r for r in fps if r.startswith("TP")}
    by_block = {}
    for ref, (fp, p) in fps.items():
        if ref not in placed:
            by_block.setdefault(p["block"], []).append(fp)
    problems = []
    for block, items in by_block.items():
        x0, y0, x1, y1 = BLOCK_RECT[block]
        blockers = []
        for ref, (fp, p) in fps.items():
            if ref in placed:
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
    text("JETTY CONTROL BOARD  rev B", 100.5, 93.3, 1.1, bold=True)
    text("BAT 4S 12.8-16.8V", 99.0, 2.0, 1.0)
    text("JETSON 5V 5A", 121.0, 66.5, 1.0)
    text("USB", 11.0, 58.0, 1.0)
    text("ISP", 59.3, 82.0, 1.0)
    for m, x in MOTOR_TP_X.items():
        text(f"M{m}", x + 1.0, 10.0, 1.2, bold=True)

    pcbnew.SaveBoard(PCB, board)
    fix_model_paths(PCB)
    print("saved", PCB, len(fps), "footprints", len(nets), "nets")


if __name__ == "__main__":
    main()
