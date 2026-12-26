"""J1 (XT60) polarity fix from the design review: the footprint's chamfered end is next to pad 1, and on an
XT60 the chamfered end is the negative contact (square end positive). The schematic now puts GND on pin 1 and
VBAT_IN on pin 2; here the footprint turns 180 degrees about the middle of its two pads, so pad 2 (VBAT_IN)
lands where pad 1 was and pad 1 (GND) where pad 2 was. Every track and pour stays as routed.
Idempotent: does nothing once pad 1 is GND. Run after review_fixes.py (or on the finished board)."""
import os
import pcbnew

PCB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "jetty-control-board.kicad_pcb")


def fix(board):
    fp = board.FindFootprintByReference("J1")
    pads = {p.GetNumber(): p for p in fp.Pads()}
    if pads["1"].GetNetname() == "GND":
        for t in list(board.GetTracks()):
            if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "GND" and pads["1"].HitTest(t.GetPosition()):
                board.Delete(t)
        return True
    vin = pads["1"].GetNet()
    gnd = pads["2"].GetNet()
    a, b = pads["1"].GetPosition(), pads["2"].GetPosition()
    fp.Rotate(pcbnew.VECTOR2I((a.x + b.x) // 2, (a.y + b.y) // 2), pcbnew.EDA_ANGLE(180, pcbnew.DEGREES_T))
    pads["1"].SetNet(gnd)
    pads["2"].SetNet(vin)
    # GND stitching vias that now sit inside the (square) GND pad: the pad's own plated hole joins all layers
    for t in list(board.GetTracks()):
        if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "GND" and pads["1"].HitTest(t.GetPosition()):
            board.Delete(t)
    return True


if __name__ == "__main__":
    board = pcbnew.LoadBoard(PCB)
    if fix(board):
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(PCB, board)
        print("J1 turned: pad 1 GND (chamfered end), pad 2 VBAT_IN")
    else:
        print("J1 already correct")
