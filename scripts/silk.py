"""Silkscreen block outlines, block names and the IMU axis marks (rev B design review, items 5 and 6).

Each functional block gets a 0.15 mm outline and a plain name, so anyone holding the board can see what
each area does. Outlines break wherever they would cross a pad, hole or another silkscreen item (the
board house clips silkscreen off pads anyway). Names go at the first clear spot inside their block.

IMU axes, from the BMI088 data sheet (BST-BMI088-DS000-19, Figure 6 pin-out top view, Figure 12 and
Table 15): looking at the top of the package with its long side horizontal and pin 1 top left, +X points
towards the pin 1-7 edge, +Y towards the pin 16 edge, +Z out of the top. U11 sits that way round on the
board, so +X points to the motor connector edge, +Y to the USB edge, +Z up out of the board. Accelerometer
and gyroscope share the axes.

Run after trim_trunk.py and before place_refs.py (references then move clear of these marks). Re-running
replaces the previous marks (they are kept in the group "review_silk").
"""
import os

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "jetty-control-board.kicad_pcb")
OX = OY = 50.0
MM, TOMM = pcbnew.FromMM, pcbnew.ToMM
LINE_W = 0.15
GAP = 0.25                     # silkscreen kept this far from pads and other silkscreen
GROUP = "review_silk"

BLOCKS = [
    ("MOTOR DRIVERS", [(7.6, 1.2), (89.6, 1.2), (89.6, 27.4), (7.6, 27.4)]),
    ("POWER IN", [(90.0, 3.0), (129.4, 3.0), (129.4, 36.6), (90.0, 36.6)]),
    ("TEST POINTS", [(7.6, 35.6), (86.6, 35.6), (86.6, 43.4), (67.6, 43.4), (67.6, 52.4), (7.6, 52.4)]),
    ("JETSON 5V BUCK", [(90.0, 37.4), (129.4, 37.4), (129.4, 67.3), (118.8, 67.3), (118.8, 57.6), (90.0, 57.6)]),
    ("LOGIC 5V BUCK", [(90.0, 63.6), (118.4, 63.6), (118.4, 67.7), (129.4, 67.7), (129.4, 76.6), (90.0, 76.6)]),
    ("USB-SERIAL", [(0.8, 55.4), (26.0, 55.4), (26.0, 83.0), (12.9, 83.0), (12.9, 73.8), (0.8, 73.8)]),
    ("MCU ATmega2560", [(26.6, 53.4), (54.6, 53.4), (54.6, 60.0), (58.4, 60.0), (58.4, 82.6), (26.6, 82.6)]),
    ("IMU", [(59.0, 61.2), (66.8, 61.2), (66.8, 73.6), (59.0, 73.6)]),
    ("LEVEL SHIFT", [(61.2, 55.4), (86.8, 55.4), (86.8, 78.9), (67.6, 78.9), (67.6, 60.0), (61.2, 60.0)]),
    ("3V3", [(72.6, 79.4), (88.6, 79.4), (88.6, 91.2), (72.6, 91.2)]),
    ("5V IO", [(8.0, 83.2), (46.5, 83.2), (46.5, 92.9), (8.0, 92.9)]),
    ("EXPANSION", [(88.9, 76.9), (116.0, 76.9), (116.0, 90.8), (88.9, 90.8)]),
]

# IMU axis mark below U11: origin, arrow length
AX0, AXL = (63.0, 72.0), 2.6


def P(x, y):
    return pcbnew.VECTOR2I(MM(x + OX), MM(y + OY))


def box(x0, y0, x1, y1, grow=0.0):
    b = pcbnew.BOX2I(P(x0 - grow, y0 - grow), pcbnew.VECTOR2L(MM(x1 - x0 + 2 * grow), MM(y1 - y0 + 2 * grow)))
    return b


def grown(bb, d):
    g = pcbnew.BOX2I(bb.GetPosition(), bb.GetSize()); g.Inflate(MM(d)); return g


