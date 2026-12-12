"""Agrega el plano de GND (B.Cu) a la placa ya ruteada y verifica.
Uso: python3 plane.py ENTRADA.kicad_pcb SALIDA.kicad_pcb [separacion_mm=2.5]
- Separacion plano-pista/pad 2.5 mm (el maximo util: a 3.0 el plano deja de alcanzar pads de GND, a 3.5 se parte en 3),
  1.0 mm al borde, 1.5 mm alrededor de los agujeros de montaje.
- Cuerpo del plano sin rasgos finos: tras el primer relleno se aplica una apertura morfologica con disco de ANCHO_MIN
  (se encoge ANCHO_MIN/2 y se vuelve a crecer): cuellos, lenguetas y astillas mas angostos que ANCHO_MIN desaparecen y los
  bolsillos que colgaban de un cuello quedan sueltos y se eliminan. Ese contorno limpio se usa como contorno de la zona
  y se rellena de nuevo, ya con los termicos.
- Pads de GND que el plano alcanza: termico (ranura TH_GAP, radios TH_SPOKE). Pads que no alcanza: pista (gen_pcb.py).
"""
import sys, pcbnew
from pcbnew import FromMM as mm
src, dst = sys.argv[1], sys.argv[2]
CLR = float(sys.argv[3]) if len(sys.argv) > 3 else 2.5
ANCHO_MIN = 2.5                 # ningun rasgo del cuerpo del plano mas angosto que esto
TH_GAP, TH_SPOKE = 1.0, 1.2     # ranura 1.0 = mismo minimo que el resto de la placa; radios de 1.2
AREA_MIN = 40.0                 # mm2: pedazos de plano mas chicos que esto se descartan
b = pcbnew.LoadBoard(src)
for z in list(b.Zones()):
    if not z.GetIsRuleArea(): b.RemoveNative(z)
gnd = b.FindNet("GND")
bb = b.GetBoardEdgesBoundingBox(); X, Y = pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())
M = 1.0

def nueva_zona(outline_poly=None):
    z = pcbnew.ZONE(b); z.SetLayer(pcbnew.B_Cu); z.SetNet(gnd); z.SetZoneName("GND")
    z.SetLocalClearance(mm(CLR)); z.SetMinThickness(mm(1.0))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    if outline_poly is None:
        ol = z.Outline(); ol.NewOutline()
        for x, y in [(M, M), (X - M, M), (X - M, Y - M), (M, Y - M)]: ol.Append(mm(x), mm(y))
    else:   # copiar al contorno propio de la zona (SetOutline con un objeto temporal de python deja la zona sin contorno)
        ol = z.Outline(); ol.RemoveAllContours()
        for i in range(outline_poly.OutlineCount()):
            k = ol.AddOutline(outline_poly.Outline(i))
            for j in range(outline_poly.HoleCount(i)): ol.AddHole(outline_poly.Hole(i, j), k)
    b.Add(z); return z

SPOKE_45 = {("C1", "2")}       # el plano solo esta arriba (abajo esta su propio pad +): dos radios en V a 45
TRACK_ONLY = {("J101", "2")}   # el pad VBAT vecino a 2.0 mm deja el plano fuera del alcance del anillo: va por pista
def conexiones(modo):
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() == "GND":
                k = (f.GetReference(), p.GetNumber())
                if modo == "solido": p.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
                else:
                    p.SetZoneConnection(pcbnew.ZONE_CONNECTION_NONE if k in TRACK_ONLY else pcbnew.ZONE_CONNECTION_THERMAL)
                    p.SetThermalGap(mm(TH_GAP)); p.SetThermalSpokeWidth(mm(TH_SPOKE)); p.SetThermalSpokeAngleDegrees(45 if k in SPOKE_45 else 90)
            if f.GetReference().startswith("H"): p.SetLocalClearance(mm(1.5))

# --- paso 1: relleno en solido (sin termicos) para obtener el cuerpo del plano
z = nueva_zona(); z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL); conexiones("solido")
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity()
cuerpo = pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(pcbnew.B_Cu)); cuerpo.Unfracture(pcbnew.SHAPE_POLY_SET.PM_FAST)   # KiCad guarda el relleno fracturado (agujeros unidos por cortes de ancho 0)
# --- paso 2: apertura morfologica (quita todo rasgo mas angosto que ANCHO_MIN) y descarte de pedazos chicos
cuerpo.Deflate(mm(ANCHO_MIN / 2), 32); cuerpo.Inflate(mm(ANCHO_MIN / 2), 32, pcbnew.SHAPE_POLY_SET.ROUND_ALL_CORNERS, True)
cuerpo.Simplify(pcbnew.SHAPE_POLY_SET.PM_FAST)
limpio = pcbnew.SHAPE_POLY_SET()
for i in range(cuerpo.OutlineCount()):
    if cuerpo.Outline(i).Area() / 1e12 < AREA_MIN: continue
    k = limpio.AddOutline(cuerpo.Outline(i))
    for j in range(cuerpo.HoleCount(i)): limpio.AddHole(cuerpo.Hole(i, j), k)
# --- paso 3: cada pedazo limpio es una zona (KiCad solo admite un contorno por zona); relleno con termicos
b.RemoveNative(z)
zonas = []
for i in range(limpio.OutlineCount()):
    uno = pcbnew.SHAPE_POLY_SET(); k = uno.AddOutline(limpio.Outline(i))
    for j in range(limpio.HoleCount(i)): uno.AddHole(limpio.Hole(i, j), k)
    zi = nueva_zona(uno); zi.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    zi.SetThermalReliefGap(mm(TH_GAP)); zi.SetThermalReliefSpokeWidth(mm(TH_SPOKE)); zi.SetZoneName(f"GND_{i+1}"); zonas.append(zi)
