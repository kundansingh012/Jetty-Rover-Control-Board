"""Single-connection maze router for the last few connections the autorouter leaves open.

For each open connection DRC reports (item A and item B of the same net), builds a 0.1 mm grid over a
window around them, marks every cell where a track (or a via) would come within the clearance of
another net's copper, and runs A* over both copper layers with a cost for each via. The path is
merged into straight segments and added as tracks and vias. Run before the pours:

    python maze.py            # route every open non-GND connection
"""
import heapq
import json
import math
import os
import subprocess

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "jetty-control-board.kicad_pcb")
CLI = "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
MM, TOMM = pcbnew.FromMM, pcbnew.ToMM
G = 0.1                       # grid, mm
CLR = 0.16                    # clearance used for new copper (board minimum 0.15)
VIA_D, VIA_H = 0.6, 0.3
VIA_COST = 12
LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)
RAIL = {"MCU_5V": 0.3, "3V3": 0.3, "5V_LOGIC": 0.3}
# the Power net class (setup_rules.py) needs 0.2 mm, so new copper keeps a little more from those nets
POWER = ("VBAT_IN", "VBAT_F", "5V_JET", "SW_JET", "SW_LOG")
CLR_POWER = 0.21


def clr_of(item):
    n = item.GetNetname().split("/")[-1]
    return CLR_POWER if n in POWER else CLR


def drc():
    rep = os.path.join(HERE, "work", "drc_maze.json")
    subprocess.run([CLI, "pcb", "drc", "--format", "json", "-o", rep, PCB], capture_output=True)
    return json.load(open(rep))


class Window:
    def __init__(self, board, net, x0, y0, x1, y1, w):
        self.b, self.net, self.w = board, net, w
        self.x0, self.y0 = round(x0 / G) * G, round(y0 / G) * G     # cells on the 0.1 mm board grid
        self.nx, self.ny = int((x1 - x0) / G) + 1, int((y1 - y0) / G) + 1
        n = self.nx * self.ny
        self.trk = {L: bytearray(n) for L in LAYERS}     # 1 = a track centre here would violate
        self.via = bytearray(n)                           # 1 = a via centre here would violate
        edge = board.GetBoardEdgesBoundingBox()
        ex0, ey0, ex1, ey1 = TOMM(edge.GetLeft()), TOMM(edge.GetTop()), TOMM(edge.GetRight()), TOMM(edge.GetBottom())
        for j in range(self.ny):
            for i in range(self.nx):
                x, y = self.xy(i, j)
                m = 0.5 + w / 2
                if x < ex0 + m or x > ex1 - m or y < ey0 + m or y > ey1 - m:
                    k = j * self.nx + i
                    for L in LAYERS:
                        self.trk[L][k] = 1
                    self.via[k] = 1
        self._rasterize()

    def xy(self, i, j):
        return self.x0 + i * G, self.y0 + j * G

    def ij(self, x, y):
        return int(round((x - self.x0) / G)), int(round((y - self.y0) / G))

    def _mark(self, shape, layers, for_track=True, for_via=True, clr=CLR):
        bb = shape.BBox(0)
        rv = VIA_D / 2 + clr
        rt = self.w / 2 + clr
        r = max(rv, rt)
        i0, j0 = self.ij(TOMM(bb.GetLeft()) - r, TOMM(bb.GetTop()) - r)
        i1, j1 = self.ij(TOMM(bb.GetRight()) + r, TOMM(bb.GetBottom()) + r)
        i0, j0 = max(i0, 0), max(j0, 0)
        i1, j1 = min(i1, self.nx - 1), min(j1, self.ny - 1)
        for j in range(j0, j1 + 1):
            for i in range(i0, i1 + 1):
                x, y = self.xy(i, j)
                p = pcbnew.VECTOR2I(MM(x), MM(y))
                k = j * self.nx + i
                if for_track:
                    for L in layers:
                        if not self.trk[L][k] and shape.Collide(p, MM(rt)):
                            self.trk[L][k] = 1
                if for_via and not self.via[k] and shape.Collide(p, MM(rv)):
                    self.via[k] = 1

    def _rasterize(self):
        win = pcbnew.BOX2I(pcbnew.VECTOR2I(MM(self.x0 - 1), MM(self.y0 - 1)),
                           pcbnew.VECTOR2L(MM(self.nx * G + 2), MM(self.ny * G + 2)))
        for fp in self.b.GetFootprints():
            if not fp.GetBoundingBox().Intersects(win):
                continue
            for p in fp.Pads():
                if p.GetNetname() == self.net and self.net:
                    continue
                if not p.GetBoundingBox().Intersects(win):
                    continue
                for L in LAYERS:
                    if p.IsOnLayer(L):
                        self._mark(p.GetEffectiveShape(L), [L], clr=clr_of(p))
                if p.HasHole():
                    self._mark(p.GetEffectiveHoleShape(), LAYERS)
        for t in self.b.GetTracks():
            if t.GetNetname() == self.net or not t.GetBoundingBox().Intersects(win):
                continue
            if t.Type() == pcbnew.PCB_VIA_T:
                self._mark(t.GetEffectiveShape(pcbnew.F_Cu), LAYERS, clr=clr_of(t))
            else:
                self._mark(t.GetEffectiveShape(t.GetLayer()), [t.GetLayer()], clr=clr_of(t))

    def route(self, starts, goals):
        """starts/goals: sets of (layer_index, i, j). A* with 8 moves and vias."""
        nx = self.nx
        gl = list(goals)

        def h(i, j):
            return min(math.hypot(i - gi, j - gj) for _, gi, gj in gl[:200])
        openq, came, cost = [], {}, {}
        for s in starts:
            cost[s] = 0
            heapq.heappush(openq, (h(s[1], s[2]), 0, s))
        moves = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.42), (1, -1, 1.42), (-1, 1, 1.42), (-1, -1, 1.42)]
        n_exp = 0
        while openq:
            _, c, cur = heapq.heappop(openq)
            if c > cost.get(cur, 1e18):
                continue
            if cur in goals:
                path = [cur]
                while path[-1] in came:
                    path.append(came[path[-1]])
                return path[::-1]
            n_exp += 1
            if n_exp > 3000000:
                return None
            li, i, j = cur
            L = LAYERS[li]
            nbrs = []
            for di, dj, mc in moves:
                a, b = i + di, j + dj
                if 0 <= a < nx and 0 <= b < self.ny and not self.trk[L][b * nx + a]:
                    if di and dj and (self.trk[L][j * nx + a] or self.trk[L][b * nx + i]):
                        continue          # no corner cutting
                    nbrs.append(((li, a, b), mc))
            if not self.via[j * nx + i] and not self.trk[LAYERS[1 - li]][j * nx + i]:
                nbrs.append(((1 - li, i, j), VIA_COST))
            for nxt, mc in nbrs:
                nc = c + mc
                if nc < cost.get(nxt, 1e18):
                    cost[nxt] = nc
                    came[nxt] = cur
                    heapq.heappush(openq, (nc + h(nxt[1], nxt[2]), nc, nxt))
        return None


