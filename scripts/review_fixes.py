"""Hand repairs to the rev B route (2026-12-26 design review). Run order at the end of routing:

    python fix_route.py
    python review_fixes.py
    python maze.py            # joins anything a repair left open (normally nothing)
    python fix_route.py       # GND pads; then sync_nets.py, trim_trunk.py, place_refs.py as usual

The reviewed board (new connectors, INA226, expansion headers) was routed from scratch. The autorouter and
maze.py left a few spots that the generic scripts cannot fix:

1. U4 (motor driver A): a VBAT branch wrapped around pins 9-10 to reach pin 11, so pin 10 (MA_OUT2) had
   no way out. The wrap is replaced by the short VBAT path the earlier rev B board used (C24 to pin 11);
   pin 10 gets its own escape via, which also joins J3 to TP20 in place of the autorouter's run left of
   U4. The charge-pump lines are redrawn around it: MA_CPH keeps its two vias (the first moved 0.15 mm),
   MA_VCP drops through a via and runs on the bottom layer to a via beside C26. A thin
   5V_LOGIC stitch under C24-C27 goes (5V_LOGIC reaches U4 through the In2 plane).
2. U1 (Jetson 5 V buck): a thin VBAT stitch squeezed between the switch node and the feedback divider. It
   is removed; maze.py (now keeping 0.21 mm from Power nets) finds another path.
3. SER2_TX ran along the bottom board edge inside the 0.4 mm edge clearance. It keeps the autorouter's path
   but the edge run moves up to y 94.31 with a 0.51/0.25 mm via, between EXP_A14 and the edge clearance.
   A 3V3 run from J18 pin 7 to a plane via in that strip is removed; J18's 3V3 pins join an arm of the
   In2 3V3 plane instead (route.py inner_planes, added here if the board predates it).
4. EXP_D49 left U8 pin 35 through a 0.12 mm neck (below the 0.15 mm minimum); it now leaves straight down
   the pad at 0.25 mm.
5. U13 (IMU interrupt level shifter) pin 2, GND, was boxed in on the top layer and had no via room below
   the bottom-layer lines under the chip; it gets a short track under the body to a via above them.
6. Fabrication review against JLCPCB's 2 oz rules: the level shifters' 0.5 mm pitch pads narrow to 0.30 mm (TI's DCU0008A land pattern, kept as
   rover:VSSOP-8_2.3x2mm_P0.5mm_TI_DCU in lib/rover.pretty), and two GND fan-out vias that route.py had drilled
   inside the USB-C shell slots are removed (route.py now treats every hole as an obstacle).
"""
import os

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "jetty-control-board.kicad_pcb")
OX = OY = 50.0
MMV = pcbnew.FromMM


def P(x, y):
    return pcbnew.VECTOR2I(MMV(x + OX), MMV(y + OY))


def rel(v):
    return round(pcbnew.ToMM(v.x) - OX, 2), round(pcbnew.ToMM(v.y) - OY, 2)


def short(t):
    return t.GetNetname().split("/")[-1]


def inside(pt, box):
    x0, y0, x1, y1 = box
    return x0 <= pt[0] <= x1 and y0 <= pt[1] <= y1


def same(a, b, tol=0.02):
    return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol


def track(board, net, pts, w, layer=pcbnew.F_Cu):
    n = board.FindNet(net)
    for a, b in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(P(*a)); t.SetEnd(P(*b)); t.SetWidth(MMV(w)); t.SetLayer(layer); t.SetNet(n); t.SetLocked(True)
        board.Add(t)


def via(board, net, x, y, d, drill):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(P(x, y)); v.SetWidth(MMV(d)); v.SetDrill(MMV(drill)); v.SetNet(board.FindNet(net)); v.SetLocked(True)
    board.Add(v)


