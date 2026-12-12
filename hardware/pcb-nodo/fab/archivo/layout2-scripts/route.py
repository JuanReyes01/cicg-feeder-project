"""Rutea cicg-trap.kicad_pcb en una sola capa (B.Cu) con Freerouting. El plano de GND lo agrega plane.py despues.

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
ROUTE_CLR = os.environ.get("ROUTE_CLR", "1000")   # separacion que usa el ruteador (um); el DRC de KiCad usa CLR de gen_pcb.py
PWR_W = os.environ.get("PWR_W", "1200")           # ancho de pistas de potencia (um); senal = W de gen_pcb.py
if os.environ.get("NOGND"):
    # GND no se rutea: lo conecta el plano (plane.py) y se revisa lo que falte
    dsn = re.sub(r"\(net GND\n\s*\(pins [^)]*\)\n\s*\)\n\s*", "", dsn, count=1)
    dsn = re.sub(r"(\(class kicad_default \"\"[^(]*?)\bGND\b", r"\1", dsn, count=1, flags=re.S)
m = re.search(r'\(class kicad_default "" (.*?)\n\s*\(circuit', dsn, re.S)
nets = m.group(1).split()
sig = [n for n in nets if n not in POWER]
pwr = [n for n in nets if n in POWER]
cls_start = m.start()
cls_end = dsn.index("\n    )", cls_start) + len("\n    )")
# separacion entre pistas y todo lo demas = ROUTE_CLR; entre pines de un mismo conector se acepta 0.6 (lo impone el paso de 2.0 / 2.54 mm)
default_cls = re.sub(r"\(clearance [\d.]+\)", "(clearance %s)\n        (clearance 600 (type pin_pin))" % ROUTE_CLR, dsn[cls_start:cls_end].replace(m.group(1), " ".join(sig)))
power_cls = re.sub(r"\(width \d+\)", "(width %s)" % PWR_W, default_cls.replace('class kicad_default ""', 'class potencia').replace(" ".join(sig), " ".join(pwr)))
dsn = dsn[:cls_start] + default_cls + "\n    " + power_cls + dsn[cls_end:]
# las pistas que ya trae la placa (semillas de gen_pcb.py) quedan fijas
dsn = dsn.replace("(type route)", "(type protect)")
# las pistas que ya trae la placa (semillas de gen_pcb.py) quedan fijas
dsn = dsn.replace("(type route)", "(type protect)")
RT = os.environ.get("RTMP", "/tmp")
open(RT + "/route.dsn", "w").write(dsn)
subprocess.run(["java", "-jar", FR, "--gui.enabled=false", "-de", RT + "/route.dsn", "-do", RT + "/route.ses", "-mp", "200"],
               check=True, capture_output=True)

ses = open(RT + "/route.ses").read()
res = float(re.search(r"\(resolution um (\d+)\)", ses).group(1))  # unidades por um
board = pcbnew.LoadBoard("cicg-trap.kicad_pcb")
for t in list(board.GetTracks()):
    board.RemoveNative(t)   # Remove() corrompe los proxies SWIG en KiCad 7
netinfo = {}  # se resuelve con FindNet por nombre (GetNetsByName falla a veces en SWIG)
out = ses[ses.index("network_out"):]
count = 0
for nm in re.finditer(r'\(net ("?)([^\s"]+)\1\s(.*?)(?=\n      \(net |\Z)', out, re.S):
    net = board.FindNet(nm.group(2)); assert net, nm.group(2)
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
board.BuildConnectivity()
print("segmentos", count, "sin rutear", board.GetConnectivity().GetUnconnectedCount(True),
      "vias", sum(1 for t in board.GetTracks() if t.GetClass() == "PCB_VIA"),
      "en F.Cu", sum(1 for t in board.GetTracks() if t.GetLayer() == pcbnew.F_Cu))
pcbnew.SaveBoard("cicg-trap.kicad_pcb", board)
# medidas reales de los pads de 2.0 mm, sobre una carga limpia de la placa
from pads2mm import set_pads_2mm
board = pcbnew.LoadBoard("cicg-trap.kicad_pcb"); set_pads_2mm(board, True); board.BuildConnectivity()
pcbnew.SaveBoard("cicg-trap.kicad_pcb", board)
pcbnew.WriteDRCReport(board, "drc.rpt", pcbnew.EDA_UNITS_MILLIMETRES, True)