class Blockers:
    """Spatial hash of things silkscreen must stay clear of."""
    CELL = 2.0

    def __init__(self):
        self.cells = {}

    def _keys(self, bb):
        x0, y0 = int((TOMM(bb.GetLeft()) - OX) // self.CELL), int((TOMM(bb.GetTop()) - OY) // self.CELL)
        x1, y1 = int((TOMM(bb.GetRight()) - OX) // self.CELL), int((TOMM(bb.GetBottom()) - OY) // self.CELL)
        return [(i, j) for i in range(x0, x1 + 1) for j in range(y0, y1 + 1)]

    def add(self, bb, shape=None):
        item = (bb, shape)
        for k in self._keys(bb):
            self.cells.setdefault(k, []).append(item)

    def hit(self, rect):
        """rect: BOX2I. True if it touches a blocker (shapes are tested on their outline)."""
        for k in self._keys(rect):
            for bb, shape in self.cells.get(k, ()):
                if not bb.Intersects(rect):
                    continue
                if shape is None or shape.HitTest(rect, False, MM(GAP)):
                    return True
        return False


def collect(board):
    blk = Blockers()
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.IsOnLayer(pcbnew.F_Cu) or pad.HasHole():
                blk.add(grown(pad.GetBoundingBox(), GAP))
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS:
                if isinstance(g, pcbnew.PCB_TEXT):
                    blk.add(grown(g.GetBoundingBox(), GAP))
                else:
                    blk.add(grown(g.GetBoundingBox(), GAP), g)
        for t in (fp.Reference(), fp.Value()):
            if t.IsVisible() and t.GetLayer() == pcbnew.F_SilkS and not fp.GetReference().startswith("TP"):
                pass                     # references are re-placed by place_refs.py afterwards
    for d in board.GetDrawings():
        if d.GetLayer() == pcbnew.F_SilkS:
            blk.add(grown(d.GetBoundingBox(), GAP), None if isinstance(d, pcbnew.PCB_TEXT) else d)
    return blk


def segment(board, group, a, b, w=LINE_W):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(P(*a)); s.SetEnd(P(*b))
    s.SetWidth(MM(w)); s.SetLayer(pcbnew.F_SilkS)
    board.Add(s); group.AddItem(s)
    return s


def text(board, group, s, x, y, size, just=pcbnew.GR_TEXT_H_ALIGN_LEFT):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s); t.SetLayer(pcbnew.F_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); t.SetTextThickness(MM(max(0.15, size * 0.15)))
    t.SetHorizJustify(just); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_TOP)
    t.SetPosition(P(x, y))
    board.Add(t); group.AddItem(t)
    return t


