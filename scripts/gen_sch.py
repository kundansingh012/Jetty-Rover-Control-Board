"""Generate the KiCad 10 hierarchical schematic from design.py.

Run with any Python 3.9+:  python gen_sch.py
Writes ../jetty-control-board.kicad_sch, one sub-sheet per functional block,
../lib/rover.kicad_sym and the project library tables.
"""
import copy
import json
import os
import re
import uuid

import design as D
from sexp import Q, dump, find, find_all, parse

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
KICAD_SYM = "C:/Program Files/KiCad/10.0/share/kicad/symbols"
NS = uuid.UUID("8b8f3f5e-6a51-4c3b-9d7e-2a1c0f9e4b11")
FONT = ["effects", ["font", ["size", 1.27, 1.27]]]
G = 1.27


def uid(*names):
    return Q(str(uuid.uuid5(NS, "/".join(names))))


def snap(v):
    return round(round(v / G) * G, 4)


# ------------------------------------------------------------------ symbols
def prop(k, v, x=0, y=0, hide=False, rot=0):
    eff = ["effects", ["font", ["size", 1.27, 1.27]]]
    if hide:
        eff.append(["hide", "yes"])
    return ["property", Q(k), Q(v), ["at", x, y, rot], eff]


def pin(kind, x, y, ang, name, num, length=2.54):
    return ["pin", kind, "line", ["at", x, y, ang], ["length", length],
            ["name", Q(name), copy.deepcopy(FONT)], ["number", Q(num), copy.deepcopy(FONT)]]


def box_symbol(name, ref, value, desc, left, right, bottom=(), width=20.32, fp=""):
    """left/right/bottom: lists of (number, name, type); None = gap."""
    rows = max(len(left), len(right))
    h = (rows + 1) * 2.54
    top = snap(h / 2)
    pins = []
    for i, p in enumerate(left):
        if p:
            pins.append(pin(p[2], -width / 2 - 5.08, top - 2.54 * (i + 1), 0, p[1], p[0], 5.08))
    for i, p in enumerate(right):
        if p:
            pins.append(pin(p[2], width / 2 + 5.08, top - 2.54 * (i + 1), 180, p[1], p[0], 5.08))
    bot = top - h
    for i, p in enumerate(bottom):
        if p:
            x = snap(-2.54 * (len(bottom) - 1) / 2 + 2.54 * i)
            pins.append(pin(p[2], x, snap(bot - 5.08), 90, p[1], p[0], 5.08))
    rect = ["rectangle", ["start", -width / 2, top], ["end", width / 2, snap(bot)],
            ["stroke", ["width", 0.254], ["type", "default"]], ["fill", ["type", "background"]]]
    return ["symbol", Q(name), ["pin_names", ["offset", 1.016]], ["exclude_from_sim", "no"],
            ["in_bom", "yes"], ["on_board", "yes"],
            prop("Reference", ref, -width / 2, top + 1.27),
            prop("Value", value, -width / 2, snap(bot) - 1.27),
            prop("Footprint", fp, 0, 0, True), prop("Datasheet", "", 0, 0, True),
            prop("Description", desc, 0, 0, True),
            ["symbol", Q(name + "_0_1"), rect], ["symbol", Q(name + "_1_1"), *pins],
            ["embedded_fonts", "no"]]


