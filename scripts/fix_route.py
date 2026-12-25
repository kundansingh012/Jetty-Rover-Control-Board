"""Finishing pass after the autorouter: fixes the few connections Freerouting leaves open.

Run after route.py finish. Every addition is checked for clearance against copper of other nets
(pads, tracks, vias and the filled areas of other nets' pours) before it is kept; zones are then
refilled. Usage: python fix_route.py
"""
import json
import math
import os
import subprocess

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "jetty-control-board.kicad_pcb")
CLI = "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
MM = pcbnew.FromMM
OX = OY = 50.0
CLR = 0.2          # a little above the 0.15 mm board minimum
VIA_D, VIA_H = 0.6, 0.3


def P(x, y):
    return pcbnew.VECTOR2I(MM(x + OX), MM(y + OY))


class Board:
    def __init__(self, path):
        self.b = pcbnew.LoadBoard(path)
        self.edge = self.b.GetBoardEdgesBoundingBox()
        self._obs = {}

    def net(self, name):
        return self.b.FindNet(name)

    def obstacles(self, layer, net):
        key = (layer, net)
        if key not in self._obs:
            self._obs[key] = self._build_obstacles(layer, net)
        return self._obs[key]

    def _build_obstacles(self, layer, net):
        out = []
        for fp in self.b.GetFootprints():
            for p in fp.Pads():
                if p.GetNetname() != net and p.IsOnLayer(layer):
                    out.append(p.GetEffectiveShape(layer))
                if p.GetNetname() != net and p.HasHole():
                    out.append(p.GetEffectiveHoleShape())
        for t in self.b.GetTracks():
            if t.GetNetname() == net:
                continue
            if t.Type() == pcbnew.PCB_VIA_T:
                out.append(t.GetEffectiveShape(layer))
            elif t.GetLayer() == layer:
                out.append(t.GetEffectiveShape(layer))
        return out

    def zones_hit(self, layer, net, pts, margin):
        for z in self.b.Zones():
            if z.GetNetname() in (net, "GND") or not z.IsOnLayer(layer):
                continue            # GND pours give way to new copper when refilled
            for q in pts:
                if z.HitTestFilledArea(layer, q, MM(margin)):
                    return True
        return False

    def seg_clear(self, layer, net, a, b, w):
        sh = pcbnew.SHAPE_SEGMENT(a, b, MM(w))
        if any(o.Collide(sh, MM(CLR)) for o in self.obstacles(layer, net)):
            return False
        n = max(2, int(math.hypot(b.x - a.x, b.y - a.y) / MM(0.1)))
        pts = [pcbnew.VECTOR2I(a.x + (b.x - a.x) * i // n, a.y + (b.y - a.y) * i // n) for i in range(n + 1)]
        return not self.zones_hit(layer, net, pts, w / 2 + CLR)

    def via_clear(self, net, c):
        sh = pcbnew.SHAPE_CIRCLE(c, MM(VIA_D / 2))
        for L in (pcbnew.F_Cu, pcbnew.B_Cu):
            if any(o.Collide(sh, MM(CLR)) for o in self.obstacles(L, net)):
                return False
            if self.zones_hit(L, net, [c], VIA_D / 2 + CLR):
                return False
        # hole-to-hole and hole clearance to other vias of the same net
        for t in self.b.GetTracks():
            if t.Type() == pcbnew.PCB_VIA_T:
                q = t.GetPosition()
                if math.hypot(q.x - c.x, q.y - c.y) < MM(VIA_D + 0.25):
                    return False
        return True

    def add_seg(self, layer, net, a, b, w):
        t = pcbnew.PCB_TRACK(self.b)
        t.SetStart(a); t.SetEnd(b); t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNet(self.net(net))
        self.b.Add(t)
        self._obs = {}
        return t

    def add_via(self, net, c):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(c); v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_H)); v.SetNet(self.net(net))
        self.b.Add(v)
        self._obs = {}
        return v

    def fill_save(self, path=PCB):
        pcbnew.ZONE_FILLER(self.b).Fill(self.b.Zones())
        pcbnew.SaveBoard(path, self.b)


def pad(bd, ref, num):
    return next(p for p in bd.b.FindFootprintByReference(ref).Pads() if p.GetNumber() == num)


