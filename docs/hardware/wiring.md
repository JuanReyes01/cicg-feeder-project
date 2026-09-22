# Node wiring

Status: draft, 2026-09-22. Proposed pinout for an ESP32 node, derived from the original
Feather M0 design. Not yet built or verified on hardware.

Board assumed: **ESP32 DevKit v1 (WROOM-32)**. On a WROVER module GPIO16 and GPIO17 are wired to
PSRAM and cannot be used; pick other pins there.

## What the original design does

From WinterLab-Berlin
[Outdoor_RFID_Logger](https://github.com/WinterLab-Berlin/Outdoor_RFID_Logger) (`defs.h`,
`rfid.cpp`, `gps_time.cpp`):

- The reader speaks **UART, 19200 baud, 8E1** — even parity, which is easy to miss.
- `RFID_EN` (pin 16) powers the reader on and off to save battery.
- The reader's RX line doubles as the **wake source**: `attachInterruptWakeup(RFID_RX, ..., CHANGE)`.
  An incoming byte pulls the MCU out of deep sleep.
- The GPS runs on a second UART at 9600 with its own enable pin and a PPS line for the
  one-pulse-per-second signal.

## RFID reader module

The module exposes Vcc (5 V), GND, on/off, TXD, RXD and LED. Its model is still unidentified, so its
supply current and logic levels are unverified.

| Module pin | Feather M0 | ESP32 | Note |
|---|---|---|---|
| Vcc (5 V) | — | External 5 V supply, **not the 3V3 pin** | The dev board's regulator cannot carry it |
| GND | GND | **GND, shared with the ESP32** | Mandatory, see below |
| TXD | 0 (RX1) | **GPIO27** (UART2 RX) | Through a 5 V → 3.3 V divider |
| RXD | 1 (TX1) | **GPIO26** (UART2 TX) | Direct, unless the module needs true 5 V |
| on/off | 16 | **GPIO25** | May need a level shifter, see below |
| LED | unused | **GPIO33** (input) | Optional, through a divider |

GPIO27 is chosen deliberately: it is an RTC GPIO, so it can wake the ESP32 from deep sleep through
`ext0`, the way the original firmware wakes on the RX line. GPIO16 and GPIO17 cannot do that.

## GPS

| Signal | Feather M0 | ESP32 |
|---|---|---|
| GPS TX | 11 | **GPIO16** (UART1 RX), 9600 baud |
| GPS RX | 10 (dummy) | **GPIO17** (UART1 TX) — the original never connects it |
| ENABLE | 15 | **GPIO4** |
| PPS | 14 | **GPIO35** (input only, which is enough) |

## Rest of the node

| Function | ESP32 | Note |
|---|---|---|
| SD card (SPI) | MOSI 23, MISO 19, SCK 18, CS 5 | The Feather had it built in |
| RTC (I2C) | SDA 21, SCL 22 | |
| RTC interrupt | GPIO32 | RTC GPIO, wakes on the countdown timer |
| Servo / reward output | GPIO13 | Through a driver, never straight off the pin |
| Light barrier | GPIO14 | RTC GPIO |
| Battery level | GPIO34 | ADC1 through a divider — **ADC2 is unusable while Wi-Fi is on** |

**Do not use** GPIO6-11: they are wired to the flash. Keep GPIO0, 2, 12 and 15 free of signals that
are active at boot — they are strapping pins and will stop the board from starting.

## Three rules that have already cost time here

1. **Common ground.** The 5 V supply, the reader and the ESP32 share a ground. A servo on this
   project once buzzed without moving for exactly this reason: the PWM signal had no reference.
2. **No 5 V on a GPIO.** ESP32 pins are not 5 V tolerant. Before wiring TXD, power the module and
   measure its idle level (it idles high). At 5 V, divide it: 1.8 kΩ in series and 3.3 kΩ to ground
   gives 3.23 V. At 3.3 V, connect it directly.
3. **`on/off` may ignore 3.3 V.** If it is a 5 V logic enable, its high threshold can sit above what
   the ESP32 outputs. Check the datasheet or measure it; a small MOSFET or a level shifter fixes it.
   A GPIO cannot power the module directly either — it does not source that current.

## Power

### Why the MCU rail is regulated down, never boosted up

Every conversion costs. Going **up** to 5 V and then **down** to 3.3 V pays twice, and the second
stage on a dev board is a linear regulator, whose efficiency is simply the voltage ratio:

| Path for the 3.3 V rail | Efficiency |
|-------------------------|-----------|
| Buck-boost, cell → 3.3 V | ~90%, and it uses the cell down to 3.0 V |
| Low-dropout LDO, cell → 3.3 V | ~85% while the cell is above ~3.4 V, then it browns out |
| Boost to 5 V → the board's AMS1117 → 3.3 V | **~59%** (0.90 × 0.66) |

