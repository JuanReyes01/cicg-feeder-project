"""Genera el esquemático KiCad 7 de la placa de la trampa CICG (v0.1).

Estilo: cada pin lleva un trazo corto y una etiqueta de red; los pines sin uso llevan no-connect.
"""
import uuid

U = lambda: str(uuid.uuid4())
ROOT = U()
PROJECT = "cicg-trap"
FS = "(effects (font (size 1.27 1.27)))"
FSH = "(effects (font (size 1.27 1.27)) hide)"

# --- definiciones de símbolos: nombre -> (ref, footprint, ancho, pines_izq, pines_der)
# cada pin: (numero, nombre)
SYMS = {
    "ESP32_DevKit_30": ("U", "cicg:ESP32_DevKit_30", 20.32,
        [("1", "VIN"), ("2", "GND"), ("3", "GPIO13"), ("4", "GPIO12"), ("5", "GPIO14"), ("6", "GPIO27"),
         ("7", "GPIO26"), ("8", "GPIO25"), ("9", "GPIO33"), ("10", "GPIO32"), ("11", "GPIO35"),
         ("12", "GPIO34"), ("13", "GPIO39"), ("14", "GPIO36"), ("15", "EN")],
        [("16", "3V3"), ("17", "GND"), ("18", "GPIO15"), ("19", "GPIO2"), ("20", "GPIO4"), ("21", "GPIO16"),
         ("22", "GPIO17"), ("23", "GPIO5"), ("24", "GPIO18"), ("25", "GPIO19"), ("26", "GPIO21"),
         ("27", "GPIO3_RX0"), ("28", "GPIO1_TX0"), ("29", "GPIO22"), ("30", "GPIO23")]),
    "Adalogger_FeatherWing": ("U", "Module:Adafruit_Feather", 20.32,
        [("1", "RST"), ("2", "3V"), ("3", "AREF"), ("4", "GND"), ("5", "A0"), ("6", "A1"), ("7", "A2"),
         ("8", "A3"), ("9", "A4"), ("10", "A5"), ("11", "SCK"), ("12", "MOSI"), ("13", "MISO"),
         ("14", "RX"), ("15", "TX"), ("16", "NC")],
        [("17", "SDA"), ("18", "SCL"), ("19", "5"), ("20", "6"), ("21", "9"), ("22", "10_SD_CS"),
         ("23", "11"), ("24", "12"), ("25", "13"), ("26", "USB"), ("27", "EN"), ("28", "BAT")]),
    "MT3608_Module": ("U", "cicg:MT3608_USB", 15.24,
        [("1", "VIN+"), ("2", "VIN-")], [("3", "VOUT+"), ("4", "VOUT-")]),
    "Conn_PH_02": ("J", "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical", 7.62,
        [("1", "1"), ("2", "2")], []),
    "Header_06": ("J", "Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical", 7.62,
        [("1", "1"), ("2", "2"), ("3", "3"), ("4", "4"), ("5", "5"), ("6", "6")], []),
    "Header_07": ("J", "Connector_PinHeader_2.54mm:PinHeader_1x07_P2.54mm_Vertical", 7.62,
        [("1", "1"), ("2", "2"), ("3", "3"), ("4", "4"), ("5", "5"), ("6", "6"), ("7", "7")], []),
    "Header_03": ("J", "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical", 7.62,
        [("1", "1"), ("2", "2"), ("3", "3")], []),
    "CP": ("C", "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm", 7.62, [("1", "+"), ("2", "-")], []),
    "CP_small": ("C", "Capacitor_THT:CP_Radial_D6.3mm_P2.50mm", 7.62, [("1", "+"), ("2", "-")], []),
    "Socket_06_2mm": ("J", "Connector_PinSocket_2.00mm:PinSocket_1x06_P2.00mm_Vertical", 7.62,
        [("1", "1"), ("2", "2"), ("3", "3"), ("4", "4"), ("5", "5"), ("6", "6")], []),
    "R": ("R", "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", 7.62,
        [("1", "1"), ("2", "2")], []),
}


