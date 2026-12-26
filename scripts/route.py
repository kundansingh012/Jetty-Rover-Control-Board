"""Route the placed board.

1. Pre-route what an autorouter should not decide: thermal vias under the
   DRV8874 and TPS54560B pads and a 2.5 mm VBAT trunk to the four motor drivers
   (all locked).
2. Export Specctra DSN, run Freerouting headless, import the session.
3. Pour GND on both layers and local power copper around the battery entry,
   then refill and save.

Run with KiCad's Python after build_pcb.py.
"""
import os
import subprocess
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
PCB = os.path.join(OUT, "jetty-control-board.kicad_pcb")
DSN = os.path.join(HERE, "work", "board.dsn")
SES = os.path.join(HERE, "work", "board.ses")
JAVA = "C:/Program Files/JetBrains/PyCharm 2025.3.3/jbr/bin/java.exe"
FREEROUTING = os.path.expanduser("~/.kicad-mcp/freerouting.jar")
OX, OY, W, H = 50.0, 50.0, 130.0, 95.0


def mm(x, y):
    return pcbnew.VECTOR2I_MM(OX + x, OY + y)


def pad_xy(board, ref, net):
    fp = board.FindFootprintByReference(ref)
    for p in fp.Pads():
        if p.GetNetname() == net:
            v = p.GetPosition()
            return pcbnew.ToMM(v.x) - OX, pcbnew.ToMM(v.y) - OY
    raise KeyError((ref, net))


def track(board, net, pts, width, layer=pcbnew.F_Cu):
    ni = board.FindNet(net)
    for a, b in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(mm(*a)); t.SetEnd(mm(*b)); t.SetWidth(pcbnew.FromMM(width))
        t.SetLayer(layer); t.SetNet(ni); t.SetLocked(True)
        board.Add(t)


