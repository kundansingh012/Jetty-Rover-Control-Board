"""Renders the bare board (no component bodies) from the top and bottom, cropped to the outline.
The website draws the board as a slab with these images on its faces and adds the component meshes
from the GLB on top. Output: export/web/board-top.png, board-bottom.png, and the 1600 px WebP copies
the web packer (portfolio-site/tools/packboard.cjs) reads.
Run with KiCad's Python: python web_textures.py
"""
import os, subprocess, pcbnew
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "jetty-control-board.kicad_pcb")
OUT = os.path.join(HERE, "..", "export", "web")
CLI = "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
os.makedirs(OUT, exist_ok=True)

board = pcbnew.LoadBoard(PCB)
for fp in board.GetFootprints():
    fp.Models().clear()
tmp = os.path.join(OUT, "bare.kicad_pcb")
board.Save(tmp)

for side in ("top", "bottom"):
    png = os.path.join(OUT, f"board-{side}-raw.png")
    subprocess.run([CLI, "pcb", "render", "--side", side, "--background", "transparent", "--quality", "high",
                    "-w", "3600", "-h", "2600", "--zoom", "1.0", "--light-camera", "0.35", "--light-top", "0.6",
                    "-o", png, tmp], check=True, capture_output=True)
    im = Image.open(png).convert("RGBA")
    im = im.crop(im.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox())
    print(side, "cropped", im.size)
    im.save(os.path.join(OUT, f"board-{side}.png"))
    # web copy: 1600 px wide, darkened per channel (gamma) so the solder mask reads as the deep green of
    # the earlier hand-graded texture under the site's lighting; whites (silkscreen, pads) stay bright
    w = 1600
    web = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    r, g, b, a = web.split()
    lut = lambda gam: [round(255 * (v / 255) ** gam) for v in range(256)]
    web = Image.merge("RGBA", (r.point(lut(1.72)), g.point(lut(1.64)), b.point(lut(1.74)), a))
    web.save(os.path.join(OUT, f"board-{side}.webp"), "WEBP", quality=88, method=6)
    os.remove(png)
for f in os.listdir(OUT):
    if f.startswith("bare."):
        os.remove(os.path.join(OUT, f))
