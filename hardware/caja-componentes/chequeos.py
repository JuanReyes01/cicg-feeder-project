"""Chequeos automaticos del inserto de la caja CICG."""
import math

import numpy as np

import modelo_caja as M

RES = []


def chk(nombre, ok, detalle=""):
    RES.append((nombre, bool(ok), detalle))


def inter(a, b):
    return M.vol(a ^ b)


def main():
    mods, (ra, rb, rc), g = M.main()

    # 1. solidos validos y cerrados
    for k, m in mods.items():
        tm = M.a_trimesh(m)
        chk(f"{k}: solido cerrado", tm.is_watertight and tm.is_volume, f"{len(tm.faces)} caras")

    # 2. huella dentro de la caja con holgura
    b = (g["mod_a"] + g["mod_b"] + g["band_c"] + g["band_d"]).bounding_box()
    bmin, bmax = b[:3], b[3:]
    hx = min(bmin[0], M.CAJA[0] - bmax[0])
    hy = min(bmin[1], M.CAJA[1] - bmax[1])
    chk("Huella dentro del piso de la caja", hx >= 1.4 and hy >= 1.4, f"holgura x {hx:.2f}, y {hy:.2f} mm")
    chk("Alto armado deja espacio para la tapa", bmax[2] <= M.CAJA[2] - 4, f"alto {bmax[2]:.1f} mm, quedan {M.CAJA[2] - bmax[2]:.1f} mm")

    # 3. modulos sin interferencia entre si (solo se tocan)
    pares = [("mod_a", "mod_b"), ("mod_a", "band_c"), ("mod_b", "band_d"), ("band_c", "band_d"),
             ("mod_a", "band_d"), ("mod_b", "band_c")]
    for p, q in pares:
        v = inter(g[p], g[q])
        chk(f"{p} vs {q}: sin interferencia", v < 0.01, f"{v:.3f} mm3")

    # 4. pestanas con juego dentro de las ranuras de la bandeja
    for mod, band in (("mod_a", "band_c"), ("mod_b", "band_d")):
        grande = None
        # dilatar las pestanas 0.35 mm: deben seguir sin tocar la bandeja
        ks = (M.K1, M.K2) if mod == "mod_a" else (M.K3, M.K4)
        for k in ks:
            e = 0.35
            kk = M.caja(k[0] - e, k[1] - e, M.H_ABAJO, k[2] + e, k[3] + e, M.H_ABAJO + M.LLAVE_H)
            kk = M.a_global_a(kk) if mod == "mod_a" else M.a_global_b(kk)
            grande = kk if grande is None else grande + kk
        v = inter(grande, g[band])
        chk(f"Pestanas de {mod} entran con juego >= 0.35 en {band}", v < 0.01, f"{v:.3f} mm3")

    # 5. piezas de referencia sin chocar con su modulo
    refs = [("ref_servos", "mod_a"), ("ref_pestillos", "mod_a"), ("ref_esp32", "band_c"),
            ("ref_ip68", "band_c"), ("ref_tag", "band_c"), ("ref_frasco", "mod_b"),
            ("ref_extras", "mod_b"), ("ref_regletas", "mod_b")]
    for r, m in refs:
        v = inter(g[r], g[m])
        chk(f"{r} cabe en {m}", v < 0.01, f"interferencia {v:.3f} mm3")
    # y que las de abajo no choquen con la bandeja de arriba
    for r, band in (("ref_servos", "band_c"), ("ref_pestillos", "band_c"), ("ref_frasco", "band_d"), ("ref_extras", "band_d")):
        v = inter(g[r], g[band])
        chk(f"{r} no toca {band}", v < 0.01, f"{v:.3f} mm3")
    # pestillo: margen de alto
    top_pest = g["ref_pestillos"].bounding_box()[5]
    chk("Pestillo acostado bajo la bandeja", top_pest <= M.H_ABAJO - 1.0, f"tope {top_pest:.1f}, bandeja a {M.H_ABAJO:.1f} mm")

    # 6. tag
    gap = M.TAG_GAP[1] - M.TAG_GAP[0]
    chk("Ranura del tag", abs(gap - 1.8) < 1e-6 and M.TAG_LARGO == 161.0, f"{gap:.1f} x {M.TAG_LARGO:.0f} mm")
    tope_tag = M.PISO + M.TAG_PISO + M.TAG[2]
    chk("Tag bajo el borde de la bandeja", tope_tag < M.H_BANDEJA, f"tope {tope_tag:.1f}, borde {M.H_BANDEJA:.0f} mm")

    # 7. cama de la Ender en diagonal
    for k, m in mods.items():
        tm = M.a_trimesh(m)
        xy = tm.vertices[:, :2] - tm.vertices[:, :2].mean(axis=0)
        mejor = 1e9
        for ang in np.arange(0, 90.1, 0.5):
            a = math.radians(ang)
            r = xy @ np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]).T
            r = np.asarray(r); s = max(np.ptp(r[:, 0]), np.ptp(r[:, 1]))
            mejor = min(mejor, s)
        chk(f"{k}: cabe en la cama de 220 x 220", mejor <= 216, f"cuadrado minimo {mejor:.1f} mm")

    # 8. masa en PLA
    total = 0
    for k, m in mods.items():
        gr = M.vol(m) / 1000 * 1.24
        total += gr
        chk(f"{k}: material", True, f"{gr:.0f} g de PLA si sale solido")
    chk("Total de material", True, f"{total:.0f} g")

    for n, ok, d in RES:
        print(("OK   " if ok else "FALLA"), n, "|", d)
    print(f"\n{sum(o for _, o, _ in RES)}/{len(RES)} OK")
    return RES


if __name__ == "__main__":
    main()