def via(board, net, x, y, d=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(mm(x, y)); v.SetWidth(pcbnew.FromMM(d)); v.SetDrill(pcbnew.FromMM(drill))
    v.SetNet(board.FindNet(net)); v.SetLocked(True)
    board.Add(v)


def thermal_vias(board):
    for ref, nx, ny, px, py in [("U4", 2, 3, 1.1, 1.3), ("U5", 2, 3, 1.1, 1.3), ("U6", 2, 3, 1.1, 1.3),
                                ("U7", 2, 3, 1.1, 1.3), ("U1", 2, 3, 1.1, 1.3)]:
        fp = board.FindFootprintByReference(ref)
        ep = max(fp.Pads(), key=lambda p: p.GetSize().x * p.GetSize().y)
        c = ep.GetPosition()
        cx, cy = pcbnew.ToMM(c.x) - OX, pcbnew.ToMM(c.y) - OY
        for i in range(nx):
            for j in range(ny):
                via(board, "GND", cx + (i - (nx - 1) / 2) * px, cy + (j - (ny - 1) / 2) * py)


def vbat_trunk(board):
    y = 33.5
    c1 = pad_xy(board, "C1", "VBAT")
    track(board, "VBAT", [(6.0, y), (c1[0] - 3.0, y), c1], 2.5)
    q1 = pad_xy(board, "Q1", "VBAT")
    track(board, "VBAT", [q1, (q1[0], c1[1] - 3.0), c1], 2.0)


def shunt_sense(board):
    """Kelvin lines from inside the shunt pads to the INA226: IN+ (pin 10) from R57's top pad, IN- and
    VBUS (pins 9 and 8) joined under the chip and run back to the VBAT_SH pour."""
    track(board, "VBAT_F", [(115.0, 13.9), (116.0, 14.9), (116.0, 15.8), (117.15, 15.8)], 0.25)
    track(board, "VBAT_SH", [(117.15, 15.3), (118.4, 15.3)], 0.25)
    track(board, "VBAT_SH", [(117.15, 14.8), (118.4, 14.8), (118.4, 16.6), (115.6, 16.6)], 0.25)


def u14_escapes(board):
    """U14 (TXS0102, Jetson UART shifter) faces the expansion-header tracks on its right side, and the
    router boxed in VCCB (pin 7) and A1 (pin 5, JET_RX) there. Both get a short escape to their own
    via before routing starts."""
    for pin, dx, dy in (("7", 1.45, 0.25), ("5", 1.7, 0.0)):
        fp = board.FindFootprintByReference("U14")
        p = next(q for q in fp.Pads() if q.GetNumber() == pin)
        x, y = pcbnew.ToMM(p.GetPosition().x) - OX, pcbnew.ToMM(p.GetPosition().y) - OY
        pts = [(x, y), (x + dx, y + dy)] if dy == 0 else [(x, y), (x + dx - 0.25, y), (x + dx, y + dy)]
        track(board, p.GetNetname(), pts, 0.25)
        via(board, p.GetNetname(), x + dx, y + dy)


def tie_to_pad(board):
    """Ground pins next to an exposed pad (DRV8874 pins 9 and 15, TPS54560B pin 7) joined to that pad."""
    MM = pcbnew.FromMM
    done = set()
    for ref, pins in [("U4", "9 15"), ("U5", "9 15"), ("U6", "9 15"), ("U7", "9 15"), ("U1", "7")]:
        fp = board.FindFootprintByReference(ref)
        ep = max(fp.Pads(), key=lambda p: p.GetSize().x * p.GetSize().y)
        e = ep.GetPosition()
        for p in fp.Pads():
            if p.GetNumber() in pins.split() and p.GetNetname() == "GND":
                P = p.GetPosition()
                # straight inward, to the exposed pad's edge on the same row
                half = ep.GetBoundingBox().GetWidth() // 2 - MM(0.2)
                X = e.x - half if P.x < e.x else e.x + half
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(P); t.SetEnd(pcbnew.VECTOR2I(X, P.y)); t.SetWidth(MM(0.3)); t.SetLayer(pcbnew.F_Cu)
                t.SetNet(board.FindNet("GND")); t.SetLocked(True); board.Add(t)
                done.add(f"{ref}-{p.GetNumber()}")
    # TXS0102 level shifters: VCCA (pin 3) and OE (pin 6) are both 3V3; join them under the body
    for ref in ("U13", "U14"):
        fp = board.FindFootprintByReference(ref)
        pp = {p.GetNumber(): p for p in fp.Pads()}
        if pp["3"].GetNetname() == pp["6"].GetNetname() == "3V3":
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pp["3"].GetPosition()); t.SetEnd(pp["6"].GetPosition()); t.SetWidth(MM(0.25))
            t.SetLayer(pcbnew.F_Cu); t.SetNet(board.FindNet("3V3")); t.SetLocked(True); board.Add(t)
    return done