conexiones("termico")
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity()
pcbnew.SaveBoard(dst, b)
pcbnew.WriteDRCReport(b, dst + ".drc.rpt", pcbnew.EDA_UNITS_MILLIMETRES, True)
# --- verificacion (sobre la union de todas las zonas de GND)
fill = pcbnew.SHAPE_POLY_SET()
for zi in zonas: fill.Append(zi.GetFilledPolysList(pcbnew.B_Cu))
fill.Simplify(pcbnew.SHAPE_POLY_SET.PM_FAST)
zs = pcbnew.SHAPE_POLY_SET(fill)
mt = min(pcbnew.ToMM(t.GetEffectiveShape().GetClearance(zs)) for t in b.GetTracks() if t.GetNetname() != "GND")
mp = min(pcbnew.ToMM(p.GetEffectiveShape(pcbnew.B_Cu).GetClearance(zs)) for f in b.GetFootprints() for p in f.Pads()
         if p.GetNetname() != "GND" and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH)
areas = sorted((fill.Outline(i).Area() / 1e12 for i in range(fill.OutlineCount())), reverse=True)
print(f"plano {CLR} mm: area {fill.Area()/1e12:.0f} mm2 en {fill.OutlineCount()} pedazos {[round(a) for a in areas]} | plano->pistas {mt:.2f} | plano->pads {mp:.2f} | sin conectar {b.GetConnectivity().GetUnconnectedCount(True)}")
# rasgos finos que queden (solo deberian ser los radios de los termicos): apertura del relleno final menos el relleno
fill_u = pcbnew.SHAPE_POLY_SET(fill); fill_u.Unfracture(pcbnew.SHAPE_POLY_SET.PM_FAST)
fin = pcbnew.SHAPE_POLY_SET(fill_u); fin.Deflate(mm(ANCHO_MIN / 2), 32); fin.Inflate(mm(ANCHO_MIN / 2), 32, pcbnew.SHAPE_POLY_SET.ROUND_ALL_CORNERS, True)
resto = pcbnew.SHAPE_POLY_SET(fill_u); resto.BooleanSubtract(fin, pcbnew.SHAPE_POLY_SET.PM_FAST); resto.Simplify(pcbnew.SHAPE_POLY_SET.PM_FAST)
pads_gnd = [p for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() == "GND"]
finos = []
for i in range(resto.OutlineCount()):
    o = resto.Outline(i); a = o.Area() / 1e12
    if a < 0.3: continue
    c = o.BBox().Centre()
    if any(((p.GetPosition().x - c.x) ** 2 + (p.GetPosition().y - c.y) ** 2) ** 0.5 < mm(TH_GAP + 2.0) for p in pads_gnd): continue   # radio de termico
    finos.append((round(a, 1), round(pcbnew.ToMM(c.x), 1), round(pcbnew.ToMM(c.y), 1)))
print(f"rasgos del plano mas angostos que {ANCHO_MIN} mm fuera de los termicos: {len(finos)} {finos}")
# extremos de pista de GND: o dentro de un pad de GND, o enterrados en el plano con margen (nada de "apenas tocando")
MARGEN = 0.8
pads_gnd_obj = [p for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() == "GND"]
fill_u2 = pcbnew.SHAPE_POLY_SET(fill); fill_u2.Unfracture(pcbnew.SHAPE_POLY_SET.PM_FAST)
malos = []
for t in b.GetTracks():
    if t.GetNetname() != "GND": continue
    w2 = pcbnew.ToMM(t.GetWidth()) / 2
    for e in (t.GetStart(), t.GetEnd()):
        if any(p.HitTest(e) for p in pads_gnd_obj): continue
        if any(u is not t and u.GetNetname() == "GND" and u.HitTest(e) and not (u.GetStart() == e or u.GetEnd() == e) for u in b.GetTracks()): continue
        if sum(1 for u in b.GetTracks() if u.GetNetname() == "GND" and (u.GetStart() == e or u.GetEnd() == e)) > 1: continue   # union entre tramos
        d = pcbnew.SHAPE_POLY_SET(fill_u2); d.Deflate(mm(w2 + MARGEN), 16)
        if d.Contains(e): continue
        if w2 >= 1.0:   # barras anchas (>= 2.0): basta con que el casquete del extremo quede entero dentro del plano (borde a ras)
            d2 = pcbnew.SHAPE_POLY_SET(fill_u2); d2.Deflate(mm(w2 - 0.05), 16)
            if d2.Contains(e): continue
        malos.append((round(pcbnew.ToMM(e.x), 2), round(pcbnew.ToMM(e.y), 2)))
print(f"extremos de pista GND sin enterrar en el plano (margen {MARGEN}): {len(malos)} {malos}")
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetNetname() != "GND": continue
        g = pcbnew.ToMM(p.GetEffectiveShape(pcbnew.B_Cu).GetClearance(zs))
        tracks = [t for t in b.GetTracks() if t.GetNetname() == "GND" and t.HitTest(p.GetPosition())]
        print(f"  GND {f.GetReference()}.{p.GetNumber()}: {'termico' if g < 0.01 else 'pista' if tracks else 'SIN UNION'}")
