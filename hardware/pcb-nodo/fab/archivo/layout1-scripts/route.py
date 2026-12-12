"""Rutea cicg-trap.kicad_pcb en una sola capa (B.Cu) con Freerouting y guarda el resultado.

1. Toma cicg-trap.dsn (exportado por gen_pcb.py), deja F.Cu como plano (sin pistas) y da 1.0 mm a las redes de potencia.
2. Corre Freerouting 2.x sin interfaz.
3. Importa las pistas del .ses y corre DRC.
"""
import os
import re
import subprocess
import pcbnew
from pcbnew import FromMM as mm, VECTOR2I

POWER = ["+3V3", "+5V", "+5V_SERVO", "VBAT", "GND"]
FR = "/tmp/fr2.jar"

dsn = open("cicg-trap.dsn").read()
# GND se rutea como pista (clase potencia). Con NOPLANE=1 no se agrega el plano de GND
dsn = re.sub(r"\(layer F\.Cu\n\s*\(type signal\)\n\s*\(property\n\s*\(index 0\)\n\s*\)\n\s*\)\n\s*", "", dsn, count=1)
dsn = dsn.replace("(index 1)", "(index 0)", 1)
def _drop_fcu_shapes(t):
    out, i = [], 0
    while True:
        j = t.find("(shape (", i)
        if j < 0:
            out.append(t[i:])
            return "".join(out)
        depth, k = 0, j
        while True:
            depth += {"(": 1, ")": -1}.get(t[k], 0)
            k += 1
            if depth == 0:
                break
        blk = t[j:k]
        out.append(t[i:j])
        if " F.Cu " not in blk:
            out.append(blk)
        i = k


dsn = _drop_fcu_shapes(dsn).replace("(circle F.Cu", "(circle B.Cu")
if os.environ.get("NOGND"):
    # GND no se rutea: lo conecta el plano (con separacion grande) despues
    dsn = re.sub(r"\(net GND\n\s*\(pins [^)]*\)\n\s*\)\n\s*", "", dsn, count=1)
    dsn = re.sub(r"(\(class kicad_default \"\"[^(]*?)\bGND\b", r"\1", dsn, count=1, flags=re.S)
m = re.search(r'\(class kicad_default "" (.*?)\n\s*\(circuit', dsn, re.S)
nets = m.group(1).split()
# lineas de IO largas y en paralelo (extension y servo): separacion extra entre ellas
IO_CLR = os.environ.get("IO_CLR", "1200")
io = [n for n in nets if n.startswith(("EXP_", "SERVO_SIG"))]  # RFID no: J102 es de 2.0 mm, no deja salir con mas de 0.9
sig = [n for n in nets if n not in POWER and n not in io]
pwr = [n for n in nets if n in POWER]
block_end = dsn.index("\n", dsn.index("(clearance", m.end())) + 1
# cerrar el bloque de la clase por defecto con las redes de senal y agregar la clase de potencia
cls_start = m.start()
cls_end = dsn.index("\n    )", cls_start) + len("\n    )")
default_cls = dsn[cls_start:cls_end].replace(m.group(1), " ".join(sig))
power_cls = default_cls.replace('class kicad_default ""', 'class potencia').replace(" ".join(sig), " ".join(pwr)).replace("(width 800)", "(width %s)" % os.environ.get("PWR_W", "1200")).replace("(clearance 600.1)", "(clearance %s)" % os.environ.get("PWR_CLR", "600.1"))
io_cls = default_cls.replace('class kicad_default ""', 'class io').replace(" ".join(sig), " ".join(io)).replace("(clearance 600.1)", "(clearance %s)" % IO_CLR)
dsn = dsn[:cls_start] + default_cls + "\n    " + power_cls + "\n    " + io_cls + dsn[cls_end:]
open("/tmp/route.dsn", "w").write(dsn)

subprocess.run(["java", "-jar", FR, "--gui.enabled=false", "-de", "/tmp/route.dsn", "-do", "/tmp/route.ses", "-mp", "200"],
               check=True, capture_output=True)

ses = open("/tmp/route.ses").read()
res = float(re.search(r"\(resolution um (\d+)\)", ses).group(1))  # unidades por um
board = pcbnew.LoadBoard("cicg-trap.kicad_pcb")
for t in list(board.GetTracks()):
    board.Remove(t)
netinfo = {str(k): v for k, v in board.GetNetsByName().items()}
out = ses[ses.index("network_out"):]
count = 0
for nm in re.finditer(r'\(net ("?)([^\s"]+)\1\s(.*?)(?=\n      \(net |\Z)', out, re.S):
    net = netinfo[nm.group(2)]
    for w in re.finditer(r"\(path (\S+) (\d+)\s+([-\d\s]+)\)", nm.group(3)):
        layer = pcbnew.B_Cu if w.group(1) == "B.Cu" else pcbnew.F_Cu
        width = int(w.group(2)) / res
        xy = list(map(int, w.group(3).split()))
        pts = [(xy[i] / res / 1000, -xy[i + 1] / res / 1000) for i in range(0, len(xy), 2)]
        for a, b in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(VECTOR2I(mm(a[0]), mm(a[1])))
            t.SetEnd(VECTOR2I(mm(b[0]), mm(b[1])))
            t.SetWidth(mm(width / 1000))
            t.SetLayer(layer)
            t.SetNet(net)
            board.Add(t)
            count += 1
import os
if not os.environ.get("NOPLANE"):
    # plano de GND en B.Cu sobre toda la placa
    zone = pcbnew.ZONE(board)
    zone.SetLayer(pcbnew.B_Cu)
    zone.SetNet(netinfo["GND"])
    zone.SetLocalClearance(mm(0.8))
    zone.SetMinThickness(mm(0.6))
    zone.SetThermalReliefGap(mm(0.5))
    zone.SetThermalReliefSpokeWidth(mm(0.8))
    zone.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    ol = zone.Outline(); ol.NewOutline()
    _bb = board.GetBoardEdgesBoundingBox(); _X, _Y = pcbnew.ToMM(_bb.GetRight()), pcbnew.ToMM(_bb.GetBottom())
    for x, y in [(0.5, 0.5), (_X - 0.5, 0.5), (_X - 0.5, _Y - 0.5), (0.5, _Y - 0.5)]:
        ol.Append(mm(x), mm(y))
    board.Add(zone)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())

board.BuildConnectivity()
print("segmentos", count, "sin rutear", board.GetConnectivity().GetUnconnectedCount(True),
      "vias", sum(1 for t in board.GetTracks() if t.GetClass() == "PCB_VIA"),
      "en F.Cu", sum(1 for t in board.GetTracks() if t.GetLayer() == pcbnew.F_Cu))
pcbnew.SaveBoard("cicg-trap.kicad_pcb", board)
pcbnew.WriteDRCReport(board, "drc.rpt", pcbnew.EDA_UNITS_MILLIMETRES, True)
