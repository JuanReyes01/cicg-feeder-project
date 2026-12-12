"""Funda del empalme v10: tubo con alojamiento cónico (cuña) y prensaestopas de TPU cónicos.

Misma rosca y mismas tapas que la v9 (holgura 0.5). Cambia la punta del tubo y el
prensaestopa: el alojamiento es un cono de 7° y el prensaestopa también. La tapa lo
empuja una vuelta (3 mm) cono adentro y el cono lo obliga a encogerse 0.37 mm por
lado en todo su largo: la ranura queda cerrada y el TPU aprieta el cable.
Costillas por dentro del hueco: apriete concentrado y espacio para que el TPU fluya.
Se arma lleno de grasa dieléctrica.

Ejes como la v9: Z a lo largo del tubo (así se imprime), tubo de z = 0 a z = TL.
Punta de arriba = servo, punta de abajo = cable largo (la de arriba girada 180° en X).
"""
import math
from build123d import *
import tubo9 as T

LAYER = 0.3
ALPHA = 7.0                       # medio ángulo del cono
TA = math.tan(math.radians(ALPHA))
SEAT_L = 11.1                     # largo del cono que ocupa el prensaestopa (37 capas)
D_B = 15.3                        # diámetro del cono al fondo del prensaestopa
D_M = D_B + 2 * SEAT_L * TA       # diámetro en la boca (~18.03)
TRAVEL = 3.0                      # una vuelta de tapa
INTERF = TRAVEL * TA              # interferencia radial al final (~0.37)
TL = T.TL                         # 62.1, igual que la v9
KEY_W, KEY_D = 1.8, 0.6           # ranura de la chaveta en el cono (ancho, hondo radial)

# Prensaestopa
G_KEY_W, G_KEY_H = 1.4, 0.4
NECK_CLR = 0.3
NECK_L = 6.9                      # cuello: pared de la tapa (3) + recorrido (3) + sobra
G_H = SEAT_L + NECK_L             # 18.0 = 60 capas
SLIT = 0.7
CABLE_VALLEY, CABLE_CREST = 6.4, 5.4      # hueco entre costillas y cresta de costilla (cable Ø6.2)
SLOT_VALLEY, SLOT_LIP = (4.4, 1.8), (3.7, 1.1)  # cinta 4.2 x 1.5
RIB_Z = (1.2, 3.9, 6.6, 9.3)      # costillas en el cuerpo
RIB_T = 0.6                       # 2 capas (labios de la ranura plana)


def seat_r(z_from_mouth):
    """Radio del alojamiento a una profundidad dada desde la boca."""
    return D_M / 2 - z_from_mouth * TA


def top_end_cuts():
    """Cortes de la punta de arriba: cono desde la boca hasta Ø15 (incluye 1.2 mm bajo el prensaestopa) + ranura de chaveta."""
    z_to_id = (D_M - T.ID) / (2 * TA)
    c = T.rev([(0, TL + 1), (D_M / 2 + TA, TL + 1), (D_M / 2, TL), (T.ID / 2, TL - z_to_id), (0, TL - z_to_id)])
    # ranura de chaveta a lo largo del cono (+X), recortada con planos
    zb = TL - SEAT_L - 0.6
    pts = [(D_M / 2 - 0.4, TL + 1), (D_M / 2 + KEY_D + TA, TL + 1), (seat_r(SEAT_L + 0.6) + KEY_D, zb), (seat_r(SEAT_L + 0.6) - 0.4, zb)]
    key = extrude(Plane.XZ * Polygon(*pts, align=None), amount=KEY_W / 2, both=True)
    return c + key


def tube():
    z_lo = TL - T.TH_L
    t = T.zcyl(T.OD / 2, TL - z_lo - 1.0, z_lo - 1.0)
    top = T.top_end_outer()
    t = t + top + T.FLIP(top)
    t -= T.zcyl(T.ID / 2, -1, TL + 1)
    cuts = top_end_cuts()
    t -= cuts
    t -= T.FLIP(cuts)
    return t