def main():
    board = pcbnew.LoadBoard(PCB)
    netname = {short(t): t.GetNetname() for t in board.GetTracks()}
    dead = {}

    # 1. U4 VBAT wrap and the MA_VCP line in the way
    wrap = [((9.81, 24.81), (9.81, 17.51)), ((9.81, 17.51), (11.44, 15.87)), ((11.44, 15.87), (12.06, 15.87)),
            ((12.06, 15.87), (13.13, 16.94)), ((13.13, 16.94), (13.13, 17.58)), ((13.13, 17.58), (13.53, 17.98)),
            ((13.53, 17.98), (14.34, 17.98)), ((14.34, 17.98), (14.34, 17.98)), ((14.34, 17.98), (14.39, 18.03)),
            ((11.2, 26.2), (9.81, 24.81))]
    vcp = [((10.32, 19.34), (10.32, 23.95)), ((10.32, 23.95), (11.75, 25.38)), ((10.32, 19.34), (11.28, 18.37)), ((11.28, 18.37), (12.47, 18.37)), ((12.47, 18.37), (12.62, 18.53)),
           ((12.62, 18.53), (14.24, 18.53)), ((14.24, 18.53), (14.39, 18.67))]
    # the autorouter's MA_OUT2 run left of U4 blocks the MA_VCP via; the new escape via joins J3 and TP20 instead
    out2_old = [((12.29, 15.01), (11.04, 16.26)), ((11.04, 16.26), (11.04, 16.87)), ((11.04, 16.87), (12.08, 17.91)),
                ((12.08, 17.91), (12.78, 17.91)), ((12.78, 17.91), (14.79, 19.92))]
    # MA_CPH jumps MA_CPL with two vias; its first via moves 0.15 mm left and its top-layer run 0.18 mm down
    # so the MA_VCP via fits between it and the VBAT feed
    cph_old = [((14.39, 19.33), (14.21, 19.15)), ((14.21, 19.15), (13.0, 19.15)), ((13.0, 19.15), (13.0, 20.5)),
               ((13.0, 20.5), (12.98, 20.52))]
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T and short(t) == "MA_CPH" and same(rel(t.GetPosition()), (13.0, 19.15)):
            dead[t.m_Uuid.AsString()] = t
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T or t.IsLocked():
            continue
        s, e, n = rel(t.GetStart()), rel(t.GetEnd()), short(t)
        segs = {"VBAT": wrap, "MA_VCP": vcp, "MA_OUT2": out2_old, "MA_CPH": cph_old}.get(n, [])
        if any((same(s, a) and same(e, b)) or (same(s, b) and same(e, a)) for a, b in segs):
            dead[t.m_Uuid.AsString()] = t

    # 2. thin VBAT stitch past the U1 switch node / feedback divider
    # 3. SER2_TX along the bottom edge
    for t in board.GetTracks():
        if t.IsLocked():
            continue
        n = short(t)
        s, e = rel(t.GetStart()), rel(t.GetEnd())
        if n == "VBAT":
            w = pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) if t.Type() == pcbnew.PCB_VIA_T else pcbnew.ToMM(t.GetWidth())
            thin = t.Type() == pcbnew.PCB_VIA_T and abs(w - 0.6) < 0.01 or t.Type() != pcbnew.PCB_VIA_T and w < 0.25
            if thin and (inside(s, (89, 39.0, 99, 65)) or inside(e, (89, 39.0, 99, 65))):
                dead[t.m_Uuid.AsString()] = t
        elif n == "SER2_TX":
            if t.Type() == pcbnew.PCB_VIA_T:
                if s[1] > 94.3:
                    t.SetPosition(P(s[0], 94.31)); t.SetWidth(MMV(0.51)); t.Cast().SetDrill(MMV(0.25))
            elif t.GetLayer() == pcbnew.F_Cu and (s[1] > 94.3 or e[1] > 94.3):
                dead[t.m_Uuid.AsString()] = t
            elif s[1] > 94.3:
                t.SetStart(P(s[0], 94.31))
            elif e[1] > 94.3:
                t.SetEnd(P(e[0], 94.31))
        elif n == "3V3" and (same(s, (60.26, 93.98)) or same(e, (60.26, 93.98)) or
                             (same(s, (50.16, 93.98)) and same(e, (48.4, 92.22)))):
            dead[t.m_Uuid.AsString()] = t       # J18-7 to a plane via along the bottom strip; maze.py re-joins J18-7
        elif n == "5V_LOGIC" and t.Type() != pcbnew.PCB_VIA_T and t.GetLayer() == pcbnew.B_Cu \
                and inside(s, (10.9, 21.4, 13.2, 27.0)) and inside(e, (10.9, 21.4, 13.2, 27.0)):
            dead[t.m_Uuid.AsString()] = t
        elif n == "EXP_D49" and t.Type() != pcbnew.PCB_VIA_T and t.GetLayer() == pcbnew.F_Cu \
                and inside(s, (38.3, 75.6, 38.6, 76.8)) and inside(e, (38.3, 75.6, 38.6, 76.8)):
            dead[t.m_Uuid.AsString()] = t
    for t in dead.values():
        board.Delete(t)
    print(len(dead), "items removed")

    # new U4 copper: VBAT C24 -> pin 11, MA_OUT2 pin 10 -> escape via -> existing B.Cu run to J3
    vb, out2 = netname.get("VBAT", "VBAT"), netname.get("MA_OUT2", "MA_OUT2")
    track(board, vb, [(14.39, 18.03), (12.85, 18.03), (11.75, 19.12)], 0.45)
    track(board, out2, [(14.39, 17.38), (13.53, 17.38), (13.0, 16.85), (13.0, 16.2)], 0.45)
    via(board, out2, 13.0, 16.2, 0.8, 0.4)
    track(board, out2, [(12.29, 15.01), (12.29, 15.49), (13.0, 16.2), (14.79, 17.99), (14.79, 19.92)], 0.45, pcbnew.B_Cu)

    cph, vcp_n = netname.get("MA_CPH", "MA_CPH"), netname.get("MA_VCP", "MA_VCP")
    track(board, cph, [(14.39, 19.33), (12.85, 19.33)], 0.25)
    via(board, cph, 12.85, 19.33, 0.6, 0.3)
    track(board, cph, [(12.85, 19.33), (12.85, 20.39), (12.98, 20.52)], 0.25, pcbnew.B_Cu)
    # MA_VCP: pin 12 -> via -> bottom layer down the left of U4 -> via onto its old top-layer run to C26
    track(board, vcp_n, [(14.39, 18.67), (13.3, 18.67), (13.3, 18.72)], 0.25)
    via(board, vcp_n, 13.3, 18.72, 0.6, 0.3)
    track(board, vcp_n, [(13.3, 18.72), (13.85, 19.27), (13.85, 22.8), (11.72, 24.93), (11.3, 24.93)], 0.25, pcbnew.B_Cu)
    via(board, vcp_n, 11.3, 24.93, 0.6, 0.3)
    track(board, vcp_n, [(11.3, 24.93), (11.75, 25.38)], 0.25)

    # SER2_TX: the autorouter's path, with the bottom-edge run moved 0.24 mm further in
    tx = netname.get("SER2_TX", "SER2_TX")
    track(board, tx, [(46.68, 94.31), (104.26, 94.31), (109.98, 88.6)], 0.25)

    # J18's 3V3 pins lose their bottom-strip run: the In2 3V3 arm (route.py inner_planes) reaches them instead
    import route
    if not any(z.GetLayer() == pcbnew.In2_Cu and short(z) == "3V3" and z.GetAssignedPriority() == 2 for z in board.Zones()):
        route.zone(board, netname.get("3V3", "3V3"), pcbnew.In2_Cu,
                   [(47.0, 83.4), (49.8, 83.4), (49.8, 93.3), (61.0, 93.3), (61.0, route.H - 0.4), (47.0, route.H - 0.4)], 2)

    # U13 pin 2 (GND): under the body to a via clear of the bottom-layer lines
    gnd = netname.get("GND", "GND")
    track(board, gnd, [(73.6, 76.75), (74.3, 76.75), (74.55, 76.5), (74.55, 75.35)], 0.2)
    via(board, gnd, 74.55, 75.35, 0.6, 0.3)

    # EXP_D49 straight down U8 pin 35 to its via
    track(board, netname.get("EXP_D49", "EXP_D49"), [(38.5, 75.66), (38.5, 76.66), (38.59, 76.75)], 0.25)

    # 2 oz fabrication rules (JLCPCB multilayer, 2 oz outer copper): pads need 0.20 mm between them to keep a solder-mask dam. The 0.5 mm pitch level shifters' pads narrow from 0.35 to 0.30 mm (0.15 -> 0.20 mm gap).
    # (the USB-C shell slots keep their 0.20 mm ring: growing them hits USB_DM and MCU_5V beside the shell)
    for ref in ("U12", "U13", "U14"):
        for p in board.FindFootprintByReference(ref).Pads():
            sz = p.GetSize(pcbnew.F_Cu)
            if min(sz.x, sz.y) > MMV(0.31):
                p.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(sz.x, MMV(0.30)) if sz.x > sz.y else pcbnew.VECTOR2I(MMV(0.30), sz.y))
        # the board footprint now matches the project library copy (lib/rover.pretty), so DRC sees no mismatch
        board.FindFootprintByReference(ref).SetFPID(pcbnew.LIB_ID("rover", "VSSOP-8_2.3x2mm_P0.5mm_TI_DCU"))
    # a GND fan-out via (route.py) that landed inside a GND through-hole pad (the USB-C shell slots): the
    # track already ends in the pad's copper, so the via only adds a second drill inside the slot
    n = 0
    for t in list(board.GetTracks()):
        if t.Type() != pcbnew.PCB_VIA_T:
            continue
        hole = pcbnew.SHAPE_CIRCLE(t.GetPosition(), t.Cast().GetDrillValue() // 2)
        for fp in board.GetFootprints():
            if any(p.HasHole() and p.GetEffectiveHoleShape().Collide(hole, MMV(0.25)) for p in fp.Pads()):
                board.Delete(t); n += 1
                break
    print(n, "vias drilled into through-hole pads removed")
    # Q1 part swap (design review, power path): 4.3 mOhm IPD90P04P4L-04 in the same DPAK footprint
    q1 = board.FindFootprintByReference("Q1"); q1.SetValue("IPD90P04P4L-04")
    for f in q1.GetFields():
        if f.GetName() == "MPN":
            f.SetText("IPD90P04P4L-04")
    # IMODE resistors 20k -> 0R (design review, motor drivers): fixed off-time current chopping, which
    # recovers by itself and works at 100 % PWM duty (cycle-by-cycle stays braked until the next input edge)
    import re as _re
    for fp in board.GetFootprints():
        if fp.GetReference().startswith("R") and any(_re.fullmatch(r".*M[A-D]_IMODE", p.GetNetname()) for p in fp.Pads()):
            fp.SetValue("0R")

    # necked tracks below the board minimum
    n = 0
    for t in board.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T and t.GetWidth() < MMV(0.15):
            t.SetWidth(MMV(0.15)); n += 1
    print(n, "necked tracks widened to 0.15 mm")
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    print("saved")


if __name__ == "__main__":
    main()
