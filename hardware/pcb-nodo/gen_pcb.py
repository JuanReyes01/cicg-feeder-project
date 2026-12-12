"""CICG Feeder Trap v0.1 - layout v3: colocacion + ruteo a mano (determinista) + serigrafia.
Genera cicg-trap-ruteada-sin-plano.kicad_pcb (sin plano). Luego: python3 plane.py ... agrega el plano de GND.

Una sola cara (B.Cu). Placa 115 x 75 mm (caja 120 x 80). Zona del lector RFID a la izquierda (sin componentes, sin plano).
Reglas de dibujo: solo tramos a 0/45/90 grados, entradas a los pads centradas, separacion pista-pista y pista-pad >= 1.0 mm
(salvo las salidas de los conectores de paso 2.0 mm, ~0.95 mm, limitadas por el propio conector).
Anchos: senal 0.8 | potencia (+5V, VBAT, +5V_SERVO, +3V3) 1.2 | GND 1.0 | rama del lector (+5V y GND desde C2) 0.8.
Uso: python3 gen_pcb.py   (lee la netlist de /tmp/net.txt generada desde cicg-trap.kicad_sch)
"""
import os, re
import pcbnew
from pcbnew import FromMM as mm, VECTOR2I

KLIB = "/usr/share/kicad/footprints/"
NET_FILE = "/tmp/net.txt"
OUT = "cicg-trap-ruteada-sin-plano.kicad_pcb"
CLR = 0.6          # separacion minima que verifica el DRC (los pads vecinos de un mismo conector estan a 0.7-0.84 mm)
W_SIG, W_PWR, W_GND = 0.8, 1.2, 1.0

BOARD = (0, 0, 115, 75)
HOLES = [(3.5, 3.5), (111.5, 3.5), (3.5, 71.5)]   # 3 x M3. La esquina inferior derecha la ocupa U4: un 4o hueco obliga a correr U3 bajo el lector

# ref -> (libreria, footprint, x, y, rot)
PLACE = {
    "J102": ("cicg.pretty", "PinSocket_1x06_P2.00mm_Vertical_RFID", 6.5, 34.0, 180),                                # pin1 LED abajo (y34), pin6 VCC arriba (y24)
    "J105": (KLIB + "Connector_PinHeader_2.54mm.pretty", "PinHeader_1x06_P2.54mm_Vertical", 12.0, 5.6, 90),   # fila horizontal arriba-izquierda
    "U1":   ("cicg.pretty", "ESP32_DevKit_30", 58.8, 28.3, 0),                                                   # pads x 46.1 / 71.5, pines y 10.52..46.08
    "U2":   (KLIB + "Module.pretty", "Adafruit_Feather", 101.0, 46.5, 180),                                      # pads x 80.68 / 101.0
    "U3":   ("cicg.pretty", "MT3608_USB", 71.96, 71.5, 180),                                                     # 5V logica: IN (71.96) / OUT (45.66)
    "U4":   ("cicg.pretty", "MT3608_USB", 83.76, 58.0, 0),                                                       # 5V servo: IN (83.76) / OUT (110.06)
    "J101": ("cicg.pretty", "JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal_oval", 76.96, 67.5, 0),                        # bateria, borde inferior
    "J103": (KLIB + "Connector_PinHeader_2.54mm.pretty", "PinHeader_1x03_P2.54mm_Vertical", 112.6, 48.0, 270),  # servo: 1 GND (112.6), 2 +5V (110.06), 3 SIG (107.52)
    "C1":   (KLIB + "Capacitor_THT.pretty", "CP_Radial_D8.0mm_P3.50mm", 110.06, 40.0, 90),                      # 470u: + abajo (y40) sobre la linea de +5V_SERVO, GND arriba (y36.5)
    "C2":   (KLIB + "Capacitor_THT.pretty", "CP_Radial_D6.3mm_P2.50mm", 39.9, 69.0, 90),                        # 100u: + sobre la linea de +5V (y69), GND arriba (y66.5)
}
# zona del lector: pines pegados al borde del lector, cuerpo 44 x 35 hacia la derecha; 15 mm mas alla de VCC, 30 mas alla de LED
_jx, _jy = PLACE["J102"][2], PLACE["J102"][3]
ZONE = (_jx - 1.5, _jy - 10 - 15, _jx + 36.5, _jy + 30)      # (5, 9, 43, 64)

