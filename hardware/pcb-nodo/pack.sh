#!/bin/bash
# Genera el paquete de fabricacion v0.1 en $OUT (por defecto /mnt/user-data/outputs/v3)
set -e
cd "$(dirname "$0")"
N=cicg-feeder-trap-v0.1
OUT=${OUT:-/mnt/user-data/outputs/v3}
T=$(mktemp -d)
rm -rf "$OUT"; mkdir -p "$OUT/$N-fabricacion/gerber" "$OUT/$N-fabricacion/pdf" "$OUT/proyecto/cicg.pretty"
F="$OUT/$N-fabricacion"
# --- gerbers y taladros
mkdir -p "$T/g"; kicad-cli pcb export gerbers --layers B.Cu,B.Mask,F.SilkS,Edge.Cuts --no-protel-ext --subtract-soldermask -o "$T/g/" cicg-trap.kicad_pcb >/dev/null
kicad-cli pcb export drill --format excellon --excellon-separate-th --excellon-units mm --excellon-zeros-format decimal --drill-origin absolute -o "$T/g/" cicg-trap.kicad_pcb >/dev/null
for f in "$T"/g/*; do b=$(basename "$f"); cp "$f" "$F/gerber/${b/cicg-trap/$N}"; done
(cd "$F/gerber" && zip -q "$OUT/$N-taller.zip" $N-B_Cu.gbr $N-B_Mask.gbr && zip -q "$OUT/$N-JLC.zip" *.gbr *.drl)
# --- pdfs 1:1
P() { kicad-cli pcb export pdf --layers "$2" --black-and-white --exclude-refdes --exclude-value $3 -o "$1" cicg-trap.kicad_pcb >/dev/null; }
P "$T/p_cu.pdf"  "B.Cu,Edge.Cuts"
P "$T/p_cum.pdf" "B.Cu,Edge.Cuts" "--mirror"
P "$T/p_mk.pdf"  "B.Mask,Edge.Cuts"
cp "$T/p_cu.pdf" "$F/pdf/$N-cobre-1a1.pdf"; cp "$T/p_cum.pdf" "$F/pdf/$N-cobre-1a1-espejo.pdf"; cp "$T/p_mk.pdf" "$F/pdf/$N-mascara-1a1.pdf"
kicad-cli pcb export pdf --layers "F.SilkS,B.Cu,Edge.Cuts" --exclude-refdes --exclude-value -o "$F/pdf/$N-ensamble.pdf" cicg-trap.kicad_pcb >/dev/null
kicad-cli sch export pdf -o "$F/pdf/$N-esquematico.pdf" cicg-trap.kicad_sch >/dev/null
python3 /tmp/claude-0/-home-claude/6f0b54dd-28fb-5b89-9e81-d4c7729a3063/scratchpad/imprimir.py "$T" "$F/pdf/$N-imprimir-1a1-carta.pdf"
# --- imagenes
kicad-cli pcb export pdf --layers "B.Cu,Edge.Cuts" --black-and-white --exclude-refdes --exclude-value -o "$T/sp.pdf" cicg-trap-ruteada-sin-plano.kicad_pcb >/dev/null
python3 vistas.py "$T" "$F" "$N"
# --- documentacion y proyecto
cp LEEME.txt "$F/LEEME.txt"
(cd "$OUT" && zip -qr "$N-fabricacion.zip" "$N-fabricacion")
cp gen_pcb.py gen_sch.py plane.py chk.py finos.py pack.sh vistas.py LEEME.txt cicg-trap.kicad_pcb cicg-trap-ruteada-sin-plano.kicad_pcb cicg-trap.kicad_sch cicg.kicad_sym fp-lib-table sym-lib-table "$OUT/proyecto/"
cp "$F/pdf/$N-esquematico.pdf" "$OUT/proyecto/cicg-trap-esquematico.pdf"
cp cicg.pretty/*.kicad_mod "$OUT/proyecto/cicg.pretty/"
rm -rf "$T"
echo "paquete en $OUT"; du -sh "$OUT"/*.zip
