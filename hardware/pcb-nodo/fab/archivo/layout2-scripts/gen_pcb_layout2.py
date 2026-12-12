"""CICG Feeder Trap v0.1 - layout v2 (desde cero). Genera cicg-trap.kicad_pcb (sin rutear) + cicg-trap.dsn.

Una sola cara (B.Cu). Placa 115 x 75 mm (caja 120 x 80). Zona del lector RFID a la izquierda.
Colocacion pensada para que las pistas de potencia no crucen los conectores:
  - J102 (lector) borde izquierdo, VCC arriba / LED abajo; zona libre 38 x 55 mm a su derecha.
  - J105 (expansion) franja superior izquierda, sobre la zona.
  - U1 DevKit al centro-izquierda; U2 Adalogger al centro-derecha.
  - U3 (5V logica) debajo de U1; U4 (5V servo) debajo de U2; J101 (bateria) abajo entre los dos, cable hacia abajo.
  - J103 (servo) y C1 en la columna derecha, junto a la salida de U4.
Uso: python3 gen_pcb.py   (variables: CLR separacion DRC [0.9], W pista senal [0.8])
"""
import os, re, json
import pcbnew
from pcbnew import FromMM as mm, VECTOR2I

KLIB = "/usr/share/kicad/footprints/"
NET_FILE = "/tmp/net.txt"
CLR = float(os.environ.get("CLR", "0.6"))     # separacion minima que verifica el DRC (las de 2.0 mm imponen ~0.95 al salir del pad)
W = float(os.environ.get("W", "0.8"))         # ancho de pista de senal (potencia: 1.2 en route.py)

BOARD = (0, 0, 115, 75)
HOLES = [(3.5, 3.5), (111.5, 3.5), (3.5, 71.5)]

# ref -> (libreria, footprint, x, y, rot)
PLACE = {
    "J102": (KLIB + "Connector_PinSocket_2.00mm.pretty", "PinSocket_1x06_P2.00mm_Vertical", 6.5, 34.0, 180),  # pin1 LED abajo (y34), pin6 VCC arriba (y24)
    "J105": (KLIB + "Connector_PinHeader_2.54mm.pretty", "PinHeader_1x06_P2.54mm_Vertical", 12.0, 5.0, 90),   # fila horizontal arriba-izquierda
    "U1":   ("cicg.pretty", "ESP32_DevKit_30", 58.8, 28.3, 0),                                                   # pads x 46.1 / 71.5, pines y 10.5..46.1
    "U2":   (KLIB + "Module.pretty", "Adafruit_Feather", 100.32, 46.5, 180),                                     # pads x 80 / 100.32, pin1 abajo-derecha
    "U3":   ("cicg.pretty", "MT3608_USB", 73.0, 71.5, 180),                                                      # 5V logica, debajo de U1: OUT a la izquierda
    "U4":   ("cicg.pretty", "MT3608_USB", 84.8, 58.0, 0),                                                        # 5V servo, debajo de U2: OUT a la derecha
    "J101": (KLIB + "Connector_JST.pretty", "JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal", 78.0, 67.5, 0),          # bateria, borde inferior, cable hacia abajo
    "J103": (KLIB + "Connector_PinHeader_2.54mm.pretty", "PinHeader_1x03_P2.54mm_Vertical", 112.6, 48.0, 270),  # servo, columna derecha; pin 1 GND a la derecha, pin 3 SIG a la izquierda
    "C1":   (KLIB + "Capacitor_THT.pretty", "CP_Radial_D8.0mm_P3.50mm", 108.5, 36.5, 90),                       # 470u salida servo
    "C2":   (KLIB + "Capacitor_THT.pretty", "CP_Radial_D6.3mm_P2.50mm", 40.5, 70.0, 90),                        # 100u salida logica
}
if os.environ.get("LAYOUT"):
    _l = json.load(open(os.environ["LAYOUT"]))
    for k, v in _l.get("place", {}).items():
        lib, fp, *_ = PLACE[k]; PLACE[k] = (lib, fp, *v)
    BOARD = tuple(_l.get("board", BOARD)); HOLES = [tuple(h) for h in _l.get("holes", HOLES)]

# zona del lector: pines pegados al borde del lector, cuerpo 44 x 35 hacia la derecha; 15 mm mas alla de VCC, 30 mas alla de LED
_jx, _jy = PLACE["J102"][2], PLACE["J102"][3]            # pin 1 (LED)
ZONE = (_jx - 1.5, _jy - 10 - 15, _jx + 36.5, _jy + 30)  # x0, y0, x1, y1

