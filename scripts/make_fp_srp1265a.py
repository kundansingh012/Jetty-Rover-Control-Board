"""Write lib/rover.pretty/L_Bourns_SRP1265A.kicad_mod (L1, the Jetson 5 V buck inductor).

Land pattern from the Bourns SRP1265A datasheet "Recommended Layout": two pads 3.1 x 5.0 mm,
8.0 mm apart inside and 14.2 mm outside, so the pad centres sit at +-5.55 mm. Body 13.5 x 12.5 mm,
13.5 along the pad axis. The 3D model is KiCad's SRR1260 as a stand-in (12.5 mm square).
Run from scripts/ with any python.
"""
import os
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "lib", "rover.pretty", "L_Bourns_SRP1265A.kicad_mod")

BX, BY = 6.75, 6.25                        # body half sizes
CX, CY = BX + 0.25, BY + 0.25              # courtyard around the body
PX, PY = 5.55 + 1.55 + 0.2, 2.5 + 0.2      # courtyard around the pads where they stick out


def u():
    return str(uuid.uuid4())


def line(layer, x1, y1, x2, y2, w):
    return (f'\t(fp_line (start {x1:g} {y1:g}) (end {x2:g} {y2:g}) (stroke (width {w:g}) (type solid)) '
            f'(layer "{layer}") (uuid "{u()}"))\n')


def loop(layer, pts, w):
    return "".join(line(layer, *a, *b, w) for a, b in zip(pts, pts[1:] + pts[:1]))


def text(kind, value, y, layer):
    return (f'\t(property "{kind}" "{value}" (at 0 {y:g} 0) (layer "{layer}") (uuid "{u()}")\n'
            f'\t\t(effects (font (size 1 1) (thickness 0.15))))\n')


s = '(footprint "L_Bourns_SRP1265A"\n\t(version 20260206)\n\t(generator "jetty_scripts")\n\t(layer "F.Cu")\n'
s += ('\t(descr "Bourns SRP1265A series shielded power inductor, 13.5 x 12.5 mm. Pads per the datasheet '
      'recommended layout: 3.1 x 5.0 mm, 8.0 mm inside, 14.2 mm outside. 3D model: SRR1260 stand-in. '
      'https://www.bourns.com/docs/product-datasheets/srp1265a.pdf")\n')
s += '\t(tags "Bourns SRP1265A SMD inductor")\n'
s += text("Reference", "REF**", -BY - 1.2, "F.SilkS")
s += text("Value", "L_Bourns_SRP1265A", BY + 1.2, "F.Fab")
s += '\t(attr smd)\n'
s += loop("F.Fab", [(-BX, -BY), (BX, -BY), (BX, BY), (-BX, BY)], 0.1)
s += loop("F.CrtYd", [(-CX, -CY), (CX, -CY), (CX, -PY), (PX, -PY), (PX, PY), (CX, PY), (CX, CY),
                      (-CX, CY), (-CX, PY), (-PX, PY), (-PX, -PY), (-CX, -PY)], 0.05)
for y in (-BY - 0.11, BY + 0.11):           # silkscreen on the two body edges without pads
    s += line("F.SilkS", -3.4, y, 3.4, y, 0.15)
for n, x in (("1", -5.55), ("2", 5.55)):
    s += (f'\t(pad "{n}" smd rect (at {x:g} 0) (size 3.1 5) (layers "F.Cu" "F.Mask" "F.Paste") '
          f'(uuid "{u()}"))\n')
s += ('\t(model "${KICAD10_3DMODEL_DIR}/Inductor_SMD.3dshapes/L_Bourns_SRR1260.step"\n'
      '\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n')
open(OUT, "w", newline="\n").write(s)
print("saved", os.path.abspath(OUT))