def custom_symbols():
    I, O, P, W, OC = "input", "output", "passive", "power_in", "open_collector"
    drv = box_symbol(
        "DRV8874PWP", "U", "DRV8874", "37 V 6 A H-bridge motor driver, current sense and regulation, HTSSOP-16",
        left=[("1", "EN/IN1", I), ("2", "PH/IN2", I), ("3", "nSLEEP", I), ("16", "PMODE", I), ("7", "IMODE", I),
              ("5", "VREF", I), ("6", "IPROPI", O), ("4", "nFAULT", OC)],
        right=[("11", "VM", W), ("12", "VCP", P), ("13", "CPH", P), ("14", "CPL", P), None,
               ("8", "OUT1", O), ("10", "OUT2", O)],
        bottom=[("15", "GND", W), ("9", "PGND", W), ("17", "PAD", P)], width=17.78,
        fp="Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm_ThermalVias")
    find(drv, "property")  # noqa
    for p in find_all(drv, "property"):
        if p[1] == "Datasheet":
            p[2] = Q("https://www.ti.com/lit/ds/symlink/drv8874.pdf")
    fp = open(os.path.join(OUT, "lib/rover.pretty/Arduino_Mega2560_R3_Shield.kicad_mod"), encoding="utf-8").read()
    pads = []
    for m in re.finditer(r'\(pad "([^"]+)" thru_hole', fp):
        if m.group(1) not in pads:
            pads.append(m.group(1))

    def key(n):
        m = re.match(r"([A-Z]+)(\d+)$", n)
        return (m.group(1), int(m.group(2))) if m else (n, 0)
    dig = sorted([p for p in pads if re.match(r"D\d+$", p)], key=key)
    ana = sorted([p for p in pads if re.match(r"A\d+$", p)], key=key)
    pw = ["5V1", "5V2", "5V3", "5V4", "3V3", "VIN", "IORF", "AREF", "RST1", "RST2", "NC"]
    gnd = sorted([p for p in pads if p.startswith("GND")], key=key)
    spi = ["MISO", "MOSI", "SCK", "SDA", "SCL"]

    def t(n):
        if n.startswith("5V") or n.startswith("GND"):
            return "power_in"
        if n in ("3V3", "IORF"):
            return "power_out"
        if n == "NC":
            return "no_connect"
        return "bidirectional"
    left = [(n, n, t(n)) for n in pw] + [None] + [(n, n, t(n)) for n in ana] + [None] + \
           [(n, n, t(n)) for n in spi] + [None] + [(n, n, t(n)) for n in gnd]
    right = [(n, n, t(n)) for n in dig]
    assert set(n for n, *_ in [x for x in left + right if x]) == set(pads), set(pads) ^ set(n for n, *_ in [x for x in left + right if x])
    mega = box_symbol("Arduino_Mega2560_Shield", "A", "Arduino Mega 2560",
                      "Arduino Mega 2560 R3 shield headers (footprint: Alarm-Siren arduino-kicad-library, CC-BY-SA 4.0)",
                      left, right, width=25.4, fp="rover:Arduino_Mega2560_R3_Shield")
    return {"DRV8874PWP": drv, "Arduino_Mega2560_Shield": mega}


CUSTOM = custom_symbols()
_cache = {}


def lib_symbol(lib_id):
    """Flattened library symbol node named 'Lib:Name'."""
    if lib_id in _cache:
        return _cache[lib_id]
    lib, name = lib_id.split(":")
    if lib == "rover":
        node = copy.deepcopy(CUSTOM[name])
    else:
        node = _load(lib, name)
    node[1] = Q(lib_id)
    _cache[lib_id] = node
    return node


def _load(lib, name):
    path = f"{KICAD_SYM}/{lib}.kicad_symdir/{name}.kicad_sym"
    node = find(parse(open(path, encoding="utf-8").read()), "symbol")
    ext = find(node, "extends")
    if not ext:
        return node
    parent = copy.deepcopy(_load(lib, ext[1]))
    pname = str(parent[1])
    parent[1] = Q(name)
    child_props = {p[1]: p for p in find_all(node, "property")}
    out = []
    for x in parent:
        if isinstance(x, list) and x[0] == "property" and x[1] in child_props:
            out.append(child_props.pop(x[1]))
        elif isinstance(x, list) and x[0] == "symbol":
            x[1] = Q(str(x[1]).replace(pname, name, 1))
            out.append(x)
        else:
            out.append(x)
    for p in child_props.values():
        out.insert(3, p)
    return out


def sym_pins(node):
    name = str(node[1]).split(":")[-1]
    pins = []
    for sub in find_all(node, "symbol"):
        m = re.match(re.escape(name) + r"_(\d+)_(\d+)$", str(sub[1]))
        if not m or m.group(1) not in ("0", "1") or m.group(2) not in ("0", "1"):
            continue
        for p in find_all(sub, "pin"):
            at = find(p, "at")
            pins.append(dict(num=str(find(p, "number")[1]), name=str(find(p, "name")[1]), type=p[1],
                             x=float(at[1]), y=float(at[2]), ang=int(float(at[3]) if len(at) > 3 else 0),
                             length=float(find(p, "length")[1])))
    return pins


def body_box(node):
    xs, ys = [], []
    name = str(node[1]).split(":")[-1]
    for sub in find_all(node, "symbol"):
        for g in sub:
            if not isinstance(g, list):
                continue
            if g[0] == "rectangle":
                for k in ("start", "end"):
                    v = find(g, k)
                    xs.append(float(v[1])); ys.append(float(v[2]))
            elif g[0] == "polyline":
                for xy in find_all(find(g, "pts"), "xy"):
                    xs.append(float(xy[1])); ys.append(float(xy[2]))
            elif g[0] == "circle":
                c, r = find(g, "center"), float(find(g, "radius")[1])
                xs += [float(c[1]) - r, float(c[1]) + r]; ys += [float(c[2]) - r, float(c[2]) + r]
    for p in sym_pins(node):
        xs.append(p["x"]); ys.append(p["y"])
    return min(xs), min(ys), max(xs), max(ys)   # lib coords, y up


