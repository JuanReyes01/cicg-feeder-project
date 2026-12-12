"""CICG Feeder Trap v0.1. Genera el PCB (una capa, B.Cu) de la placa de trampa CICG a partir del netlist del esquemático.

Uso: python3 gen_pcb.py  -> cicg-trap.kicad_pcb (sin rutear) + cicg-trap.dsn para Freerouting
"""
import re
import pcbnew
from pcbnew import FromMM as mm, VECTOR2I

KLIB = "/usr/share/kicad/footprints/"
NET_FILE = "/tmp/net.txt"

# ref -> (libreria, footprint, x, y, rot)
PLACE = {
    # zona del lector RFID a la izquierda (x 6..44, y 20..75); TX rodea J102 por la izquierda; lo alto empieza en x 43; arriba queda un canal para VBAT
    # J102 girado 180: pin 6 (VCC) arriba, pin 1 (LED) abajo, visto desde arriba con el lector boca arriba
    "J102": (KLIB + "Connector_PinSocket_2.00mm.pretty", "PinSocket_1x06_P2.00mm_Vertical", 7.5, 45, 180),
    # franja superior izquierda, fuera de la zona del lector
    "J101": (KLIB + "Connector_JST.pretty", "JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal", 41.0, 7.5, 180),  # borde de arriba, cable hacia arriba, junto a U4
    "C1": (KLIB + "Capacitor_THT.pretty", "CP_Radial_D8.0mm_P3.50mm", 39.5, 16.95, 90),  # debajo de J101, junto al OUT+ de U4
    "J105": (KLIB + "Connector_PinHeader_2.54mm.pretty", "PinHeader_1x06_P2.54mm_Vertical", 11.0, 9.0, 90),
    "J103": (KLIB + "Connector_PinHeader_2.54mm.pretty", "PinHeader_1x03_P2.54mm_Vertical", 27.4, 9.0, 90),
    # modulos (misma distribucion de antes, corrida 23.8 mm a la derecha)
    "U4": ("cicg.pretty", "MT3608_USB", 72.8, 16.7, 180),
    "U3": ("cicg.pretty", "MT3608_USB", 78.3, 2.5, 0),
    "U1": ("cicg.pretty", "ESP32_DevKit_30", 58.8, 46.8, 0),
    "U2": (KLIB + "Module.pretty", "Adafruit_Feather", 102.8, 64.2, 180),
    "C2": (KLIB + "Capacitor_THT.pretty", "CP_Radial_D6.3mm_P2.50mm", 110.0, 26, 90),
}
BOARD = (0, 0, 114.5, 75)  # x0, y0, x1, y1 en mm (caja de 120 x 80: 2.75 mm libres por lado a lo largo, 2.5 a lo alto)
HOLES = [(3.5, 3.5), (111.0, 3.5), (3.5, 71.5), (111.0, 71.5)]

import json, os
if os.environ.get("LAYOUT"):
    _l = json.load(open(os.environ["LAYOUT"]))
    for k, v in _l.get("place", {}).items():
        lib, fp, *_ = PLACE[k]
        PLACE[k] = (lib, fp, *v)
    BOARD = tuple(_l.get("board", BOARD))
    HOLES = [tuple(h) for h in _l.get("holes", HOLES)]

# --- netlist (formato kicadsexpr exportado por kicad-cli)
txt = open(NET_FILE).read()
pin_net = {}
for m in re.finditer(r'\(net \(code "\d+"\) \(name "([^"]+)"\)(.*?)\)\s*\)(?=\s*\(net|\s*\)\s*\)\s*$)', txt, re.S):
    name = m.group(1).lstrip("/")
    for ref, pin in re.findall(r'\(ref "([^"]+)"\) \(pin "([^"]+)"', m.group(2)):
        if not name.startswith("unconnected"):
            pin_net[(ref, pin)] = name

board = pcbnew.BOARD()
nets = {}
for n in sorted(set(pin_net.values())):
    ni = pcbnew.NETINFO_ITEM(board, n)
    board.Add(ni)
    nets[n] = ni

for ref, (lib, fp, x, y, rot) in PLACE.items():
    f = pcbnew.FootprintLoad(lib, fp)
    assert f, (lib, fp)
    f.SetReference(ref)
    f.SetPosition(VECTOR2I(mm(x), mm(y)))
    f.SetOrientationDegrees(rot)
    board.Add(f)
    for p in f.Pads():
        k = (ref, p.GetNumber())
        if k in pin_net:
            p.SetNet(nets[pin_net[k]])

