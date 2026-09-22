# Node wiring

Status: draft, 2026-09-22. Proposed pinout for the single-board trap node. Not yet built or verified
on hardware.

Board assumed: **ESP32 DevKit v1 (WROOM-32)**. On a WROVER module GPIO16 and GPIO17 are wired to
PSRAM and cannot be used; pick other pins there.

## What the node is made of

| Part | Role | Reused or new |
|------|------|---------------|
| ESP32 | Everything: reader, logging, trap logic, radio | New |
| Adalogger FeatherWing | microSD on SPI + PCF8523 RTC on I²C, no microcontroller | **Reused** from the Feather stack |
| RFID reader module | Emits a frame per tag read | Reused |
| Servo | Releases the trap | Reused |
| Radio | ESP-NOW on the ESP32's own radio, LoRa module later | New |

The FeatherWing is a breakout, not a shield: it carries no MCU, so it wires to the ESP32 like any
other SPI + I²C peripheral. Both it and the ESP32 are 3.3 V parts, so no level shifting is needed
between them.

## What the original design tells us

From WinterLab-Berlin
[Outdoor_RFID_Logger](https://github.com/WinterLab-Berlin/Outdoor_RFID_Logger) (`defs.h`,
`rfid.cpp`, `logs.cpp`):

- The reader speaks **UART, 19200 baud, 8E1** — even parity, which is easy to miss.
- **The reader is never polled.** `rfid.cpp` contains no `Serial1.write()`: the firmware enables the
  module and listens. The module pushes a frame whenever it reads a tag, so no Modbus master is
  needed — only frame sync, a CRC16 check and seven tag bytes.
- `RFID_EN` (pin 16) powers the reader on and off to save battery.
- The line into the MCU also serves as a **wake source** on an edge, which is why the pin chosen for
  it below is RTC-capable.

## Pinout

### RFID reader module

| Module pin | ESP32 | Note |
|---|---|---|
| Vcc (5 V) | Boost output, **not the 3V3 pin** | See power, below |
| GND | GND | |
| TXD | **GPIO27** (UART2 RX), 19200 8E1 | Through a divider if TXD idles at 5 V — measure it first |
| RXD | not connected | The module is never commanded |
| on/off | **GPIO25**, through the high-side switch | Restores the original's power gating |
| LED | optional, skip | Nothing depends on it |

GPIO27 is deliberate: it is an RTC GPIO, so a frame can wake the ESP32 from deep sleep through
`ext0` when the sleep policy of R7 eventually becomes configurable.

### Adalogger FeatherWing

| Wing signal | ESP32 | Note |
|---|---|---|
| SD SCK | **GPIO18** | VSPI |
| SD MISO | **GPIO19** | |
| SD MOSI | **GPIO23** | |
| SD CS | **GPIO5** | The wing's CS trace is cut and rerouted to this pin |
| RTC SDA | **GPIO21** | PCF8523 at 0x68 |
| RTC SCL | **GPIO22** | |
| RTC INT | **GPIO4** | Optional today; RTC-capable, for the future timer wake |
| 3V3 / GND | 3V3 / GND | Both parts are 3.3 V |

### Rest of the node

| Function | ESP32 | Note |
|---|---|---|
| Servo signal | **GPIO26** | Signal only; the servo's power is the AA pack |
| Arm button (bench) | GPIO32 | Existing prototype, internal pull-up |
| Trigger button (bench) | GPIO33 | Existing prototype, internal pull-up |
| Node cell voltage | GPIO34 | ADC1 through a divider — **ADC2 is unusable while Wi-Fi is on** |
| AA pack voltage | GPIO39 | ADC1, so a trap can report it will not be able to fire |
| LoRa CS / RST / DIO0 | GPIO17 / GPIO16 / GPIO13 | Shares VSPI with the SD card |

**Do not use** GPIO6-11: they are wired to the flash. Keep GPIO0, 2, 12 and 15 free of signals that
are active at boot — they are strapping pins and will stop the board from starting.

**The SD card and the LoRa module share one SPI bus.** That works — different chip selects — but it
is a classic source of intermittent bugs: every transaction must deassert its CS, and a slow SD
write must not sit in the middle of a radio interrupt. If the two start interfering, moving LoRa to
HSPI (GPIO14/12/13) is the escape hatch, minding that GPIO12 is a strapping pin.

## Power

### Two supplies, one ground