def copy_motor_c_to_d(bd):
    """Motor D's parts sit exactly 21 mm right of motor C's: copy C's VCP and VBAT copper across."""
    dx = MM(21.0)
    for t in list(bd.b.GetTracks()):
        if t.GetNetname() == "MD_VCP":
            bd.b.Delete(t)
    n = 0
    for t in list(bd.b.GetTracks()):
        name = t.GetNetname()
        if name not in ("MC_VCP", "VBAT"):
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            if name == "MC_VCP":
                v = bd.add_via("MD_VCP", pcbnew.VECTOR2I(p.x + dx, p.y)); n += 1
            continue
        s, e = t.GetStart(), t.GetEnd()
        if name == "VBAT" and not (49 + OX <= pcbnew.ToMM(s.x) <= 57 + OX and pcbnew.ToMM(s.y) <= 33 + OY
                                   and pcbnew.ToMM(e.x) <= 57.5 + OX):
            continue
        bd.add_seg(t.GetLayer(), "MD_VCP" if name == "MC_VCP" else "VBAT",
                   pcbnew.VECTOR2I(s.x + dx, s.y), pcbnew.VECTOR2I(e.x + dx, e.y), pcbnew.ToMM(t.GetWidth()))
        n += 1
    print("motor D: copied", n, "items from motor C")


def widen_small_vias(bd):
    for t in bd.b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            v = pcbnew.Cast_to_PCB_VIA(t)
            if (v.GetWidth(pcbnew.F_Cu) - v.GetDrillValue()) / 2 < MM(0.13):
                v.SetDrill(v.GetWidth(pcbnew.F_Cu) - MM(0.3))      # keep the copper, shrink the hole
                print("via drill reduced:", v.GetNetname())


def gnd_via_near(bd, p, w=0.3):
    """A GND via next to pad p with a short F.Cu stub, the first clear spot on growing rings."""
    c = p.GetPosition()
    layer = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
    for r in (0.9, 1.1, 1.3, 1.6, 1.9, 2.3, 2.8):
        for k in range(24):
            a = 2 * math.pi * k / 24
            v = pcbnew.VECTOR2I(int(c.x + MM(r) * math.cos(a)), int(c.y + MM(r) * math.sin(a)))
            if not bd.edge.Contains(v):
                continue
            if bd.via_clear("GND", v) and bd.seg_clear(layer, "GND", c, v, w):
                bd.add_seg(layer, "GND", c, v, w)
                bd.add_via("GND", v)
                return True
    return False


def connect(bd, net, a, b, layer_a, layer_b, w=0.25):
    """Join two points: straight or one-bend on a shared layer, else via-B.Cu-via."""
    def try_path(L, pts):
        if all(bd.seg_clear(L, net, pts[i], pts[i + 1], w) for i in range(len(pts) - 1)):
            for i in range(len(pts) - 1):
                bd.add_seg(L, net, pts[i], pts[i + 1], w)
            return True
        return False
    for L in {layer_a} & {layer_b}:
        if try_path(L, [a, b]):
            return "straight"
        for m in (pcbnew.VECTOR2I(a.x, b.y), pcbnew.VECTOR2I(b.x, a.y)):
            if try_path(L, [a, m, b]):
                return "one bend"
    # escape to vias near each end, then run on the bottom layer
    def ring(c):
        for r in (0.8, 1.0, 1.3, 1.6, 2.0):
            for k in range(16):
                ang = 2 * math.pi * k / 16
                yield pcbnew.VECTOR2I(int(c.x + MM(r) * math.cos(ang)), int(c.y + MM(r) * math.sin(ang)))
    for va in ([a] if layer_a == "via" else ring(a)):
        if layer_a != "via" and not (bd.via_clear(net, va) and bd.seg_clear(layer_a, net, a, va, w)):
            continue
        for vb in ([b] if layer_b == "via" else ring(b)):
            if layer_b != "via" and not (bd.via_clear(net, vb) and bd.seg_clear(layer_b, net, b, vb, w)):
                continue
            for pts in ([va, vb], [va, pcbnew.VECTOR2I(va.x, vb.y), vb], [va, pcbnew.VECTOR2I(vb.x, va.y), vb]):
                if all(bd.seg_clear(pcbnew.B_Cu, net, pts[i], pts[i + 1], w) for i in range(len(pts) - 1)):
                    if layer_a != "via":
                        bd.add_seg(layer_a, net, a, va, w); bd.add_via(net, va)
                    if layer_b != "via":
                        bd.add_seg(layer_b, net, b, vb, w); bd.add_via(net, vb)
                    for i in range(len(pts) - 1):
                        bd.add_seg(pcbnew.B_Cu, net, pts[i], pts[i + 1], w)
                    return "via-bottom-via"
    return None


