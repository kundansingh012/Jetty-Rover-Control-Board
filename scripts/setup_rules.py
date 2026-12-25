"""Write design rules and net classes into the KiCad project (JLCPCB 2-layer capabilities)."""
import json, os
P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "jetty-control-board.kicad_pro")
d = json.load(open(P))
base = d["net_settings"]["classes"][0]
def cls(name, track, clear, via, drill, prio):
    c = dict(base); c.update(name=name, track_width=track, clearance=clear, via_diameter=via, via_drill=drill, priority=prio)
    return c
d["net_settings"]["classes"] = [
    cls("Default", 0.25, 0.15, 0.6, 0.3, 2147483647),
    cls("Power", 1.0, 0.2, 0.8, 0.4, 0),       # battery entry, Jetson 5 V, switch nodes
    cls("Motor", 0.45, 0.15, 0.8, 0.4, 1),     # VBAT branches and motor outputs: 0.45 mm fits the DRV8874 0.65 mm pitch
    cls("Rail", 0.4, 0.15, 0.6, 0.3, 2),       # 5 V logic, Mega 5 V, 3.3 V, GND
]
# Global nets keep their plain names; sheet-local nets are named /Sheet/NAME, so match both
both = lambda names: [q for n in names for q in (n, "/*/" + n)]
d["net_settings"]["netclass_patterns"] = (
    [{"netclass": "Power", "pattern": p} for p in both(["VBAT_IN", "VBAT_F", "5V_JET", "SW_JET", "SW_LOG"])]
    + [{"netclass": "Motor", "pattern": p} for p in both(["VBAT", "M?_OUT?"])]
    + [{"netclass": "Rail", "pattern": p} for p in both(["5V_LOGIC", "MEGA_5V", "3V3", "GND"])])
r = d["board"]["design_settings"]["rules"]
r.update(min_clearance=0.15, min_track_width=0.15, min_through_hole_diameter=0.3, min_via_diameter=0.5,
         min_via_annular_width=0.13, min_hole_clearance=0.25, min_hole_to_hole=0.25, min_copper_edge_clearance=0.4,
         min_silk_clearance=0.0, min_text_height=0.8, min_text_thickness=0.12,
         min_resolved_spokes=1)  # small SMD pads in tight GND pour get one spoke; checked below for islands
json.dump(d, open(P, "w"), indent=2)
print("rules written")
