"""Add parallel vias where the buck converters' switch-node current changes layer.

Also the eight motor outputs (3 A at a stall, about 1 A driving): one extra via per crossing, and
0.6/0.3 vias widened where there is room. The SW_JET (TPS54560B, up to 5 A) and SW_LOG (LMR33630A, up to 3 A) paths each crossed between
F.Cu and B.Cu through single 0.8/0.4 mm vias. A 0.4 mm via carries roughly 1.5-2 A before it heats
noticeably, while the full load current flows through these. At each such via this script adds up to
EXTRA more vias, 1.0 mm apart along the tracks leaving it, plus a short track on the other layer so
each new via joins both layers. A spot is used only if the via (and any new track) keeps the board's
clearance to every other-net pad, track, via and hole. Idempotent: an existing via at a spot counts.
Run after l1_swap.py, before sync_nets.py. KiCad's python, from scripts/.
"""
import math
import os
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "jetty-control-board.kicad_pcb")
MOTOR = tuple(f"/Motors/M{m}_OUT{k}" for m in "ABCD" for k in (1, 2))
NETS = ("/Power/SW_JET", "/Power/SW_LOG") + MOTOR
EXTRA_FOR = {n: 3 for n in NETS[:2]}      # switch nodes: 4 in parallel
EXTRA_FOR.update({n: 1 for n in MOTOR})   # motor outputs (3 A stall, 1 A typical): 2 in parallel
EXTRA = 3
TW_FOR = {n: (0.45 if n in MOTOR else 1.0) for n in NETS}   # stub width = the net's track width
PITCH = 1.0               # mm between via centres along the track
VIA_D, VIA_DRILL, TW = 0.8, 0.4, 1.0
CLEAR = 0.20              # mm: the power net class clearance (board minimum is 0.15)
O = 50.0
MM = pcbnew.FromMM

board = pcbnew.LoadBoard(PCB)


def mm(v):
    return pcbnew.ToMM(v) - O


def P(x, y):
    return pcbnew.VECTOR2I(MM(x + O), MM(y + O))


# ---- make room at the two SW pins for a wider via: nudge two thin B.Cu signal tracks ----
# U1_RT: its diagonal moves 0.3 mm up-left, parallel to itself, away from the SW_JET via at (104.60, 41.39).
# U2_BOOT: its jog moves 0.1 mm left, away from the SW_LOG via at (105.00, 67.54).
MOVES = {
    "/Power/U1_RT": {(105.766, 39.019): (105.466, 39.019), (103.426, 41.359): (103.126, 41.359)},
    "/Power/U2_BOOT": {(105.115, 66.202): (105.015, 66.202), (104.145, 67.172): (104.045, 67.172),
                       (104.145, 68.71): (104.045, 68.61)},
}

def _at(v, pt):
    return abs(mm(v.x) - pt[0]) < 0.01 and abs(mm(v.y) - pt[1]) < 0.01


for t in board.GetTracks():
    moves = MOVES.get(t.GetNetname())
    if not moves or t.Type() == pcbnew.PCB_VIA_T or t.GetLayer() != pcbnew.B_Cu:
        continue
    s0, e0 = t.GetStart(), t.GetEnd()
    for old, new in moves.items():
        if _at(s0, old):
            t.SetStart(P(*new))
        if _at(e0, old):
            t.SetEnd(P(*new))

# ---- snapshot of all copper as plain numbers (SWIG objects are not re-read after edits) ----
tracks, vias, pads = [], [], []
for t in board.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        vias.append((mm(t.GetPosition().x), mm(t.GetPosition().y), pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) / 2,
                     t.GetNetname(), pcbnew.ToMM(t.GetDrill())))
    else:
        tracks.append((mm(t.GetStart().x), mm(t.GetStart().y), mm(t.GetEnd().x), mm(t.GetEnd().y),
                       pcbnew.ToMM(t.GetWidth()) / 2, t.GetLayer(), t.GetNetname()))
for fp in board.GetFootprints():
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        layers = [l for l in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu) if p.IsOnLayer(l)]
        pads.append((mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()),
                     p.GetNetname(), layers, p.HasHole()))


def seg_dist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L))
    return math.hypot(px - x1 - t * dx, py - y1 - t * dy)


