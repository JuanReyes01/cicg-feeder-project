"""Inserto de dos niveles para la caja de componentes del CICG.

Caja de carton: piso interior 235 x 145 mm, 80 mm de alto.
4 modulos impresos en PLA: 2 de abajo (44 mm) y 2 bandejas (31 mm), cada uno 232 x 71 mm.
Coordenadas locales de cada modulo: x 0..232 (largo), y 0..71 (y=0 es la pared que da a la caja), z hacia arriba.
"""
import json
import math
from functools import reduce
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import Manifold

OUT = Path(__file__).parent / "out"
OUT.mkdir(exist_ok=True)

# ---------------- parametros ----------------
CAJA = (235.0, 145.0, 80.0)      # interior medido en el piso
HOLG_CAJA = 1.5                  # por lado
L, W = 232.0, 71.0               # huella de cada modulo
T = 1.2                          # paredes (2 perimetros con boquilla 0.6)
PISO = 1.2
H_ABAJO = 44.0
H_BANDEJA = 31.0
LLAVE_H = 2.5                    # pestana de ubicacion sobre el divisor
LLAVE_HOLG = 0.4                 # juego "libre" por lado
X0, X1 = T, L - T                # interior en x: 1.2..230.8
Y0, Y1 = T, W - T                # interior en y: 1.2..69.8

SEG = 64


def caja(x0, y0, z0, x1, y1, z1):
    return Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))


def cil_z(cx, cy, z0, h, r, seg=SEG):
    return Manifold.cylinder(h, r, r, seg).translate((cx, cy, z0))


def cil_x(x0, cy, cz, length, r):
    # cilindro a lo largo de x: (x,y,z) -> (z, y, -x) con rotacion de 90 grados en y
    return Manifold.cylinder(length, r, r, SEG).rotate((0, 90, 0)).translate((x0, cy, cz))


def unir(lst):
    return reduce(lambda a, b: a + b, lst)


def vol(m):
    return m.volume() if hasattr(m, "volume") else m.get_properties().volume


def cascaron(h):
    return caja(0, 0, 0, L, W, h) - caja(X0, Y0, PISO, X1, Y1, h + 1)


def mano(x0, x1, yc, zc):
    """Agujero de mano tipo estadio 40 x 16 a traves de un muro que corre en y."""
    r = 8.0
    return unir([
        caja(x0 - 1, yc - 12, zc - r, x1 + 1, yc + 12, zc + r),
        cil_x(x0 - 1, yc - 12, zc, x1 - x0 + 2, r),
        cil_x(x0 - 1, yc + 12, zc, x1 - x0 + 2, r),
    ])


# ---------------- modulo A: abajo, atras ----------------
SERVO_PASO, SERVO_HUECO, N_SERVO = 15.2, 14.0, 9
FILA_Y = (17.95, 53.05)          # centro del cuerpo de cada fila (orejas a 0.5 de las paredes)
ALETA_L, ALETA_H = 18.0, 20.0
D1 = (136.8, 138.0)              # divisor servos | pestillos (x)
PEST_DIV = (183.9, 185.1)        # divisor entre los dos pestillos (x)
D2 = (46.6, 47.8)                # divisor pestillos | tornilleria (y)
K1 = (D1[0], 30.0, D1[1], 40.0)  # pestana sobre D1: x0, y0, x1, y1
K2 = (138.6, D2[0], 148.6, D2[1])  # pestana sobre D2
MUESCA_PEST = [(149.95, 171.95), (196.9, 218.9)]  # dedos por D2, en x
MUESCA_PEST_Z = 15.0


def modulo_a():
    m = cascaron(H_ABAJO)
    partes = []
    for fy in FILA_Y:
        for i in range(N_SERVO - 1):
            x = X0 + i * SERVO_PASO + SERVO_HUECO
            partes.append(caja(x, fy - ALETA_L / 2, 0, x + (SERVO_PASO - SERVO_HUECO), fy + ALETA_L / 2, PISO + ALETA_H))
    partes.append(caja(D1[0], Y0, 0, D1[1], Y1, H_ABAJO))
    partes.append(caja(PEST_DIV[0], Y0, 0, PEST_DIV[1], D2[0], H_ABAJO))
    partes.append(caja(D1[1], D2[0], 0, X1, D2[1], H_ABAJO))
    for k in (K1, K2):
        partes.append(caja(k[0], k[1], H_ABAJO - 0.01, k[2], k[3], H_ABAJO + LLAVE_H))
    m = m + unir(partes)
    # muescas para meter los dedos a los pestillos desde la tornilleria
    for x0, x1 in MUESCA_PEST:
        m = m - caja(x0, D2[0] - 1, MUESCA_PEST_Z, x1, D2[1] + 1, H_ABAJO + 1)
    return m


