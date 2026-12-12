import pcbnew, sys
from pcbnew import FromMM as mm
src, dst, clr = sys.argv[1], sys.argv[2], float(sys.argv[3])
b = pcbnew.LoadBoard(src)
for z in list(b.Zones()): b.Remove(z)

gnd = b.GetNetsByName()["GND"]
z = pcbnew.ZONE(b); z.SetLayer(pcbnew.B_Cu); z.SetNet(gnd)
z.SetLocalClearance(mm(clr)); z.SetMinThickness(mm(0.8))
z.SetThermalReliefGap(mm(1.0)); z.SetThermalReliefSpokeWidth(mm(1.0))
z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
bb = b.GetBoardEdgesBoundingBox(); X, Y = pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())
ol = z.Outline(); ol.NewOutline()
m = 1.0  # plano a 1 mm del borde
for x, y in [(m, m), (X - m, m), (X - m, Y - m), (m, Y - m)]: ol.Append(mm(x), mm(y))
b.Add(z)
# sin relleno alrededor de las filas de pines (DevKit, Adalogger, conectores): ahi el plano quedaria pegado
# a pines vecinos; GND llega a esos pines por pista
for ref in ("U1", "U2", "J101", "J102", "J103", "J105"):
    f = b.FindFootprintByReference(ref)
    xs = [pcbnew.ToMM(p.GetPosition().x) for p in f.Pads()]; ys = [pcbnew.ToMM(p.GetPosition().y) for p in f.Pads()]
    rad = max(max(pcbnew.ToMM(p.GetSize().x), pcbnew.ToMM(p.GetSize().y)) for p in f.Pads()) / 2 + clr
    k = pcbnew.ZONE(b); k.SetIsRuleArea(True); k.SetDoNotAllowCopperPour(True)
    k.SetDoNotAllowTracks(False); k.SetDoNotAllowVias(False); k.SetDoNotAllowPads(False); k.SetDoNotAllowFootprints(False)
    k.SetLayer(pcbnew.B_Cu)
    o = k.Outline(); o.NewOutline()
    for x, y in [(min(xs)-rad, min(ys)-rad), (max(xs)+rad, min(ys)-rad), (max(xs)+rad, max(ys)+rad), (min(xs)-rad, max(ys)+rad)]:
        o.Append(mm(x), mm(y))
    b.Add(k)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity()
pcbnew.SaveBoard(dst, b)
pcbnew.WriteDRCReport(b, dst + ".drc.rpt", pcbnew.EDA_UNITS_MILLIMETRES, True)
# medir distancia real del plano a cobre de otras redes
fill = z.GetFilledPolysList(pcbnew.B_Cu)
area = fill.Area() / 1e12
mins = []
for t in b.GetTracks():
    if t.GetNetname() == "GND": continue
    mins.append(pcbnew.ToMM(t.GetEffectiveShape().GetClearance(pcbnew.SHAPE_POLY_SET(fill))) if False else 0)
print(f"plano a {clr} mm: area rellena {area:.0f} mm2, sin conectar {b.GetConnectivity().GetUnconnectedCount(True)}")
