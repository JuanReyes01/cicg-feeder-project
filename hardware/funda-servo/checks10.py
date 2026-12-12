"""Chequeos de la funda v10 (tubo con cuña cónica + tapas v9 de holgura 0.5)."""
import math
from build123d import *
import tubo9 as T
import cuna10 as W

res = []


def ok(name, cond, info=""):
    res.append((name, bool(cond), info))


def inter(a, b):
    try:
        return (a & b).volume
    except Exception:
        return float("nan")


t = W.tube()
gs, gc = W.grommet("servo"), W.grommet("cable")
for k, s in (("tubo", t), ("prensaestopa servo", gs), ("prensaestopa cable", gc)):
    ok(f"sólido válido: {k}", s.is_valid)

# Rosca con las tapas v9 de 0.5
loose_cap, stop_cap = W.cap_at(T.HOLE_SERVO), W.cap_at(T.HOLE_SERVO, pushed=True)
v0, v1 = inter(t, loose_cap), inter(t, stop_cap)
ok("tapa v9 (0.5) enrosca en el tubo nuevo, suelta y en el tope", v0 < 1e-3 and v1 < 1e-3, f"{v0:.3f} / {v1:.3f} mm³")
over = Pos(0, 0, -0.3) * Rot(0, 0, -0.3 / T.P * 360) * stop_cap
ok("tope: pasar 0.3 del tope hace chocar la pared de la tapa con la punta del tubo", inter(t, over) > 1)
eng = T.TL - max(T.TL - T.TH_L, T.TL + W.TRAVEL - T.CAP_TH)
ok("al empezar a apretar la rosca ya tiene más de 3 vueltas enganchadas", eng / T.P >= 3.0, f"{eng:.1f} mm = {eng / T.P:.1f} vueltas")
ok("recorrido de la tapa = una vuelta", abs(W.TRAVEL - T.P) < 1e-9, f"{W.TRAVEL} mm")

# Cuña
for k, g in (("servo", gs), ("cable", gc)):
    vl = inter(t, W.place(g, False))
    vp = inter(t, W.place(g, True))
    rm = (W.D_M + W.D_B) / 4 + W.INTERF / 2
    exp = 2 * math.pi * rm * W.INTERF * W.SEAT_L
    ok(f"prensaestopa {k}: suelto apenas toca el cono", vl < 3, f"{vl:.2f} mm³")
    ok(f"prensaestopa {k}: empujado una vuelta, el cono lo aprieta {W.INTERF:.2f} por lado (chaveta libre)", 0.75 * exp < vp < 1.25 * exp, f"{vp:.0f} mm³ (esperado ~{exp:.0f})")
for k, hole in (("servo", T.HOLE_SERVO), ("cable", T.HOLE_CABLE)):
    g = W.place(W.grommet(k), False)
    c = W.cap_at(hole)
    ok(f"prensaestopa {k}: la tapa suelta toca el hombro sin apretar", inter(g, c) < 1.0, f"{inter(g, c):.2f} mm³")
    gp, cp = W.place(W.grommet(k), True), W.cap_at(hole, pushed=True)
    ok(f"prensaestopa {k}: en el tope el hombro queda al ras de la punta del tubo", inter(gp, cp) < 1.0, f"{inter(gp, cp):.2f} mm³")
    ok(f"prensaestopa {k}: cuello entra en el agujero de la tapa ({hole})", W.NECK_CLR / 2 >= 0.1, f"{W.NECK_CLR / 2:.2f} por lado")
perim = 2 * math.pi * W.INTERF
ok("la ranura queda cerrada y apretada", perim > 2 * W.SLIT, f"el perímetro baja {perim:.2f} mm contra ranura de {W.SLIT}")