# ---------------- modulo B: abajo, adelante ----------------
EXTRAS_X1 = 183.2
D3 = (183.2, 184.4)              # extras/regletas | frasco (x)
D4 = (51.2, 52.4)                # extras | regletas (y)
K3 = (D3[0], 30.0, D3[1], 40.0)
K4 = (20.0, D4[0], 30.0, D4[1])
FRASCO_C = ((D3[1] + X1) / 2, (Y0 + Y1) / 2)
FRASCO_R_HUECO = 17.5            # frasco de 34 mm de diametro
ANILLO_T, ANILLO_H = 1.6, 20.0


def modulo_b():
    m = cascaron(H_ABAJO)
    partes = [
        caja(D3[0], Y0, 0, D3[1], Y1, H_ABAJO),
        caja(X0, D4[0], 0, D3[0], D4[1], H_ABAJO),
        cil_z(*FRASCO_C, 0, PISO + ANILLO_H, FRASCO_R_HUECO + ANILLO_T) - cil_z(*FRASCO_C, PISO, ANILLO_H + 1, FRASCO_R_HUECO),
    ]
    for k in (K3, K4):
        partes.append(caja(k[0], k[1], H_ABAJO - 0.01, k[2], k[3], H_ABAJO + LLAVE_H))
    return m + unir(partes)


# ---------------- bandeja C: arriba, atras (sobre A) ----------------
TAG = (160.0, 1.0, 23.0)         # largo, espesor, alto
TAG_HOLG_CARA, TAG_HOLG_PUNTA = 0.4, 0.5
TAG_GAP = (Y0, Y0 + TAG[1] + 2 * TAG_HOLG_CARA)          # 1.2..3.0
TAG_MURO = (TAG_GAP[1], TAG_GAP[1] + T)                   # 3.0..4.2
TAG_LARGO = TAG[0] + 2 * TAG_HOLG_PUNTA                   # 161
TAG_X = (116.0 - TAG_LARGO / 2, 116.0 + TAG_LARGO / 2)    # 35.5..196.5
TAG_PISO = 5.0
CHAFLAN = 0.8
VENTANA_X, VENTANA_Z = (102.5, 122.5), 12.0
YC0 = TAG_MURO[1]                                         # interior util de la bandeja C en y: 4.2..69.8
ESP_PASO, ESP_HUECO, N_ESP = 16.2, 15.0, 6
ESP_Y = (YC0, YC0 + 53.0)                                 # 4.2..57.2
ALETA_ESP_H = 10.0
W1 = (97.2, 98.4)
ASA_C = (126.7, 129.1)
W2 = (157.4, 158.6)
IP_COSTILLA = ((YC0 + Y1) / 2 - 0.6, (YC0 + Y1) / 2 + 0.6)  # 36.4..37.6
COSTILLA_H = 10.0
ASA_ZC = H_BANDEJA - 5.0 - 8.0                             # centro del agujero de mano


def ranura_llave(k):
    h = LLAVE_HOLG
    return caja(k[0] - h, k[1] - h, -1, k[2] + h, k[3] + h, PISO + 1)


def chaflan_tag():
    # prisma trapezoidal en (y,z) extruido en x: boca de la ranura del tag
    from manifold3d import CrossSection
    zt = H_BANDEJA + 0.01
    prof = CrossSection([[
        (TAG_GAP[0] - CHAFLAN, zt), (TAG_GAP[1] + CHAFLAN, zt),
        (TAG_GAP[1], zt - CHAFLAN), (TAG_GAP[0], zt - CHAFLAN)]])
    ext = prof.extrude(TAG_X[1] - TAG_X[0])  # perfil en (x,y)=(y,z), extruido en z
    mat = [[0, 0, 1, TAG_X[0]], [1, 0, 0, 0], [0, 1, 0, 0]]
    return ext.transform(mat)


