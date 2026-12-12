"""Quita las pistas de GND que sobran una vez puesto el plano: se prueba quitar cada tramo (de mas largo a mas corto)
y se deja fuera solo si todo sigue conectado. Uso: python3 prune.py ENTRADA.kicad_pcb SALIDA.kicad_pcb"""
import sys, pcbnew
src, dst = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(src)
def ok():
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity()
    return b.GetConnectivity().GetUnconnectedCount(True) == 0
assert ok(), "la placa de entrada ya tiene conexiones faltantes"
gnd = [t for t in b.GetTracks() if t.GetNetname() == "GND"]
gnd.sort(key=lambda t: -t.GetLength())
total0 = sum(t.GetLength() for t in gnd) / 1e6
removed = 0
for t in gnd:
    b.RemoveNative(t)
    if ok(): removed += 1
    else: b.Add(t)
# tramos colgantes de GND (un extremo libre que no toca nada): se quitan si todo sigue conectado
for _ in range(3):
    for t in [t for t in b.GetTracks() if t.GetNetname() == "GND"]:
        b.RemoveNative(t)
        if ok(): removed += 1
        else: b.Add(t)
ok()
pcbnew.SaveBoard(dst, b)
pcbnew.WriteDRCReport(b, dst + ".drc.rpt", pcbnew.EDA_UNITS_MILLIMETRES, True)
left = [t for t in b.GetTracks() if t.GetNetname() == "GND"]
print(f"GND: {len(gnd)} tramos / {total0:.0f} mm  ->  quedan {len(left)} tramos / {sum(t.GetLength() for t in left)/1e6:.0f} mm  (quitados {removed}); sin conectar {b.GetConnectivity().GetUnconnectedCount(True)}")
for t in sorted(left, key=lambda t: -t.GetLength())[:12]:
    print(f"  {pcbnew.ToMM(t.GetLength()):5.1f} mm  ({pcbnew.ToMM(t.GetStart().x):.1f},{pcbnew.ToMM(t.GetStart().y):.1f})->({pcbnew.ToMM(t.GetEnd().x):.1f},{pcbnew.ToMM(t.GetEnd().y):.1f})")