def gnd_fanout(board, skip=()):
    """Short track and via from every SMD ground pad to the bottom GND plane (placed before routing,
    so the autorouter only has to route signals and power, not ground)."""
    import math
    MM, mm = pcbnew.FromMM, pcbnew.ToMM
    R_VIA, CLR, W_T = 0.3, 0.2, 0.3
    obst = []   # (bbox, shape, layers, net)
    for fp in board.GetFootprints():
        for p in fp.Pads():
            for L in (pcbnew.F_Cu, pcbnew.B_Cu):
                if p.IsOnLayer(L):
                    obst.append((p.GetBoundingBox(), p.GetEffectiveShape(L), L, p.GetNetname()))
            if p.HasHole():      # holes of any net, GND included: a via must never be drilled into a hole
                obst.append((p.GetBoundingBox(), p.GetEffectiveHoleShape(), "hole", ""))
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            obst.append((t.GetBoundingBox(), t.GetEffectiveShape(pcbnew.F_Cu), "via", t.GetNetname()))
        else:
            obst.append((t.GetBoundingBox(), t.GetEffectiveShape(t.GetLayer()), t.GetLayer(), t.GetNetname()))
    vias = [t.GetPosition() for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]

    def free(P, V):
        circ = pcbnew.SHAPE_CIRCLE(V, MM(R_VIA))
        seg = pcbnew.SHAPE_SEGMENT(P, V, MM(W_T))
        x, y = mm(V.x) - OX, mm(V.y) - OY
        if not (1.0 < x < W - 1.0 and 1.0 < y < H - 1.0):
            return False
        for q in vias:
            if (q.x - V.x) ** 2 + (q.y - V.y) ** 2 < MM(0.9) ** 2:
                return False
        for bb, sh, L, net in near:
            if net == "GND":
                continue
            if sh.Collide(circ, MM(CLR + 0.02)):
                return False
            if L in (pcbnew.F_Cu, "via") and sh.Collide(seg, MM(CLR + 0.02)):
                return False
        return True

    added, failed = 0, []
    for fp in board.GetFootprints():
        c = fp.GetPosition()
        tht_gnd = [p for p in fp.Pads() if p.GetNetname() == "GND" and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
        for p in fp.Pads():
            if p.GetNetname() != "GND" or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            if f"{fp.GetReference()}-{p.GetNumber()}" in skip:
                continue
            bbp = p.GetBoundingBox()
            if any(bbp.Contains(v) for v in vias) or any(bbp.Intersects(q.GetBoundingBox()) for q in tht_gnd):
                continue   # exposed pad with its own vias
            P = p.GetPosition()
            box = pcbnew.BOX2I(P - pcbnew.VECTOR2I(MM(4), MM(4)), pcbnew.VECTOR2I(MM(8), MM(8)))
            near = [o for o in obst if o[0].Intersects(box)]
            dx, dy = P.x - c.x, P.y - c.y
            a0 = math.atan2(dy, dx) if (dx or dy) else -math.pi / 2
            half = max(mm(bbp.GetWidth()), mm(bbp.GetHeight())) / 2
            done = False
            for d in [half + 0.55 + 0.3 * k for k in range(8)]:
                for da in (0, 30, -30, 60, -60, 90, -90, 120, -120, 150, -150, 180):
                    a = a0 + math.radians(da)
                    V = pcbnew.VECTOR2I(int(P.x + MM(d) * math.cos(a)), int(P.y + MM(d) * math.sin(a)))
                    if free(P, V):
                        t = pcbnew.PCB_TRACK(board)
                        t.SetStart(P); t.SetEnd(V); t.SetWidth(MM(W_T)); t.SetLayer(pcbnew.F_Cu)
                        t.SetNet(board.FindNet("GND")); t.SetLocked(True); board.Add(t)
                        v = pcbnew.PCB_VIA(board)
                        v.SetPosition(V); v.SetWidth(MM(0.6)); v.SetDrill(MM(0.3))
                        v.SetNet(board.FindNet("GND")); v.SetLocked(True); board.Add(v)
                        vias.append(V)
                        obst.append((t.GetBoundingBox(), t.GetEffectiveShape(pcbnew.F_Cu), pcbnew.F_Cu, "GND"))
                        added += 1; done = True
                        break
                if done:
                    break
            if not done:
                failed.append(f"{fp.GetReference()}-{p.GetNumber()}")
    print("GND fan-out vias:", added, "left to the router:", failed)
    return failed


def strip_gnd(dsn, keep):
    """Leave fanned-out GND pads out of the autorouter's job: its pin list keeps only the pads with
    no room for a via, which the router connects to the nearest GND copper."""
    import re
    s = open(dsn, encoding="utf-8").read()
    s2, n = re.subn(r"\(net GND\s*\(pins[^)]*\)", "(net GND (pins " + " ".join(keep) + ")", s, count=1)
    if n != 1:
        raise SystemExit("GND net not found in DSN")
    open(dsn, "w", encoding="utf-8").write(s2)


def stitch(board, pitch=4.0):
    """GND stitching vias wherever both GND pours have copper, tying top and bottom ground together."""
    MM = pcbnew.FromMM
    zf = [z for z in board.Zones() if z.GetNetname() == "GND" and z.GetLayer() == pcbnew.F_Cu]
    zb = [z for z in board.Zones() if z.GetNetname() == "GND" and z.GetLayer() == pcbnew.B_Cu]
    vias = [t.GetPosition() for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    items = []
    holes = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.HasHole():
                holes.append(p.GetEffectiveHoleShape())          # any net: hole-to-hole spacing
            if p.GetNetname() != "GND":
                for L in (pcbnew.F_Cu, pcbnew.B_Cu):
                    if p.IsOnLayer(L):
                        items.append(p.GetEffectiveShape(L))
    for t in board.GetTracks():
        if t.GetNetname() != "GND":
            items.append(t.GetEffectiveShape(pcbnew.F_Cu if t.Type() == pcbnew.PCB_VIA_T else t.GetLayer()))

    def clear(V):
        c = pcbnew.SHAPE_CIRCLE(V, MM(0.3))
        h = pcbnew.SHAPE_CIRCLE(V, MM(0.15))
        return not any(sh.Collide(c, MM(0.35)) for sh in items) and not any(sh.Collide(h, MM(0.35)) for sh in holes)
    n = 0
    y = 2.0
    while y < H - 1.5:
        x = 2.0
        while x < W - 1.5:
            V = mm(x, y)
            ok = all(any(z.HitTestFilledArea(L, V, MM(0.75)) for z in zs) for zs, L in ((zf, pcbnew.F_Cu), (zb, pcbnew.B_Cu)))
            if ok and all((q.x - V.x) ** 2 + (q.y - V.y) ** 2 > MM(2.0) ** 2 for q in vias) and clear(V):
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(V); v.SetWidth(MM(0.6)); v.SetDrill(MM(0.3))
                v.SetNet(board.FindNet("GND")); v.SetLocked(True); board.Add(v)
                vias.append(V); n += 1
            x += pitch
        y += pitch
    print("GND stitching vias:", n)


def prune_isolated_vias(rounds=3):
    """Remove GND stitching vias that ended up joining only isolated islands (DRC reports them as
    unconnected via-to-via), then refill."""
    import json
    cli = "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
    rep = os.path.join(HERE, "work", "drc_prune.json")
    for _ in range(rounds):
        subprocess.run([cli, "pcb", "drc", "--format", "json", "-o", rep, PCB], capture_output=True)
        d = json.load(open(rep))
        pts = set()
        for u in d["unconnected_items"]:
            for it in u["items"]:
                if it["description"].startswith("Via [GND]"):
                    pts.add((round(it["pos"]["x"], 3), round(it["pos"]["y"], 3)))
        board = pcbnew.LoadBoard(PCB)
        gone = 0
        for t in list(board.GetTracks()):
            if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "GND":
                p = t.GetPosition()
                if (round(pcbnew.ToMM(p.x), 3), round(pcbnew.ToMM(p.y), 3)) in pts and not any(
                        o.GetNetname() == "GND" and o.Type() == pcbnew.PCB_TRACE_T and (o.GetStart() == p or o.GetEnd() == p)
                        for o in board.GetTracks()):
                    board.Delete(t); gone += 1
        if not gone:
            break
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(PCB, board)
        print("pruned isolated GND vias:", gone)


def zone(board, net, layer, pts, prio, clearance=0.3, thermal=True):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(board.FindNet(net))
    ol = z.Outline()
    ol.NewOutline()
    for x, y in pts:
        ol.Append(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))
    z.SetAssignedPriority(prio)
    z.SetLocalClearance(pcbnew.FromMM(clearance))
    z.SetMinThickness(pcbnew.FromMM(0.25))
    z.SetThermalReliefGap(pcbnew.FromMM(0.4))
    z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.6))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL if thermal else pcbnew.ZONE_CONNECTION_FULL)
    board.Add(z)
    return z