def item_cells(win, board, desc, pos, net):
    """Grid cells (layer_index, i, j) that lie on DRC item `desc` at `pos` (mm, page coords)."""
    x, y = pos
    best, bd = None, 1e9
    P = pcbnew.VECTOR2I(MM(x), MM(y))
    for t in board.GetTracks():
        if t.GetNetname() != net:
            continue
        d = t.GetEffectiveShape(pcbnew.F_Cu if t.Type() == pcbnew.PCB_VIA_T else t.GetLayer())
        if d.Collide(P, MM(0.02)):
            best = t
            break
    if best is None:
        for fp in board.GetFootprints():
            for p in fp.Pads():
                if p.GetNetname() == net and p.GetEffectiveShape(pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu).Collide(P, MM(0.02)):
                    best = p
    if best is None:
        return set(), None
    cells = set()
    if isinstance(best, pcbnew.PAD) or best.Type() == pcbnew.PCB_PAD_T:
        layers = [li for li, L in enumerate(LAYERS) if best.IsOnLayer(L)]
        sh = {li: best.GetEffectiveShape(LAYERS[li]) for li in layers}
    elif best.Type() == pcbnew.PCB_VIA_T:
        layers = [0, 1]
        sh = {0: best.GetEffectiveShape(pcbnew.F_Cu), 1: best.GetEffectiveShape(pcbnew.F_Cu)}
    else:
        layers = [LAYERS.index(best.GetLayer())]
        sh = {layers[0]: pcbnew.SHAPE_SEGMENT(best.GetStart(), best.GetEnd(), 1)}   # centreline only
    bb = best.GetBoundingBox()
    i0, j0 = win.ij(TOMM(bb.GetLeft()), TOMM(bb.GetTop()))
    i1, j1 = win.ij(TOMM(bb.GetRight()), TOMM(bb.GetBottom()))
    for li in layers:
        for j in range(max(j0 - 1, 0), min(j1 + 1, win.ny - 1) + 1):
            for i in range(max(i0 - 1, 0), min(i1 + 1, win.nx - 1) + 1):
                qx, qy = win.xy(i, j)
                q = pcbnew.VECTOR2I(MM(qx), MM(qy))
                tol = MM(0.06) if isinstance(sh[li], pcbnew.SHAPE_SEGMENT) else -MM(0.05)
                if sh[li].Collide(q, max(tol, 0)):
                    cells.add((li, i, j))
    return cells, best