# ---------------- netlist ----------------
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
    f.SetFPID(pcbnew.LIB_ID(os.path.basename(lib)[:-7], fp))     # apodo de libreria = nombre de la carpeta .pretty (ver fp-lib-table)
    f.SetReference(ref); f.SetPosition(VECTOR2I(mm(x), mm(y))); f.SetOrientationDegrees(rot)
    board.Add(f)
    for p in f.Pads():
        k = (ref, p.GetNumber())
        if k in pin_net: p.SetNet(nets[pin_net[k]])

board.FindFootprintByReference("U2").SetLocalClearance(0)   # la huella Adafruit_Feather trae (clearance 0.2): anularia la separacion del plano
# J102 y J101 (paso 2.0 mm) usan copias en cicg.pretty con pads ovalados (anillo 0.25 mm); J102 pin 2 (RXD, sin uso) es agujero sin cobre
# Pads mas generosos para placa de una cara (agujeros posiblemente sin metalizar): ovalados, alargados en el sentido
# perpendicular a la fila (entre pines vecinos no cabe mas cobre). Anillo 0.35 -> 0.60 en el eje largo. Medidas en el
# marco de la placa (ancho x, alto y); se convierten al marco de la huella segun su rotacion.
# Las huellas modificadas se guardan en cicg.pretty (nombre + sufijo) para que el DRC no las vea distintas a la libreria.
BIG_PADS = {"U1": (2.2, 1.7),                            # columnas verticales: mas ancho en x
            "J105": (1.7, 2.2), "J103": (1.7, 2.2),      # filas horizontales: mas alto en y
            "C1": (2.0, 2.0),                            # paso 3.5: redondo de 2.0 (anillo 0.6); 2.2 quedaria a 0.94 del puente de GND
            "C2": (2.2, 1.8)}                            # paso 2.5 en y: ovalado ancho en x (anillo 0.5 / 0.7)
import shutil, tempfile
_tmp = tempfile.mkdtemp(); _io = pcbnew.PCB_PLUGIN()
for ref, (w, h) in BIG_PADS.items():
    f = board.FindFootprintByReference(ref)
    if round(f.GetOrientationDegrees()) % 180 != 0: w, h = h, w
    for p in f.Pads():
        if p.GetAttribute() != pcbnew.PAD_ATTRIB_PTH: continue
        if p.GetShape() == pcbnew.PAD_SHAPE_RECT: pass                       # pin 1 cuadrado se queda cuadrado
        else: p.SetShape(pcbnew.PAD_SHAPE_OVAL if w != h else pcbnew.PAD_SHAPE_CIRCLE)
        p.SetSize(VECTOR2I(mm(w), mm(h)))
    name = f.GetFPID().GetLibItemName().wx_str()
    if not name.endswith("_CICG"): name += "_CICG"
    if ref in ("C1", "C2"):   # quitar el rayado del lado negativo (pisaria el pad); quedan el circulo y el "+"
        for it in [it for it in f.GraphicalItems() if it.GetLayer() == pcbnew.F_SilkS and it.GetShape() == pcbnew.SHAPE_T_SEGMENT]:
            f.RemoveNative(it)      # (Remove() corrompe los proxies de SWIG)
        f = board.FindFootprintByReference(ref)
    if ref == "U1":           # el rectangulo de serigrafia de la DevKit (+-14) tocaria la apertura de los pads de 2.2: se abre a +-14.3
        for it in f.GraphicalItems():
            if it.GetLayer() == pcbnew.F_SilkS and hasattr(it, "GetShape") and it.GetShape() == pcbnew.SHAPE_T_RECT:
                it.SetStart0(VECTOR2I(mm(-14.3), mm(-27))); it.SetEnd0(VECTOR2I(mm(14.3), mm(25.4))); it.SetDrawCoord()   # coords locales de la huella
    g2 = pcbnew.FOOTPRINT(f); g2.SetFPID(pcbnew.LIB_ID("cicg", name)); g2.SetReference("REF**")
    g2.SetPosition(VECTOR2I(0, 0)); g2.SetOrientationDegrees(0)
    for p in g2.Pads(): p.SetNetCode(0)
    _io.FootprintSave(_tmp, g2); shutil.copy(f"{_tmp}/{name}.kicad_mod", f"cicg.pretty/{name}.kicad_mod")
    f.SetFPID(pcbnew.LIB_ID("cicg", name))