OUTWARD = {0: (-1, 0, 180), 180: (1, 0, 0), 90: (0, 1, 270), 270: (0, -1, 90)}


# ------------------------------------------------------------------ layout
def net_sheets():
    where = {}
    for p in D.parts:
        for n in p["nets"].values():
            where.setdefault(n, set()).add(p["sheet"])
    for s, nets in D.PWR_FLAGS.items():
        for n in nets:
            where.setdefault(n, set()).add(s)
    return where


WHERE = net_sheets()
GLOBAL = {n for n, s in WHERE.items() if len(s) > 1} | {"GND", "VBAT", "5V_LOGIC", "MEGA_5V", "3V3"}


def resolve(p):
    node = lib_symbol(p["lib_id"])
    pins = sym_pins(node)
    out = {}
    for k, net in p["nets"].items():
        hit = [q for q in pins if q["num"] == k] or [q for q in pins if q["name"] == k]
        if not hit:
            raise SystemExit(f"{p['ref']}: no pin {k} in {p['lib_id']}")
        for q in hit:
            out[q["num"]] = net
    return node, pins, out


def text_len(s):
    return len(s) * 1.05 + 2.5


def part_box(p):
    node, pins, conn = resolve(p)
    x0, y0, x1, y1 = body_box(node)
    # schematic coords (y down)
    bx0, by0, bx1, by1 = x0, -y1, x1, -y0
    for q in pins:
        n = conn.get(q["num"])
        px, py = q["x"], -q["y"]
        dx, dy, _ = OUTWARD[q["ang"]]
        L = text_len(n) if n and not (n == "GND" and dy == 1) else 2.5
        if n == "GND" and dy == 1:
            L = 5
        ex, ey = px + dx * L, py + dy * L
        bx0, bx1 = min(bx0, ex, px - 1), max(bx1, ex, px + 1)
        by0, by1 = min(by0, ey, py - 1), max(by1, ey, py + 1)
    has_right = any(OUTWARD[q["ang"]][0] == 1 for q in pins)
    if has_right or len(pins) > 4:
        by0 -= 3.5
        by1 += 3.5
    else:
        bx1 += 2 + max(len(p["ref"]), len(p["value"])) * 1.05
    return bx0, by0, bx1, by1


BLOCK_TITLES = {
    "input": "Battery input: XT60, 15 A fuse, P-FET reverse-polarity protection, TVS after the FET (a reversed pack does not blow the fuse), bulk capacitance, battery sense",
    "jetson": "Jetson Nano rail: 5 V / 5 A buck, TPS54560B at 400 kHz, UVLO 11.5 V on / 10.5 V off",
    "logic": "Logic rail: 5 V / 3 A buck, LMR33630A at 400 kHz; Schottky feeds the Mega so USB cannot back-feed",
    "ldo": "3.3 V rail: AMS1117-3.3 from 5 V logic (IMU, level shifters, 3.3 V outputs)",
    "tp": "Test points (top side, 1.5 mm pads) for in-circuit and functional test",
    "mA": "Motor A (back left): DRV8874, PWM mode (PMODE high), cycle-by-cycle current limit (IMODE 20 k)",
    "mB": "Motor B (front left)", "mC": "Motor C (front right)", "mD": "Motor D (back right)",
    "shared": "Shared driver control: VREF 2.48 V sets ITRIP = 2.48 V / (1.8 k x 450 uA/A) = 3.1 A; nSLEEP held low until the Mega enables it",
    "mega": "Arduino Mega 2560 (plugs in under the board through its shield headers)",
    "misc": "Reset button (the Mega's own button is covered) and user LEDs",
    "holes": "Mounting holes (the Mega's own four holes are in its footprint)",
    "io5": "Ten 5 V IO ports (GND, 5 V, signal): D4 D9 D10 D13 D45 are PWM, A5-A7 A14 A15 are analog",
    "io3": "3.3 V power outputs",
    "imu": "BMI088 6-axis IMU, I2C mode (PS = VDDIO), accel 0x18, gyro 0x68; place at board centre",
    "i2c": "I2C level shifter 3.3 V <-> 5 V (PCA9306) and Qwiic connector",
    "shift": "TXS0102 level shifters: IMU interrupts to the Mega, Mega Serial3 to the Jetson UART",
}