def sym_def(name):
    ref, fp, w, left, right = SYMS[name]
    n = max(len(left), len(right))
    h = (n + 1) * 2.54
    top = h / 2
    out = [f'(symbol "cicg:{name}" (pin_names (offset 1.016)) (in_bom yes) (on_board yes)',
           f'(property "Reference" "{ref}" (at 0 {top + 2.54:.2f} 0) {FS})',
           f'(property "Value" "{name}" (at 0 {-top - 2.54:.2f} 0) {FS})',
           f'(property "Footprint" "{fp}" (at 0 {-top - 5.08:.2f} 0) {FSH})',
           f'(property "Datasheet" "" (at 0 0 0) {FSH})',
           f'(symbol "{name}_0_1" (rectangle (start {-w/2:.2f} {top:.2f}) (end {w/2:.2f} {-top:.2f}) '
           f'(stroke (width 0.254) (type default)) (fill (type background))))',
           f'(symbol "{name}_1_1"']
    for side, pins in ((-1, left), (1, right)):
        for i, (num, pname) in enumerate(pins):
            y = top - 2.54 * (i + 1)
            x = side * (w / 2 + 2.54)
            ang = 0 if side < 0 else 180
            out.append(f'(pin passive line (at {x:.2f} {y:.2f} {ang}) (length 2.54) '
                       f'(name "{pname}" {FS}) (number "{num}" {FS}))')
    out.append('))')
    return "\n".join(out), {num: ((-1 if (num, p) in left else 1) * (w / 2 + 2.54),
                                  top - 2.54 * ((left if (num, p) in left else right).index((num, p)) + 1),
                                  (num, p) in left)
                            for num, p in left + right}


DEFS = {k: sym_def(k) for k in SYMS}
items = []


def place(name, ref, value, X, Y, nets):
    """nets: num -> netname | None (no-connect)."""
    _, pinpos = DEFS[name]
    ref0, fp, *_ = SYMS[name]
    top = max(abs(p[1]) for p in pinpos.values()) + 2.54
    s = [f'(symbol (lib_id "cicg:{name}") (at {X:.2f} {Y:.2f} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid {U()})',
         f'(property "Reference" "{ref}" (at {X:.2f} {Y - top - 1.27:.2f} 0) {FS})',
         f'(property "Value" "{value}" (at {X:.2f} {Y + top + 1.27:.2f} 0) {FS})',
         f'(property "Footprint" "{fp}" (at {X:.2f} {Y:.2f} 0) {FSH})',
         f'(property "Datasheet" "" (at {X:.2f} {Y:.2f} 0) {FSH})']
    for num in pinpos:
        s.append(f'(pin "{num}" (uuid {U()}))')
    s.append(f'(instances (project "{PROJECT}" (path "/{ROOT}" (reference "{ref}") (unit 1)))))')
    items.append("\n".join(s))
    for num, (px, py, is_left) in pinpos.items():
        wx, wy = X + px, Y - py
        net = nets.get(num)
        if net is None:
            items.append(f'(no_connect (at {wx:.2f} {wy:.2f}) (uuid {U()}))')
            continue
        d = -5.08 if is_left else 5.08
        ex = wx + d
        items.append(f'(wire (pts (xy {wx:.2f} {wy:.2f}) (xy {ex:.2f} {wy:.2f})) (stroke (width 0) (type default)) (uuid {U()}))')
        ang, just = (180, "right") if is_left else (0, "left")
        items.append(f'(label "{net}" (at {ex:.2f} {wy:.2f} {ang}) (effects (font (size 1.27 1.27)) (justify {just} bottom)) (uuid {U()}))')


def text(t, x, y, size=2.0):
    items.append(f'(text "{t}" (at {x:.2f} {y:.2f} 0) (effects (font (size {size} {size})) (justify left bottom)) (uuid {U()}))')


# ---------------- instancias ----------------
GND = "GND"
esp = {"1": "+5V", "2": GND, "3": "SERVO_SIG", "5": "RFID_LED", "6": "RFID_TX",
       "10": "EXP_GPIO32", "11": "EXP_GPIO35", "12": "EXP_GPIO34", "13": "EXP_GPIO39", "14": "EXP_GPIO36",
       "16": "+3V3", "17": GND,
       "22": "SPI_SCK", "24": "SPI_MOSI", "25": "SPI_MISO", "26": "SD_CS", "29": "I2C_SCL", "30": "I2C_SDA"}
place("ESP32_DevKit_30", "U1", "ESP32 DevKit v1 (30 pines)", 101.6, 101.6,
      {str(i): esp.get(str(i)) for i in range(1, 31)})

ada = {"2": "+3V3", "4": GND, "11": "SPI_SCK", "12": "SPI_MOSI", "13": "SPI_MISO",
       "17": "I2C_SDA", "18": "I2C_SCL", "22": "SD_CS"}
place("Adalogger_FeatherWing", "U2", "Adalogger FeatherWing (SD + PCF8523)", 203.2, 101.6,
      {str(i): ada.get(str(i)) for i in range(1, 29)})

