# Latch (pestillo) v8

The add-on that turns a feeder into a trap. A micro servo (SG90) swings an arm that lowers a 1 mm
wire. While the wire tip is up it holds the eyelet at the end of the net's cord; when it drops, the
cord slips off and the net falls. The feeder works the same with or without it.

Two printed parts, no screws and no clips:

- **Sleeve (`manga`, 13.1 g):** slides onto the end of the trap's aluminium bar (slot 39.4 x 3.3 mm)
  with an end cap that stops it against the pull of the cord, a 5 x 3 mm channel for the knot and a
  31 x 1.5 mm pocket for the cord. Carries the male dovetail.
- **Servo holder (`soporte del servo`, 12.7 g):** a 4.5 mm base with the female dovetail, rails that
  hold the SG90 by its mounting ears (it lifts out by hand), and a portal with the 1.2 mm wire duct.

The holder slides on sideways until it reaches the stop. The dovetail runs across the bar, so the
cord pulls on its flanks and not along it. Dovetail clearance: 0.20 mm per side, the tightest of
five printed coupons that still slid in and out by hand (5 Dec 2026). The firing angle is calibrated
per trap from the station.

## Files

| File | What it is |
|------|------------|
| `2_manga.stl` | Sleeve. Print on its side with the end-cap wall on the bed, no supports |
| `3_soporte_servo_holgura020.stl` | Servo holder with the 0.20 mm dovetail. Print standing on its base, no supports |
| `bandeja_4_soportes_servo_holgura020.3mf` / `.stl` | Tray of four holders (named objects `soporte_servo_1` to `_4`) |
| `cupones_cola_milano.3mf` / `.stl` | Five dovetail coupons, 0.20 to 0.40 mm per side, marked with 1 to 5 dots. 1 dot (0.20) was chosen |
| `ojal_pita_agarre.stl` | Cord eyelet with a ridged grip to pull the cord back when re-arming (8 Dec 2026), PLA, printed flat |
| `ojal_pita.stl` | The previous eyelet, without the grip (7 Dec 2026) |

Printed in PETG on the Ender-3 V2 (see [`../README.md`](../README.md) for the profile).

The build123d source (`pestillo.py`) and the assembly STEP are not in the repository: they were not
found on the build machine on 2026-12-12. These STL files are the reference geometry until they turn
up.

## `archivo/`: superseded

| File | Why it is not used |
|------|--------------------|
| `3_soporte_servo.stl` | Original v8 holder with 0.15 mm per side. Printed on the Ender-3 V2, its dovetail did not slide onto the sleeve (5 Dec 2026), so the holder was corrected to 0.20 |
| `bandeja_4_pestillos_v8.3mf` / `.stl` | Tray of four sleeves and four original holders. The four sleeves printed from it were kept; the four holders were replaced |
| `pestillov6.stl` | Single-piece v6 (29 Oct 2026), before the latch was split into sleeve and holder for printability |
