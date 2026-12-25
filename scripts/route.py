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
OX, OY, W, H = 50.0, 50.0, 150.0, 100.0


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
    track(board, "VBAT", [(8.0, y), (c1[0] - 3.0, y), c1], 2.5)
    q1 = pad_xy(board, "Q1", "VBAT")
    track(board, "VBAT", [q1, (q1[0], c1[1] - 3.0), c1], 2.0)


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


def pours(board):
    inset = 0.4
    outline = [(inset, inset), (W - inset, inset), (W - inset, H - inset), (inset, H - inset)]
    zone(board, "GND", pcbnew.B_Cu, outline, 0)
    zone(board, "GND", pcbnew.F_Cu, outline, 0)
    zone(board, "VBAT_IN", pcbnew.F_Cu, box_around(board, [("J1", "VBAT_IN"), ("F1", "VBAT_IN")]), 5, thermal=False)
    zone(board, "VBAT_F", pcbnew.F_Cu, box_around(board, [("F1", "VBAT_F"), ("Q1", "VBAT_F")], 1.5), 4, thermal=False)
    zone(board, "VBAT", pcbnew.F_Cu, box_around(board, [("Q1", "VBAT"), ("C1", "VBAT"), ("C2", "VBAT")], 1.5), 3, thermal=False)
    zone(board, "5V_JET", pcbnew.F_Cu, box_around(board, [("L1", "5V_JET"), ("J2", "5V_JET")], 1.5), 3, thermal=False)
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())


def main():
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    os.makedirs(os.path.dirname(DSN), exist_ok=True)
    board = pcbnew.LoadBoard(PCB)
    if stage in ("all", "pre"):
        for z in list(board.Zones()):
            board.Remove(z)
        thermal_vias(board)
        vbat_trunk(board)
        pcbnew.SaveBoard(PCB, board)
        board = pcbnew.LoadBoard(PCB)
        if not pcbnew.ExportSpecctraDSN(board, DSN):
            raise SystemExit("DSN export failed")
        print("DSN written")
    if stage in ("all", "route"):
        cmd = [JAVA, "-jar", FREEROUTING, "-de", DSN, "-do", SES, "-mp", "40", "--gui.enabled=false"]
        print(" ".join(cmd))
        subprocess.run(cmd, check=True)
    if stage in ("all", "post"):
        board = pcbnew.LoadBoard(PCB)
        if not pcbnew.ImportSpecctraSES(board, SES):
            raise SystemExit("SES import failed")
        pours(board)
        pcbnew.SaveBoard(PCB, board)
        print("routed board saved")


if __name__ == "__main__":
    main()