def bandeja_c():
    m = cascaron(H_BANDEJA)
    partes = [
        caja(X0, TAG_MURO[0], 0, X1, TAG_MURO[1], H_BANDEJA),                       # muro interior de la ranura
        caja(X0, TAG_GAP[0], 0, TAG_X[0], TAG_GAP[1], H_BANDEJA),                    # tope izquierdo
        caja(TAG_X[1], TAG_GAP[0], 0, X1, TAG_GAP[1], H_BANDEJA),                    # tope derecho
        caja(TAG_X[0] - 0.01, TAG_GAP[0], 0, TAG_X[1] + 0.01, TAG_GAP[1], PISO + TAG_PISO),  # piso elevado
        caja(W1[0], YC0, 0, W1[1], Y1, H_BANDEJA),
        caja(ASA_C[0], YC0, 0, ASA_C[1], Y1, H_BANDEJA),
        caja(W2[0], YC0, 0, W2[1], Y1, H_BANDEJA),
        caja(X0, ESP_Y[1], 0, W1[0], ESP_Y[1] + T, PISO + ALETA_ESP_H),              # costilla al final de las ESP32
        caja(W2[1], IP_COSTILLA[0], 0, X1, IP_COSTILLA[1], PISO + COSTILLA_H),
    ]
    for i in range(N_ESP - 1):
        x = X0 + i * ESP_PASO + ESP_HUECO
        partes.append(caja(x, ESP_Y[0], 0, x + (ESP_PASO - ESP_HUECO), ESP_Y[1], PISO + ALETA_ESP_H))
    m = m + unir(partes)
    m = m - mano(ASA_C[0], ASA_C[1], (YC0 + Y1) / 2, ASA_ZC)
    m = m - chaflan_tag()
    m = m - caja(VENTANA_X[0], -1, VENTANA_Z, VENTANA_X[1], TAG_MURO[1], H_BANDEJA + 1)
    for k in (K1, K2):
        m = m - ranura_llave(k)
    return m


# ---------------- bandeja D: arriba, adelante (sobre B) ----------------
CUB = 56.2
D_DIV = [(X0 + CUB, X0 + CUB + T)]
ASA_D = (D_DIV[0][1] + CUB, D_DIV[0][1] + CUB + 2.4)
D_DIV.append((ASA_D[1] + CUB, ASA_D[1] + CUB + T))


def bandeja_d():
    m = cascaron(H_BANDEJA)
    partes = [caja(a, Y0, 0, b, Y1, H_BANDEJA) for a, b in D_DIV]
    partes.append(caja(ASA_D[0], Y0, 0, ASA_D[1], Y1, H_BANDEJA))
    m = m + unir(partes)
    m = m - mano(ASA_D[0], ASA_D[1], (Y0 + Y1) / 2, ASA_ZC)
    for k in (K3, K4):
        m = m - ranura_llave(k)
    return m


# ---------------- piezas de referencia (coordenadas locales) ----------------
def servo(cx, cy, z0):
    return unir([
        caja(cx - 6.1, cy - 11.4, z0, cx + 6.1, cy + 11.4, z0 + 22.7),
        caja(cx - 6.1, cy - 16.25, z0 + 15.7, cx + 6.1, cy + 16.25, z0 + 18.2),
        cil_z(cx, cy - 5.5, z0 + 22.7, 4.3, 5.9, 20),
        cil_z(cx, cy - 5.5, z0 + 27.0, 4.0, 2.4, 12),
    ])


def refs_a():
    servos = [servo(X0 + i * SERVO_PASO + SERVO_HUECO / 2, fy, PISO) for fy in FILA_Y for i in range(N_SERVO)]
    pest = []
    for a, b in ((D1[1], PEST_DIV[0]), (PEST_DIV[1], X1)):
        cx, cy = (a + b) / 2, (Y0 + D2[0]) / 2
        pest.append(caja(cx - 22.2, cy - 22.2, PISO, cx + 22.2, cy + 22.2, PISO + 41.0))
    return {"servos": unir(servos), "pestillos": unir(pest)}