def P(ref, n):
    p = board.FindFootprintByReference(ref).FindPadByNumber(str(n))
    return (pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y))

# ---------------- ruteo a mano ----------------
# cada ruta: (net, ancho, [puntos]) ; tramos consecutivos solo a 0/45/90
R = []
def route(net, w, pts): R.append((net, w, pts))

# --- lector (J102) -> U1 columna izquierda
route("RFID_LED", W_SIG, [P("J102", 1), (8.5, 34.0), (10.42, 35.92), P("U1", 5)])
route("RFID_TX",  W_SIG, [P("J102", 3), (8.5, 30.0), (11.88, 33.38), P("U1", 6)])
# +5V al lector entra por la izquierda (borde) a los pines 4 y 6; viene de abajo (U3) por el borde izquierdo
# Rama del lector (+5V y GND, ~150 mA) toda de 0.8 mm: entre los pines de 2.0 mm de J102 solo cabe 0.8 y asi no hay
# escalones de anchura; el unico cambio (1.2 -> 0.8) queda escondido bajo el pad de C2.
u3x, c2x = P("U3", 3)[0], P("C2", 1)[0]
route("+5V", W_PWR, [P("U3", 3), (u3x - 2.5, 69.0), P("C2", 1)])
route("+5V", W_SIG, [P("C2", 1), (6.5, 69.0), (3.5, 66.0), (3.5, 28.0), (3.5, 24.8)])
route("+5V", W_SIG, [(3.5, 28.0), P("J102", 4)])
route("+5V", W_SIG, [(3.5, 24.8), (4.3, 24.0), P("J102", 6)])
# GND del lector sale a la derecha, sube pegado al lector y cruza por encima de J105 hasta el plano
route("GND", W_SIG, [P("J102", 5), (8.5, 26.0), (9.5, 25.0), (9.5, 3.5), (10.5, 2.5), (30.0, 2.5)])
# --- expansion J105 -> U1 pines 10..14 (escalera: el pin de mas a la izquierda va al nivel mas bajo)
for k in range(1, 6):
    x0, y0 = P("J105", k); xe, ye = P("U1", 9 + k)
    route(f"EXP_GPIO{[32, 35, 34, 39, 36][k - 1]}", W_SIG, [(x0, y0), (x0, ye - 1.0), (x0 + 1.0, ye), (xe, ye)])