def seg_seg(a, b):
    (x1, y1, x2, y2), (x3, y3, x4, y4) = a, b
    return min(seg_dist(x1, y1, x3, y3, x4, y4), seg_dist(x2, y2, x3, y3, x4, y4),
               seg_dist(x3, y3, x1, y1, x2, y2), seg_dist(x4, y4, x1, y1, x2, y2))


def box_seg(box, s):
    x0, y0, x1, y1 = box
    # distance from a segment to an axis-aligned box (0 if they touch)
    if any(x0 <= x <= x1 and y0 <= y <= y1 for x, y in ((s[0], s[1]), (s[2], s[3]))):
        return 0.0
    edges = [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]
    return min(seg_seg(s, e) for e in edges)


def clear_via(x, y, net):
    r = VIA_D / 2
    for tx1, ty1, tx2, ty2, hw, lay, n in tracks:          # a via is on every layer
        if n != net and seg_dist(x, y, tx1, ty1, tx2, ty2) < r + hw + CLEAR:
            return False
    for vx, vy, vr, n, _ in vias:
        d = math.hypot(x - vx, y - vy)
        if d < r + vr + (CLEAR if n != net else 0.15):       # same net: keep drill spacing
            return False
    for x0, y0, x1, y1, n, layers, hole in pads:          # no via in any pad, whatever its net
        if box_seg((x0, y0, x1, y1), (x, y, x, y)) < r + (CLEAR if n != net else 0.1):
            return False
    return True


def clear_track(s, layer, net):
    TW = TW_FOR[net]
    for tx1, ty1, tx2, ty2, hw, lay, n in tracks:
        if lay == layer and n != net and seg_seg(s, (tx1, ty1, tx2, ty2)) < TW / 2 + hw + CLEAR:
            return False
    for vx, vy, vr, n, _ in vias:
        if n != net and seg_dist(vx, vy, *s) < TW / 2 + vr + CLEAR:
            return False
    for x0, y0, x1, y1, n, layers, hole in pads:
        if (layer in layers or hole) and n != net and box_seg((x0, y0, x1, y1), s) < TW / 2 + CLEAR:
            return False
    return True


def other(layer):
    return pcbnew.B_Cu if layer == pcbnew.F_Cu else pcbnew.F_Cu


# group same-net vias that sit within 1.45 mm of each other: one group = one layer crossing
sites = [v for v in vias if v[3] in NETS]
groups = []
for v in sites:
    hit = [g for g in groups if any(w[3] == v[3] and math.hypot(w[0] - v[0], w[1] - v[1]) < 1.45 for w in g)]
    merged = [v] + [w for g in hit for w in g]
    groups = [g for g in groups if g not in hit] + [merged]

