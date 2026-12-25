"""Post-routing clean-up, safe to re-run:
1. Renames board nets to the schematic's full names (local nets are /Sheet/NAME in KiCad), so
   'Update PCB from schematic' and DRC's schematic parity both match.
2. Copies the Datasheet field and the exclude-from-BOM flag from the schematic.
3. Trims the VBAT trunk to its last connection and removes dangling track stubs.
4. Mirrors any text left unmirrored on a back layer.
Run with KiCad's Python from scripts/: python sync_nets.py
"""
import os, subprocess, json, xml.etree.ElementTree as ET, pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
PCB = os.path.join(ROOT, "jetty-control-board.kicad_pcb")
SCH = os.path.join(ROOT, "jetty-control-board.kicad_sch")
CLI = "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
XML = os.path.join(HERE, "work", "sch-netlist.xml")

subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", XML, SCH], check=True, capture_output=True)
x = ET.parse(XML).getroot()
pin_net = {}
for n in x.iter("net"):
    for node in n.iter("node"):
        pin_net[(node.get("ref"), node.get("pin"))] = n.get("name")
comp = {c.get("ref"): c for c in x.iter("comp")}

board = pcbnew.LoadBoard(PCB)

# 1. net names
rename = {}
for fp in board.GetFootprints():
    for pad in fp.Pads():
        name = pad.GetNetname()
        want = pin_net.get((fp.GetReference(), pad.GetNumber()))
        if name and want and name != want:
            rename.setdefault(name, set()).add(want)
bad = {k: v for k, v in rename.items() if len(v) > 1}
assert not bad, f"one board net maps to several schematic nets: {bad}"
nets = board.GetNetInfo()
for old, (new,) in rename.items():
    ni = board.FindNet(old)
    ni.SetNetname(new)
    try:
        ni.SetShortNetname(new.split("/")[-1])
    except AttributeError:
        pass
print("renamed", len(rename), "nets")
# pins with a no-connect flag get KiCad's own "unconnected-(...)" net, as Update PCB would give them
made = 0
for fp in board.GetFootprints():
    for pad in fp.Pads():
        want = pin_net.get((fp.GetReference(), pad.GetNumber()))
        if not pad.GetNetname() and want and want.startswith("unconnected-"):
            ni = board.FindNet(want)
            if ni is None:
                ni = pcbnew.NETINFO_ITEM(board, want); board.Add(ni)
            pad.SetNet(ni); made += 1
print("no-connect nets", made)

# 2. fields and attributes from the schematic
for fp in board.GetFootprints():
    c = comp.get(fp.GetReference())
    if c is None:
        continue
    ds = c.findtext("datasheet") or ""
    if ds and ds != "~":
        fp.SetField("Datasheet", ds)
    excl_bom = any(p.get("name") == "exclude_from_bom" for p in c.iter("property"))
    fp.SetExcludedFromBOM(excl_bom)

# 3. tracks: trim the VBAT trunk to its last connection, drop stubs whose end touches nothing
def touching(pt, item, layer):
    hits = 0
    for t in board.GetTracks():
        if t is item or t.GetNetCode() != item.GetNetCode():
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            if (t.GetPosition() - pt).EuclideanNorm() <= t.GetWidth(pcbnew.F_Cu) / 2 + item.GetWidth() / 2:
                hits += 1
        elif t.GetLayer() == layer and t.HitTest(pt, int(item.GetWidth() / 2)):
            hits += 1
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetCode() == item.GetNetCode() and pad.IsOnLayer(layer) and pad.HitTest(pt, int(item.GetWidth() / 2)):
                hits += 1
    for z in board.Zones():
        if z.GetNetCode() == item.GetNetCode() and z.IsOnLayer(layer) and z.HitTestFilledArea(layer, pt):
            hits += 1
    return hits

removed = trimmed = 0
for _ in range(5):
    changed = False
    for t in list(board.GetTracks()):
        if t.Type() != pcbnew.PCB_TRACE_T:
            continue
        a, b = t.GetStart(), t.GetEnd()
        ha, hb = touching(a, t, t.GetLayer()), touching(b, t, t.GetLayer())
        if ha and hb:
            continue
        if t.GetLength() < pcbnew.FromMM(1) or (not ha and not hb):
            board.Remove(t); removed += 1; changed = True; continue
        # long track with one free end: pull the free end back to the nearest connection along it
        free, fixed = (a, b) if not ha else (b, a)
        L = t.GetLength(); best = None
        steps = int(pcbnew.ToMM(L) * 4)
        for k in range(1, steps):
            f = k / steps
            p = pcbnew.VECTOR2I(int(free.x + (fixed.x - free.x) * f), int(free.y + (fixed.y - free.y) * f))
            if touching(p, t, t.GetLayer()):
                best = p; break
        if best is not None:
            if not ha: t.SetStart(best)
            else: t.SetEnd(best)
            trimmed += 1; changed = True
    if not changed:
        break
print("removed", removed, "stubs, trimmed", trimmed)

# 4. back-layer text must read mirrored
for fp in board.GetFootprints():
    for item in fp.GraphicalItems():
        if isinstance(item, pcbnew.PCB_TEXT) and pcbnew.IsBackLayer(item.GetLayer()) and not item.IsMirrored():
            item.SetMirrored(True)

filler = pcbnew.ZONE_FILLER(board)
filler.Fill(board.Zones())
board.Save(PCB)
print("saved")