PAPERS = [("A3", 420, 297), ("A2", 594, 420), ("A1", 841, 594)]


def layout_sheet(sheet):
    parts = [p for p in D.parts if p["sheet"] == sheet]
    blocks = []
    for p in parts:
        if not blocks or blocks[-1][0] != p["block"]:
            blocks.append((p["block"], []))
        blocks[-1][1].append(p)
    for paper, W, H in PAPERS:
        placed, ok = [], True
        x_l, x_r, y = 20, W - 20, 30
        col_x = x_l
        for name, ps in blocks:
            y += 8
            title_at = (x_l, y - 3)
            row_h, x = 0, x_l
            row = []
            for p in ps:
                bx0, by0, bx1, by1 = part_box(p)
                w, h = bx1 - bx0, by1 - by0
                if x + w > x_r and row:
                    y += row_h + 4
                    x, row_h, row = x_l, 0, []
                placed.append((p, snap(x - bx0), snap(y - by0)))
                row.append(p)
                x += w + 5
                row_h = max(row_h, h)
            placed_title = (name, title_at)
            placed.append((None, placed_title, None))
            y += row_h + 6
        if y < H - 45:
            return paper, W, H, placed
    raise SystemExit(f"sheet {sheet} does not fit")


# ------------------------------------------------------------------ writer
ROOT_UUID = uid("root")
SHEET_UUID = {s: uid("sheet", s) for s, *_ in D.SHEETS}
_pwr = [0]


def title_block(page_title, page):
    return ["title_block", ["title", Q(D.TITLE)], ["date", Q(D.DATE)], ["rev", Q(D.REV)],
            ["company", Q("Kundan Singh, designed, not yet fabricated")],
            ["comment", 1, Q(page_title)], ["comment", 2, Q("Jetty vision-based lane-following mecanum rover")]]


def label(net, x, y, ang, sheet):
    just = "left" if ang in (0, 90) else "right"
    if net in GLOBAL:
        return ["global_label", Q(net), ["shape", "bidirectional"], ["at", x, y, ang], ["fields_autoplaced", "yes"],
                ["effects", ["font", ["size", 1.27, 1.27]], ["justify", just]], ["uuid", uid(sheet, "gl", net, str(x), str(y))]]
    return ["label", Q(net), ["at", x, y, ang], ["fields_autoplaced", "yes"],
            ["effects", ["font", ["size", 1.27, 1.27]], ["justify", just, "bottom"]], ["uuid", uid(sheet, "l", net, str(x), str(y))]]


def power_symbol(lib_id, x, y, sheet, value):
    _pwr[0] += 1
    ref = f"#PWR{_pwr[0]:03d}" if "FLAG" not in lib_id else f"#FLG{_pwr[0]:03d}"
    u = uid(sheet, "pwr", str(_pwr[0]))
    return ["symbol", ["lib_id", Q(lib_id)], ["at", x, y, 0], ["unit", 1], ["exclude_from_sim", "no"],
            ["in_bom", "yes"], ["on_board", "yes"], ["dnp", "no"], ["uuid", u],
            prop("Reference", ref, x, y + 6.35, True), prop("Value", value, x, y + (3.81 if "GND" in lib_id else -3.81)),
            prop("Footprint", "", x, y, True), prop("Datasheet", "", x, y, True),
            ["pin", Q("1"), ["uuid", uid(sheet, "pwrpin", str(_pwr[0]))]],
            ["instances", ["project", Q(D.PROJECT), ["path", Q(f"/{ROOT_UUID}/{SHEET_UUID[sheet]}"), ["reference", Q(ref)], ["unit", 1]]]]]