def broken_line(board, group, blk, a, b, step=0.1):
    """Draw a-b as the runs that stay clear of blockers."""
    (x0, y0), (x1, y1) = a, b
    n = max(1, int(round(((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5 / step)))
    half = LINE_W / 2
    clear = []
    for k in range(n + 1):
        x, y = x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n
        clear.append(not blk.hit(box(x - half, y - half, x + half, y + half)))
    runs, start = [], None
    for k, c in enumerate(clear + [False]):
        if c and start is None:
            start = k
        elif not c and start is not None:
            if k - 1 - start >= 5:              # skip slivers under 0.5 mm
                runs.append((start, k - 1))
            start = None
    drawn = []
    for s, e in runs:
        pa = (x0 + (x1 - x0) * s / n, y0 + (y1 - y0) * s / n)
        pb = (x0 + (x1 - x0) * e / n, y0 + (y1 - y0) * e / n)
        drawn.append(segment(board, group, pa, pb))
    return drawn


def inside(poly, x, y):
    c = False
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            c = not c
    return c


def bodies(board):
    """Courtyard boxes: a block label under a part body would be hidden once it is assembled."""
    out = []
    for fp in board.GetFootprints():
        c = fp.GetCourtyard(pcbnew.F_CrtYd)
        if c.OutlineCount():
            out.append(c.BBox())
    return out


def place_label(board, group, blk, name, poly, under=()):
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    for size in (1.0, 0.8):
        t = text(board, group, name, 0, 0, size)
        bb = t.GetBoundingBox()
        w, h = TOMM(bb.GetWidth()), TOMM(bb.GetHeight())
        y = min(ys) + 0.5
        while y + h < max(ys) - 0.3:
            x = min(xs) + 0.5
            while x + w < max(xs) - 0.3:
                if all(inside(poly, cx, cy) for cx, cy in ((x, y), (x + w, y), (x, y + h), (x + w, y + h))):
                    t.SetPosition(P(x, y))
                    r = grown(t.GetBoundingBox(), 0.05)
                    if not blk.hit(r) and not any(c.Intersects(r) for c in under):
                        blk.add(grown(t.GetBoundingBox(), GAP))
                        return t, size
                x += 0.25
            y += 0.25
        group.RemoveItem(t); board.Delete(t)
    # no room inside (a block full of headers): just below the outline instead
    for size in (1.0, 0.8):
        t = text(board, group, name, min(xs) + 0.5, max(ys) + 0.2, size)
        x = min(xs) + 0.5
        while x < max(xs) - 2:
            t.SetPosition(P(x, max(ys) + 0.2))
            r = grown(t.GetBoundingBox(), 0.05)
            if not blk.hit(r) and not any(c.Intersects(r) for c in under) and TOMM(t.GetBoundingBox().GetBottom()) - OY < 94.5:
                blk.add(grown(t.GetBoundingBox(), GAP))
                return t, size
            x += 0.25
        group.RemoveItem(t); board.Delete(t)
    return None, None


def imu_axes(board, group, blk):
    x0, y0 = AX0
    head = 0.5
    # +X towards the top edge (smaller y on the board), +Y towards the left (smaller x)
    for (tx, ty), (hx1, hy1), (hx2, hy2) in [
            ((x0, y0 - AXL), (x0 - head * 0.6, y0 - AXL + head), (x0 + head * 0.6, y0 - AXL + head)),
            ((x0 - AXL, y0), (x0 - AXL + head, y0 - head * 0.6), (x0 - AXL + head, y0 + head * 0.6))]:
        segment(board, group, (x0, y0), (tx, ty))
        segment(board, group, (tx, ty), (hx1, hy1))
        segment(board, group, (tx, ty), (hx2, hy2))
    c = pcbnew.PCB_SHAPE(board)                      # +Z out of the board: circle with a dot
    c.SetShape(pcbnew.SHAPE_T_CIRCLE); c.SetCenter(P(x0, y0)); c.SetEnd(P(x0 + 0.45, y0))
    c.SetWidth(MM(LINE_W)); c.SetLayer(pcbnew.F_SilkS); board.Add(c); group.AddItem(c)
    d = pcbnew.PCB_SHAPE(board)
    d.SetShape(pcbnew.SHAPE_T_CIRCLE); d.SetCenter(P(x0, y0)); d.SetEnd(P(x0 + 0.08, y0))
    d.SetWidth(MM(0.16)); d.SetFilled(True); d.SetLayer(pcbnew.F_SilkS); board.Add(d); group.AddItem(d)
    text(board, group, "X", x0 + 0.4, y0 - AXL - 0.2, 0.8)
    text(board, group, "Y", x0 - AXL - 0.1, y0 + 0.45, 0.8)
    text(board, group, "Z", x0 + 0.6, y0 + 0.3, 0.8)
    for it in group.GetItems():
        blk.add(grown(it.GetBoundingBox(), GAP))


POLARITY = [("J1", "2", "+"), ("J1", "1", "-"), ("J2", "1", "+"), ("J2", "2", "-")]


def polarity_marks(board, group, blk):
    """+ and - beside the battery connector and the Jetson power terminal, at the nearest clear spot."""
    import math
    for ref, num, sym in POLARITY:
        pad = [p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == num][0]
        c = pad.GetPosition()
        half = max(pad.GetBoundingBox().GetWidth(), pad.GetBoundingBox().GetHeight()) / 2
        t = text(board, group, sym, 0, 0, 1.5, pcbnew.GR_TEXT_H_ALIGN_CENTER)
        t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        done = False
        for d in [half + MM(0.7) + MM(0.25) * k for k in range(24)]:
            for a in range(0, 360, 15):
                t.SetPosition(pcbnew.VECTOR2I(int(c.x + d * math.cos(math.radians(a))), int(c.y + d * math.sin(math.radians(a)))))
                bb = t.GetBoundingBox()
                if not blk.hit(grown(bb, 0.05)) and board.GetBoardEdgesBoundingBox().Contains(grown(bb, 0.5)):
                    blk.add(grown(bb, GAP)); done = True
                    break
            if done:
                break
        print(ref, num, sym, "placed" if done else "NO ROOM")
        if not done:
            group.RemoveItem(t); board.Delete(t)


def main():
    board = pcbnew.LoadBoard(PCB)
    for g in list(board.Groups()):
        if g.GetName() == GROUP:
            for it in list(g.GetItems()):
                board.Delete(it)
            board.Delete(g)
    group = pcbnew.PCB_GROUP(board); group.SetName(GROUP); board.Add(group)
    blk = collect(board)
    under = bodies(board)
    imu_axes(board, group, blk)
    polarity_marks(board, group, blk)
    labels = {}
    for name, poly in BLOCKS:                          # names first, so outlines break around them
        t, size = place_label(board, group, blk, name, poly, under)
        labels[name] = size
        print(f"{name:16s}", "label %.1f mm" % size if t else "NO ROOM FOR LABEL")
    for name, poly in BLOCKS:
        n = 0
        for a, b in zip(poly, poly[1:] + poly[:1]):
            n += len(broken_line(board, group, blk, a, b))
        print(f"{name:16s} outline in {n} pieces")
    pcbnew.SaveBoard(PCB, board)
    print("saved")


if __name__ == "__main__":
    main()