def refs_c():
    esp = []
    for i in range(N_ESP):
        cx = X0 + i * ESP_PASO + ESP_HUECO / 2
        cy = (ESP_Y[0] + ESP_Y[1]) / 2
        esp.append(caja(cx - 6.7, cy - 26.0, PISO, cx + 6.7, cy + 26.0, PISO + 28.5))
    ip = [cil_x((W2[1] + X1) / 2 - 35, yc, PISO + 13.5, 70.0, 13.5)
          for yc in ((YC0 + IP_COSTILLA[0]) / 2, (IP_COSTILLA[1] + Y1) / 2)]
    tag_y = (TAG_GAP[0] + TAG_GAP[1]) / 2
    tag = caja(116 - 80, tag_y - 0.5, PISO + TAG_PISO, 116 + 80, tag_y + 0.5, PISO + TAG_PISO + 23.0)
    return {"esp32": unir(esp), "ip68": unir(ip), "tag": tag}


def refs_b():
    frasco = cil_z(*FRASCO_C, PISO, 40.0, 17.0)
    placa = caja(3, 2, PISO, 118, 50, PISO + 1.6)
    antena = caja(3, 3, PISO + 1.6, 181, 28, PISO + 15.6)
    gps = caja(120, 5, PISO + 15.6, 155, 30, PISO + 23.6)
    feather = caja(60, 3, PISO + 15.6, 111, 26, PISO + 23.6)
    regletas = caja(10, 55, PISO, 112, 67, PISO + 14)
    return {"frasco": frasco, "extras": unir([placa, antena, gps, feather]), "regletas": regletas}


# ---------------- ensamble ----------------
def a_global_b(m, z=0.0):
    return m.translate((HOLG_CAJA, HOLG_CAJA, z))


def a_global_a(m, z=0.0):
    # giro de 180 grados: y=0 local queda contra la pared de atras
    return m.rotate((0, 0, 180)).translate((HOLG_CAJA + L, HOLG_CAJA + 2 * W, z))


def a_trimesh(m):
    me = m.to_mesh()
    return trimesh.Trimesh(np.asarray(me.vert_properties)[:, :3], np.asarray(me.tri_verts), process=True)


def guardar_json(m, nombre):
    tm = a_trimesh(m)
    d = {"v": [round(float(v), 2) for v in tm.vertices.ravel()], "i": [int(i) for i in tm.faces.ravel()]}
    (OUT / "web").mkdir(exist_ok=True)
    (OUT / "web" / f"{nombre}.json").write_text(json.dumps(d, separators=(",", ":")))


def main():
    mods = {"A_abajo_atras": modulo_a(), "B_abajo_adelante": modulo_b(),
            "C_bandeja_atras": bandeja_c(), "D_bandeja_adelante": bandeja_d()}
    ra, rb, rc = refs_a(), refs_b(), refs_c()

    # exportar STL de impresion (coordenadas locales, piso en la cama)
    (OUT / "stl").mkdir(exist_ok=True)
    for k, m in mods.items():
        a_trimesh(m).export(OUT / "stl" / f"caja_cicg_{k}.stl")

    g = {
        "mod_a": a_global_a(mods["A_abajo_atras"]),
        "mod_b": a_global_b(mods["B_abajo_adelante"]),
        "band_c": a_global_a(mods["C_bandeja_atras"], H_ABAJO),
        "band_d": a_global_b(mods["D_bandeja_adelante"], H_ABAJO),
        "ref_servos": a_global_a(ra["servos"]),
        "ref_pestillos": a_global_a(ra["pestillos"]),
        "ref_esp32": a_global_a(rc["esp32"], H_ABAJO),
        "ref_ip68": a_global_a(rc["ip68"], H_ABAJO),
        "ref_tag": a_global_a(rc["tag"], H_ABAJO),
        "ref_frasco": a_global_b(rb["frasco"]),
        "ref_extras": a_global_b(rb["extras"]),
        "ref_regletas": a_global_b(rb["regletas"]),
    }
    cx, cy, cz = CAJA
    g["caja"] = caja(-2, -2, -2, cx + 2, cy + 2, cz) - caja(0, 0, 0, cx, cy, cz + 1)
    for k, m in g.items():
        guardar_json(m, k)
    # modulo A en la cama de la Ender (220 x 220), girado 45 grados
    cama = mods["A_abajo_atras"].translate((-L / 2, -W / 2, 0)).rotate((0, 0, 45)).translate((110, 110, 0))
    guardar_json(cama, "cama_mod_a")
    return mods, (ra, rb, rc), g


if __name__ == "__main__":
    main()
    print("listo")
