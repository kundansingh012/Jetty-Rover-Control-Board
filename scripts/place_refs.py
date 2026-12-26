"""Places each reference designator on the silkscreen where it overlaps no pad, via, other text,
silkscreen line or board edge: tries spots around the part at 0 and 90 degrees and keeps the first
clear one. A reference with no clear spot moves to the fabrication layer (it stays on the assembly
drawing). Test-point references are tried first, so they win the space: they are needed to test.
Run with KiCad's Python from scripts/ after routing."""
import pcbnew

import os
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "jetty-control-board.kicad_pcb")
b = pcbnew.LoadBoard(P)
MM, mm = pcbnew.FromMM, pcbnew.ToMM
GAP = MM(0.15)
edge = b.GetBoardEdgesBoundingBox()
edge_in = pcbnew.BOX2I(edge.GetPosition() + pcbnew.VECTOR2I(MM(0.6), MM(0.6)), edge.GetSize() - pcbnew.VECTOR2I(MM(1.2), MM(1.2)))


def grow(bb, d):
    g = pcbnew.BOX2I(bb.GetPosition(), bb.GetSize()); g.Inflate(d); return g


def side_layer(fp, front):
    return pcbnew.F_SilkS if front else pcbnew.B_SilkS


blockers = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}
for fp in b.GetFootprints():
    for pad in fp.Pads():
        bb = grow(pad.GetBoundingBox(), GAP)
        if pad.IsOnLayer(pcbnew.F_Cu): blockers[pcbnew.F_SilkS].append(bb)
        if pad.IsOnLayer(pcbnew.B_Cu): blockers[pcbnew.B_SilkS].append(bb)
    for g in fp.GraphicalItems():
        if g.GetLayer() in blockers and not isinstance(g, pcbnew.PCB_TEXT):
            blockers[g.GetLayer()].append(grow(g.GetBoundingBox(), GAP))
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        bb = grow(t.GetBoundingBox(), GAP)
        blockers[pcbnew.F_SilkS].append(bb); blockers[pcbnew.B_SilkS].append(bb)
for d in b.GetDrawings():
    if d.GetLayer() in blockers:
        blockers[d.GetLayer()].append(grow(d.GetBoundingBox(), GAP))

fps = sorted(b.GetFootprints(), key=lambda f: (not f.GetReference().startswith("TP"), f.GetReference()))
moved = fab = 0
for fp in fps:
    ref = fp.Reference()
    if not ref.IsVisible() or fp.GetReference().startswith("H"):
        continue
    front = not fp.IsFlipped()
    lay = side_layer(fp, front)
    if ref.GetLayer() not in (pcbnew.F_SilkS, pcbnew.B_SilkS):
        ref.SetLayer(lay)
    ref.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8))); ref.SetTextThickness(MM(0.12))
    body = fp.GetBoundingBox(False)  # without text
    c = body.GetCenter()
    hw, hh = body.GetWidth() // 2, body.GetHeight() // 2
    off = MM(0.7)
    spots = [(0, -hh - off, 0), (0, hh + off, 0), (-hw - off - MM(1.2), 0, 0), (hw + off + MM(1.2), 0, 0),
             (-hw - off, 0, 90), (hw + off, 0, 90), (0, 0, 0)]
    spots += [(dx, dy + s, r) for dx, dy, r in spots[:2] for s in (MM(-0.9), MM(0.9))]
    placed = False
    for dx, dy, rot in spots:
        ref.SetTextAngle(pcbnew.EDA_ANGLE(rot, pcbnew.DEGREES_T))
        ref.SetPosition(pcbnew.VECTOR2I(c.x + dx, c.y + dy))
        bb = ref.GetBoundingBox()
        if not edge_in.Contains(bb):
            continue
        if any(bb.Intersects(o) for o in blockers[lay]):
            continue
        blockers[lay].append(grow(bb, MM(0.1)))
        placed = True; moved += 1
        break
    if not placed:
        ref.SetLayer(pcbnew.F_Fab if front else pcbnew.B_Fab)
        ref.SetTextAngle(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T)); ref.SetPosition(c)
        fab += 1
print("references placed on silk:", moved, "moved to fab layer:", fab)

# mounting holes need no reference on the silk; front text never mirrored
for fp in b.GetFootprints():
    if fp.GetReference().startswith("H"):
        fp.Reference().SetVisible(False)
    if not fp.IsFlipped() and fp.Reference().IsMirrored():
        fp.Reference().SetMirrored(False)
# board-level labels: nudge each to the nearest clear spot (spiral search, 0.5 mm steps)
own = []
for d in b.GetDrawings():
    if isinstance(d, pcbnew.PCB_TEXT) and d.GetLayer() == pcbnew.F_SilkS:
        g = d.GetParentGroup()
        if g is not None and g.GetName() == "review_silk":
            continue                     # block names and IMU axis marks are placed by silk.py
        start = d.GetPosition()
        others = [o for o in blockers[pcbnew.F_SilkS]]
        for fp in b.GetFootprints():
            if fp.Reference().GetLayer() == pcbnew.F_SilkS and fp.Reference().IsVisible():
                others.append(grow(fp.Reference().GetBoundingBox(), MM(0.1)))
        others = [o for o in others if not o.Contains(d.GetBoundingBox())] + own
        found = False
        for r in range(0, 30):
            for k in range(max(1, 8 * r)):
                import math
                a = 2 * math.pi * k / max(1, 8 * r)
                d.SetPosition(pcbnew.VECTOR2I(start.x + int(MM(0.5) * r * math.cos(a)), start.y + int(MM(0.5) * r * math.sin(a))))
                bb = d.GetBoundingBox()
                if edge_in.Contains(bb) and not any(bb.Intersects(o) for o in others):
                    found = True; break
            if found: break
        if not found: d.SetPosition(start)
        own.append(grow(d.GetBoundingBox(), MM(0.1)))
        print("label", d.GetText(), "moved", round(mm((d.GetPosition() - start).EuclideanNorm()), 1), "mm" if found else "(no clear spot)")
b.Save(P)