def box_around(board, refs_nets, m=2.0):
    xs, ys = [], []
    for ref, net in refs_nets:
        fp = board.FindFootprintByReference(ref)
        for p in fp.Pads():
            if p.GetNetname() == net:
                bb = p.GetBoundingBox()
                xs += [pcbnew.ToMM(bb.GetLeft()) - OX, pcbnew.ToMM(bb.GetRight()) - OX]
                ys += [pcbnew.ToMM(bb.GetTop()) - OY, pcbnew.ToMM(bb.GetBottom()) - OY]
    x0, x1, y0, y1 = min(xs) - m, max(xs) + m, min(ys) - m, max(ys) + m
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def inner_planes(board):
    """In1.Cu: GND over the whole board. In2.Cu: rail regions, each under the parts it feeds."""
    i = 0.4
    zone(board, "GND", pcbnew.In1_Cu, [(i, i), (W - i, i), (W - i, H - i), (i, H - i)], 0)
    # motor drivers, encoder connectors and the test-point field
    zone(board, "5V_LOGIC", pcbnew.In2_Cu, [(i, i), (90, i), (90, 50), (60, 50), (60, 36), (i, 36)], 1)
    # MCU, USB, CH340, ISP and the IO header row
    zone(board, "MCU_5V", pcbnew.In2_Cu, [(i, 36), (60, 36), (60, H - i), (i, H - i)], 1)
    # IMU, I2C, level shifters, LDO
    zone(board, "3V3", pcbnew.In2_Cu, [(60, 50), (90, 50), (90, H - i), (60, H - i)], 1)
    # battery input and the two bucks
    zone(board, "VBAT", pcbnew.In2_Cu, [(90, i), (W - i, i), (W - i, H - i), (90, H - i)], 1)
    # expansion and Qwiic headers in the bottom-right corner: a 5V_LOGIC island over the VBAT region
    zone(board, "5V_LOGIC", pcbnew.In2_Cu, [(90.0, 77.5), (117.0, 77.5), (117.0, H - i), (90.0, H - i)], 2)
    # J18 (3.3 V I2C/sensor header) sits over the MCU_5V region; an arm of the 3V3 plane reaches its 3V3 pins
    # (through-hole, so they join the plane directly) along the bottom edge, where no via fits between the
    # expansion lines and the board edge
    zone(board, "3V3", pcbnew.In2_Cu, [(47.0, 83.4), (49.8, 83.4), (49.8, 93.3), (61.0, 93.3), (61.0, H - i), (47.0, H - i)], 2)