route("GND", W_GND, [P("J105", 6), (30.0, 5.6)])
# --- +5V troncal: U3 OUT+ -> U1 VIN, pasa a la derecha de U3 OUT- (bajo el modulo)
tx = u3x + 2.8                                   # sube bajo el cuerpo de U3, a la derecha de su columna OUT
route("+5V", W_PWR, [P("U3", 3), (tx - 1.0, 71.5), (tx, 70.5), (tx, 46.08 + abs(46.1 - tx)), P("U1", 1)])
# --- GND lado izquierdo: U1 pin 2 alimenta el plano interior (derecha) y, por la izquierda, U3 OUT- y C2
route("GND", W_GND, [P("U1", 2), (52.0, 43.54), (53.0, 44.54), (53.0, 47.5)])     # baja por debajo de la franja de la senal del servo
gx = u3x - 2.5                                   # baja a la izquierda de la columna OUT de U3
route("GND", W_GND, [P("U1", 2), (gx + 1.0, 43.54), (gx, 44.54), (gx, 66.5 - (gx - c2x)), P("C2", 2)])
route("GND", W_GND, [(gx, 57.3 - (u3x - gx)), P("U3", 4)])
route("GND", W_GND, [P("U1", 17), (67.3, 43.54), (66.3, 42.54), (66.3, 39.5)])   # sube por encima de la franja de +3V3
# --- servo: U1 GPIO13 (columna izquierda) -> por el interior de la DevKit -> sale por debajo -> J103 pin 3 (entra desde abajo)
s3x = P("J103", 3)[0]; YS = 48.8    # a 1.1 mm del pad inferior del Feather; deja 2.8 mm de plano entre su franja y el pad VBAT de U4
route("SERVO_SIG", W_SIG, [P("U1", 3), (57.0, 41.0), (58.0, 42.0), (58.0, YS - 1.0), (59.0, YS), (s3x - 0.8, YS), P("J103", 3)])
# --- +3V3: U1 pin 16 -> U2 pin 2 (entra por la izquierda, esquivando el pad 1)
route("+3V3", W_PWR, [P("U1", 16), (96.0, 46.08), (98.12, 43.96), P("U2", 2)])
# --- SPI: salen a la derecha, bajan por la ranura entre U1 y U2, van por el canal bajo U2 y suben por dentro de U2
def spi(net, u1pin, u2pin, xa, ych, xb):
    x0, y0 = P("U1", u1pin); xe, ye = P("U2", u2pin)
    route(net, W_SIG, [(x0, y0), (xa - 1.0, y0), (xa, y0 + 1.0), (xa, ych - 1.0), (xa + 1.0, ych),
                       (xb - 1.0, ych), (xb, ych - 1.0), (xb, ye + 1.0), (xb + 1.0, ye), (xe, ye)])
