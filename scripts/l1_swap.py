"""Swap L1 (Jetson 5 V buck inductor) from Bourns SRR1260-6R8Y to SRP1265A-6R8M.

SRR1260-6R8Y is not stocked at JLCPCB; SRP1265A-6R8M (LCSC C2041326) is, and is better
(Isat 18 A vs 7.8 A, 9.5 vs about 13 mOhm). Its land pattern is 1.6 mm wider, which in the old
orientation would land on a GND via and the U1_FB trace, so L1 is turned 90 degrees about the
same centre:
  pad 1 (SW_JET) on top at (118.0, 40.45), reached from the existing SW_JET B.Cu track end at
  (110.998, 46.0) by a short B.Cu run and a new via beside the pad;
  pad 2 (5V_JET) below at (118.0, 51.55), sitting on the existing 1 mm 5V_JET track at y 51.409.
Removed: the old F.Cu stubs to the two old pads, the two GND vias the new pads cover, and the
SW_JET via at (110.998, 46.0), which after that only joins B.Cu tracks.
Idempotent: run it on the board after j1_polarity.py. Run with KiCad's python from scripts/.
"""
import os
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "jetty-control-board.kicad_pcb")
LIB = os.path.join(HERE, "..", "lib", "rover.pretty")
O = 50.0                                     # board origin offset
MM = pcbnew.FromMM


def P(x, y):
    return pcbnew.VECTOR2I(MM(x + O), MM(y + O))


def near(a, x, y, tol=0.02):
    return abs(pcbnew.ToMM(a.x) - O - x) < tol and abs(pcbnew.ToMM(a.y) - O - y) < tol


board = pcbnew.LoadBoard(PCB)
nets = board.GetNetsByName()
SW, V5, GND = (nets[n] for n in ("/Power/SW_JET", "/Power/5V_JET", "GND"))

def mm(v):
    return pcbnew.ToMM(v) - O


SNAP = []                                    # every track and via, read once before any edit
for t in board.GetTracks():
    SNAP.append((t, t.Type() == pcbnew.PCB_VIA_T, t.GetLayer(), t.GetNetname(),
                 mm(t.GetStart().x), mm(t.GetStart().y), mm(t.GetEnd().x), mm(t.GetEnd().y)))

# 1. new footprint in place of the old one
old = board.FindFootprintByReference("L1")
new = pcbnew.FootprintLoad(LIB, "L_Bourns_SRP1265A")
new.SetFPID(pcbnew.LIB_ID("rover", "L_Bourns_SRP1265A"))
new.SetReference("L1")
new.SetValue("6.8uH 11.5A")
new.SetPath(old.GetPath())
new.SetSheetname(old.GetSheetname())
new.SetSheetfile(old.GetSheetfile())
new.SetField("Datasheet", "")              # as in the schematic symbol
new.SetField("Description", "")
new.SetField("MPN", "SRP1265A-6R8M")
for name in ("Datasheet", "Description", "MPN"):   # fields stay hidden, as on the old footprint
    new.GetField(name).SetVisible(False)
new.SetPosition(P(118.0, 46.0))
board.Remove(old)
board.Add(new)
for ang in (90.0, 270.0):                    # whichever puts pad 1 on top
    new.SetOrientationDegrees(ang)
    pads = {p.GetNumber(): p for p in new.Pads()}
    if pcbnew.ToMM(pads["1"].GetPosition().y) - O < 46.0:
        break
pads["1"].SetNet(SW)
pads["2"].SetNet(V5)
p1, p2 = (pcbnew.ToMM(pads[n].GetPosition().y) - O for n in ("1", "2"))
assert abs(p1 - 40.45) < 0.01 and abs(p2 - 51.55) < 0.01, (p1, p2)

# 2. remove what the new pads make wrong (decided from the snapshot taken before any edit:
#    re-reading the board after Remove() trips the SWIG wrapper)
def at(x0, y0, x, y, tol=0.02):
    return abs(x - x0) < tol and abs(y - y0) < tol


gone = 0
for obj, via, layer, net, sx, sy, ex, ey in SNAP:
    if via:
        # the two vias under the new pads (KiCad may already have given them the pad's net),
        # and the old SW_JET via that now only joins B.Cu tracks
        kill = at(118.0, 42.0, sx, sy) or at(118.0, 50.0, sx, sy) or (at(110.998, 46.0, sx, sy) and net == "/Power/SW_JET")
    elif net == "/Power/SW_JET" and layer == pcbnew.F_Cu:
        kill = at(113.15, 46.0, sx, sy) or at(113.15, 46.0, ex, ey)
    elif net == "/Power/5V_JET" and layer == pcbnew.F_Cu:
        kill = {(round(sx, 3), round(sy, 3)), (round(ex, 3), round(ey, 3))} == {(122.85, 46.0), (122.85, 51.409)}
    else:
        kill = False
    if kill:
        board.Remove(obj); gone += 1


# 3. SW_JET: B.Cu track end (110.998, 46.0) -> B.Cu -> new via (114.4, 40.45) -> F.Cu -> pad 1
def have_track(layer, a, b):
    want = {(round(a[0], 3), round(a[1], 3)), (round(b[0], 3), round(b[1], 3))}
    return any(not via and lay == layer and {(round(sx, 3), round(sy, 3)), (round(ex, 3), round(ey, 3))} == want
               for _, via, lay, _, sx, sy, ex, ey in SNAP)


def track(layer, a, b):
    t = pcbnew.PCB_TRACK(board); t.SetLayer(layer); t.SetWidth(MM(1.0)); t.SetNet(SW)
    t.SetStart(P(*a)); t.SetEnd(P(*b)); board.Add(t)


added = 0
path = [(110.998, 46.0), (112.4, 44.598), (112.4, 41.5), (113.45, 40.45), (114.4, 40.45)]
for a, b in zip(path, path[1:]):
    if not have_track(pcbnew.B_Cu, a, b):
        track(pcbnew.B_Cu, a, b); added += 1
if not any(via and at(114.4, 40.45, sx, sy) for _, via, _, _, sx, sy, _, _ in SNAP):
    v = pcbnew.PCB_VIA(board); v.SetPosition(P(114.4, 40.45)); v.SetWidth(MM(0.8)); v.SetDrill(MM(0.4))
    v.SetNet(SW); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); board.Add(v); added += 1
if not have_track(pcbnew.F_Cu, (114.4, 40.45), (118.0, 40.45)):
    track(pcbnew.F_Cu, (114.4, 40.45), (118.0, 40.45)); added += 1

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
board.Save(PCB)
print(f"L1 -> SRP1265A-6R8M at {new.GetOrientationDegrees():g} deg; removed {gone} items, added {added}")
