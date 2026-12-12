"""Imagenes rapidas del paquete: cobre, plano-vs-pistas, vista (serigrafia+cobre) y vista con el lector dibujado encima."""
import sys, subprocess
from PIL import Image, ImageDraw, ImageFont
T, F, N = sys.argv[1:4]
DPI = 300; S = DPI / 25.4; OFF = 0.0   # px por mm
def ras(pdf, out):
    subprocess.run(["pdftoppm", "-r", str(DPI), "-x", "0", "-y", "0", "-W", str(int(116.5 * S)), "-H", str(int(76.5 * S)), "-png", "-singlefile", pdf, out], check=True)
    return Image.open(out + ".png").convert("L")
cu = ras(f"{T}/p_cu.pdf", f"{T}/cu"); cu.save(f"{F}/{N}-cobre.png")
sp = ras(f"{T}/sp.pdf", f"{T}/sp")
# plano gris claro, pistas/pads azul oscuro
w, h = cu.size
out = Image.new("RGB", (w, h), (255, 255, 255)); px = out.load(); pc = cu.load(); ps = sp.load()
for y in range(h):
    for x in range(w):
        if ps[x, y] < 128: px[x, y] = (20, 40, 120)
        elif pc[x, y] < 128: px[x, y] = (190, 190, 190)
out.save(f"{F}/{N}-plano-vs-pistas.png")
# vista: ensamble en color
subprocess.run(["pdftoppm", "-r", str(DPI), "-x", "0", "-y", "0", "-W", str(int(116.5 * S)), "-H", str(int(76.5 * S)), "-png", "-singlefile", f"{F}/pdf/{N}-ensamble.pdf", f"{T}/vista"], check=True)
v = Image.open(f"{T}/vista.png").convert("RGB"); v.save(f"{F}/{N}-vista.png")
# lector RFID 44 x 35 acostado: pines en J102 (x=6.5, y 24..34), cuerpo hacia la derecha; 15 mm mas alla de VCC (y24) y 30 mas alla de LED (y34)
ov = Image.new("RGBA", v.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
x0, y0, x1, y1 = 5.0, 9.0, 43.0, 64.0   # zona reservada: 15 mm mas alla de VCC, 30 mas alla de LED, 35 + 3 mm hacia la derecha
d.rectangle([x0 * S, y0 * S, x1 * S, y1 * S], fill=(30, 140, 60, 90), outline=(0, 90, 30, 255), width=4)
try: fnt = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
except Exception: fnt = None
d.text(((x0 + 3) * S, (y0 + 18) * S), "ZONA LECTOR RFID\n44 x 35 mm acostado\nsobre la placa", fill=(0, 60, 20, 255), font=fnt)
Image.alpha_composite(v.convert("RGBA"), ov).convert("RGB").save(f"{F}/{N}-vista-con-lector.png")
print("vistas ok", v.size)