# --- netlist (kicadsexpr)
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
    ni = pcbnew.NETINFO_ITEM(board, n); board.Add(ni); nets[n] = ni

for ref, (lib, fp, x, y, rot) in PLACE.items():
    f = pcbnew.FootprintLoad(lib, fp); assert f, (lib, fp)
    f.SetReference(ref); f.SetPosition(VECTOR2I(mm(x), mm(y))); f.SetOrientationDegrees(rot)
    board.Add(f)
    for p in f.Pads():
        k = (ref, p.GetNumber())
        if k in pin_net: p.SetNet(nets[pin_net[k]])

# pads de los conectores de paso 2.0 mm: alargados perpendicular a la fila para dejar mas cobre entre pines
from pads2mm import set_pads_2mm
set_pads_2mm(board, bool(os.environ.get("REAL_PADS")))
# condensadores: pad de GND en solido al plano (se decide en plane.py), nada aqui

# --- serigrafia
def silk(t, x, y, size=1.0, rot=0, just=None):
    tx = pcbnew.PCB_TEXT(board); tx.SetText(t); tx.SetLayer(pcbnew.F_SilkS)
    tx.SetPosition(VECTOR2I(mm(x), mm(y))); tx.SetTextSize(VECTOR2I(mm(size), mm(size)))
    tx.SetTextThickness(mm(0.15 if size < 1.2 else 0.2)); tx.SetTextAngleDegrees(rot)
    if just == "left": tx.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    elif just == "right": tx.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_RIGHT)
    board.Add(tx)
def rect(x0, y0, x1, y1, layer=pcbnew.F_SilkS, w=0.15):
    for a, b in [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]:
        ln = pcbnew.PCB_SHAPE(board); ln.SetShape(pcbnew.SHAPE_T_SEGMENT)
        ln.SetStart(VECTOR2I(mm(a[0]), mm(a[1]))); ln.SetEnd(VECTOR2I(mm(b[0]), mm(b[1])))
        ln.SetLayer(layer); ln.SetWidth(mm(w)); board.Add(ln)

for ref in PLACE: board.FindFootprintByReference(ref).Reference().SetVisible(False)

# J102: etiqueta por pin a la derecha
for p in board.FindFootprintByReference("J102").Pads():
    names = {"1": "LED", "2": "--", "3": "TX", "4": "5V", "5": "GND", "6": "VCC"}
    silk(names[p.GetNumber()], pcbnew.ToMM(p.GetPosition().x) + 2.2, pcbnew.ToMM(p.GetPosition().y), 0.9, just="left")
silk("J102 RFID 2mm", _jx + 2.0, _jy + 3.0, 1.0, just="left")
rect(*ZONE)
silk("ZONA LECTOR RFID", (ZONE[0] + ZONE[2]) / 2 + 2, (ZONE[1] + ZONE[3]) / 2 + 2, 1.3)
silk("44 x 35 mm, sin componentes", (ZONE[0] + ZONE[2]) / 2 + 2, (ZONE[1] + ZONE[3]) / 2 + 4.6, 0.9)
silk("CICG Feeder Trap v0.1", (ZONE[0] + ZONE[2]) / 2 + 2, (ZONE[1] + ZONE[3]) / 2 + 9, 1.3)

# J105 / J103 (filas horizontales): etiqueta girada debajo de cada pin
for ref, names, title in [("J105", ["IO32", "IO35", "IO34", "IO39", "IO36", "GND"], "J105 EXP"),
                          ("J103", ["GND", "+5V", "SIG"], "J103 SERVO")]:
    f = board.FindFootprintByReference(ref); xs = []
    for p in f.Pads():
        px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y); xs.append(px)
        silk(names[int(p.GetNumber()) - 1], px, py + 2.0, 0.8, rot=90)
    silk(title, (min(xs) + max(xs)) / 2, PLACE[ref][3] - 2.0, 0.9)

# J101
j = board.FindFootprintByReference("J101")
silk("J101 BAT", PLACE["J101"][2] + 1.0, PLACE["J101"][3] - 3.2, 0.8)
for p in j.Pads():
    silk("+" if p.GetNetname() == "VBAT" else "-", pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y) - 1.7, 0.9)

