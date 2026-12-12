"""Funda del empalme del servo v9: tubo de PETG con tapas roscadas y prensaestopas de TPU.

Sin unión a lo largo. Cada punta del tubo tiene un alojamiento donde entra un
prensaestopa de TPU (con ranura para meter el cable y cuello que llena el
agujero de la tapa). La tapa roscada empuja el TPU 1.2 mm contra un cono:
el TPU queda encerrado y aprieta contra el cable y contra el tubo.

Ejes: Z a lo largo del tubo (así se imprime), tubo de z = 0 a z = TL.
La punta de arriba (z = TL) es el lado del servo; la de abajo, el cable largo.
La punta de abajo es la de arriba girada 180° alrededor de X: las dos roscas
quedan derechas (las tapas cierran en el sentido del reloj, vistas desde afuera).
"""
import math
from build123d import *

LAYER = 0.3

# ---------------- Rosca (paso 3, flancos a 45°: imprimible de pie) ----------------
P = 3.0
R0, R1 = 11.5, 12.5           # fondo y cresta de la rosca macho (Ø23 / Ø25)
W_ROOT, W_APEX = 2.5, 0.5     # ancho del filete en el fondo y en la cresta
TH_L = 12.0                   # largo roscado en cada punta (40 capas)
CLEARANCES = (0.35, 0.5, 0.65)   # holgura radial de la tapa (prueba); flanco = 0.71 x
CLEARANCE = 0.5

# ---------------- Tubo ----------------
ID = 15.0                     # hueco del cuerpo (pasa el termoencogible 9 x 8)
OD = 21.0                     # cuerpo: pared 3.0
SEAT_D = 17.4                 # alojamiento del prensaestopa
SEAT_L = 9.9                  # 33 capas
CONE_L = 1.2                  # cono 45° de Ø17.4 a Ø15 (4 capas)
FREE_L = 39.9                 # largo libre entre conos (par de conectores ~29 mm)
TL = FREE_L + 2 * (SEAT_L + CONE_L)   # 62.1 = 207 capas
KEY_W, KEY_R = 1.8, 9.5       # ranura de la chaveta en el alojamiento (ancho, radio de fondo)
END_CH = 1.0                  # entrada de la rosca en cada punta

# ---------------- Prensaestopa (TPU) ----------------
G_OD = 17.7                   # 0.3 de apriete en diámetro contra el alojamiento
PROT = 1.2                    # cuánto sobresale del tubo antes de apretar (= recorrido de la tapa)
G_L = SEAT_L + CONE_L + PROT  # 12.3 = 41 capas
G_KEY_W, G_KEY_H = 1.4, 0.5   # chaveta en el lado opuesto a la ranura
SLIT = 0.7
NECK_CLR = 0.3                # cuello: agujero de la tapa - 0.3
NECK_L = 4.5                  # 15 capas
CABLE_BORE = 6.0              # cable redondo (prueba de anillos: justo en Ø6.0)
RIB_H, RIB_W = 0.4, 1.0
SERVO_SLOT = (4.0, 1.6)       # cinta del servo (prueba: 4.1 x 1.8 muy justa)

# ---------------- Tapa ----------------
CAP_OD = 30.0
CAP_WALL = 3.0                # 10 capas
CAP_TH = TH_L + 0.6           # largo de rosca interior
CAP_H = CAP_WALL + CAP_TH     # 15.6 = 52 capas
HOLE_SERVO = 9.5              # pasa el conector JR (diagonal 8.7)
HOLE_CABLE = 13.0             # pasa el termoencogible (diagonal ~12.0)
GRIP_N, GRIP_R = 12, 1.4
NUT_H = 6.0                   # tuercas de prueba (20 capas)

# Supuestos (los mismos de la v8)
JR = (14.5, 7.8, 3.9)
HS = (12.0, 9.0, 8.0)
HDR = (2.5, 7.6, 2.5)
CABLE_D = 6.2
RIBBON = (4.2, 1.5)


def zcyl(r, z0, z1):
    return Pos(0, 0, z0) * Cylinder(r, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN))


def rev(pts):
    """Sólido de revolución alrededor de Z a partir de puntos (r, z)."""
    return revolve(Plane.XZ * Polygon(*pts, align=None), Axis.Z)


def ridge(pts_rz, z_start, height):
    """Filete helicoidal derecho: perfil (r, dz) barrido desde z_start."""
    prof = Plane.XZ * Polygon(*[(r, z_start + dz) for r, dz in pts_rz], align=None)
    s = sweep(prof, Helix(P, height, R0, center=(0, 0, z_start)), is_frenet=True)
    return Rot(0, 0, 17) * s       # que la cara de arranque no caiga sobre las costuras de cilindros y revoluciones


