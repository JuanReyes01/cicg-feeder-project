# Device wiring

Status: 2026-09-27. The reader path and the single-board trap have been brought up and measured on
the bench: the reader's frame format (2026-09-23), the servo's real travel and its supply voltage,
and the over-centre latch that holds the arm with the servo de-energised (2026-09-27). Not everything
here is verified — still open are whether the 5 V boost is shared between the reader and the servo,
the limit switch, and battery sensing. The individual pin assignments below are the intended wiring,
not a record of the bench board; where the two differ the code wins (see `[env:trap]` in
`platformio.ini`, and `docs/pending.md`). Not yet validated in the field.

**Everything here is on jumpers, and that is the chosen stage, not a defect to nag about.** The
prototype stays on jumper wires until it becomes a PCB; that is the named exit, and soldering a rig
that is still being rewired weekly buys nothing. What the stage does cost is diagnostic, and it is
worth knowing before reading a single row below: **a loose jumper disguises itself as a software
bug.** It cost three false diagnoses in one day, because a wire that is ninety per cent connected
produces a symptom that points straight at code — the reader goes quiet, or an SD write fails, and
nothing anywhere reports a wire. Re-seat first, re-read the firmware second.

The header this replaces read "draft, 2026-09-22. Proposed pinouts for the two devices at a feeder.
Not yet built or verified on hardware." It was false from 2026-09-23 onward and stayed up anyway,
contradicted further down by this file's own measured power topology. That is not a harmless stale
date: it told every reader that the bench facts inside this file — the 12-byte frame count, the
retracted pull-up, the servo's real travel — were as provisional as everything else, and invited
re-deriving what two dead servos and three false diagnoses had already paid for.

Boards assumed: **ESP32 DevKit v1 (WROOM-32)** on every board here. On a WROVER module GPIO16 and
GPIO17 are wired to PSRAM and cannot be used; pick other pins there.

**The live trap is ONE ESP32.** `[env:trap]` builds `apps/reader/main.c` with `-DAPP_READER
-DREADER_LOCAL_SERVO`, and that single board carries the RFID module, the Adalogger (microSD + RTC)
and the servo on GPIO26. Device 1 below is that board: read its pinout as the whole trap.