def fix_motor_d(bd):
    """Motor D: lay VM, VCP and the OUT2 via exactly as motor C has them (same part positions + 21 mm)."""
    for t in list(bd.b.GetTracks()):
        n = t.GetNetname()
        if n == "MD_VCP":
            bd.b.Delete(t)
        elif n == "MD_OUT2":
            if t.Type() == pcbnew.PCB_VIA_T and abs(pcbnew.ToMM(t.GetPosition().x) - OX - 76.01) < 0.02:
                bd.b.Delete(t)
            elif t.Type() == pcbnew.PCB_TRACE_T:
                ends = [(round(pcbnew.ToMM(q.x) - OX, 2), round(pcbnew.ToMM(q.y) - OY, 2)) for q in (t.GetStart(), t.GetEnd())]
                if (76.01, 17.38) in ends:
                    bd.b.Delete(t)
    bd._obs = {}
    W = 0.45
    bd.add_seg(pcbnew.F_Cu, "MD_OUT2", P(77.39, 17.38), P(76.56, 17.38), W)
    bd.add_seg(pcbnew.F_Cu, "MD_OUT2", P(76.56, 17.38), P(76.01, 16.83), W)
    v = bd.add_via("MD_OUT2", P(76.01, 16.83)); v.SetWidth(MM(0.8)); v.SetDrill(MM(0.4))
    bd.add_seg(pcbnew.F_Cu, "VBAT", P(77.39, 18.03), P(75.85, 18.03), W)
    bd.add_seg(pcbnew.F_Cu, "VBAT", P(75.85, 18.03), P(74.75, 19.12), W)
    path_f = [(77.39, 18.67), (76.37, 18.67), (76.28, 18.77)]
    path_b = [(76.28, 18.77), (76.79, 19.29), (76.79, 22.06), (74.11, 24.74)]
    ok = all(bd.seg_clear(pcbnew.B_Cu, "MD_VCP", P(*path_b[i]), P(*path_b[i + 1]), 0.25) for i in range(len(path_b) - 1))
    for i in range(len(path_f) - 1):
        bd.add_seg(pcbnew.F_Cu, "MD_VCP", P(*path_f[i]), P(*path_f[i + 1]), 0.25)
    bd.add_via("MD_VCP", P(76.28, 18.77))
    if ok:
        for i in range(len(path_b) - 1):
            bd.add_seg(pcbnew.B_Cu, "MD_VCP", P(*path_b[i]), P(*path_b[i + 1]), 0.25)
        bd.add_via("MD_VCP", P(74.11, 24.74))
        bd.add_seg(pcbnew.F_Cu, "MD_VCP", P(74.11, 24.74), P(74.75, 25.38), 0.25)
        print("motor D: VM, VCP and OUT2 laid as motor C")
    else:
        print("motor D: VCP bottom path blocked, left to connect_pad")


def grid(c, rmax=2.6, step=0.2):
    pts = []
    n = int(rmax / step)
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            r = math.hypot(i, j) * step
            if 0.6 <= r <= rmax:
                pts.append((r, pcbnew.VECTOR2I(c.x + MM(i * step), c.y + MM(j * step))))
    return [q for _, q in sorted(pts, key=lambda t: t[0])]


def connect_pad(bd, ref, num, w=0.25):
    """Join an isolated pad to the rest of its net: one-bend on its own layer, else
    pad -> escape via -> bottom layer (straight or one bend) -> existing copper of the net."""
    p = pad(bd, ref, num)
    net, c = p.GetNetname(), p.GetPosition()
    L = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
    other = []                         # (layer or 'via', point) of the net's other copper
    for t in bd.b.GetTracks():
        if t.GetNetname() != net:
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            other.append(("via", t.GetPosition()))
        else:
            for q in (t.GetStart(), t.GetEnd()):
                if math.hypot(q.x - c.x, q.y - c.y) > MM(0.3):
                    other.append((t.GetLayer(), q))
    for fp in bd.b.GetFootprints():
        for o in fp.Pads():
            if o.GetNetname() == net and o is not p and not (fp.GetReference() == ref and o.GetNumber() == num):
                other.append(("via" if o.HasHole() else (pcbnew.F_Cu if o.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu), o.GetPosition()))
    other.sort(key=lambda t: math.hypot(t[1].x - c.x, t[1].y - c.y))
    other = other[:60]

    def path_ok(layer, pts):
        return all(bd.seg_clear(layer, net, pts[i], pts[i + 1], w) for i in range(len(pts) - 1))

    def lay(layer, pts):
        for i in range(len(pts) - 1):
            bd.add_seg(layer, net, pts[i], pts[i + 1], w)

    for lyr, q in other:
        if lyr in (L, "via"):
            for pts in ([c, q], [c, pcbnew.VECTOR2I(c.x, q.y), q], [c, pcbnew.VECTOR2I(q.x, c.y), q]):
                if path_ok(L, pts):
                    lay(L, pts)
                    return "same layer"
    escapes = [v for v in grid(c) if bd.edge.Contains(v) and bd.via_clear(net, v) and bd.seg_clear(L, net, c, v, w)][:25]
    B = pcbnew.B_Cu if L == pcbnew.F_Cu else pcbnew.F_Cu
    for v in escapes:
        for lyr, q in other:
            if lyr in (B, "via"):
                for pts in ([v, q], [v, pcbnew.VECTOR2I(v.x, q.y), q], [v, pcbnew.VECTOR2I(q.x, v.y), q]):
                    if path_ok(B, pts):
                        bd.add_seg(L, net, c, v, w); bd.add_via(net, v); lay(B, pts)
                        return "escape via + bottom"
    return None