def male_profile():
    return [(R0 - 0.4, -W_ROOT / 2), (R0, -W_ROOT / 2), (R1, -W_APEX / 2), (R1, W_APEX / 2), (R0, W_ROOT / 2), (R0 - 0.4, W_ROOT / 2)]


def female_profile(c):
    R, Ra = R1 + c, R0 + c
    return [(R + 0.4, -W_ROOT / 2), (R, -W_ROOT / 2), (Ra, -W_APEX / 2), (Ra, W_APEX / 2), (R, W_ROOT / 2), (R + 0.4, W_ROOT / 2)]


Z_A = TL - TH_L - P           # inicio de la hélice del tubo (punta de arriba)


def zbox(z0, z1, w=80.0):
    return Pos(0, 0, (z0 + z1) / 2) * Box(w, w, z1 - z0)


def male_ridge_top():
    """Filete macho de la punta de arriba, recortado con planos (z_lo a TL)."""
    z_lo = TL - TH_L
    return ridge(male_profile(), Z_A, TH_L + 2 * P) & zbox(z_lo, TL)


def top_end_outer():
    """Rosca macho de la punta de arriba: núcleo + transición a 45° desde el cuerpo + filete."""
    z_lo = TL - TH_L
    core = zcyl(R0 - 0.05, z_lo, TL) + rev([(0, z_lo - 1.0), (OD / 2, z_lo - 1.0), (R0 - 0.05, z_lo - 0.05), (R0 - 0.05, z_lo + 0.01), (0, z_lo + 0.01)])
    return core + male_ridge_top()


def top_end_cuts():
    z_s = TL - SEAT_L
    c = zcyl(SEAT_D / 2, z_s, TL + 1)
    c += rev([(0, z_s - CONE_L), (ID / 2, z_s - CONE_L), (SEAT_D / 2, z_s + 0.01), (0, z_s + 0.01)])
    x0 = SEAT_D / 2 - 0.3
    c += Pos((x0 + KEY_R) / 2, 0, (z_s + TL + 1) / 2) * Box(KEY_R - x0, KEY_W, TL + 1 - z_s)
    return c


FLIP = lambda s: Pos(0, 0, TL / 2) * Rot(180, 0, 0) * Pos(0, 0, -TL / 2) * s


def tube():
    z_lo = TL - TH_L
    t = zcyl(OD / 2, TL - z_lo - 1.0, z_lo - 1.0)          # cuerpo entre las dos transiciones
    top = top_end_outer()
    t = t + top + FLIP(top)
    t -= zcyl(ID / 2, -1, TL + 1)
    cuts = top_end_cuts()
    t -= cuts
    t -= FLIP(cuts)
    return t


def grommet(kind):
    """Prensaestopa en orientación de impresión: cono abajo (z = 0), cuello arriba. Ranura hacia +Y, chaveta hacia -Y."""
    hole = HOLE_SERVO if kind == "servo" else HOLE_CABLE
    r = G_OD / 2
    g = rev([(0, 0), (r - CONE_L, 0), (r, CONE_L), (r, G_L), (0, G_L)])
    g += zcyl((hole - NECK_CLR) / 2, G_L - 0.01, G_L + NECK_L)
    g += Pos(0, -(r + G_KEY_H / 2 - 0.05), (CONE_L + G_L) / 2) * Box(G_KEY_W, G_KEY_H + 0.1, G_L - CONE_L)
    H = G_L + NECK_L
    if kind == "cable":
        g -= zcyl(CABLE_BORE / 2, -1, H + 1)
        for z in (H * 0.3, H * 0.7):
            prof = Plane.XZ * Polygon((CABLE_BORE / 2 + 0.05, z - RIB_W / 2), (CABLE_BORE / 2 - RIB_H, z), (CABLE_BORE / 2 + 0.05, z + RIB_W / 2), align=None)
            g += revolve(prof, Axis.Z)
    else:
        a, b = SERVO_SLOT
        g -= Pos(0, 0, H / 2) * extrude(SlotOverall(a, b), amount=H / 2 + 1, both=True)
    g -= Pos(0, (r + 1) / 2, H / 2) * Box(SLIT, r + 1, H + 2)
    v = Polygon((-0.6, r + 0.2), (-SLIT / 2, r - 0.6), (SLIT / 2, r - 0.6), (0.6, r + 0.2))
    g -= extrude(v, amount=H + 2).moved(Location((0, 0, -1)))
    return g