# orden de las tres lineas (invariante en un haz plano): la de arriba en U1 (pin 25) llega al pad de arriba en U2 (13)
spi("SPI_MISO", 25, 13, 77.75, 38.8, 92.5)
spi("SPI_MOSI", 24, 12, 75.95, 40.8, 94.5)
spi("SPI_SCK",  22, 11, 74.15, 42.8, 96.5)
route("SD_CS", W_SIG, [P("U1", 26), (78.3, 20.68), (78.72, 21.1), P("U2", 22)])
route("I2C_SCL", W_SIG, [P("U1", 29), (75.4, 13.06), (77.52, 10.94), P("U2", 18)])
route("I2C_SDA", W_SIG, [P("U1", 30), (72.9, 10.52), (75.02, 8.4), P("U2", 17)])
# --- bateria -> entradas de los dos reguladores
# Una sola anchura desde el centro del pad (sin escalones): el extremo de la pista queda debajo del propio pad, asi que el
# cobre real frente al pin vecino del JST es el borde del pad, no el de la pista.
j1x = P("J101", 1)[0]
route("VBAT", W_PWR, [P("J101", 1), (j1x - 4.0, 71.5), P("U3", 1)])
route("VBAT", W_PWR, [P("J101", 1), (j1x - 0.8, 66.7), (j1x - 0.8, 65.6), P("U4", 1)])
# --- salida servo: U4 OUT+ -> J103 pin 2 -> C1
route("+5V_SERVO", W_PWR, [P("U4", 3), P("J103", 2), P("C1", 1)])   # una sola recta vertical
# GND de J103: baja a U4 OUT- y sube al plano de la columna derecha. Es el PUENTE entre las dos mitades del plano:
# la senal del servo cruza la cintura entre U2 y U4 y parte el plano en mitad superior e inferior (una sola capa).
j1gx = P("J103", 1)[0]
# El puente entre las dos mitades del plano: baja desde la mitad superior (y=32), pasa por J103 pin 1 y termina DENTRO de la
# mitad inferior (y=65), sin entrar a ningun pad: asi C1 GND y U4 OUT- quedan con su termico limpio de 4 radios.
route("GND", W_GND, [(j1gx, 31.0), P("J103", 1), (j1gx, 65.0)])
# --- GND de la bateria: el pad VBAT vecino (2.0 mm) deja el plano fuera del alcance del termico: sale por pista al plano
route("GND", W_GND, [P("J101", 2), (P("J101", 2)[0] + 5.5, 67.5)])
# --- barra de GND que une las dos mitades inferiores del plano (U3 | U4), a ras del borde del plano bajo la senal del servo:
#     entre esa franja y el pad VBAT de U4 el plano queda angosto, y la apertura morfologica de plane.py lo cortaria.
Y_BAR_TOP = YS + W_SIG / 2 + 2.5          # borde superior = borde del plano (separacion 2.5 de la senal del servo)
W_BAR = 3.2                                # borde inferior a 2.1 mm del pad VBAT de U4
route("GND", W_BAR, [(70.0, Y_BAR_TOP + W_BAR / 2), (95.0, Y_BAR_TOP + W_BAR / 2)])
# --- GND del Feather: pin 4 sale a la derecha hasta el plano de la columna derecha
route("GND", W_GND, [P("U2", 4), (103.5, 38.88), (106.2, 36.18), (106.2, 33.0)])  # sube entre la columna de U2 y C1, lejos del pad + de C1

def ang_ok(a, b):
    dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1])
    return dx < 1e-6 or dy < 1e-6 or abs(dx - dy) < 1e-6
for net, w, pts in R:
    for a, b in zip(pts, pts[1:]):
        assert ang_ok(a, b), (net, a, b)
        if abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-6: continue
        t = pcbnew.PCB_TRACK(board); t.SetStart(VECTOR2I(mm(a[0]), mm(a[1]))); t.SetEnd(VECTOR2I(mm(b[0]), mm(b[1])))
        t.SetWidth(mm(w)); t.SetLayer(pcbnew.B_Cu); t.SetNet(nets[net]); board.Add(t)

# ---------------- serigrafia ----------------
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

# J102: etiqueta por pin a la derecha del pad
names = {"1": "LED", "2": "--", "3": "TX", "4": "5V", "5": "GND", "6": "VCC"}
for p in board.FindFootprintByReference("J102").Pads():
    silk(names[p.GetNumber() or "2"], pcbnew.ToMM(p.GetPosition().x) + 2.3, pcbnew.ToMM(p.GetPosition().y), 0.9, just="left")   # el pin 2 (agujero sin cobre) no tiene numero
silk("J102 RFID 2mm", _jx + 2.0, _jy + 3.2, 1.0, just="left")
for yy in (_jy - 10.0 - 1.6, _jy + 1.6):   # extremos del zocalo
    ln = pcbnew.PCB_SHAPE(board); ln.SetShape(pcbnew.SHAPE_T_SEGMENT); ln.SetLayer(pcbnew.F_SilkS); ln.SetWidth(mm(0.15))
    ln.SetStart(VECTOR2I(mm(_jx - 1.0), mm(yy))); ln.SetEnd(VECTOR2I(mm(_jx + 1.0), mm(yy))); board.Add(ln)
rect(*ZONE)
silk("ZONA LECTOR RFID", (ZONE[0] + ZONE[2]) / 2 + 2, (ZONE[1] + ZONE[3]) / 2 + 4, 1.3)
silk("44 x 35 mm, sin componentes", (ZONE[0] + ZONE[2]) / 2 + 2, (ZONE[1] + ZONE[3]) / 2 + 6.6, 0.9)
silk("CICG Feeder Trap v0.1", (ZONE[0] + ZONE[2]) / 2 + 2, (ZONE[1] + ZONE[3]) / 2 + 11, 1.3)