def sheet_items(sheet):
    paper, W, H, placed = layout_sheet(sheet)
    items, used_libs = [], set()
    for entry in placed:
        if entry[0] is None:
            name, (tx, ty) = entry[1]
            items.append(["text", Q(BLOCK_TITLES.get(name, name)), ["exclude_from_sim", "no"], ["at", tx, ty, 0],
                          ["effects", ["font", ["size", 2, 2], ["thickness", 0.4], ["bold", "yes"]], ["justify", "left", "bottom"]],
                          ["uuid", uid(sheet, "title", name)]])
            continue
        p, X, Y = entry
        node, pins, conn = resolve(p)
        used_libs.add(p["lib_id"])
        x0, y0, x1, y1 = body_box(node)
        has_right = any(OUTWARD[q["ang"]][0] == 1 for q in pins)
        if has_right or len(pins) > 4:
            rpos, vpos, just = (X + x0, Y - y1 - 1.5), (X + x0, Y - y0 + 2.5), "left"
        else:
            rpos, vpos, just = (X + x1 + 1.5, Y - (y0 + y1) / 2 - 1.3), (X + x1 + 1.5, Y - (y0 + y1) / 2 + 1.3), "left"
        su = uid(sheet, p["ref"])
        p["uuid"] = str(su)
        props = [["property", Q("Reference"), Q(p["ref"]), ["at", snap(rpos[0]), round(rpos[1], 2), 0],
                  ["effects", ["font", ["size", 1.27, 1.27]], ["justify", just]]],
                 ["property", Q("Value"), Q(p["value"]), ["at", snap(vpos[0]), round(vpos[1], 2), 0],
                  ["effects", ["font", ["size", 1.27, 1.27]], ["justify", just]]],
                 prop("Footprint", p["fp"] or str(find_prop(node, "Footprint")), X, Y, True),
                 prop("Datasheet", str(find_prop(node, "Datasheet")), X, Y, True)]
        for k, v in p["props"].items():
            props.append(prop(k, v, X, Y, True))
        if not p["fp"]:
            p["fp"] = str(find_prop(node, "Footprint"))
        sym = ["symbol", ["lib_id", Q(p["lib_id"])], ["at", X, Y, 0], ["unit", 1], ["exclude_from_sim", "no"],
               ["in_bom", "yes" if not p["lib_id"].startswith("Mechanical") else "no"], ["on_board", "yes"], ["dnp", "no"],
               ["uuid", su], *props]
        for q in pins:
            sym.append(["pin", Q(q["num"]), ["uuid", uid(sheet, p["ref"], "pin", q["num"])]])
        sym.append(["instances", ["project", Q(D.PROJECT), ["path", Q(f"/{ROOT_UUID}/{SHEET_UUID[sheet]}"),
                                                             ["reference", Q(p["ref"])], ["unit", 1]]]])
        items.append(sym)
        for q in pins:
            px, py = snap(X + q["x"]), snap(Y - q["y"])
            n = conn.get(q["num"])
            dx, dy, ang = OUTWARD[q["ang"]]
            if n is None:
                if q["type"] != "no_connect" or True:
                    items.append(["no_connect", ["at", px, py], ["uuid", uid(sheet, p["ref"], "nc", q["num"])]])
                continue
            if n == "GND" and dy == 1:
                used_libs.add("power:GND")
                items.append(power_symbol("power:GND", px, py, sheet, "GND"))
            else:
                items.append(label(n, px, py, ang, sheet))
    # PWR_FLAGs
    fx = 25
    for n in D.PWR_FLAGS.get(sheet, []):
        used_libs.add("power:PWR_FLAG")
        items.append(power_symbol("power:PWR_FLAG", snap(fx), snap(H - 30), sheet, "PWR_FLAG"))
        items.append(label(n, snap(fx), snap(H - 30), 270, sheet))
        fx += 22.86
    return paper, items, used_libs


def find_prop(node, k):
    for p in find_all(node, "property"):
        if p[1] == k:
            return p[2]
    return ""


def lib_symbols_node(libs):
    out = ["lib_symbols"]
    for l in sorted(libs):
        if l.startswith("power:"):
            node = copy.deepcopy(_load("power", l.split(":")[1]))
            node[1] = Q(l)
            out.append(node)
        else:
            out.append(lib_symbol(l))
    return out


def write_sheet(sheet, title, desc, page):
    paper, items, libs = sheet_items(sheet)
    doc = ["kicad_sch", ["version", 20260101], ["generator", Q("eeschema")], ["generator_version", Q("10.0")],
           ["uuid", SHEET_UUID[sheet]], ["paper", Q(paper)], title_block(f"{title}: {desc}", page),
           lib_symbols_node(libs), *items]
    open(os.path.join(OUT, f"{sheet}.kicad_sch"), "w", encoding="utf-8", newline="\n").write(dump(doc) + "\n")