added_v = added_t = 0
report = []
for g in groups:
    vx, vy, vr, net, drill = g[-1] if len(g) > 1 else g[0]
    if len(g) > 1:                       # stitch around the member placed first on the board
        vx, vy, vr, net, drill = min(g, key=lambda w: sites.index(w))
    # tracks of this net that end at this via, walked away from it
    legs = []
    for tx1, ty1, tx2, ty2, hw, lay, n in tracks:
        if n != net or lay not in (pcbnew.F_Cu, pcbnew.B_Cu):
            continue
        if math.hypot(tx1 - vx, ty1 - vy) < 0.02:
            legs.append((lay, tx2 - tx1, ty2 - ty1))
        elif math.hypot(tx2 - vx, ty2 - vy) < 0.02:
            legs.append((lay, tx1 - tx2, ty1 - ty2))
    have = len(g) - 1
    need = EXTRA_FOR[net] - have
    got = []
    for lay, dx, dy in sorted(legs, key=lambda l: -math.hypot(l[1], l[2])):
        L = math.hypot(dx, dy)
        k = 1
        while need > 0 and k * PITCH <= max(L, EXTRA * PITCH):
            x, y = vx + dx / L * k * PITCH, vy + dy / L * k * PITCH
            stub = (vx, vy, x, y)
            on_leg = k * PITCH <= L                        # beyond the leg's end, extend that layer too
            ok = clear_via(x, y, net) and clear_track(stub, other(lay), net) and (on_leg or clear_track(stub, lay, net))
            if not ok:
                break                                      # keep vias in a contiguous row
            v = pcbnew.PCB_VIA(board); v.SetPosition(P(x, y)); v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_DRILL))
            v.SetNet(board.FindNet(net)); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); board.Add(v)
            vias.append((x, y, VIA_D / 2, net, VIA_DRILL)); added_v += 1
            for l in ([other(lay)] if on_leg else [other(lay), lay]):
                t = pcbnew.PCB_TRACK(board); t.SetLayer(l); t.SetWidth(MM(TW_FOR[net])); t.SetNet(board.FindNet(net))
                t.SetStart(P(vx, vy)); t.SetEnd(P(x, y)); board.Add(t)
                tracks.append((vx, vy, x, y, TW_FOR[net] / 2, l, net)); added_t += 1
            got.append((round(x, 2), round(y, 2)))
            need -= 1
            k += 1
    # still short: a ring around the via, each new via bridged by short tracks on both layers
    for radius in (1.0, 1.4):
        for ang in range(0, 360, 30):
            if need <= 0:
                break
            x, y = vx + radius * math.cos(math.radians(ang)), vy + radius * math.sin(math.radians(ang))
            stub = (vx, vy, x, y)
            if not (clear_via(x, y, net) and clear_track(stub, pcbnew.F_Cu, net) and clear_track(stub, pcbnew.B_Cu, net)):
                continue
            v = pcbnew.PCB_VIA(board); v.SetPosition(P(x, y)); v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_DRILL))
            v.SetNet(board.FindNet(net)); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); board.Add(v)
            vias.append((x, y, VIA_D / 2, net, VIA_DRILL)); added_v += 1
            for l in (pcbnew.F_Cu, pcbnew.B_Cu):
                t = pcbnew.PCB_TRACK(board); t.SetLayer(l); t.SetWidth(MM(TW_FOR[net])); t.SetNet(board.FindNet(net))
                t.SetStart(P(vx, vy)); t.SetEnd(P(x, y)); board.Add(t)
                tracks.append((vx, vy, x, y, TW_FOR[net] / 2, l, net)); added_t += 1
            got.append((round(x, 2), round(y, 2)))
            need -= 1
    report.append(f"  {net.split('/')[-1]:7s} via ({vx:.2f}, {vy:.2f}): {have} already, added {len(got)} -> {1 + have + len(got)} in parallel")

# where no second via fits (the crossings right at the U1 and U2 SW pins), widen the single via
# instead: 1.1/0.7 mm has 1.75 x the plated wall of 0.8/0.4, at the same 0.2 mm ring
BIG_D, BIG_DRILL = 1.1, 0.7


def big_for(net):
    return (0.8, 0.4) if net in MOTOR else (BIG_D, BIG_DRILL)


def fits_big(x, y, net):
    r = big_for(net)[0] / 2
    for tx1, ty1, tx2, ty2, hw, lay, n in tracks:
        if n != net and seg_dist(x, y, tx1, ty1, tx2, ty2) < r + hw + CLEAR:
            return False
    for ox, oy, orr, n, _ in vias:
        if n != net and math.hypot(x - ox, y - oy) < r + orr + CLEAR:
            return False
    for x0, y0, x1, y1, n, layers, hole in pads:
        if n != net and box_seg((x0, y0, x1, y1), (x, y, x, y)) < r + CLEAR:
            return False
    return True


singles = [g[0] for g in groups if len(g) == 1 and not
           any(n == g[0][3] and 0.01 < math.hypot(x - g[0][0], y - g[0][1]) < 1.45 for x, y, _, n, _ in vias)]
for t in board.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() in NETS:
        x, y = mm(t.GetPosition().x), mm(t.GetPosition().y)
        if any(abs(x - sx) < 0.01 and abs(y - sy) < 0.01 for sx, sy, *_ in singles) and \
                pcbnew.ToMM(t.GetDrill()) < big_for(t.GetNetname())[1] - 0.01 and fits_big(x, y, t.GetNetname()):
            d, dr = big_for(t.GetNetname())
            t.SetWidth(MM(d)); t.SetDrill(MM(dr))
            report.append(f"  {t.GetNetname().split('/')[-1]:7s} via ({x:.2f}, {y:.2f}): widened to {d}/{dr} mm")

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
board.Save(PCB)
print("\n".join(report))
print(f"added {added_v} vias, {added_t} tracks")
