"""Pads de los conectores de paso 2.0 mm (J102 lector, J101 bateria).
Para rutear se usan pads mas angostos a lo largo de la fila, de modo que el ruteador mantenga 1.0 mm entre la
pista que sale de un pin y los pines vecinos; al final se restauran las medidas reales (gap real en la salida ~0.9 mm)."""
import pcbnew
from pcbnew import FromMM as mm, VECTOR2I

PADS_2MM = {"J102": ((2.4, 1.25, 0.8), (2.4, 0.8, 0.8)),    # (ancho, alto, taladro): real / para rutear
            "J101": ((1.25, 2.0, 0.75), (0.8, 2.0, 0.75))}

def set_pads_2mm(board, real):
    for ref, (r, q) in PADS_2MM.items():
        w, h, d = r if real else q
        f = board.FindFootprintByReference(ref)
        for p in f.Pads():
            p.SetShape(pcbnew.PAD_SHAPE_OVAL); p.SetSize(VECTOR2I(mm(w), mm(h))); p.SetDrillSize(VECTOR2I(mm(d), mm(d)))
            if ref == "J102" and p.GetNumber() == "2" and real:   # pin 2 del lector (RXD) no se usa: agujero sin cobre, deja aire a TX
                p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH); p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
                p.SetSize(VECTOR2I(mm(d), mm(d))); p.SetLayerSet(pcbnew.LSET.AllCuMask().AddLayer(pcbnew.B_Mask).AddLayer(pcbnew.F_Mask)) if False else None