```mermaid
flowchart LR
    subgraph node["Node — 1S LiPo"]
        CELL["1S LiPo<br/>3.0-4.2 V"]
        BB["buck-boost 3.3 V<br/>~90%"]
        BST["boost 5 V<br/>MT3608, set with a meter"]
        SW["P-MOSFET<br/>high-side switch (GPIO25)"]
        MCU["ESP32 + FeatherWing<br/>via the 3V3 pin"]
        RDR["RFID reader"]
    end

    subgraph act["Release — 4×AA pack"]
        AA["4×AA in series<br/>6.0-6.4 V"]
        SRV["servo"]
    end

    CELL --> BB --> MCU
    CELL --> BST --> SW --> RDR
    AA --> SRV
    MCU -. "PWM signal" .-> SRV
    AA == "ground tied to the node" ==> MCU
```

### Why the MCU rail is regulated down, never boosted up

Every conversion costs. Going **up** to 5 V and then **down** to 3.3 V pays twice, and the second
stage on a dev board is a linear regulator, whose efficiency is simply the voltage ratio:

| Path for the 3.3 V rail | Efficiency |
|-------------------------|-----------|
| Buck-boost, cell → 3.3 V | ~90%, and it uses the cell down to 3.0 V |
| Low-dropout LDO, cell → 3.3 V | ~85% while the cell is above ~3.4 V, then it browns out |
| Boost to 5 V → the board's AMS1117 → 3.3 V | **~59%** (0.90 × 0.66) |

Look for a **TPS63020**-class module: buck-boost, 1.8-5.5 V in, 3.3 V out at up to 2 A, 25 µA
quiescent — against the 5 mA of an LM2596, which alone would burn 120 mAh a day doing nothing. If
none arrives in time, a low-dropout 3.3 V LDO rated 500 mA or more (ME6211, AP2112) straight from
the cell is ~85% and acceptable. An AMS1117 is not: it needs roughly 4.4 V in, which a LiPo only
provides when nearly full.

### The 5 V rail

The reader needs 5 V and the cell never reaches it, so this rail is boosted. An **MT3608** module
takes 2-24 V in and covers the whole cell range. Two things when using one:

1. **Set its output to 5.0 V with a multimeter before connecting the reader.** It ships at an
   arbitrary voltage and goes as high as 28 V.
2. **It has no enable pin**, which is why the P-MOSFET high-side switch is there: it gives GPIO25
   the power gating the original firmware had on `RFID_EN`.

The **PTM2-3-S5-S** from the old stack does not come along: its input maxes out at 3.63 V, so it
cannot hang off a cell that reaches 4.2 V. It does leave one useful fact behind — it carries the
reader today, so the reader draws **under 0.4 A**.

### Bench setup, for now

- ESP32 from **USB**, which is needed for flashing and the monitor anyway.
- Reader from the **5 V / 5 A supply on hand**.
- Servo from its **4×AA pack**, which already works.
- **All grounds tied together**, including the USB ground.

## Four rules that have already cost time here

1. **Common ground.** A servo on this project once buzzed without moving for exactly this reason:
   the PWM signal had no reference.
2. **No 5 V on a GPIO.** ESP32 pins are not 5 V tolerant — the datasheet's absolute maximum is
   3.6 V. Before wiring TXD, power the module and measure its idle level (a serial line idles high).
   At 5 V, divide it: 1.8 kΩ in series and 3.3 kΩ to ground gives 3.23 V.
3. **`on/off` may ignore 3.3 V.** If it is a 5 V logic enable, its high threshold can sit above what
   the ESP32 outputs. Measure it; the MOSFET switch handles it either way.
4. **Keep switching converters away from the reader's coil.** 134.2 kHz and 2.4 GHz cannot interfere
   — they are 18,000× apart — but a buck-boost switching in the hundreds of kHz sits close to the
   reader's own band, and its analog front end is sensitive. Separate them physically, keep coil
   leads short, and **measure read range with the ESP32 powered and unpowered**.

## Open issue: what holds the trap armed

Today `TRAP_ARMED` means the servo is *holding against its mechanical end* (`src/main.c`), with the
PWM signal driving continuously. On a bench that is fine. In the field it is not: a trap sits armed
for hours or days, and a servo pushing against a stop draws a stall-level current the whole time and
heats up. A 4×AA pack would not survive a day of it.

The armed position has to be held **mechanically** — a latch, a detent or an over-centre linkage —
so the servo moves, the firmware stops driving the PWM, and the servo goes limp until it is asked to
release. This is a mechanical change, not a firmware one, and it belongs in `hardware/` before a
trap goes outside.