# Costillas contra cable y cinta (prensaestopa empujado)
a = W.assembly(pushed=True)
vcab = inter(a["gr_cable"], a["cable"])
ok("costillas del prensaestopa del cable abrazan el cable", vcab > 1, f"{vcab:.1f} mm³ (cresta Ø{W.CABLE_CREST} en cable Ø{T.CABLE_D})")
vrib = inter(a["gr_servo"], a["ribbon"])
ok("labios del prensaestopa del servo aprietan la cinta", vrib > 0.5, f"{vrib:.1f} mm³ (labio {W.SLOT_LIP[0]} x {W.SLOT_LIP[1]} en cinta {T.RIBBON[0]} x {T.RIBBON[1]})")
worst = max(inter(t, a[k]) for k in ("hs", "hdr", "jr"))
ok("conectores libres dentro del tubo", worst < 1e-3, f"{worst:.4f} mm³")
hs_d = math.hypot(T.HS[1], T.HS[2])
ok("el par de conectores pasa por el tubo", T.ID - hs_d >= 2.0, f"diagonal {hs_d:.1f} en Ø{T.ID}")
free = T.TL - 2 * W.SEAT_L
ok("largo libre para los conectores", free - (T.HS[0] + T.HDR[0] + T.JR[0]) >= 6, f"{free:.1f} mm")

# Paredes y esfuerzos
wall = T.R0 - W.D_M / 2 - W.KEY_D
ok("pared mínima en la boca (detrás de la chaveta)", wall >= 1.8, f"{wall:.2f} mm (3 líneas)")
p = 2.5            # MPa, presión de contacto estimada del TPU 95A apretado ~6 %
hoop = p * (W.D_M / 2) / wall
ok("la pared aguanta la presión del TPU (esfuerzo de aro)", hoop < 20, f"{hoop:.1f} MPa con {p} MPa adentro; PETG ~45")
zs = dict(tubo=T.TL, cono=W.SEAT_L, prensaestopa=W.G_H, cuello=W.NECK_L, recorrido=W.TRAVEL)
bad = {k: v for k, v in zs.items() if abs(v / T.LAYER - round(v / T.LAYER)) > 1e-6}
ok("cotas en Z múltiplos de la capa (0.3)", not bad, ", ".join(f"{k} {v:.1f}" for k, v in zs.items()))
ok("cono imprimible (7° de la vertical)", W.ALPHA <= 45)

# Fuerza para llegar al tope (estimado)
A = math.pi * (W.D_M + W.D_B) / 2 * W.SEAT_L / math.cos(math.radians(W.ALPHA))
need = {mu: 2.0 * A * (math.sin(math.radians(W.ALPHA)) + mu * math.cos(math.radians(W.ALPHA))) for mu in (0.1, 0.3)}
dm = T.R0 + T.R1
lam = math.atan(T.P / (math.pi * dm))
hand = {mu: 2 * 1.5 * 1000 / (dm * (math.tan(lam) + mu / math.cos(math.radians(45)))) for mu in (0.15, 0.3)}
ok("con grasa la mano alcanza el tope", hand[0.15] > 1.3 * need[0.1], f"hace falta ~{need[0.1]:.0f} N; la mano da ~{hand[0.15]:.0f} N con rosca engrasada")
vol = 2 * math.pi * ((W.D_M + W.D_B) / 4) * W.INTERF * W.SEAT_L

if __name__ == "__main__":
    n = sum(r[1] for r in res)
    for name, good, info in res:
        print(("OK " if good else "XX ") + name + (f"  [{info}]" if info else ""))
    print(f"\n{n}/{len(res)} OK")
    print(f"en seco: hace falta ~{need[0.3]:.0f} N y la mano da ~{hand[0.3]:.0f} N  -> armar con grasa")
    print(f"TPU desplazado por la cuña ~{vol:.0f} mm³ por punta; sale por el cuello, la ranura, los valles entre costillas y bajo el cono")
    print("masa (g):", round(t.volume * 1.27e-3, 1), round(gs.volume * 1.21e-3, 2), round(gc.volume * 1.21e-3, 2))
