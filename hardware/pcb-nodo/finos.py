"""Detector raster de rasgos finos del plano: rasteriza el relleno de la zona GND (0.05 mm/px), aplica una apertura
morfologica con disco de diametro D y reporta lo que desaparece (cuellos, lenguetas, astillas), excluyendo los radios de
los termicos (a menos de 3 mm de un pad de GND). Uso: python3 finos.py PLACA.kicad_pcb [D=2.5]"""
import sys, pcbnew, numpy as np
from scipy import ndimage
from PIL import Image
b = pcbnew.LoadBoard(sys.argv[1]); D = float(sys.argv[2]) if len(sys.argv) > 2 else 2.5
RES = 20  # px por mm
import cv2
bb = b.GetBoardEdgesBoundingBox(); W, H = int(pcbnew.ToMM(bb.GetWidth()) * RES) + 2, int(pcbnew.ToMM(bb.GetHeight()) * RES) + 2
a = np.zeros((H, W), dtype=np.uint8)
def pts(o): return np.array([[pcbnew.ToMM(o.CPoint(k).x) * RES, pcbnew.ToMM(o.CPoint(k).y) * RES] for k in range(o.PointCount())], dtype=np.int32)
for zz in b.Zones():                           # todas las zonas de GND (una por pedazo), poligonos fracturados tal cual
    if zz.GetIsRuleArea(): continue
    fill = zz.GetFilledPolysList(pcbnew.B_Cu)
    for i in range(fill.OutlineCount()):
        cv2.fillPoly(a, [pts(fill.Outline(i))], 1)
        for j in range(fill.HoleCount(i)): cv2.fillPoly(a, [pts(fill.Hole(i, j))], 0)
a = ndimage.binary_closing(a.astype(bool), structure=np.ones((3, 3)))   # cierra rendijas de 1 px de los cortes de fractura
r = int(round(D / 2 * RES)); yy, xx = np.ogrid[-r:r + 1, -r:r + 1]; disco = (xx * xx + yy * yy) <= r * r
abierto = ndimage.binary_opening(a, structure=disco)
resto = a & ~abierto
lab, n = ndimage.label(resto)
pads_gnd = [(pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)) for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() == "GND"]
finos = []
for k in range(1, n + 1):
    m = lab == k; area = m.sum() / RES ** 2
    if area < 0.5: continue
    ys, xs = np.nonzero(m); cx, cy = xs.mean() / RES, ys.mean() / RES
    x0, y0, x1, y1 = xs.min() / RES, ys.min() / RES, xs.max() / RES, ys.max() / RES
    if any(((px - cx) ** 2 + (py - cy) ** 2) ** 0.5 < 3.0 for px, py in pads_gnd): continue   # radios de termico
    finos.append((round(area, 1), (round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1))))
print(f"rasgos del plano mas angostos que {D} mm (fuera de termicos): {len(finos)}")
for f in sorted(finos, reverse=True): print("  ", f[0], "mm2 en", f[1])
if "--png" in sys.argv:
    out = np.zeros((H, W, 3), dtype=np.uint8); out[a] = (190, 190, 190); out[resto] = (220, 0, 0)
    Image.fromarray(out).save("finos.png"); print("finos.png")