# serigrafia: etiqueta por pin y por grupo, para que se lea sin el esquematico
def silk(t, x, y, size=1.0, rot=0, just=None):
    tx = pcbnew.PCB_TEXT(board)
    tx.SetText(t)
    tx.SetLayer(pcbnew.F_SilkS)
    tx.SetPosition(VECTOR2I(mm(x), mm(y)))
    tx.SetTextSize(VECTOR2I(mm(size), mm(size)))
    tx.SetTextThickness(mm(0.15 if size < 1.2 else 0.2))
    tx.SetTextAngleDegrees(rot)
    if just == "left":
        tx.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    elif just == "right":
        tx.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_RIGHT)
    board.Add(tx)

PIN_LABELS = {
    "J105": ["IO36", "IO39", "IO34", "IO35", "IO32", "GND"],  # GND a la derecha, junto al GND de J103
    "J103": ["GND", "+5V", "SIG"],
    "J102": ["LED", "--", "TX", "5V", "GND", "5V"],
}
for ref, names in PIN_LABELS.items():
    f = board.FindFootprintByReference(ref)
    f.Reference().SetVisible(False)
    horiz = abs(f.GetOrientationDegrees()) == 90
    for p in f.Pads():
        i = int(p.GetNumber()) - 1
        px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
        if horiz:   # fila horizontal: etiqueta encima de cada pin, girada
            silk(names[i], px, py + 1.6, 0.8, rot=90, just="right")
        else:
            silk(names[i], px + 1.8, py, 0.9, just="left")
for ref, t in {"J105": "J105 EXP", "J103": "J103 SERVO"}.items():
    f = board.FindFootprintByReference(ref)
    xs = [pcbnew.ToMM(p.GetPosition().x) for p in f.Pads()]
    silk(t, (min(xs) + max(xs)) / 2, PLACE[ref][3] + 7.8, 0.8)
# zona del lector RFID (44 x 35 mm, pines pegados a un borde): 30 mm del lado LED, 15 mm del lado VCC, 35 + 1.5 mm hacia adentro
_jx, _jy = PLACE["J102"][2], PLACE["J102"][3]
_x0, _x1, _y0, _y1 = _jx - 1.5, _jx + 36.5, _jy - 10 - 15, min(_jy + 30, BOARD[3] - 0.3)  # 15 mm del lado VCC (arriba), 30 del lado LED (abajo)
for a, b in [((_x0, _y0), (_x1, _y0)), ((_x1, _y0), (_x1, _y1)), ((_x1, _y1), (_x0, _y1)), ((_x0, _y1), (_x0, _y0))]:
    ln = pcbnew.PCB_SHAPE(board)
    ln.SetShape(pcbnew.SHAPE_T_SEGMENT)
    ln.SetStart(VECTOR2I(mm(a[0]), mm(a[1])))
    ln.SetEnd(VECTOR2I(mm(b[0]), mm(b[1])))
    ln.SetLayer(pcbnew.F_SilkS)
    ln.SetWidth(mm(0.15))
    board.Add(ln)
silk("J102 RFID 2mm", _jx + 7.5, _jy - 5, 1.0, just="left")
silk("ZONA LECTOR RFID", (_x0 + _x1) / 2, _y0 + 9, 1.2)
silk("44 x 35 mm, sin componentes", (_x0 + _x1) / 2, _y0 + 11.5, 0.9)
j = board.FindFootprintByReference("J101")
j.Reference().SetVisible(False)
silk("J101 BAT", 36.0, 3.0, 0.8, just="right")
silk("-", 39.0, 10.2, 1.0)
silk("+", 41.0, 10.2, 1.0)
for ref, t in {"U3": "U3  5V LOGICA", "U4": "U4  5V SERVO"}.items():
    f = board.FindFootprintByReference(ref)
    f.Reference().SetVisible(False)
    # etiquetas del modulo derechas en la placa (U4 va rotado 180): se ocultan las de la huella y se ponen en la placa
    for it in f.GraphicalItems():
        if it.GetClass() in ("FP_TEXT", "PCB_TEXT") and it.GetLayer() == pcbnew.F_SilkS:
            it.SetVisible(False)
    names = {"1": "IN+", "2": "IN-", "3": "OUT+", "4": "OUT-"}
    cx = pcbnew.ToMM(f.GetPosition().x) + (13.15 if f.GetOrientationDegrees() == 0 else -13.15)
    for p in f.Pads():
        px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
        inward = 1 if px < cx else -1
        tx = pcbnew.PCB_TEXT(board); tx.SetText(names[p.GetNumber()]); tx.SetLayer(pcbnew.F_SilkS)
        tx.SetTextSize(VECTOR2I(mm(0.9), mm(0.9))); tx.SetTextThickness(mm(0.15))
        tx.SetPosition(VECTOR2I(mm(px + inward * 1.8), mm(py)))
        tx.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT if inward > 0 else pcbnew.GR_TEXT_H_ALIGN_RIGHT)
        board.Add(tx)
    usbx = pcbnew.ToMM(f.GetPosition().x) + (2.4 if f.GetOrientationDegrees() == 0 else -2.4)
    silk("USB", usbx, pcbnew.ToMM(f.GetPosition().y) + (7.1 if f.GetOrientationDegrees() == 0 else -7.1), 0.9, rot=90)
    bb = f.GetBoundingBox(False, False)
    silk(t, pcbnew.ToMM(bb.Centre().x), pcbnew.ToMM(bb.Centre().y) + (2.5 if f.GetOrientationDegrees() == 0 else -2.5), 1.0)

