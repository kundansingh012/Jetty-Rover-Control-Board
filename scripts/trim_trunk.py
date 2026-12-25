"""Trims the VBAT trunk (y 83.5 page mm) back to its leftmost connection and splits it at each
T-junction, so every branch ends on a track end. Run after route.py post and sync_nets.py."""
import pcbnew
import os
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "jetty-control-board.kicad_pcb")
b = pcbnew.LoadBoard(P)
mm, MM = pcbnew.ToMM, pcbnew.FromMM
vb = b.FindNet("VBAT").GetNetCode()
Y = MM(83.5)
trunk = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetCode() == vb
         and t.GetStart().y == Y and t.GetEnd().y == Y and mm(t.GetWidth()) > 2][0]
x0, x1 = sorted([trunk.GetStart().x, trunk.GetEnd().x])
taps = set()
for t in b.GetTracks():
    if t is trunk or t.GetNetCode() != vb:
        continue
    for p in ([t.GetPosition()] if t.Type() == pcbnew.PCB_VIA_T else [t.GetStart(), t.GetEnd()]):
        if abs(p.y - Y) <= trunk.GetWidth() // 2 and x0 < p.x < x1:
            taps.add(p.x)
for fp in b.GetFootprints():
    for pad in fp.Pads():
        p = pad.GetPosition()
        if pad.GetNetCode() == vb and pad.IsOnLayer(trunk.GetLayer()) and abs(p.y - Y) <= trunk.GetWidth() // 2 and x0 <= p.x <= x1:
            taps.add(p.x)
taps = sorted(taps)
print("taps at", [round(mm(x), 2) for x in taps])
pts = [taps[0]] + taps[1:] + [x1]
b.Remove(trunk)
for a, c in zip(pts, pts[1:]):
    if c - a < MM(0.01):
        continue
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(a, Y)); t.SetEnd(pcbnew.VECTOR2I(c, Y))
    t.SetWidth(trunk.GetWidth()); t.SetLayer(trunk.GetLayer()); t.SetNetCode(vb); t.SetLocked(True)
    b.Add(t)
print("trunk now", round(mm(pts[0]), 2), "to", round(mm(x1), 2), "in", len(pts) - 1, "pieces")
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(P)