An LDO from 5 V wastes 1.7 V as heat on every milliamp. From the cell it only wastes ~0.5 V, which
is why the same part is acceptable in one place and wasteful in the other. The reader needs 5 V, so
that rail is boosted; the MCU does not, so it never goes through 5 V.

### Two supplies, one ground

Sensing and actuation are powered separately, and they stay that way. A servo pulls hundreds of
milliamps the instant it moves; sharing a rail with the reader and the MCU would drag that rail down
exactly when the trap fires — the one moment the node must not reset.

```mermaid
flowchart LR
    subgraph sense["Sensing domain — 1S LiPo"]
        CELL["1S LiPo<br/>3.0-4.2 V"]
        BB["buck-boost<br/>3.3 V, ~90%"]
        BST["MT3608 boost<br/>5 V, set with a meter"]
        SW["P-MOSFET<br/>high-side switch<br/>GPIO controlled"]
        MCU["ESP32 + radio<br/>via the 3V3 pin"]
        RDR["RFID reader<br/>continuous"]
    end

    subgraph act["Release domain — 4×AA pack"]
        AA["4×AA in series<br/>6.0-6.4 V alkaline"]
        SRV["servo"]
    end

    CELL --> BB --> MCU
    CELL --> BST --> SW --> RDR
    AA --> SRV
    MCU -. "PWM signal" .-> SRV
    AA == "ground tied to the MCU" ==> MCU
```

Notes that matter more than the diagram:

- **The two supplies share a ground.** The PWM line is a signal, and a signal needs a reference. This
  project has already lost a day to a servo that buzzed without moving because the supply ground was
  not tied to the ESP32's.
- **Feed the board's `3V3` pin and bypass its onboard regulator.** An AMS1117 needs roughly 4.4 V in
  to hold 3.3 V out, which a LiPo only provides when nearly full.
- **The MOSFET switch keeps `RFID_EN` alive.** The original firmware powers the reader down to save
  battery (`defs.h`, pin 16). A bare MT3608 has no enable pin, so a high-side P-MOSFET driven from a
  GPIO restores that capability. It is also what makes the future sleep mode worth anything.
- **Set the MT3608's output to 5.0 V with a multimeter before connecting anything to it.** It ships
  at an arbitrary voltage and goes up to 28 V.
- **Measure both supplies** through dividers into ADC1 pins (GPIO34 and one of 36/39). ADC2 does not
  work while Wi-Fi is on. A trap that cannot fire because its AA pack died is worse than a trap that
  reports a low pack.
- Four fresh alkaline cells are 6.0-6.4 V, slightly above the usual 4.8-6.0 V servo rating. Four NiMH
  give 4.8 V, sit inside the rating and are rechargeable.

### Open issue: what holds the trap armed

Today `TRAP_ARMED` means the servo is *holding against its mechanical end* (`src/main.c`), with the
PWM signal driving continuously. On a bench that is fine. In the field it is not: a trap sits armed
for hours or days, and a servo pushing against a stop draws a stall-level current the whole time and
heats up. A 4×AA pack would not survive a day of it.

The armed position has to be held **mechanically** — a latch, a detent or an over-centre linkage —
so that the servo moves, the firmware then stops driving the PWM, and the servo goes limp until it
is asked to release. This is a mechanical design change, not a firmware one, and it belongs in
`hardware/` before a trap goes outside.

### Bench setup, for now

While the node is on the desk, do not fight the battery problem at all:

- ESP32 from **USB**, which is needed for flashing and the serial monitor anyway.
- Reader and servo from the **5 V / 5 A supply already on hand**.
- **All grounds tied together**, including the USB ground. This project has already lost time to a
  servo that buzzed without moving because the supply ground was not tied to the ESP32's.

A 4×AA pack is not a good stand-in for the 5 V rail: four fresh alkaline cells are 6.0-6.4 V, above
what the reader expects, so it would need a regulator anyway — and the LM2596 on hand is marginal
there, because a buck needs meaningful headroom above its output.

### The converter that is already on the hardware

The 3.3 V to 5 V converter on the existing boards is a **Bel/CUI PTM2-3-S5-S**: isolated, 2 W, 5 V
at 0.4 A, SIP7. It does not survive into the new design. Two reasons are recorded in
[the design document](../design.md#22-power-constraints): a LiPo cell cannot feed it directly
(4.2 V full versus a 3.63 V input maximum), and the chain it belongs to wastes about a third of the
pack. Its 0.4 A ceiling may also sit below the reader's real draw, which is still unmeasured. Do not carry that chain into the new node without revisiting it.