def write_root():
    items = []
    x, y = 30, 60
    for i, (s, title, desc) in enumerate(D.SHEETS):
        sx, sy = 30 + (i % 2) * 190, 60 + (i // 2) * 90
        items.append(["sheet", ["at", sx, sy], ["size", 160, 60], ["exclude_from_sim", "no"], ["in_bom", "yes"],
                      ["on_board", "yes"], ["dnp", "no"], ["fields_autoplaced", "yes"],
                      ["stroke", ["width", 0.1524], ["type", "solid"]], ["fill", ["color", 0, 0, 0, 0.0]],
                      ["uuid", SHEET_UUID[s]],
                      ["property", Q("Sheetname"), Q(title), ["at", sx, sy - 0.7, 0],
                       ["effects", ["font", ["size", 2, 2]], ["justify", "left", "bottom"]]],
                      ["property", Q("Sheetfile"), Q(f"{s}.kicad_sch"), ["at", sx, sy + 60.6, 0],
                       ["effects", ["font", ["size", 1.27, 1.27]], ["justify", "left", "top"]]],
                      ["instances", ["project", Q(D.PROJECT), ["path", Q(f"/{ROOT_UUID}"), ["page", Q(str(i + 2))]]]]])
        items.append(["text", Q(desc), ["exclude_from_sim", "no"], ["at", sx + 4, sy + 10, 0],
                      ["effects", ["font", ["size", 2, 2]], ["justify", "left", "bottom"]], ["uuid", uid("root", "t", s)]])
    notes = ("Power tree: 4S LiPo 12.8-16.8 V -> 15 A fuse -> P-FET reverse protection -> VBAT\n"
             "VBAT -> TPS54560B 5 V / 5 A (Jetson Nano)   VBAT -> LMR33630A 5 V / 3 A (logic, Mega, encoders, IO)\n"
             "5 V logic -> AMS1117 3.3 V (IMU, level shifters, Qwiic, 3.3 V outputs)   VBAT -> 4 x DRV8874 motor drivers\n"
             "Status: designed, not yet fabricated. Rev A.")
    items.append(["text", Q(notes), ["exclude_from_sim", "no"], ["at", 30, 250, 0],
                  ["effects", ["font", ["size", 2, 2]], ["justify", "left", "bottom"]], ["uuid", uid("root", "notes")]])
    doc = ["kicad_sch", ["version", 20260101], ["generator", Q("eeschema")], ["generator_version", Q("10.0")],
           ["uuid", ROOT_UUID], ["paper", Q("A3")], title_block("Top level: block overview", 1), ["lib_symbols"], *items,
           ["sheet_instances", ["path", Q("/"), ["page", Q("1")]]]]
    open(os.path.join(OUT, f"{D.PROJECT}.kicad_sch"), "w", encoding="utf-8", newline="\n").write(dump(doc) + "\n")


def write_lib_files():
    lib = ["kicad_symbol_lib", ["version", 20251024], ["generator", Q("kicad_symbol_editor")],
           ["generator_version", Q("10.0")], *[copy.deepcopy(v) for v in CUSTOM.values()]]
    open(os.path.join(OUT, "lib/rover.kicad_sym"), "w", encoding="utf-8", newline="\n").write(dump(lib) + "\n")
    open(os.path.join(OUT, "sym-lib-table"), "w", newline="\n").write(
        '(sym_lib_table\n\t(version 7)\n\t(lib (name "rover")(type "KiCad")(uri "${KIPRJMOD}/lib/rover.kicad_sym")(options "")(descr "Jetty board symbols"))\n)\n')
    open(os.path.join(OUT, "fp-lib-table"), "w", newline="\n").write(
        '(fp_lib_table\n\t(version 7)\n\t(lib (name "rover")(type "KiCad")(uri "${KIPRJMOD}/lib/rover.pretty")(options "")(descr "Jetty board footprints"))\n)\n')


def main():
    write_lib_files()
    for i, (s, title, desc) in enumerate(D.SHEETS):
        write_sheet(s, title, desc, i + 2)
    write_root()
    # netlist snapshot for the PCB builder
    nl = []
    for p in D.parts:
        _, _, conn = resolve(p)
        nl.append(dict(ref=p["ref"], value=p["value"], fp=p["fp"], sheet=p["sheet"], uuid=p.get("uuid"),
                       sheet_uuid=str(SHEET_UUID[p["sheet"]]), pins=conn, props=p["props"], block=p["block"]))
    json.dump(nl, open(os.path.join(HERE, "netlist.json"), "w"), indent=1)
    print(f"{len(D.parts)} parts, {len({n for p in D.parts for n in p['nets'].values()})} nets")


if __name__ == "__main__":
    main()