place("MT3608_Module", "U3", "MT3608 5V logica + lector", 76.2, 190.5,
      {"1": "VBAT", "2": GND, "3": "+5V", "4": GND})
place("MT3608_Module", "U4", "MT3608 5V servo", 76.2, 228.6,
      {"1": "VBAT", "2": GND, "3": "+5V_SERVO", "4": GND})
place("Conn_PH_02", "J101", "BAT - LiPo 1S (JST-PH 2)", 30.48, 190.5, {"1": "VBAT", "2": GND})
place("CP_small", "C2", "100uF 25V", 127.0, 190.5, {"1": "+5V", "2": GND})
place("CP", "C1", "470uF 16V", 127.0, 228.6, {"1": "+5V_SERVO", "2": GND})
place("Socket_06_2mm", "J102", "RFID -> lector J3 (regleta hembra 1x6 paso 2.0 mm)", 190.5, 200.66,
      {"1": "RFID_LED", "2": None, "3": "RFID_TX", "4": "+5V", "5": GND, "6": "+5V"})
place("Header_03", "J103", "SERVO (GND, +5V, senal)", 279.4, 190.5,
      {"1": GND, "2": "+5V_SERVO", "3": "SERVO_SIG"})

place("Header_06", "J105", "EXP (GPIO32, GPIO35, GPIO34, GPIO39, GPIO36, GND)", 279.4, 241.3,
      {"1": "EXP_GPIO32", "2": "EXP_GPIO35", "3": "EXP_GPIO34", "4": "EXP_GPIO39", "5": "EXP_GPIO36", "6": GND})

text("CICG Feeder Trap v0.1 - esquematico", 20.32, 20.32, 3.0)
text("Power: LiPo 1S -> U3 (5V: ESP32 VIN + lector) y U4 (5V solo servo, aislado del lector). 3V3 sale del regulador de la DevKit hacia el Adalogger.", 20.32, 27.94)
text("J102 RFID, mismo orden que el J3 del lector: 1 LED, 2 RXD (sin uso), 3 TXD, 4 on/off (fijo a +5V, lector siempre encendido), 5 GND, 6 +VCC.", 20.32, 33.02)
text("VERIFICAR antes de fabricar: polaridad de J101, orden de pines de J102 contra el J3 del lector, polaridad +/- de los MT3608, pin 16 del Feather.", 20.32, 38.10)
text("Firmware [env:trap] (pines elegidos para rutear en una capa): -DREADER_LED_GPIO=14 -DREADER_RX_GPIO=27 -DSERVO_GPIO=13 -DSD_CS_GPIO=21 -DSD_SCK_GPIO=17 -DSD_MOSI_GPIO=18 -DSD_MISO_GPIO=19 -DRTC_SDA_GPIO=23 -DRTC_SCL_GPIO=22", 20.32, 53.34)
text("J105: expansion generica; GPIO34/35/36/39 son solo entrada (ADC1), GPIO32 entrada/salida.", 20.32, 58.42)
text("Nomenclatura: J1xx = conectores de esta placa. J3/J4 a secas = conectores de la placa del lector.", 20.32, 48.26)

lib = "\n".join(d for d, _ in DEFS.values())
sch = f"""(kicad_sch (version 20230121) (generator eeschema)
(uuid {ROOT})
(paper "A3")
(title_block (title "CICG trampa RFID - placa nodo") (date "2026-10-13") (rev "0.1"))
(lib_symbols
{lib}
)
{chr(10).join(items)}
(sheet_instances (path "/" (page "1")))
)
"""
open("cicg-trap.kicad_sch", "w").write(sch)

# libreria de simbolos standalone (para editar despues)
lib_std = "\n".join(d for d, _ in DEFS.values()).replace('(symbol "cicg:', '(symbol "')
open("cicg.kicad_sym", "w").write(f"(kicad_symbol_lib (version 20220914) (generator cicg)\n{lib_std}\n)\n")
open("sym-lib-table", "w").write('(sym_lib_table\n  (lib (name "cicg")(type "KiCad")(uri "${KIPRJMOD}/cicg.kicad_sym")(options "")(descr ""))\n)\n')
open("fp-lib-table", "w").write('(fp_lib_table\n  (lib (name "cicg")(type "KiCad")(uri "${KIPRJMOD}/cicg.pretty")(options "")(descr ""))\n)\n')
open("cicg-trap.kicad_pro", "w").write('{"meta": {"filename": "cicg-trap.kicad_pro", "version": 1}}\n')
print("ok")