def pours(board):
    inset = 0.4
    outline = [(inset, inset), (W - inset, inset), (W - inset, H - inset), (inset, H - inset)]
    zone(board, "GND", pcbnew.B_Cu, outline, 0)
    zone(board, "GND", pcbnew.F_Cu, outline, 0)
    zone(board, "VBAT_IN", pcbnew.F_Cu, box_around(board, [("J1", "VBAT_IN"), ("F1", "VBAT_IN")]), 5, thermal=False)
    # fuse to shunt, and shunt to the reverse-polarity FET: the shunt R57 splits the old VBAT_F pour
    zone(board, "VBAT_F", pcbnew.F_Cu, [(102.03, 5.11), (108.6, 5.11), (108.6, 12.8), (116.0, 12.8),
                                       (116.0, 15.2), (102.03, 15.2)], 4, thermal=False)
    zone(board, "VBAT_SH", pcbnew.F_Cu, [(104.0, 16.4), (116.0, 16.4), (116.0, 24.4), (104.0, 24.4)], 4, thermal=False)
    zone(board, "VBAT", pcbnew.F_Cu, box_around(board, [("Q1", "VBAT"), ("C1", "VBAT"), ("C2", "VBAT")], 1.5), 3, thermal=False)
    zone(board, "5V_JET", pcbnew.F_Cu, box_around(board, [("L1", "5V_JET"), ("J2", "5V_JET")], 1.5), 3, thermal=False)
    # rev B: VBAT copper along the motor-driver row (between the drivers and the trunk), so each
    # driver's supply is a pour rather than one narrow track
    zone(board, "VBAT", pcbnew.F_Cu, [(5.0, 23.0), (90.0, 23.0), (90.0, 35.2), (5.0, 35.2)], 2, thermal=False)
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())