# J105: etiquetas sobre cada pin (entre el pin y el borde), girado 90, texto termina justo arriba del pad
for p in board.FindFootprintByReference("J105").Pads():
    px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
    silk(["IO32", "IO35", "IO34", "IO39", "IO36", "GND"][int(p.GetNumber()) - 1], px, py - 1.75, 0.7, rot=90, just="left")
silk("J105 EXP", 29.5, 5.6 + 0.35, 0.9, just="left")
# J103: etiquetas bajo cada pin, girado 90, texto empieza justo debajo del pad
for p in board.FindFootprintByReference("J103").Pads():
    px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
    silk(["GND", "5V", "SIG"][int(p.GetNumber()) - 1], px, py + 1.75, 0.7, rot=90, just="right")
silk("J103 SERVO", 110.06, 54.2, 0.9)

# J101: polaridad y nombre arriba del cuerpo del conector
silk("J101 BAT", PLACE["J101"][2] + 1.0, PLACE["J101"][3] - 4.6, 0.8)
for p in board.FindFootprintByReference("J101").Pads():
    silk("+" if p.GetNetname() == "VBAT" else "-", pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y) - 3.0, 1.0)

# MT3608: etiquetas propias (la huella trae texto que queda al reves cuando gira 180)
for ref, t in {"U3": "U3  5V LOGICA", "U4": "U4  5V SERVO"}.items():
    f = board.FindFootprintByReference(ref)
    for it in f.GraphicalItems():
        if it.GetClass() in ("FP_TEXT", "PCB_TEXT") and it.GetLayer() == pcbnew.F_SilkS: it.SetVisible(False)
    pn = {"1": "IN+", "2": "IN-", "3": "OUT+", "4": "OUT-"}
    s = 1 if f.GetOrientationDegrees() == 0 else -1
    cx = pcbnew.ToMM(f.GetPosition().x) + s * 13.15; cy = pcbnew.ToMM(f.GetPosition().y) + s * 7.1
    for p in f.Pads():
        px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y); inward = 1 if px < cx else -1
        silk(pn[p.GetNumber()], px + inward * 2.0, py, 0.9, just="left" if inward > 0 else "right")
    silk(t, cx, cy, 1.0)
    silk("USB", pcbnew.ToMM(f.GetPosition().x) + s * 2.4, cy, 0.9, rot=90)
silk("C1", PLACE["C1"][2] - 5.4, PLACE["C1"][3] - 1.75, 0.9); silk("C2", PLACE["C2"][2] - 5.0, PLACE["C2"][3] - 1.25, 0.9)
silk("U1 DEVKIT ESP32", PLACE["U1"][2], PLACE["U1"][3], 1.1)
silk("U2 ADALOGGER", PLACE["U2"][2] - 10.16, PLACE["U2"][3] - 19.0, 1.0, rot=90)

# ---------------- contorno, agujeros, zonas sin relleno ----------------
x0, y0, x1, y1 = BOARD
rect(x0, y0, x1, y1, layer=pcbnew.Edge_Cuts, w=0.1)
for i, (hx, hy) in enumerate(HOLES, 1):
    h = pcbnew.FootprintLoad(KLIB + "MountingHole.pretty", "MountingHole_3.2mm_M3"); h.SetFPID(pcbnew.LIB_ID("MountingHole", "MountingHole_3.2mm_M3"))
    h.SetPosition(VECTOR2I(mm(hx), mm(hy))); h.SetReference(f"H{i}"); h.Reference().SetVisible(False); board.Add(h)