def net_items(board, net):
    items = [t for t in board.GetTracks() if t.GetNetname() == net]
    for fp in board.GetFootprints():
        items += [p for p in fp.Pads() if p.GetNetname() == net]
    return items


def layers_of(it):
    if it.Type() == pcbnew.PCB_VIA_T:
        return [0, 1]
    if it.Type() == pcbnew.PCB_PAD_T:
        return [li for li, L in enumerate(LAYERS) if it.IsOnLayer(L)]
    return [LAYERS.index(it.GetLayer())] if it.GetLayer() in LAYERS else []


def shape_of(it, li):
    if it.Type() == pcbnew.PCB_VIA_T:
        return it.GetEffectiveShape(pcbnew.F_Cu)
    return it.GetEffectiveShape(LAYERS[li])


def islands(board, net):
    """Copper islands of a net (union-find on touching items)."""
    items = net_items(board, net)
    par = list(range(len(items)))

    def f(i):
        while par[i] != i:
            par[i] = par[par[i]]; i = par[i]
        return i
    boxes = [it.GetBoundingBox() for it in items]
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if not boxes[i].Intersects(boxes[j]):
                continue
            for li in set(layers_of(items[i])) & set(layers_of(items[j])):
                if shape_of(items[i], li).Collide(shape_of(items[j], li), 0):
                    par[f(i)] = f(j)
                    break
    groups = {}
    for i, it in enumerate(items):
        groups.setdefault(f(i), []).append(it)
    return list(groups.values())


def island_at(isl, pos):
    P = pcbnew.VECTOR2I(MM(pos[0]), MM(pos[1]))
    for g in isl:
        for it in g:
            for li in layers_of(it):
                if shape_of(it, li).Collide(P, MM(0.03)):
                    return g
    return None


def cells_of(win, items):
    cells = set()
    for it in items:
        bb = it.GetBoundingBox()
        i0, j0 = win.ij(TOMM(bb.GetLeft()), TOMM(bb.GetTop()))
        i1, j1 = win.ij(TOMM(bb.GetRight()), TOMM(bb.GetBottom()))
        if i1 < 0 or j1 < 0 or i0 >= win.nx or j0 >= win.ny:
            continue
        for li in layers_of(it):
            if it.Type() == pcbnew.PCB_TRACE_T:
                sh, tol = pcbnew.SHAPE_SEGMENT(it.GetStart(), it.GetEnd(), 1), MM(0.06)   # centreline
            else:
                sh, tol = shape_of(it, li), 0
            for j in range(max(j0 - 1, 0), min(j1 + 1, win.ny - 1) + 1):
                for i in range(max(i0 - 1, 0), min(i1 + 1, win.nx - 1) + 1):
                    qx, qy = win.xy(i, j)
                    if sh.Collide(pcbnew.VECTOR2I(MM(qx), MM(qy)), tol):
                        cells.add((li, i, j))
    return cells


def lay_path(board, win, net, path, w):
    """Turn a cell path into merged segments and vias."""
    n = board.FindNet(net)
    added = 0
    seg_start = path[0]
    prev_dir = None
    for k in range(1, len(path)):
        a, b = path[k - 1], path[k]
        if a[0] != b[0]:                       # via
            if seg_start != a:
                added += _seg(board, win, n, seg_start, a, w)
            v = pcbnew.PCB_VIA(board)
            x, y = win.xy(a[1], a[2])
            v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_H)); v.SetNet(n)
            board.Add(v); added += 1
            seg_start, prev_dir = b, None
            continue
        d = (b[1] - a[1], b[2] - a[2])
        if prev_dir is not None and d != prev_dir:
            added += _seg(board, win, n, seg_start, a, w)
            seg_start = a
        prev_dir = d
    if seg_start != path[-1]:
        added += _seg(board, win, n, seg_start, path[-1], w)
    return added


def _seg(board, win, n, a, b, w):
    t = pcbnew.PCB_TRACK(board)
    xa, ya = win.xy(a[1], a[2]); xb, yb = win.xy(b[1], b[2])
    t.SetStart(pcbnew.VECTOR2I(MM(xa), MM(ya))); t.SetEnd(pcbnew.VECTOR2I(MM(xb), MM(yb)))
    t.SetWidth(MM(w)); t.SetLayer(LAYERS[a[0]]); t.SetNet(n)
    board.Add(t)
    return 1