def narrow_branches(board):
    """The router lays every 5V_JET track at the rail width (1.0 mm), including the branch west of the
    buck that only feeds test point TP6, which then crowds the VBAT vias by the input. That branch
    carries no load current: 0.5 mm."""
    n = 0
    for t in board.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T and t.GetNetname().endswith("5V_JET") \
                and max(pcbnew.ToMM(t.GetStart().x), pcbnew.ToMM(t.GetEnd().x)) - OX < 108.0:
            t.SetWidth(pcbnew.FromMM(0.5)); n += 1
    print("5V_JET test-point branch narrowed:", n, "tracks")


def main():
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    os.makedirs(os.path.dirname(DSN), exist_ok=True)
    board = pcbnew.LoadBoard(PCB)
    if stage in ("all", "pre"):
        for z in list(board.Zones()):
            board.Remove(z)
        thermal_vias(board)
        vbat_trunk(board)
        shunt_sense(board)
        u14_escapes(board)
        keep = gnd_fanout(board, tie_to_pad(board))
        open(os.path.join(HERE, "work", "gnd_keep.txt"), "w").write(" ".join(keep))
        inner_planes(board)
        pcbnew.SaveBoard(PCB, board)
        board = pcbnew.LoadBoard(PCB)
        if not pcbnew.ExportSpecctraDSN(board, DSN):
            raise SystemExit("DSN export failed")
        strip_gnd(DSN, keep)
        print("DSN written")
    if stage in ("all", "route"):
        # heap capped so the router cannot starve the machine; GND is left to the pours (strip_gnd)
        cmd = [JAVA, "-Xmx1500m", "-jar", FREEROUTING, "-de", DSN, "-do", SES, "-mp", os.environ.get("FR_PASSES", "30"), "-mt", "2", "--gui.enabled=false", "--router.optimizer.enabled=false",
               # Freerouting 2.6 tries 6 fallback strategies after stalling and saves only at the very end;
               # on this board only fanout-retry helped (10 -> 5 unrouted), so run just that one
               "--router.autorouter.fallback_strategies=" + os.environ.get("FR_FALLBACK", "fanout-retry")]
        print(" ".join(cmd))
        subprocess.run(cmd, check=True)
    if stage == "import":            # take the router's result so far, no pours yet
        board = pcbnew.LoadBoard(PCB)
        if not pcbnew.ImportSpecctraSES(board, SES):
            raise SystemExit("SES import failed")
        narrow_branches(board)
        pcbnew.SaveBoard(PCB, board)
        print("imported")
    if stage == "cont":              # export the partly routed board so the next router run continues from it
        board = pcbnew.LoadBoard(PCB)
        keep = [f"{fp.GetReference()}-{p.GetNumber()}" for fp in board.GetFootprints() for p in fp.Pads()
                if p.GetNetname() == "GND" and f"{fp.GetReference()}-{p.GetNumber()}" in open(os.path.join(HERE, "work", "gnd_keep.txt")).read().split()]
        if not pcbnew.ExportSpecctraDSN(board, DSN):
            raise SystemExit("DSN export failed")
        strip_gnd(DSN, keep)
        print("DSN written from the routed board")
    if stage in ("all", "post", "finish"):
        board = pcbnew.LoadBoard(PCB)
        if stage != "finish" and not pcbnew.ImportSpecctraSES(board, SES):
            raise SystemExit("SES import failed")
        pcbnew.SaveBoard(PCB, board)
        board = pcbnew.LoadBoard(PCB)          # fresh connectivity before filling the pours
        pours(board)
        pcbnew.SaveBoard(PCB, board)
        board = pcbnew.LoadBoard(PCB)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        stitch(board)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(PCB, board)
        prune_isolated_vias()
        print("routed board saved")


if __name__ == "__main__":
    main()
