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

## The tap: one wire

The ESP32 does not own the reader. The Feather does, and keeps doing so. The ESP32 is added as a
second listener on the line the reader already drives:

```
reader TXD ──┬──→ Feather M0 pin 0 (RX1)   unchanged, still logging
             └──→ ESP32 GPIO27 (UART2 RX)  new, passive
```

An RX pin observes a serial line without loading it, so one transmitter can drive several listeners.
The Feather is not modified, not reflashed and not aware of the addition.

| Wire | From | To | Note |
|---|---|---|---|
| Tag frames | reader TXD | **GPIO27** (UART2 RX), 19200 8E1 | Through a divider if TXD idles at 5 V — measure it |
| Reference | logger GND | **ESP32 GND** | Without it the tap reads nothing |

GPIO27 is chosen deliberately: it is an RTC GPIO, so it can wake the ESP32 from deep sleep through
`ext0` when a frame arrives, the way the original firmware wakes on its RX line. GPIO16 and GPIO17
cannot do that.

**Nothing else is connected to the reader.** No TXD from the ESP32 into the module's RXD, no `on/off`
line, no LED line: the module is not ours to command. Those pins belong to the Feather, and driving
them from a second board is how two masters end up fighting over one device.

## Rest of the ESP32 node

| Function | ESP32 | Note |
|---|---|---|
| Servo signal | GPIO26 | Signal only; the servo's power is the AA pack |
| Arm button (bench) | GPIO32 | Existing prototype, internal pull-up |
| Trigger button (bench) | GPIO33 | Existing prototype, internal pull-up |
| Cell voltage | GPIO34 | ADC1 through a divider — **ADC2 is unusable while Wi-Fi is on** |
| AA pack voltage | GPIO39 | ADC1, so a trap can report that it will not be able to fire |
| Radio | SPI for LoRa, or none for ESP-NOW | Decided in P2/P4 |

No SD card, no GPS and no RTC on the ESP32: the scientific record and absolute time belong to the
Feather, and the station provides time over the protocol's `TIME_SYNC`.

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
is why the same part is acceptable in one place and wasteful in the other. The ESP32 needs 3.3 V, so
its rail never goes through 5 V at all.

Look for a **TPS63020**-class module: buck-boost, 1.8-5.5 V in, 3.3 V out at up to 2 A, and 25 µA
quiescent — against the 5 mA of an LM2596, which alone would burn 120 mAh a day doing nothing. If
nothing like it arrives in time, a low-dropout 3.3 V LDO rated 500 mA or more (ME6211, AP2112) fed
straight from the cell is ~85% and acceptable; an AMS1117 is not, because it cannot work from a
LiPo.

### Three supplies, one ground

Each subsystem has its own source. A servo pulls hundreds of milliamps the instant it moves, and an
ESP32 does the same when its radio transmits; neither may be able to drag down the rail the logger
runs on. Ruling 1 of the design applies to power too.

```mermaid
flowchart LR
    subgraph log["Logging — left as it is"]
        L1["1S LiPo"] --> L2["Feather M0 regulator"] --> L3["Feather + GPS + SD"]
        L2 --> L4["PTM2 boost 5 V"] --> L5["RFID reader"]
    end

    subgraph net["Trapping and network — to build"]
        CELL["1S LiPo<br/>3.0-4.2 V"] --> BB["buck-boost 3.3 V<br/>~90%"] --> MCU["ESP32 + radio<br/>via the 3V3 pin"]
    end

    subgraph act["Release — works today"]
        AA["4×AA in series<br/>6.0-6.4 V"] --> SRV["servo"]
    end

    L5 -. "TXD, overheard" .-> MCU
    MCU -. "PWM signal" .-> SRV
    MCU === GND(["common ground"])
    AA === GND
    L3 === GND
```

Notes that matter more than the diagram:

- **All three share a ground.** The tap and the PWM line are signals, and a signal needs a reference.
  This project has already lost a day to a servo that buzzed without moving because the supply
  ground was not tied to the ESP32's.
- **The ESP32 never hangs off the Feather's 3.3 V rail.** Its transmit peaks would brown out the
  logger, which is the one failure this whole architecture exists to avoid.
- **Feed the board's `3V3` pin and bypass its onboard regulator.** An AMS1117 needs roughly 4.4 V in
  to hold 3.3 V out, which a LiPo only provides when nearly full. A board with onboard LiPo
  management (Heltec, T-Beam) solves this and adds a charger.
- **Measure both new supplies** through dividers into ADC1 pins (GPIO34 and GPIO39). ADC2 does not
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
- Logger and reader from whatever already powers them, or from the **5 V / 5 A supply on hand**.
- Servo from its **4×AA pack**, which already works.
- **All grounds tied together**, including the USB ground. This project has already lost time to a
  servo that buzzed without moving because the supply ground was not tied to the ESP32's.

### The logger's own chain, noted and left alone

The 3.3 V to 5 V converter feeding the reader is a **Bel/CUI PTM2-3-S5-S**: isolated, 2 W, 5 V at
0.4 A, SIP7. It hangs off the Feather's regulated rail, so the chain is cell → linear regulator
(~79%) → boost (~80%), about **63% end to end**, and roughly a third of the logger's pack goes to
heat.

That is worth fixing one day — a single boost from the cell would be ~90% — but not now: it means
opening a working logger, and this iteration does not touch one. Two things it does tell us, for
free: the reader draws **under 0.4 A**, since that converter carries it today, and any future rework
of that chain has to be sized above the reader's real draw, which is still unmeasured.