The two-device split — a reader that decides, a separate release board that moves the servo, and an
ESP-NOW trigger link between them — is **an alternative, not the live configuration.** It still
builds (`[env:reader]` + `[env:release]`), and the reason it exists is worth keeping: only in that
configuration do the two devices **share no wire at all** — not power, not signal, not even a
ground. See [the design document](../design.md#31-a-feeder-two-devices) for why. On the live single
board that isolation is gone by construction, and reading it as a guarantee that a servo spike
cannot reach the reader is exactly the mistake the power section below exists to prevent.

---

## Device 1 — reader

Sits at the drinking port. Reads tags, keeps the scientific record, decides, and talks to both the
release and the station. Built as `[env:trap]` it is also the trap itself: it drives the servo
directly and there is no release board and no trigger link in that build.

### What it is made of

| Part | Role | Reused or new |
|------|------|---------------|
| ESP32 | Reader, logging, trap logic, both links over its own radio | New |
| Adalogger FeatherWing | microSD on SPI + PCF8523 RTC on I²C, no microcontroller | **Reused** from the Feather stack |
| RFID reader module | Emits a frame per tag read | Reused |
| Antenna coil | On its own cable, away from the electronics | Reused, **already tested** |

The FeatherWing is a breakout, not a shield: it carries no MCU, so it wires to the ESP32 like any
other SPI + I²C peripheral. Both parts are 3.3 V, so no level shifting between them.

### What the original firmware tells us

From WinterLab-Berlin
[Outdoor_RFID_Logger](https://github.com/WinterLab-Berlin/Outdoor_RFID_Logger) (`defs.h`,
`rfid.cpp`, `logs.cpp`):

- The reader speaks **UART, 19200 baud, 8E1** — even parity, which is easy to miss.
- **The reader is never polled.** `rfid.cpp` contains no `Serial1.write()`: the firmware enables the
  module and listens. It pushes a frame whenever it reads a tag, so no Modbus master is needed —
  only frame sync, a CRC16 check and the first seven data bytes.
- `RFID_EN` (pin 16) powers the reader on and off to save battery.

A real frame captured on the bench, 2026-09-23:

```
03 03 0C 03 84 19 9C 87 EC 06 00 00 00 00 00 E5 15
│  │  │  └──────── 12 data bytes ─────────┘ └ CRC ┘
│  │  └─ byte count: 12, NOT 7
│  └─ function
└─ device address
```

**The count is read from the frame and never assumed.** The module pads the tag out to twelve
bytes. The original firmware accepted any length and took the first seven; tightening that to
exactly seven silently rejected every real frame.

### Pinout

| Signal | ESP32 | Note |
|---|---|---|
| Reader TXD | **GPIO14** (UART2 RX), 19200 8E1 | Moved here during bring-up and never moved back — see "The wire is on GPIO14" below. No pull-up, no series resistor: measure the module's idle level before wiring it (rule 2 below). The earlier 1 kΩ requirement is retracted — see "No pull-up is needed" below |
| Reader RXD | not connected | The module is never commanded |
| Reader LED | **GPIO4** | The module's read indicator. Watching it proves the reader is alive independently of the serial line, which is how the bring-up was untangled |
| Reader on/off | **+5 V**, or GPIO25 → high-side switch | Must be HIGH or the module never starts. On the bench, tie it straight to 5 V |

### No pull-up is needed (retracted claim, 2026-09-23)

An earlier revision of this document stated that the TXD idles at 2.42 V, falls 55 mV below the
ESP32's 2.475 V threshold, and needs a 1 kΩ pull-up. **That was wrong and is retracted.** P0 went on
to work with no resistor of any kind on the line.

Two mistakes produced it, and both are worth remembering:

- The 2.42 V was measured **with the ESP32 unpowered**. A powered-down chip's protection diodes sink
  current from any signal reaching them and drag it down, so the reading described the measurement
  setup, not the module. Never characterise a line into a board that is switched off.
- The garbled bytes that seemed to confirm it (`22 00 03 55 06 00 07 FF FF ...`) were **partial tag
  reads from the module itself**, not misread logic levels. They cleared up when the tag was passed
  properly through the coil, not when anything electrical changed.

What actually made P0 work: passing the tag far enough into the coil, and reading the byte count
from the frame instead of assuming seven.
| SD SCK / MISO / MOSI | **18 / 19 / 23** | VSPI |
| SD CS | **GPIO33** | The Adalogger FeatherWing's own ESP32 routing — no trace cut. On the wing's silkscreen this is the pin labelled `10~` (Feather/Atmel numbering); it carries CS whatever the host board calls it |
| RTC SDA / SCL | **21 / 22** | PCF8523 at 0x68. The wing carries its own 10 kΩ pull-ups |
| RTC INT | — | Not wired. The wing jumpers it to its pin `5`, and we only read the time — no alarms. It must **not** go to GPIO4, which the RFID module's LED already holds |
| LoRa CS / RST / DIO0 | *reserved:* 17 / 16 / 13 | Not wired in the prototype; kept free for P5 |
| Cell voltage | **GPIO34** | ADC1 through a divider — **ADC2 is unusable while Wi-Fi is on** |
| Servo signal | **GPIO26** | `[env:trap]` only: `SERVO_GPIO` in `apps/reader/main.c`, under `READER_LOCAL_SERVO`. On the live single board the servo hangs off this board's own rail and ground — see the power section below. The arm's measured travel, and why this pin can command an angle but never read one back, are in "The arm: measured geometry" below |
| Status LED | **GPIO2** | The devkit's onboard LED, driven as an output by `apps/reader/main.c` (`status_led_gpio_init()`, written every loop pass). **Taken, not free** — including on the single-board trap, since `[env:trap]` builds this same app. Overridable with `-DSTATUS_LED_GPIO`. Same pin as Device 2's status LED below; distinct boards, so not a collision |

### The wire is on GPIO14

This table said **GPIO27** for five days while every build that was actually flashed compiled for
GPIO14. `-DREADER_RX_GPIO=14` is set by the live `[env:trap]` and by every other flashed environment
in `feeder-node-firmware/platformio.ini`; GPIO27 survives only as the compiled-in default in
`apps/reader/main.c`, which the unflagged `[env:reader]` falls through to. A board genuinely wired to
27 is served by `-DREADER_RX_GPIO=27`.

What that cost is worth naming, because it is the reason this row is not left to the reader to
reconcile. Wire the module's TXD from the old row, flash `[env:trap]`, and the UART listens on a pin
nothing is connected to. The failure is silent in both directions: the module's LED still blinks and
the station still shows a healthy trap, so the symptom is "no tags" with every witness saying the
system is fine. That is the same shape as the bring-up day `docs/pending.md` records, where the
answer turned out to be a loose jumper — and a document that disagrees with the firmware about the
pin adds a false lead to exactly the fault that is hardest to diagnose here.

**The wire being on 14 today does not settle where it belongs.** Whether it moves back to 27 or stays
is a hardware call, and `docs/pending.md` tracks it as open. What is closed is the disagreement: this
table now reports what is wired.

The pin choice is deliberate either way, and the reason survives the move: **both 14 and 27 are RTC
GPIOs** on the ESP32 (RTCIO channels 16 and 17, `soc/esp32/rtc_io_channel.h`), so a frame can wake
the ESP32 from deep sleep through `ext0` when the sleep policy of R7 becomes configurable, on either
pin.

**If LoRa is ever added, it shares the SD card's SPI bus.** That works — different chip selects — but it
is a classic source of intermittent bugs: every transaction must deassert its CS, and a slow SD
write must not sit inside a radio interrupt. If they interfere, HSPI (14/12/13) is the obvious escape
hatch, but **it is not free as written and has to be re-planned against the live pin map before P5.**
GPIO14 carries the RFID module's TXD in every flashed environment, `[env:trap]` included — which is
not a resolution of the 27-vs-14 question, only a report of where the wire is; `docs/pending.md`
still owns that. And GPIO13 is already reserved for LoRa's own DIO0 in the table above, so it cannot
also be the bus MOSI. GPIO12 is a strapping pin either way.

The escape hatch also buys less than its name suggests. The SD card is initialised on
`SDSPI_DEFAULT_HOST`, which on the ESP32 is `SPI2_HOST` — HSPI — with 18/19/23 routed through the
GPIO matrix (`apps/reader/main.c`). So "VSPI" in the table above names those pins' IOMUX defaults,
not the controller in use: HSPI is the controller the SD is already on, and the free one is
SPI3/VSPI. Moving LoRa to HSPI would buy no controller separation at all.

No replacement pins are named here, deliberately. Nobody has measured a P5 pin map against a real
board, free pins on this one are genuinely scarce, and writing an unmeasured map into this table is
the assumed-state defect the rest of this document keeps paying for.

### Power

This section is Device 1's own rails: what the reader needs and what to buy. It is **not** the
measured topology of the live single-board trap, and it is not where the boost-sharing question is
answered — the servo is absent from the diagram below because in the two-board split it is not on
this board at all. For the live board, including the measurement that puts the servo on a 5 V rail
and the still-open question of whose boost that is, see
[Power on the live single-board trap](#power-on-the-live-single-board-trap-measured-2026-09-27)
below. One pointer elsewhere in the doc set (`design.md`'s Rails paragraph) aims `#power` at this
heading on purpose, for the reader's own rail budget. Two more used to land here by mistake; both
were repointed 2026-09-27 to that section below instead, and that section's own text now says outright
that the boost-sharing question is open, so a reader who lands on `#power` no longer finds a settled
answer where one was left open.

```mermaid
flowchart LR
    CELL["1S LiPo<br/>3.0-4.2 V"]
    BB["buck-boost 3.3 V<br/>~90%"]
    BST["boost 5 V<br/>MT3608, set with a meter"]
    SW["P-MOSFET<br/>high-side switch (GPIO25)"]
    MCU["ESP32 + FeatherWing<br/>via the 3V3 pin"]
    RDR["RFID reader"]

    CELL --> BB --> MCU
    CELL --> BST --> SW --> RDR
```

**The 3.3 V rail is regulated down, never boosted up.** Every conversion costs, and going up to 5 V
to come back down pays twice:

| Path for the 3.3 V rail | Efficiency |
|-------------------------|-----------|
| Buck-boost, cell → 3.3 V | ~90%, and it uses the cell down to 3.0 V |
| Low-dropout LDO, cell → 3.3 V | ~85% while the cell is above ~3.4 V, then it browns out |
| Boost to 5 V → the board's AMS1117 → 3.3 V | **~59%** (0.90 × 0.66) |

Look for a **TPS63020**-class module: buck-boost, 1.8-5.5 V in, 3.3 V out at up to 2 A, 25 µA
quiescent. If none arrives in time, a low-dropout 3.3 V LDO rated 500 mA or more (ME6211, AP2112)
straight from the cell is ~85% and acceptable. An AMS1117 is not: it needs roughly 4.4 V in, which a
LiPo only provides when nearly full.

**The 5 V rail** exists here only for the reader, which the cell can never reach on its own — on the
live single board a servo also runs at 5 V, and whether it shares this boost is the open question the
note above points at. An **MT3608** takes 2-24 V in and covers the whole cell range. Two things when
using one:

1. **Set its output to 5.0 V with a multimeter before connecting the reader.** It ships at an
   arbitrary voltage and goes as high as 28 V.
2. **It has no enable pin**, which is why the P-MOSFET high-side switch is there: it gives GPIO25
   the power gating the original firmware had on `RFID_EN`.

The **PTM2-3-S5-S** from the old stack does not come along: its input maxes out at 3.63 V, so it
cannot hang off a cell that reaches 4.2 V. It leaves one useful fact behind — it carries the reader
today, so the reader draws **under 0.4 A**.

---

## Device 2 — release (the alternative, not the live trap)

Sits on the trap mechanism. Waits for its paired reader and moves the servo. Nothing else.

**This board is not in the live configuration.** It is built by `[env:release]` (and
`[env:release_selftest]`), both of which still compile, and the rationale behind it still holds — a
firing servo on its own board cannot sag anything the reader depends on, which is the argument
`platformio.ini` cites when `[env:trap]` deliberately gives it up. But `[env:trap]` does not build
this app, and neither this board nor the ESP-NOW trigger link is part of the live trap. The pins
below are correct **for this board**, and carrying one of them onto the single-board trap without
checking it against Device 1's pinout first is how GPIO33 below became a hazard.

### Pinout

| Signal | ESP32 | Note |
|---|---|---|
| Servo signal | **GPIO26** | `SERVO_GPIO` in `apps/release/main.c` for this two-board split, and the same pin in `apps/reader/main.c` under `READER_LOCAL_SERVO` (`[env:trap]`), which is the live single-board trap. Not in `src/main.c` — that is only the entry-point dispatcher |
| Arm button | **GPIO33** | Retired two-board configuration only (`[env:release]`). Internal pull-up, wired to GND. The person places the cord and presses it; the servo winds to its stop and holds |
| ~~Trigger button~~ | ~~GPIO32~~ | Gone. A target tag read by the reader fires the trap now — there is nothing left for a person to press at fire time |
| Cell voltage | GPIO34 | ADC1 through a divider, so it can report it cannot fire. The divider goes on the **cell**, ahead of any boost — after a boost it reads a flat 5 V. **Not wired yet** — see `docs/pending.md` |
| Limit switch | — | Not wired, on either board. `wall_reached()` in `components/trap_cycle` is the one function it lands in; until then the firmware knows the sweep it commanded finished, not that the arm met the wall — and it cannot learn that from the servo, whose position loop closes inside its own case. See "The servo cannot tell the firmware where the arm is" below |
| Status LED | GPIO2 | Onboard on most devkits |
| Radio | — | ESP-NOW uses the ESP32's built-in 2.4 GHz radio; no module, no pins |

No reader, no SD, no RTC, no LoRa. That is the point: the decision lives in device 1, so this
firmware stays small enough to be obviously correct.

**On the live single-board trap, GPIO33 must not carry a button.** There it is the microSD chip
select — `SD_CS_GPIO` in `apps/reader/main.c`, handed to `slot_config.gpio_cs` — which is the same
assignment this document already makes in Device 1's own pinout above. The firmware states the
premise the two assignments relied on: "SD_CS_GPIO here, ARM_BUTTON_GPIO there — two ESP32s that
share no wire at all". One board removes that premise, and the row above stood unqualified through
it. A button pressed on GPIO33, or a marginal jumper on it, pulls the chip select low or leaves it
floating mid-transaction and corrupts or kills the SD record — the scientific record R8 exists to
protect. The button is also dead there: nothing in the single-board build reads an arm button.
Arming is a station command (`STATION_MSG_ARM` / `STATION_MSG_DISARM`, handled in
`apps/reader/main.c`), not a press at the feeder.

If a physical arm button is still wanted on the one-board trap, a free pin has to be chosen and
named first, and this document does not name one yet. The firmware's own list of that board's taken
pins — 21/22 RTC, 18/19/23/33 SD, 14-or-27 reader RX, 25 reader power, 4 reader LED, 2 status LED —
ends by calling GPIO26 free, and GPIO26 is the servo in this build. That comment's "free" no longer
holds, and nothing in the tree establishes a replacement, so nothing is written here as one.

---

## Power on the live single-board trap (measured 2026-09-27)

This section was written under "Device 2 — release" and does not belong there. What it describes is
the live single board: one cell feeding the ESP32, the RFID reader and the servo. It is kept here,
promoted out of the alternative, because it is the only measured power topology in this file — and
because filing it under a retired configuration is how it came to sit ten lines away from a pinout
row naming a supply it had just declared dead.

**The 4×AA pack was retired 2026-09-27.** The node now runs from the single 1S LiPo cell
[design.md](../design.md#22-power) already specified, and the servo moved onto the same cell — which
is the part the design never covered, and it changes what a servo current spike can damage. What is
below is the topology as measured, not as planned.

```mermaid
flowchart LR
    CELL["1S LiPo<br/>3.0-4.2 V"]
    BB["buck-boost → 3.3 V"]
    BST["boost → 5 V"]
    ESP["ESP32<br/>via the 3V3 pin"]
    RDR["RFID reader"]
    SRV["servo"]

    CELL --> BB --> ESP
    CELL --> BST
    BST --> RDR
    BST -. "measured ~4.9-5.0 V at the servo's own cable" .-> SRV
    ESP -. "PWM, shared ground" .-> SRV
```

- **The servo is on a 5 V rail, not on the bare cell.** Measured 2026-09-27 at the servo's own supply
  cable: 4.9-5.0 V, firm. A 1S cell is 3.0-4.2 V, so there is a boost in that path. **Whether that
  boost is shared with the reader or is a second one of its own is not yet established** — the dashed
  edge above is the inference, and the rest of this section is what follows if it is shared.
- **The servo sits below its own rating either way.** The usual hobby-servo range is 4.8-6.0 V, and a
  1S cell never reaches it. Torque scales roughly with voltage, so at 3.7 V nominal this mechanism —
  already stiff enough to need its travel measured by hand rather than guessed — gets about 77% of
  the rated torque. That is the direction that causes a stall, not the one that avoids it.
- **A boost draws more from the cell than the load takes.** A servo pulling 1 A at 5 V, from a 3.7 V
  cell at ~90%, is ~1.5 A out of the cell. Stall current for a servo of this class is 1-2.5 A
  depending on the model, so the transient asked of a single 1S cell is 2-4 A.
- **The 4×AA measurement is not void, it changed target.** The mechanism was never "alkaline cells
  are weak" — it was *servo spike → shared rail sags → something resets*. The AA pack was 6.0-6.4 V,
  **above** the servo's rating; a 1S cell is **below** it, so the headroom shrank. What changed is
  which victim: with AA, the ESP32 browned out, which is loud (a reset, a log, a `boot_count`
  increment). If the 5 V boost is shared, the victim is the **reader**, and that is silent — no
  reset, no brownout message, just a read that never happened.
- **Which window that loss falls in is decided, and it is not the arming sweep (2026-09-27).** Arming
  happens with a person standing at the trap, hands on the net: no bird approaches, so there is no
  read to lose, and a document that names the arming sweep as the hazard is costing a rail or a
  capacitor against a consequence that cannot occur. The window where a read can genuinely vanish is
  **fire** — the servo moves with an animal at the port. **That loss is accepted:** the read that
  fired the trap is already recorded, by definition, and what the sweep can swallow is what happens
  after, which is not the research target. The sag is still worth knowing about, because a reader that
  browns out is silent about it; the arming sweep simply is not where it costs data.
- **The test that settles the shared-rail question needs no hardware change.** The arming sweep is
  the convenient probe — it lasts seconds, a person can pass a tag across the antenna on cue, and
  reads that vanish inside the window and return after it confirm the shared rail. That proves the
  rail, not which sweep costs more current. Which of the two draws the larger transient is **not
  established**: `trap_cycle_on_fire()` commands the whole 20° back to rest in one step where arming
  advances 1° per tick, but `trap_cycle.h`'s own argument is that a motor's peak is at start-up
  regardless of degrees travelled — which would make arming's twenty ticked start-ups at least as
  costly as fire's one, not less. A multimeter will not show either — a DMM averages and the sag is
  milliseconds. Test both sweeps, not only the convenient one.
- **Fix, in order, if it is shared**: (1) give the servo its own rail, so its sag cannot reach the
  reader; (2) a 470-1000 µF electrolytic across the servo's own V+/GND, which supplies the inrush
  locally instead of pulling it through a converter. The third fix this list used to carry — the
  mechanical latch, "the only one that removes the sustained hold rather than budgeting for it" — is
  **built and verified**, see "Open issue: what holds the trap armed" below. There is no sustained
  hold left on this mechanism to budget for, and the firmware stops driving the PWM three seconds
  after the arm settles, so what (1) and (2) are protecting the reader from is the sweep transient
  alone.
- **Inside this device, everything shares a ground.** The PWM line is a signal and a signal needs a
  reference. A servo on this project once buzzed without moving for exactly this reason.

---

## The arm: measured geometry (2026-09-27)

Every number in this document above this line is electrical — pins, rails, volts, amps. These are
mechanical, and until today they lived in no document at all, only in `platformio.ini`'s `[env:trap]`
comment and `components/trap_cycle/trap_cycle.h`'s own header. Only one of the four below was actually
**measured by hand on this mechanism** — armed, jogged one degree at a time from rest until the cord
caught, because the wrong value here cost two servos. Rest and the hold backoff are the client's own
prototype defaults, kept because this mechanism happens to match them, not because anybody
re-measured them.

| What | Value | Where it is set |
|---|---|---|
| Rest — held on boot, and where a release returns to | **70°** | `TRAP_CYCLE_ANGLE_REST`, `components/trap_cycle/trap_cycle.h` |
| Armed | **50°** | `-DTRAP_CYCLE_ANGLE_ARMED=50` in `[env:trap]`, `feeder-node-firmware/platformio.ini` |
| Hold backoff — how far the arm relaxes off the wall before holding | **0°** | `TRAP_CYCLE_HOLD_BACKOFF_DEG`, the header default, not overridden |
| Travel | **20°, downward from rest** | derived: rest → armed |

**These numbers describe this servo horn on this mechanism, not a property of the design.** Which real
position an angle maps to depends on how the horn sits on the spline: on the bench 2026-09-27 a
replacement servo made the arming sweep travel *away* first, because `servo_init()` parks at REST and
that number was no longer where rest was for the new mounting. Swap the servo, remount the horn or
rebuild the arm, and these four numbers have to be re-measured the same way — jogged from rest with
the arm watched — not assumed to carry over.

**Firing is that same 20° back to rest, in one step.** `TRAP_CYCLE_ANGLE_FIRED` equals rest, arming
advances 1° per tick so the arm does not slam into the wall, and `trap_cycle_on_fire()` commands the
whole way back at once. Which of the two sweeps draws the larger current transient is **not
established** — see the power section above, where `trap_cycle.h`'s own model argues the opposite of
the obvious guess.

The backoff being 0 means the arm holds *at* the wall rather than relaxing a degree or two off it.
That is the prototype's own behaviour and it is kept deliberately: whether the cord stays caught
while the arm backs off is a property of the mechanism, not of the code, and on this mechanism it did
not need testing because the linkage latches (below) and the firmware stops driving the PWM
altogether.

**The number that cost two servos was 0.** `TRAP_CYCLE_ANGLE_ARMED`'s inherited default is 0 — the
*servo's* own mechanical end, not any mechanism's arm position. On this arm that is three and a half
times the real travel, so every arming sweep ended pushing at a stop it could never reach, and two
servos died before anybody measured the range. The measurement that replaced it was made by jogging
one degree at a time from rest with the servo watched, never by commanding a guess. Note which builds
still carry the 0: `[env:release]` and `[env:release_selftest]` do not pass the flag, so flashing
either onto a board wired to a real arm reintroduces exactly that stall — and the self-test one
sweeps three times at boot, which is the environment documented as the way to *prove* a servo.
Pass that mechanism's own measured value.

**The numbers live in `platformio.ini` and this table reports them.** If the two disagree the code
wins and this table is wrong, the same rule as the pinouts above. Do not flash a spare board from a
document.

### The servo cannot tell the firmware where the arm is

Not "has not been measured yet" — **cannot**, and the reason is physical. A hobby servo closes its
position loop *inside its own case*: the potentiometer on the output shaft feeds the servo's own
controller, and the case brings out three wires — power, ground, and PWM going **in**. There is no
wire out. This board can command an angle. It can never read one.

So the firmware knows the angle it *commanded* and nothing else. `wall_reached()` in
`components/trap_cycle/trap_cycle.c` compares the component's own `angle` variable against the
compile-time `TRAP_CYCLE_ANGLE_ARMED` — a number it set itself, checked against a constant. An arm
that is blocked, mis-mounted or mirrored reports nothing at all; the servo answers by drawing more
current, silently. The two dead servos are the evidence that the feedback never reaches code: the
firmware was satisfied the whole time.

**The fix is a limit switch on one GPIO**, and the code is already shaped for it — `wall_reached()`
is the single seam it lands in, taking a caller-resolved boolean the way `button_debounce.h` already
does for its own GPIO reads. It is wired on neither board today. Device 2's pinout carries the row;
on the single-board trap a free pin has to be chosen and named first, the same unfinished problem as
the arm button above, and this document does not name one.

**Stall-current sensing and timing heuristics are the wrong next step**, and they are what a sentence
like "the arm position has not been measured" invites: a week of instrumentation inferring a
mechanical fact from an electrical proxy, in place of a switch that costs cents and one free pin. The
arm's position is not observable from this board. The work is to make it observable, not to estimate
it.

---

## Device 3 — gateway

Sits at the station, not at the feeder, and it is the **only uplink the trap has.** This document
described two boards and never mentioned a third, which is how a field kit gets assembled with a
working trap and no way to reach it: the station's `--transport serial` has nothing on the other end
until this board exists. `apps/gateway/main.c` and `platformio.ini` have both called it "Device 3"
since it was written; this file simply never said so, and neither does anything else in `hardware/`.

```
trap  --ESP-NOW-->  gateway  --USB serial-->  the station
```

- **What it is made of:** an ESP32 DevKit v1 and nothing else. No RFID module, no microSD, no RTC, no
  servo, no LoRa. Its entire purpose is the one wire, which is why UART0 is free for it here and is
  not free on the reader.
- **Power:** the station's own USB port. It is permanently powered and carries no cell, no buck-boost
  and no 5 V boost, so none of the power topology in this document applies to it.
- **Radio side:** ESP-NOW only, on the same `TRIGGER_LINK_CHANNEL` every other board on the site
  uses. The channel is a compile-time default and is not overridden per environment today, so
  overriding it on one board only is the failure mode — a gateway on the wrong channel is alive,
  boots, logs "gateway up" and silently hears nothing.
- **Station side:** UART0 at **115200 8N1** (`STATION_UART` / `STATION_BAUD`, 8 data bits, parity
  disabled, one stop bit), on the devkit's own onboard USB-serial bridge — GPIO1 TX / GPIO3 RX.
  **There is nothing to wire here.** It is the same USB cable used to flash the board, so do not run
  a jumper to GPIO1/3.
- **The one rule: never put a console on that wire.** `[env:gateway]` silences `ESP_LOGx` for exactly
  this reason. `[env:gateway_diag]` keeps the logs and belongs on the bench only, with the station
  disconnected from that port. A log line landing mid-frame is an unrecoverable corrupt block, not a
  cosmetic one.
- **Flash it with `[env:gateway]`**, and pass the upload port explicitly: with two boards plugged in,
  auto-detection will happily flash the wrong one.

---

## Rules that have already cost time here

1. **Common ground inside each device** — and, in the two-board alternative, no ground between them,
   because nothing but radio crosses. On the live single board there is no "between" to protect: the
   servo shares the reader's ground and its rail, which is precisely why the power section above is
   the one that matters.
2. **No 5 V on a GPIO.** ESP32 pins are not 5 V tolerant; the datasheet's absolute maximum is 3.6 V.
   Before wiring the reader's TXD, power the module and measure its idle level (a serial line idles
   high). At 5 V, divide it: 1.8 kΩ in series and 3.3 kΩ to ground gives 3.23 V.
3. **`on/off` may ignore 3.3 V.** If it is a 5 V logic enable, its high threshold can sit above what
   the ESP32 outputs. Measure it; the MOSFET switch handles it either way.
4. **Do not use** GPIO6-11 on either board: they are wired to the flash. Keep GPIO0, 2, 12 and 15
   free of signals that are active at boot — they are strapping pins and will stop the board from
   starting.
5. **Keep switching converters away from the reader's coil.** 134.2 kHz and 2.4 GHz cannot interfere
   — they are 18,000× apart — but a buck-boost switching in the hundreds of kHz sits close to the
   reader's own band, and its analog front end is sensitive. The antenna's separate cable already
   helps; keep the converters at the electronics end of it.

## Open issue: what holds the trap armed

**Answered on the bench, 2026-09-27: this mechanism latches over-centre.** With the trap armed, the
servo's supply was disconnected — repeatedly, not once — and the cord stayed caught every time. What
holds the trap armed is the linkage, not servo torque, and it holds with the servo completely
de-energised.

That was the condition this section demanded, so what it demanded is kept below as history rather
than as work still owed. It read: "Today `TRAP_ARMED` means the servo is *holding against its
mechanical end* (`src/main.c`), with the PWM signal driving continuously. On a bench that is fine. In
the field it is not: a trap sits armed for hours or days, and a servo pushing against a stop draws a
stall-level current the whole time and heats up. A 4×AA pack would not survive a day of it." Both the
symbol and the file were wrong: `TRAP_ARMED` names nothing in this firmware and `src/main.c` is a
27-line entry-point dispatcher — the real name is `TRAP_CYCLE_ARMED`, in `components/trap_cycle`, and
the brownout it describes was measured 2026-09-26 on the 4×AA pack of the day (since retired, see the
power section above), where the release board browned out and rebooted at the end of the arming
sweep, the measurement `components/trap_cycle/trap_cycle.h` still cites. The remedy it asked for was a
latch, a detent or an over-centre linkage, so that the servo moves, the firmware stops driving the
PWM, and the arm goes limp until it is asked to release. That is what the mechanism turned out to do.

**Both halves are live.** The firmware stops driving the PWM while ARMED once the arm has had three
seconds without an angle change (`LOCAL_TRAP_SETTLE_MS`, `local_trap_servo_should_be_driven()`, commit
6773e51), and it logs `servo: PWM released` when it does, because state is reported, never assumed.
It is allowed to do that only because the latch holds. So "with the PWM signal driving continuously"
is no longer true of `[env:trap]`, and it is not a harmless stale sentence: it sends the next person
to size a cell, or a second rail, against hours of stall current that nothing draws, and it leaves
"before a trap goes outside" standing over the most expensive gate on the board after that gate has
been passed.

**What the verification does not prove**, and none of it follows from the paragraphs above:

- Nothing about a **different** mechanism. Over-centre is a property of this linkage, this horn
  mounting and this geometry. Rebuild the arm, mirror it, or lay out a PCB that moves the servo and it
  has to be re-verified the same way: arm it, pull the servo's supply, pull on the cord.
- Nothing about **how long** it holds. What was tested is a de-energised servo on a bench, not a night
  of wind and rain with an animal fighting the cord.
- Nothing about the arm's **position being known**. The latch removes the sustained current; it gives
  the firmware no way to see where the arm is — see "The servo cannot tell the firmware where the arm
  is" above. A latched mechanism whose arming sweep silently fell short latches nothing.