def grommet(kind):
    """Prensaestopa cónico en orientación de impresión: punta chica abajo (z = 0), cuello arriba.
    Ranura hacia +Y, chaveta hacia -Y."""
    hole = T.HOLE_SERVO if kind == "servo" else T.HOLE_CABLE
    rb = D_B / 2 + INTERF
    rt = D_M / 2 + INTERF
    g = T.rev([(0, 0), (rb, 0), (rt, SEAT_L), (0, SEAT_L)])
    g += T.zcyl((hole - NECK_CLR) / 2, SEAT_L - 0.01, G_H)
    # chaveta sobre el cono (-Y)
    kp = [(-(rb - 0.1), 0), (-(rb + G_KEY_H), 0), (-(rt + G_KEY_H), SEAT_L), (-(rt - 0.1), SEAT_L)]
    g += extrude(Plane.YZ * Polygon(*kp, align=None), amount=G_KEY_W / 2, both=True)
    if kind == "cable":
        g -= T.zcyl(CABLE_VALLEY / 2, -1, G_H + 1)
        for z in RIB_Z:   # costilla triangular (flancos a 45°): imprimible
            h = (CABLE_VALLEY - CABLE_CREST) / 2
            prof = [(CABLE_VALLEY / 2 + 0.05, z - h - 0.15), (CABLE_CREST / 2, z - 0.15), (CABLE_CREST / 2, z + 0.15), (CABLE_VALLEY / 2 + 0.05, z + h + 0.15)]
            g += revolve(Plane.XZ * Polygon(*prof, align=None), Axis.Z)
    else:
        a, b = SLOT_VALLEY
        g -= Pos(0, 0, G_H / 2) * extrude(SlotOverall(a, b), amount=G_H / 2 + 1, both=True)
        la, lb = SLOT_LIP
        for z in RIB_Z:
            ring = extrude(SlotOverall(a + 0.1, b + 0.1), amount=RIB_T) - extrude(SlotOverall(la, lb), amount=RIB_T)
            g += Pos(0, 0, z - RIB_T / 2) * ring
    r = rt + 0.5
    g -= Pos(0, (r + 1) / 2, G_H / 2) * Box(SLIT, r + 1, G_H + 2)
    v = Polygon((-0.6, r + 0.2), (-SLIT / 2, rt - 0.6), (SLIT / 2, rt - 0.6), (0.6, r + 0.2))
    g -= extrude(v, amount=G_H + 2).moved(Location((0, 0, -1)))
    return g


def place(g, pushed):
    """Prensaestopa en la punta de arriba: chaveta hacia +X; suelto (tocando el cono) o empujado TRAVEL."""
    z0 = TL - SEAT_L + (0 if pushed else TRAVEL)
    return Pos(0, 0, z0) * Rot(0, 0, 90) * g


def cap_at(hole, c=T.CLEARANCE, pushed=False):
    """Tapa v9 (misma rosca) con la pared tocando el hombro del prensaestopa (suelto) o en el tope."""
    base = T.cap_assembled(hole, c)              # pared en TL + PROT (1.2)
    dz = (TRAVEL - T.PROT) if not pushed else -T.PROT
    return Pos(0, 0, dz) * Rot(0, 0, dz / T.P * 360) * base


def assembly(pushed=True):
    t = tube()
    gs = place(grommet("servo"), pushed)
    gc = T.FLIP(place(grommet("cable"), pushed))
    cs = cap_at(T.HOLE_SERVO, pushed=pushed)
    cc = T.FLIP(cap_at(T.HOLE_CABLE, pushed=pushed))
    return dict(tube=t, gr_servo=gs, gr_cable=gc, cap_servo=cs, cap_cable=cc, **T.dummies_z())


if __name__ == "__main__":
    import time
    t0 = time.time()
    t = tube()
    print("tubo", t.is_valid, round(t.volume * 1.27e-3, 1), "g", round(time.time() - t0, 1), "s")
    for k in ("cable", "servo"):
        g = grommet(k)
        print("prensaestopa", k, g.is_valid, round(g.volume * 1.21e-3, 2), "g")
    print(f"D_M {D_M:.2f}  D_B {D_B}  interferencia {INTERF:.3f}  pared en la boca {T.R0 - D_M / 2:.2f} (tras chaveta {T.R0 - D_M / 2 - KEY_D:.2f})")