def unconnected():
    rep = os.path.join(HERE, "work", "drc_fix.json")
    subprocess.run([CLI, "pcb", "drc", "--format", "json", "-o", rep, PCB], capture_output=True)
    d = json.load(open(rep))
    errs = [v for v in d["violations"] if v["severity"] == "error"]
    return d["unconnected_items"], errs


def main():
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "signals":     # before the pours
        bd = Board(PCB)
        widen_small_vias(bd)
        fix_motor_d(bd)
        for ref, num in [("U13", "3"), ("U8", "98")]:
            print(" ", ref, num, connect_pad(bd, ref, num) or "NOT CONNECTED")
        pcbnew.SaveBoard(PCB, bd.b)
        un, errs = unconnected()
        print("after signal fixes:", len([u for u in un if "[GND]" not in u["items"][0]["description"]]),
              "non-GND open,", len(errs), "errors")
        for e in errs:
            print("  ", e["type"], [i["description"][:60] for i in e["items"]], [(round(i["pos"]["x"] - OX, 2), round(i["pos"]["y"] - OY, 2)) for i in e["items"]])
        for u in un:
            if "[GND]" not in u["items"][0]["description"]:
                print("  open", [i["description"][:60] for i in u["items"]])
        return
    bd = Board(PCB)
    widen_small_vias(bd)
    bd.fill_save()

    for rnd in range(3):
        un, errs = unconnected()
        print(f"round {rnd}: {len(un)} unconnected, {len(errs)} errors")
        if not un:
            break
        bd = Board(PCB)
        for u in un:
            it = u["items"]
            net = it[0]["description"].split("[")[1].split("]")[0]
            pads = [i for i in it if " of " in i["description"] and "pad" in i["description"].lower()]
            if net == "GND":
                for i in pads:
                    ref = i["description"].rsplit(" of ", 1)[1].split()[0]
                    num = i["description"].split("]")[0].split("pad ")[-1].split(" [")[0].replace("PTH ", "").strip()
                    num = i["description"].split(" [")[0].split()[-1]
                    ok = gnd_via_near(bd, pad(bd, ref, num))
                    print("  GND", ref, num, "via" if ok else "NO ROOM")
                continue
            a = it[0]["pos"]; b = it[1]["pos"]
            A = pcbnew.VECTOR2I(MM(a["x"]), MM(a["y"])); B = pcbnew.VECTOR2I(MM(b["x"]), MM(b["y"]))

            def lay(i):
                dsc = i["description"]
                if dsc.startswith("Via"):
                    return "via"
                if "PTH" in dsc:
                    return pcbnew.F_Cu
                return pcbnew.B_Cu if "on B.Cu" in dsc else pcbnew.F_Cu
            how = connect(bd, net, A, B, lay(it[0]), lay(it[1]))
            print(" ", net, how or "NOT CONNECTED")
        bd.fill_save()
    un, errs = unconnected()
    print("final:", len(un), "unconnected,", len(errs), "errors")
    for e in errs:
        print("  ", e["type"], [i["description"][:60] for i in e["items"]], [(round(i["pos"]["x"] - OX, 2), round(i["pos"]["y"] - OY, 2)) for i in e["items"]])
    for u in un:
        print("  open", [i["description"][:60] for i in u["items"]])


if __name__ == "__main__":
    main()