def gnd_escape(board, ref, num, via_d=0.55, via_h=0.25):
    """Shortest track from a GND pad to a spot where a via fits; the via lands on the In1.Cu GND plane."""
    global VIA_D
    fp = board.FindFootprintByReference(ref)
    p = next(q for q in fp.Pads() if q.GetNumber() == num)
    c = p.GetPosition(); x, y = TOMM(c.x), TOMM(c.y)
    old = VIA_D
    VIA_D = via_d
    try:
        win = Window(board, "GND", x - 3, y - 3, x + 3, y + 3, 0.2)
    finally:
        VIA_D = old
    li0 = 0 if p.IsOnLayer(pcbnew.F_Cu) else 1
    S = {cell for cell in cells_of(win, [p]) if cell[0] == li0}
    for li, i, j in S:
        win.trk[LAYERS[li]][j * win.nx + i] = 0
    from collections import deque
    q, came = deque(S), {s: None for s in S}
    L = LAYERS[li0]
    while q:
        cur = q.popleft()
        _, i, j = cur
        if cur not in S and not win.via[j * win.nx + i]:
            path = [cur]
            while came[path[-1]] is not None:
                path.append(came[path[-1]])
            path = path[::-1]
            n = board.FindNet("GND")
            lay_path(board, win, "GND", path, 0.2)
            v = pcbnew.PCB_VIA(board)
            vx, vy = win.xy(i, j)
            v.SetPosition(pcbnew.VECTOR2I(MM(vx), MM(vy))); v.SetWidth(MM(via_d)); v.SetDrill(MM(via_h)); v.SetNet(n)
            board.Add(v)
            return True
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            a, b = i + di, j + dj
            nxt = (li0, a, b)
            if 0 <= a < win.nx and 0 <= b < win.ny and nxt not in came and not win.trk[L][b * win.nx + a]:
                came[nxt] = cur
                q.append(nxt)
    return False


def main(skip_gnd=True):
    d = drc()
    opens = [u for u in d["unconnected_items"] if not (skip_gnd and "[GND]" in u["items"][0]["description"])]
    opens.sort(key=lambda u: u["items"][0]["description"].split("[")[1].split("]")[0] in RAIL)   # signals first
    print(len(opens), "open connections to route")
    board = pcbnew.LoadBoard(PCB)
    done = 0
    for u in opens:
        a, b = u["items"]
        net = a["description"].split("[")[1].split("]")[0]
        w = RAIL.get(net, 0.2)
        pa, pb = (a["pos"]["x"], a["pos"]["y"]), (b["pos"]["x"], b["pos"]["y"])
        ok = False
        # a rail connection that finds no path at rail width is tried again at signal width: the last
        # few are short stubs to low-current pins (a level shifter's VCCB, a decoupling capacitor)
        tries = [(w, m) for m in (4.0, 8.0, 14.0)] + ([(0.2, m) for m in (4.0, 8.0)] if w > 0.2 else [])
        for w, margin in tries:
            if ok:
                break
            x0, x1 = min(pa[0], pb[0]) - margin, max(pa[0], pb[0]) + margin
            y0, y1 = min(pa[1], pb[1]) - margin, max(pa[1], pb[1]) + margin
            win = Window(board, net, x0, y0, x1, y1, w)
            isl = islands(board, net)
            ia, ib = island_at(isl, pa), island_at(isl, pb)
            if ia is None or ib is None or ia is ib:
                print("  ", net, "islands not found or already joined")
                ok = True
                break
            S, T = cells_of(win, ia), cells_of(win, ib)
            # the start and goal copper itself is own-net, so its cells are free on its layers
            for li, i, j in S | T:
                win.trk[LAYERS[li]][j * win.nx + i] = 0
            if not S or not T:
                print("  ", net, "could not locate items")
                break
            path = win.route(S, T)
            if path:
                n = lay_path(board, win, net, path, w)
                print(f"   {net}: routed, {n} items (window margin {margin} mm)")
                ok = True
                done += 1
                break
        if not ok:
            print(f"   {net}: no path")
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    d = drc()
    errs = [v for v in d["violations"] if v["severity"] == "error"]
    rest = [u for u in d["unconnected_items"] if "[GND]" not in u["items"][0]["description"]]
    print(f"routed {done}; now {len(rest)} non-GND open, {len(errs)} errors")
    for e in errs:
        print("  ERR", e["type"], [i["description"][:55] for i in e["items"]], [(round(i["pos"]["x"] - 50, 2), round(i["pos"]["y"] - 50, 2)) for i in e["items"]])
    for u in rest:
        print("  open", [i["description"][:55] for i in u["items"]])


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "gnd":
        board = pcbnew.LoadBoard(PCB)
        for spec in sys.argv[2:]:
            ref, num = spec.split("-")
            print(spec, "via to GND plane" if gnd_escape(board, ref, num) else "NO ROOM")
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(PCB, board)
    else:
        main()