# MT3608: etiquetas propias derechas (la huella trae texto que queda al reves cuando gira 180)
for ref, t in {"U3": "U3  5V LOGICA", "U4": "U4  5V SERVO"}.items():
    f = board.FindFootprintByReference(ref)
    for it in f.GraphicalItems():
        if it.GetClass() in ("FP_TEXT", "PCB_TEXT") and it.GetLayer() == pcbnew.F_SilkS: it.SetVisible(False)
    names = {"1": "IN+", "2": "IN-", "3": "OUT+", "4": "OUT-"}
    cx = pcbnew.ToMM(f.GetPosition().x) + (13.15 if f.GetOrientationDegrees() == 0 else -13.15)
    cy = pcbnew.ToMM(f.GetPosition().y) + (7.1 if f.GetOrientationDegrees() == 0 else -7.1)
    for p in f.Pads():
        px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y); inward = 1 if px < cx else -1
        silk(names[p.GetNumber()], px + inward * 1.9, py, 0.9, just="left" if inward > 0 else "right")
    silk(t, cx, cy, 1.0)
    silk("USB", pcbnew.ToMM(f.GetPosition().x) + (2.4 if f.GetOrientationDegrees() == 0 else -2.4), cy, 0.9, rot=90)
silk("C1", PLACE["C1"][2] - 5.2, PLACE["C1"][3] - 1.7, 0.9); silk("C2", PLACE["C2"][2] - 5.0, PLACE["C2"][3] - 1.2, 0.9)
silk("U1 DEVKIT ESP32", PLACE["U1"][2], PLACE["U1"][3], 1.1)
silk("U2 ADALOGGER", PLACE["U2"][2] - 10.16, PLACE["U2"][3] - 19.0, 1.0, rot=90)

# pistas semilla (fijas para el ruteador): salidas de J102 hacia el lado correcto
#   +5V entra por la izquierda a los pines 4 y 6; GND (pin 5) sale a la derecha; asi no se cruzan
SEED = [("+5V", [(6.5, 28.0), (3.5, 28.0), (3.5, 24.0), (6.5, 24.0)], 1.0),
        ("GND", [(6.5, 26.0), (10.0, 26.0)], 1.0),
        # SERVO_SIG: U1 pin 20 (GPIO4, columna derecha) -> interior de U1 -> canal bajo U1/U2 -> J103 pin 3
        ("SERVO_SIG", [(71.5, 35.92), (69.0, 35.92), (69.0, 50.5), (107.52, 50.5), (107.52, 48.0)], 0.8),
        # tramos cortos de GND desde los pines que el plano no puede tocar (vecinos a 2.54 mm) hasta donde si hay plano
        ("GND", [(46.1, 43.54), (52.5, 43.54)], 1.0),      # U1 pin 2 -> interior de U1
        ("GND", [(100.32, 38.88), (105.0, 38.88)], 1.0),   # U2 pin 4 -> columna derecha
        ("GND", [(112.6, 48.0), (112.6, 44.5)], 1.0),      # J103 pin 1 -> arriba, columna derecha
        ("GND", [(24.7, 5.0), (27.5, 5.0)], 1.0)]          # J105 pin 6 -> franja superior
for netname, pts, w in SEED:
    for a, b in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board); t.SetStart(VECTOR2I(mm(a[0]), mm(a[1]))); t.SetEnd(VECTOR2I(mm(b[0]), mm(b[1])))
        t.SetWidth(mm(w)); t.SetLayer(pcbnew.B_Cu); t.SetNet(nets[netname]); board.Add(t)

# contorno y agujeros
x0, y0, x1, y1 = BOARD
rect(x0, y0, x1, y1, layer=pcbnew.Edge_Cuts, w=0.1)
for i, (hx, hy) in enumerate(HOLES, 1):
    h = pcbnew.FootprintLoad(KLIB + "MountingHole.pretty", "MountingHole_3.2mm_M3")
    h.SetPosition(VECTOR2I(mm(hx), mm(hy))); h.SetReference(f"H{i}"); h.Reference().SetVisible(False); board.Add(h)

# reglas
ds = board.GetDesignSettings()
ds.SetCopperLayerCount(2)
nc = ds.m_NetSettings.m_DefaultNetClass
nc.SetTrackWidth(mm(W)); nc.SetClearance(mm(CLR)); nc.SetViaDiameter(mm(1.6)); nc.SetViaDrill(mm(0.8))
ds.m_TrackMinWidth = mm(W - 0.05); ds.m_MinClearance = mm(CLR)
ds.m_SolderMaskExpansion = mm(0.15); ds.m_SolderMaskMinWidth = mm(0.25)

pcbnew.SaveBoard("cicg-trap.kicad_pcb", board)
ok = pcbnew.ExportSpecctraDSN(pcbnew.LoadBoard("cicg-trap.kicad_pcb"), "cicg-trap.dsn")
print("placed", len(PLACE), "nets", len(nets), "dsn", ok, "zone", ZONE)