title = pcbnew.PCB_TEXT(board)
title.SetText("CICG Feeder Trap v0.1")
title.SetLayer(pcbnew.F_SilkS)
title.SetPosition(VECTOR2I(mm(110.1), mm(50)))
title.SetTextAngleDegrees(90)
title.SetTextSize(VECTOR2I(mm(1.3), mm(1.3)))
title.SetTextThickness(mm(0.2))
board.Add(title)

for ref in ("C1", "C2", "U2", "U1"):
    board.FindFootprintByReference(ref).Reference().SetVisible(False)
silk("C1", 34.0, 13.0, 0.9)
silk("C2", 110.0, 31.4, 1.0)
silk("U1 DEVKIT ESP32", PLACE["U1"][2], PLACE["U1"][3], 1.1)
silk("U2 ADALOGGER", 106.7, 50.0, 1.0, rot=90)

# contorno
x0, y0, x1, y1 = BOARD
for a, b in [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]:
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(VECTOR2I(mm(a[0]), mm(a[1])))
    s.SetEnd(VECTOR2I(mm(b[0]), mm(b[1])))
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(mm(0.1))
    board.Add(s)

# agujeros M3
for i, (hx, hy) in enumerate(HOLES, 1):
    h = pcbnew.FootprintLoad(KLIB + "MountingHole.pretty", "MountingHole_3.2mm_M3")
    h.SetPosition(VECTOR2I(mm(hx), mm(hy)))
    h.SetReference(f"H{i}")
    h.Reference().SetVisible(False)
    board.Add(h)

# reglas: una capa (B.Cu), para taller local con fotolito: separacion 0.6 mm, pista 0.8 mm (potencia 1.2), plano a 0.8 mm
ds = board.GetDesignSettings()
ds.SetCopperLayerCount(2)
nc = ds.m_NetSettings.m_DefaultNetClass
nc.SetTrackWidth(mm(0.8))
nc.SetClearance(mm(0.6))
nc.SetViaDiameter(mm(1.6))
nc.SetViaDrill(mm(0.8))
ds.m_TrackMinWidth = mm(0.8)
ds.m_MinClearance = mm(0.6)
# mascara (solo B.Mask, lado de soldadura): 0.1 mm de holgura alrededor de cada pad para tolerar
# el desalineado de fabricacion local; puente minimo de 0.2 mm (entre pads mas juntos se abre de corrido)
ds.m_SolderMaskExpansion = mm(0.1)
ds.m_SolderMaskMinWidth = mm(0.2)
# pads de GND de C1/C2 unidos al plano en solido (sin alivio termico): las pistas vecinas dejaban un solo radio
for _r in ("C1", "C2"):
    for _p in board.FindFootprintByReference(_r).Pads():
        if _p.GetNetname() == "GND":
            _p.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
# pads del JST de bateria agrandados (venian de 1.2 mm con anillo de 0.2 mm): mas faciles de soldar a mano
for pd in board.FindFootprintByReference("J101").Pads():
    pd.SetSize(VECTOR2I(mm(1.4), mm(2.0)))  # 2.0 mm de paso: 0.6 mm entre pads

pcbnew.SaveBoard("cicg-trap.kicad_pcb", board)
ok = pcbnew.ExportSpecctraDSN(pcbnew.LoadBoard("cicg-trap.kicad_pcb"), "cicg-trap.dsn")
print("placed", len(PLACE), "nets", len(nets), "dsn", ok)