def keepout(name, bx0, by0, bx1, by1):
    k = pcbnew.ZONE(board); k.SetIsRuleArea(True); k.SetDoNotAllowCopperPour(True)
    k.SetDoNotAllowTracks(False); k.SetDoNotAllowVias(False); k.SetDoNotAllowPads(False); k.SetDoNotAllowFootprints(False)
    k.SetLayer(pcbnew.B_Cu); k.SetZoneName(name)
    o = k.Outline(); o.NewOutline()
    for x, y in [(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)]: o.Append(mm(x), mm(y))
    board.Add(k)
# sin plano bajo el lector RFID (bobina de 125 kHz: el cobre debajo la desintoniza), con 1 mm de margen, ni en la franja
# que queda debajo/junto a el (entre la +5V del borde y el troncal de +5V): solo se uniria al plano por los termicos de C2 y U3
keepout("sin_plano_lector", ZONE[0] - 1.0, ZONE[1] - 1.0, P("U1", 1)[0] + 1.1 + 2.5, BOARD[3])   # borde alineado con la franja de la columna izquierda de U1 (x = 49.7)
keepout("sin_plano_esquina_J105", 0, 0, 28.05, 8.0)
# franja sin plano a lo largo de cada columna de pines de U1 y U2 (= separacion del plano, 2.5): el borde del plano queda
# recto junto a las filas, sin lenguetas entre pines, y las pistas de GND entran a un borde recto
for ref in ("U1", "U2"):
    cols = {}
    for p in board.FindFootprintByReference(ref).Pads(): cols.setdefault(round(pcbnew.ToMM(p.GetPosition().x), 2), []).append(p)
    for cx, pads in cols.items():
        ys = [pcbnew.ToMM(p.GetPosition().y) for p in pads]
        hx = max(pcbnew.ToMM(p.GetBoundingBox().GetWidth()) for p in pads) / 2 + 2.5
        hy = max(pcbnew.ToMM(p.GetBoundingBox().GetHeight()) for p in pads) / 2 + 2.5
        keepout(f"sin_plano_columna_{ref}_{cx}", cx - hx, min(ys) - hy, cx + hx, max(ys) + hy)   # hasta 2.5 mm mas alla del pin 6: los 6 pines de J105 quedan fuera del plano, borde recto

# ---------------- reglas ----------------
ds = board.GetDesignSettings()
ds.SetCopperLayerCount(2)
nc = ds.m_NetSettings.m_DefaultNetClass
nc.SetTrackWidth(mm(W_SIG)); nc.SetClearance(mm(CLR)); nc.SetViaDiameter(mm(1.6)); nc.SetViaDrill(mm(0.8))
ds.m_TrackMinWidth = mm(W_SIG - 0.05); ds.m_MinClearance = mm(CLR)
ds.m_SolderMaskExpansion = mm(0.15); ds.m_SolderMaskMinWidth = mm(0.25)
ds.m_MinSilkTextHeight = mm(0.7); ds.m_MinSilkTextThickness = mm(0.12)

# tabla de librerias del proyecto (para que KiCad encuentre las huellas al abrir el proyecto)
libs = sorted({os.path.basename(l)[:-7] for l, *_ in PLACE.values()} | {"MountingHole"})
with open("fp-lib-table", "w") as fh:
    fh.write("(fp_lib_table\n  (version 7)\n")
    for n in libs:
        uri = "${KIPRJMOD}/cicg.pretty" if n == "cicg" else "${KICAD7_FOOTPRINT_DIR}/%s.pretty" % n
        fh.write('  (lib (name "%s")(type "KiCad")(uri "%s")(options "")(descr ""))\n' % (n, uri))
    fh.write(")\n")
pcbnew.SaveBoard(OUT, board)
b2 = pcbnew.LoadBoard(OUT); b2.BuildConnectivity()
print("placed", len(PLACE), "nets", len(nets), "tracks", len(list(b2.GetTracks())), "sin conectar", b2.GetConnectivity().GetUnconnectedCount(True))