def female_ridge(c, z_b, z_wall):
    """Diente de la rosca hembra entre z_b y z_wall, en fase con el tubo (cae en el surco)."""
    k = math.floor((z_b - P - (Z_A + P / 2)) / P)
    zh = Z_A + P / 2 + k * P
    return ridge(female_profile(c), zh, (z_wall - zh) + 2 * P) & zbox(z_b, z_wall + (0.0 if False else 0.01))


def cap_assembled(hole, c, marks=0, nut=False):
    """Tapa de la punta de arriba, en coordenadas del ensamble, con la pared tocando el prensaestopa sin apretar.
    La fase de la rosca coincide con la del tubo (el diente cae en el surco)."""
    z_wall = TL + PROT
    z_b = z_wall - (NUT_H if nut else CAP_TH)
    R = R1 + c
    body = zcyl(CAP_OD / 2, z_b, z_wall + (0 if nut else CAP_WALL)) - zcyl(R + 0.05, z_b - 1, z_wall)
    if not nut:
        body -= zcyl(hole / 2, z_wall - 1, z_wall + CAP_WALL + 1)
    cap = body + female_ridge(c, z_b, z_wall)
    for i in range(GRIP_N):
        a = 2 * math.pi * (i + 0.5) / GRIP_N
        cap -= Pos((CAP_OD / 2 + 0.6) * math.cos(a), (CAP_OD / 2 + 0.6) * math.sin(a), 0) * zcyl(GRIP_R, z_b - 1, z_wall + CAP_WALL + 1)
    for i in range(marks):                    # marcas en el borde de la boca (queda arriba al imprimir)
        a = math.radians(-8 * (marks - 1) / 2 + 8 * i)
        cap -= Pos(CAP_OD / 2 * math.cos(a), CAP_OD / 2 * math.sin(a), z_b) * Rot(0, 0, math.degrees(a)) * Box(1.6, 1.0, 1.6)
    return cap


def for_print(cap_asm, nut=False):
    """Tapa con la pared en la cama (girada 180° alrededor de X)."""
    s = Rot(180, 0, 0) * cap_asm
    return Pos(0, 0, -s.bounding_box().min.Z) * s


def dummies_z():
    """Par de conectores en el eje Z: cable largo abajo, servo arriba (solo para ver y chequear)."""
    zc = TL / 2
    off = zc - (HS[0] + HDR[0] + JR[0]) / 2
    hs = Pos(0, 0, off + HS[0] / 2) * Box(HS[1], HS[2], HS[0])
    hdr = Pos(0, 0, off + HS[0] + HDR[0] / 2) * Box(HDR[1], HDR[2], HDR[0])
    jr = Pos(0, 0, off + HS[0] + HDR[0] + JR[0] / 2) * Box(JR[1], JR[2], JR[0])
    cable = zcyl(CABLE_D / 2 * 0.98, -25, off + 0.5)
    rib = Pos(0, 0, (off + HS[0] + HDR[0] + JR[0] + TL + 25) / 2) * Box(RIBBON[0] * 0.97, RIBBON[1] * 0.97, TL + 25 - (off + HS[0] + HDR[0] + JR[0]) + 0.5)
    return dict(hs=hs, hdr=hdr, jr=jr, cable=cable, ribbon=rib)


def assembly(c=CLEARANCE, tight=False):
    """Ensamble en Z. tight=True: tapas en el tope (prensaestopa apretado PROT)."""
    t = tube()
    dz = -PROT if tight else 0.0
    cap_s = Pos(0, 0, dz) * cap_assembled(HOLE_SERVO, c)
    cap_c = FLIP(Pos(0, 0, dz) * cap_assembled(HOLE_CABLE, c))
    # prensaestopa con la chaveta hacia +X (donde está la ranura del alojamiento)
    place = lambda g: Pos(0, 0, TL - SEAT_L - CONE_L) * Rot(0, 0, 90) * g
    gs = place(grommet("servo"))
    gc = FLIP(place(grommet("cable")))
    return dict(tube=t, cap_servo=cap_s, cap_cable=cap_c, gr_servo=gs, gr_cable=gc, **dummies_z())


if __name__ == "__main__":
    import time
    t0 = time.time()
    t = tube()
    print("tubo", t.is_valid, round(t.volume * 1.27e-3, 1), "g", round(time.time() - t0, 1), "s")
    c = cap_assembled(HOLE_SERVO, CLEARANCE, 2)
    print("tapa", c.is_valid, round(c.volume * 1.27e-3, 1), "g", round(time.time() - t0, 1), "s")
    for k in ("servo", "cable"):
        g = grommet(k)
        print("prensaestopa", k, g.is_valid, round(g.volume * 1.21e-3, 2), "g")
    v = (t & c).volume
    print("choque tubo/tapa", round(v, 3), "TL", TL, round(time.time() - t0, 1), "s")
