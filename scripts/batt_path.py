"""Widen the battery current path from the XT60 (J1) through the fuse (F1) to the shunt (R57).

J1 sits to the right of the fuse holder but the holder's input pins are on its left, so the battery
current has to pass the fuse's output pins. As routed, that leg was a single 1 mm B.Cu track (about
5 A comfortable in 2 oz) and the fuse-output pour to R57 was pinched to 1 mm by the input pour. The
board's worst case is 15 A (the fuse rating). This script:
  - VBAT_IN: a strip along the top edge, y 0.4-6.4 mm, from the fuse input to J1, on F.Cu and B.Cu,
    plus the block round the fuse input pins. J1 and F1 are through-hole, so both layers join there.
  - VBAT_F: one pour from the fuse output pins, under J1, to R57 (x 102.4-115.6, y 6.7-16.2).
  - Moves the TP2 test lead (VBAT_F to the test point, no current) off F.Cu onto In2 where it
    crossed the strip, and removes four GND stitching vias that sat in the strip.
Coordinates are board mm (origin offset 50). Idempotent. Run after via_stitch.py.
"""
import os
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "jetty-control-board.kicad_pcb")
O = 50.0
MM = pcbnew.FromMM
board = pcbnew.LoadBoard(PCB)


def mm(v):
    return pcbnew.ToMM(v) - O


def P(x, y):
    return pcbnew.VECTOR2I(MM(x + O), MM(y + O))


VBAT_IN_SHAPE = [(91.6, 0.4), (116.6, 0.4), (116.6, 6.4), (102.2, 6.4), (102.2, 13.0), (91.6, 13.0)]
VBAT_F_SHAPE = [(102.4, 6.7), (115.6, 6.7), (115.6, 16.2), (102.4, 16.2)]


def set_outline(z, pts):
    o = z.Outline()
    o.RemoveAllContours()
    o.NewOutline()
    for x, y in pts:
        o.Append(P(x, y))


zones = {(z.GetNetname(), z.GetLayer()): z for z in board.Zones()}
zin = zones[("/Power/VBAT_IN", pcbnew.F_Cu)]
set_outline(zin, VBAT_IN_SHAPE)
set_outline(zones[("/Power/VBAT_F", pcbnew.F_Cu)], VBAT_F_SHAPE)
if ("/Power/VBAT_IN", pcbnew.B_Cu) not in zones:
    zb = pcbnew.ZONE(zin)                    # same settings as the F.Cu pour
    zb.SetLayer(pcbnew.B_Cu)
    zb.SetZoneName("VBAT_IN_B")
    board.Add(zb)
else:
    zb = zones[("/Power/VBAT_IN", pcbnew.B_Cu)]
set_outline(zb, VBAT_IN_SHAPE)
zb.SetAssignedPriority(zin.GetAssignedPriority())

# TP2 lead: F1 pin 2 -> (97.91, 0.99) -> (10.06, 0.99) via; on In2 instead of F.Cu, 0.5 mm wide
moved = removed = 0
for t in list(board.GetTracks()):
    if t.Type() == pcbnew.PCB_VIA_T:
        x, y = mm(t.GetPosition().x), mm(t.GetPosition().y)
        if t.GetNetname() == "GND" and abs(y - 2.0) < 0.01 and any(abs(x - v) < 0.01 for v in (102.0, 106.0, 110.0, 114.0)):
            board.Remove(t); removed += 1
        continue
    if t.GetNetname() != "/Power/VBAT_F":
        continue
    ends = {(round(mm(t.GetStart().x), 2), round(mm(t.GetStart().y), 2)), (round(mm(t.GetEnd().x), 2), round(mm(t.GetEnd().y), 2))}
    if ends in ({(104.92, 8.0), (97.91, 0.99)}, {(97.91, 0.99), (10.06, 0.99)}) and t.GetLayer() != pcbnew.In2_Cu:
        t.SetLayer(pcbnew.In2_Cu); t.SetWidth(MM(0.5)); moved += 1

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
board.Save(PCB)
print(f"battery path pours set; TP2 lead segments moved to In2: {moved}; GND vias removed: {removed}")
