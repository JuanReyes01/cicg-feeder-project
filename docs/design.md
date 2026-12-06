# CICG feeder project — design

Status: draft, 2026-09-22. Written from the client conversations; not yet validated in the field.

This is the document you read front to back, once. It states what the system must do, how it is put
together and in what order it gets built. Two reference documents sit beside it and are consulted
rather than read: the [node ↔ station protocol](protocol/messages.md) and the
[node wiring](hardware/wiring.md). The repository map lives in the [README](../README.md).

---

## 1. Context

### 1.1 What exists today

Each feeder is an isolated logger. It runs the WinterLab-Berlin
[Outdoor_RFID_Logger](https://github.com/WinterLab-Berlin/Outdoor_RFID_Logger) firmware on an
Adafruit Feather M0 carrying an **Adalogger FeatherWing** (microSD + PCF8523 RTC) and an Ultimate
GPS: it reads an external RFID reader module over UART (19200 8E1, Modbus RTU), timestamps readings
with GPS time and writes them to the SD card, which somebody walks out to collect. The analysis
pipeline that consumes those CSVs is `feeder-analysis`, proven against the legacy pipeline by a
parity gate.

Traps are separate boxes. A trap is an ESP32 with a servo and two buttons: a person arms it by hand
and fires it by hand, standing at the feeder.

### 1.2 What must change

A trap fires on its own when a target animal is read, and a person finds out without walking to the
feeder.

**A feeder holds one ESP32, and that board is the whole trap.** It carries the RFID module on UART,
the Adalogger FeatherWing (microSD on SPI, PCF8523 RTC on I²C) and the servo on **GPIO26**. It reads
tags, timestamps them, writes the SD record, holds the target list, decides, drives the servo itself
and talks to the station. There is no second board to ask. It is built as `[env:trap]`
(`-DAPP_READER -DREADER_LOCAL_SERVO -DSTATION_LINK_GATEWAY`), and it announces itself to the station
as `STATION_APP_TRAP` rather than `STATION_APP_READER`, so the protocol distinguishes the two
configurations instead of leaving the station to infer which one it is talking to.

Device 1 takes over everything the Feather did — reading the RFID module, timestamping, writing the
SD card — and adds the target-tag list and the radios. The **Adalogger FeatherWing is reused as
is**: it carries no microcontroller, only a microSD socket on SPI and a PCF8523 RTC on I²C, so it
wires straight to the ESP32.

**Amended 2026-09-27 — the trap is one board.** Until the servo was physically rewired off the
release board's PWM pin onto the reader's GPIO26, a feeder held two independent devices, each with
its own power, its own electronics and its own firmware. That design was real, it still builds, and
it is recorded below rather than deleted. Section 2.2 and most of section 3 are still written around
that split, each place carrying its own dated amendment where the live board differs; section 4's
roadmap is left as it was planned.

**Alternative, still building, not deployed: the two-device split.** `[env:reader_gateway]` plus
`[env:release]` still compile it and it still behaves as described, so it is a configuration and not
history — but nothing is flashed that way today.

| | Device 1 — reader | Device 2 — release |
|---|---|---|
| Sits | at the drinking port, antenna on its own cable | on the trap mechanism |
| Has | ESP32, RFID module, Adalogger FeatherWing | ESP32, servo |
| Does | reads tags, logs to SD, decides, talks to the station | moves the servo when told |
| Radio | ESP-NOW to device 2, ESP-NOW to the station | ESP-NOW to device 1 only |

Device 2 carries no reader, no card and no clock. It is an actuator with a radio. That is true of the
alternative and false of the live trap, which carries all three and the servo besides.

What leaves the node:

| Part | Why it goes | What replaces it |
|------|-------------|------------------|
| Feather M0 | A second MCU to power, house and maintain | The ESP32 does its work |
| Ultimate GPS | Only there to discipline the clock offline | The station's NTP-disciplined clock, delivered as `TIME_SYNC`, with the FeatherWing's PCF8523 holding it in between. The node never speaks NTP itself |
| Feather's LiPo charger | Cells are charged off the node today | Nothing for now; a TP4056 or a board with onboard charging when solar arrives |

**What this costs, stated plainly:** the scientific record now rides on firmware we are writing.
That is the real price of consolidating, and section 4 sequences the work so it is paid before any
Feather is removed from a feeder.

### 1.3 Site

The study site is in Fusagasugá, Colombia. There is Wi-Fi coverage in the feeder area, but the
client wants to place traps beyond its reach. Every node runs on battery, charged off-site; solar
panels are planned for a later iteration.

---

## 2. Requirements

| ID | Requirement |
|----|-------------|
| R1 | Traps must work at increasing distance from the Wi-Fi access point. |
| R2 | The system must deliver an activation signal that deploys a trap. |
| R3 | The set of RFID tags a trap is trying to catch must be configurable and editable remotely. |
| R4 | When a trap captures an animal, the user must be notified, and the notification must identify which trap fired. |
| R5 | The system must report which traps are currently armed. |
| R6 | The network must support at least 10 traps. |
| R7 | Monitoring runs 24 hours a day: no node sleeps. Sleep is a network-wide policy — either every node sleeps or none does, never a mix. The policy must become configurable in a later iteration. |
| R8 | The node must keep producing the scientific record the analysis pipeline already ingests, in the same CSV layout. |

R8 is not a client request. It is inherited: the moment the Feather leaves the feeder, this firmware
owns the data that years of study depend on.

**R8 is not met today. Four places downstream of it read as though it were, until they were corrected
here on 2026-09-27** — the §2.1 R8 bullet below, §3.7 contract 2, P2's "Done when" cell and §4.1. The
node writes one file, `/sdcard/tag_reads_v2.csv`, header `tag,timestamp_utc,clock_trusted`, timestamps in ISO-8601
with a trailing `Z`. The analysis app's ingest spec pins `time` as `DD.MM.YYYY HH:MM:SS` ("MUST NOT
be inferred") and takes unit, date and deployment from the path
`rfid/<deployment>/<YYYYMMDD>_UnitNN.CSV`, calling any other root unparseable. Wrong root, no unit
token, no date in the file name, different column names, different time format: the card this
firmware writes is not partially ingestible, it is unparseable by the contract as written. §3.7
contract 2 has the detail and open question 8 has the part nobody has decided.

### 2.1 What each requirement implies

- **R1** rules out Wi-Fi as the only transport. Extending Wi-Fi by mesh hops costs roughly half the
  throughput per hop and needs a powered relay at every hop. A sub-GHz link (LoRa, 915 MHz for this
  region) reaches kilometres in a single hop and is the cheaper answer to distance.
- **R2** is a downlink, operator to trap. Arming is not time critical: minutes of latency are
  acceptable. The *firing* decision is a different thing entirely — see ruling 1.
- **R3** is versioned configuration state per trap. A trap reports which version of the target-tag
  list it is running, so an operator can tell a delivered edit from a pending one.
- **R4** is the only latency-critical uplink in the system. An animal held in a trap is an animal
  welfare problem, so a capture alert is acknowledged end to end and retried until it is.
- **R5** is periodic state: armed, disarmed or fired, plus battery, clock and config version.
- **R6** fits inside the radio limits. ESP-NOW allows 20 peers (7 encrypted by default, up to 17).
  Meshtastic scales past 40 nodes before it throttles broadcast intervals.
- **R7** removes the night sleep window the original firmware uses (`NIGHT_START_HR` in `defs.h`)
  and goes further: nodes stay awake permanently. Radio latency stops being a design problem in both
  directions.
- **R8** means the CSV format is a contract, not an implementation detail: line shapes, file naming
  and folder layout all have to agree with `feeder-analysis`'s ingest spec, and the parity gate is
  the acceptance test. **They do not agree today.** This bullet said they "all come from" that spec,
  in the present tense, which was the most load-bearing of the false claims: it is the sentence
  somebody would quote to sign P2 off. The divergence is itemised in §3.7 contract 2.

### 2.2 Power

<!-- Anchor added 2026-09-27: this heading's real slug is #22-power, because the section number is
     part of it, so every deep link written as design.md#power resolved nowhere. Keep both. -->
<a id="power"></a>

Autonomy is explicitly **not** a goal for this iteration. Cells are charged off the node and swapped;
solar comes later. The numbers below are recorded so they are ready when it matters, not to drive
decisions now.

**The live trap is one board on one cell.** There is no second device to power and nothing left to
keep apart: the ESP32, the RFID reader, the SD card, the RTC, the radio and the servo all run from
the same 1S LiPo cell, and everything inside that board shares a ground, the servo's PWM line
included.

| Device | Powers | Supply |
|--------|--------|--------|
| The trap, one board | ESP32, RFID reader, SD, RTC, servo | 1S LiPo: buck-boost to 3.3 V for the ESP32, boost to ~5 V for the reader and for the servo (measured 4.9-5.0 V at the servo's own supply cable, 2026-09-27). Whether that boost is shared between the two, or the servo has one of its own, is **not established** — see [wiring](hardware/wiring.md#power-on-the-live-single-board-trap-measured-2026-09-27) |

**Alternative, still buildable, not the live configuration** (`[env:reader_gateway]` plus
`[env:release]` or `[env:release_selftest]`): two devices, each powering itself, sharing no wire at
all, not even a ground — everything between them travels by radio.

| Device | Powers | Supply |
|--------|--------|--------|
| 1, reader | ESP32, RFID reader, SD, RTC | 1S LiPo, buck-boost to 3.3 V + boost to 5 V for the reader |
| 2, release | ESP32, servo | 4×AA pack: the servo directly, and a buck down to 3.3 V for the ESP32 |

~~Device 2's buck can be the **LM2596 already on hand**~~ — retracted 2026-09-27 with the AA pack.
It needs at least 4.5 V in and a 1S cell tops out at 4.2 V, so it cannot serve the live node at all:
the same objection that rules out the board's own AMS1117. It stays on the shelf, recorded here so
nobody sources one twice, and its 5 mA quiescent draw is why it would not have been the right part
for an autonomy build either.

The servo keeping its own pack is not a choice any more, it is the shape of the system: the release
is a separate device, so a firing servo cannot sag anything the reader depends on.

**Amended 2026-09-27 — true of the two-board configuration only, and the live trap inverts it.** The
servo is on the same board and the same cell as the reader, the SD card, the RTC and the radio, so
the isolation the paragraph above describes is gone, and `[env:trap]` deliberately accepts the risk
as the cost of one board doing the whole job. Its own POWER WARNING holds the number: a 4×AA pack fed
straight to a servo sagged from 5.39 V to 3.4 V under load and rebooted the board repeatedly,
measured on the bench 2026-09-26. **That measurement is not void, it changed target.** The mechanism
was never "alkaline cells are weak", it was *servo spike → shared rail sags → something resets*, and
the AA pack sat **above** the servo's 4.8-6.0 V rating while a 1S cell sits **below** it, so the
headroom shrank. What changed is the victim: with AA the ESP32 browned out, which is loud. If the 5 V
boost is shared with the reader — **not yet established** — the victim is a silently lost read
instead: no reset, no log, no brownout message, just a read that never happened.

**Which read, though, and this document had it backwards until 2026-09-27.** It named the *arming*
sweep as the window where an animal goes unrecorded. That is the one window in which a lost read
costs nothing: arming happens with a person standing at the trap, handling the net, so no bird is
approaching and there is nothing to read. The window that really loses reads is *firing*, which by
definition has an animal at the port — and the operator accepts that loss deliberately: post-fire
behaviour is not the research target, so a read lost while the servo swings is a read nobody was
going to use. Getting this backwards was not untidy, it was expensive in both directions: it priced a
second rail and a bulk capacitor against a consequence that cannot occur, and it aimed the settling
test at a sweep during which nothing is trying to read, where the only available outcome is a
negative that means nothing. The question stays open. Its stakes are simply smaller, and different,
than they were written.

The test that settles it needs no hardware change — pass a tag across the antenna through the *fire*
sweep, not the arming one — and the fixes in order if it is shared are its own rail, then a
470-1000 µF local bulk capacitor. The third one, the mechanical latch, is no longer owed: open
question 1 was answered on the bench 2026-09-27, and the firmware now stops driving the PWM while
`ARMED`, which removes the sustained hold rather than budgeting for it. All of this is in
[wiring](hardware/wiring.md#power-on-the-live-single-board-trap-measured-2026-09-27). Until the boost
question is settled, give this board's own rail real margin before trusting it unattended.

It is amended in place rather than deleted because the firmware quotes it by name: `[env:trap]`'s
POWER WARNING and `apps/reader/main.c`'s own header both cite this exact sentence to say it no longer
holds. A reader who found those two and not this amendment would have to work out for themselves
which document was lying — and the sentence is the one someone relies on to decide a trap needs no
bulk capacitor, no separate servo rail and no brownout margin.

**The cell.** A single 8870129 LiPo pouch, 3.7 V nominal, sold as 10,000 mAh. Treat that rating as
unproven: the code means 8.8 × 70 × 129 mm, which is 79.4 cm³. 10 Ah at 3.7 V is 37 Wh, or
**466 Wh/L**, well above what a LiPo pouch delivers (250-300 Wh/L is typical). The honest planning
figure is **20-24 Wh**, pending a discharge test. 1S is fixed: the packs were already bought.

**Rails.** The reader needs 5 V, so it gets a boost straight from the cell. The ESP32 needs 3.3 V,
so its rail is regulated **down** and never routed through 5 V: a buck-boost from the cell is ~90%,
while boosting to 5 V and dropping through the board's AMS1117 is ~59%, and that regulator cannot
work from a LiPo anyway. Details and part choices are in the reader's own
[wiring](hardware/wiring.md#power) section — the one `#power` link left in this document, aimed there
on purpose, for the reader's own rail budget. Two more used to point here too; both were repointed
2026-09-27 to the measured single-board topology instead, and that section's own text now says
outright that whether the servo shares this boost is open, so a reader who lands on `#power` no
longer mistakes the reader-only rail for a settled answer.

**Order of magnitude, for later:** an ESP32 on Wi-Fi draws ~80-100 mA continuously, on LoRa ~40-50,
and the reader is somewhere under 400 mA — bounded by the 0.4 A converter that carries it today,
still unmeasured. LoRa roughly doubles the runtime of the same pack, which is worth remembering when
autonomy does become a goal.

### 2.3 Bandwidth

The existing corpus holds 8,225,579 readings in 1,326 files: about **6,200 readings per unit per
day**, ~74 KB raw. At Meshtastic's Long Fast preset (1.07 kbps theoretical) that is ~9 minutes of
airtime per unit per day before headers, hops or retransmissions. With ten units sharing one
channel, **raw readings never go over the radio**. Events do, and comfortably — see ruling 2.

**Amended 2026-09-27 — that conclusion is conditional on LoRa, and the live link is not LoRa.** The
arithmetic above is Meshtastic's Long Fast preset. The flashed transport is ESP-NOW to a gateway
ESP32 and a USB cable from there, where a frame costs about 4 ms and airtime is not the scarce
resource — so raw readings **do** cross the radio today, as `READS` (0x06): every tag the module
reports, batched 17 at a time or every 3 s, unpacked back into one row per read at the station. Read
"never over the radio" as "never over a link that spends 0.37 s on a frame", which is the argument
this section was always making. Stated as an absolute it is a principle the protocol's own catalogue
violates, and that shape is how a built, depended-on message gets proposed for deletion. Ruling 2
carries the decision.

### 2.4 Open questions

| # | Question | Why it matters |
|---|----------|----------------|
| ~~1~~ | ~~What holds a trap armed — the servo or a mechanical latch?~~ | **Answered on the bench 2026-09-27: the mechanism latches over-centre and holds with the servo completely de-energised.** Verified by disconnecting the servo's power with the trap armed, repeatedly, and watching the cord stay trapped every time. The answer is in the end *neither*: the servo sets the latch and then has no further job, so the firmware drives the PWM only until the arm has had 3 s to settle and then releases the pin (`components/local_trap`, firmware commit `6773e51`) instead of holding a stop it cannot quite reach for as long as the trap is armed. This was the most expensive open item on the board — "a trap cannot go outside until the mechanism holds without power" — and it is closed by measurement, not by argument. What it does **not** prove: it is a property of *this* mechanism and not of the firmware, so a rebuilt, mirrored or re-horned arm has to be re-verified the same way; and it says nothing about whether the cord is actually on the arm, which is open question 5's remaining half. **The geometry that makes it work:** rest at 70, armed at 50 — 20 degrees of travel, downward from rest — with no hold-backoff (`TRAP_CYCLE_ANGLE_REST` and `TRAP_CYCLE_HOLD_BACKOFF_DEG 0`, both `components/trap_cycle/trap_cycle.h` header defaults, never overridden; `TRAP_CYCLE_ANGLE_ARMED=50` set in `platformio.ini`'s `[env:trap]`). Only armed was actually measured on this mechanism, jogged one degree at a time from rest until the cord caught, 2026-09-27 — rest and the hold-backoff are the client's own prototype defaults, kept because this mechanism happens to match them. The prototype's inherited 0 was three and a half times this arm's real travel, so every sweep ended stalled against a stop it could never reach: that cost **two servos** before anybody measured the range, which is why the numbers are written down here and not only in a build flag. |
| 2 | What is the reader's range on the coil, in centimetres? | **Partly answered on the bench, 2026-09-23: the tag has to pass almost entirely through the coil.** That is centimetres, not tens of them, and it turns the feeder's geometry into part of the detection system: the coil has to encircle the exact spot where the bird puts its head, not sit near it. Still to measure properly, with the tag on the real mechanism. |
| 3 | Is there a location with permanent power for the station? | The station listens continuously and is the one device that should not be on battery. |
| ~~4~~ | ~~Does a trap fire on any tag in a shared list, or does each trap have its own?~~ | **Answered 2026-09-26: one list, shared by the whole network.** The study decides which animals matter, not the feeder. So `SET_TARGETS` may be broadcast to `0xFFFF` — the node's own `node_id` check admits it (`apps/reader/main.c`), and the station recomputes and re-pushes the shared list to every known trap on a roster edit, so editing "this trap's" targets edits every trap's. R3's per-trap versioning is unaffected: the list is one, only the *confirmation* is per trap. Full rationale: [messages.md open question 2](protocol/messages.md). |
| ~~5~~ | ~~Can a fired trap be re-armed remotely, or does it always need a person?~~ | **Answered 2026-09-26: remotely, in the single-board `[env:trap]` configuration.** The servo is on the reader board's GPIO26, so `ARM` from the station starts the sweep itself, through the UNGUARDED door (`trap_cycle_on_arm_press()` returns early only for ARMING and ARMED, so FIRED re-arms); it is refused only when `expires_epoch` says the order is stale, and obeyed-but-reported when the clock cannot judge it. The two-board build is unchanged and still answers `FAULT ARM_REQUIRES_PRESENCE`. What is **not** answered is the mechanism half: nothing proves the cord is on it — `wall_reached()` compares the *commanded* angle, so a remote arm can report a confident `armed` for a trap nobody prepared, which is what the limit switch would close. See [messages.md](protocol/messages.md) question 3 and open question 1 above. |
| 6 | How fast must a capture alert reach a person, and on what device? | Sets how hard the retry path works and whether the station needs SMS or LTE. |
| 7 | What does the RFID reader module draw, and what model is it? | **Draw measured 2026-12-05, model still unidentified.** Multimeter in series with the cell (trap 9AB4, PCB v0.1): ~400 mA for the whole trap, reading or not; 70-80 mA with the reader unplugged. The reader is ~320 mA from the cell, about 80 % of the trap. At the cell's realistic 20-24 Wh that is ~13-16 h with the reader, ~70-80 h without. The next board gets a high-side switch on the reader's 5 V (GPIO25, `READER_POWER_GPIO`) so it can be switched off at night or duty-cycled; the model decides whether it also has a low-power mode. |
| 8 | Which side of the raw-file contract moves — the node's format, the ingest spec, or a converter between them? | R8 gates pulling a Feather out of a feeder, and the two ends disagree in every dimension (§3.7 contract 2). Until this is decided, P2 cannot honestly be signed off and §4.1's parity gate cannot be run at all. A careless answer is the expensive one: it reaches for the firmware and takes the honest empty timestamp with it. |

---

## 3. Architecture

### 3.1 A feeder: one board

```mermaid
flowchart LR
    ANT["Antenna coil<br/>on its own cable"]
    RDR["RFID reader module"]
    subgraph trap["The trap — one ESP32, env:trap"]
        ESP1["ESP32"]
        WING["Adalogger FeatherWing<br/>microSD + PCF8523 RTC"]
        SRV["Servo"]
    end
    GW["Field station"]

    ANT --- RDR
    RDR -->|"UART 19200 8E1"| ESP1
    ESP1 <-->|"SPI + I²C"| WING
    ESP1 -->|"PWM, GPIO26"| SRV
    ESP1 <-.->|"ESP-NOW: events and commands"| GW
```

The FeatherWing is reused rather than replaced: no microcontroller of its own, just a microSD socket
on SPI and an RTC on I²C, so it is a breakout like any other.

**The trigger never leaves the board.** A target tag drives `trap_cycle_on_fire()` against this
board's own cycle, synchronously, in the same pass the tag was read, and the PWM leaves GPIO26 a few
lines later. There is no `FIRE` frame in this build and no `FIRED` to wait for, so there is no
trigger packet to lose and none to go looking for on the bench.

<!-- Anchor kept: wiring.md's deep link cites this section for why the two devices share no wire. -->
<a id="31-a-feeder-two-devices"></a>

#### Alternative configuration, still building, not the live build: two devices

**Amended 2026-09-27.** The servo signal was physically rewired off device 2's own PWM pin onto the
reader's GPIO26, so the diagram below is not what gets flashed. `[env:release]` and the ESP-NOW
trigger link still build and still behave exactly as described — only Wi-Fi was removed from this
firmware, not this. Sections 3.2, 3.5 and 3.6 below still lead with this split rather than the live
board, each with its own dated amendment where the two differ, so a reader who lands mid-document is
reading the alternative first there too.

```mermaid
flowchart LR
    ANT["Antenna coil<br/>on its own cable"]
    RDR["RFID reader module"]
    subgraph d1["Device 1 — reader"]
        ESP1["ESP32"]
        WING["Adalogger FeatherWing<br/>microSD + PCF8523 RTC"]
    end
    subgraph d2["Device 2 — release"]
        ESP2["ESP32"]
        SRV["Servo"]
    end
    GW["Field station"]

    ANT --- RDR
    RDR -->|"UART 19200 8E1"| ESP1
    ESP1 <-->|"SPI + I²C"| WING
    ESP1 ==>|"ESP-NOW: FIRE<br/>paired, acked"| ESP2
    ESP2 -->|"PWM"| SRV
    ESP1 <-.->|"ESP-NOW: events and commands"| GW
```

**One reader commands exactly one release — the one at its own feeder.** They are paired by MAC
address and each frame is link-layer acknowledged, but the link is neither encrypted nor
authenticated: `info.encrypt = false` in `components/trigger_link`, and no key is ever set anywhere
in the firmware. A MAC is not a credential and a source MAC is trivially forged, so anything within
ESP-NOW range could forge a `FIRE` and spring a trap. That was decided deliberately and the
consequence was written down with it — see [messages.md](protocol/messages.md)'s answered open
question 1.

This document said the opposite until 2026-09-27, in four separate places, and that is worth
recording rather than quietly fixing. A stated security guarantee is the one kind of stale claim a
reader cannot detect: it reads as a reason to stop thinking, and it invites someone either to
"restore" encryption that was consciously rejected or to tell the client the actuator command is
protected when it is not.

The split existed for a reason that has not stopped being true: the release is a separate device, so
a firing servo cannot sag anything the reader depends on. The single board deliberately accepts that
risk — `[env:trap]` measured it, 5.39 V down to 3.4 V on the retired 4×AA pack — as the cost of one
board doing the whole job. Section 2.2 carries the amendment.

At the network level:

```mermaid
flowchart TB
    subgraph field["Field — battery powered"]
        T1["Trap node"]
        T2["Trap node<br/>…up to 10"]
        F1["Plain feeder<br/>still a Feather logger, untouched"]
    end

    GWB["Gateway ESP32<br/>env:gateway"]

    subgraph station["Field station — permanently powered"]
        LINK["Station link"]
        UI["Local UI<br/>arm · targets · alerts"]
        ST["Storage"]
    end

    OP(["Operator"])
    AN["Analysis app<br/>desktop, off-site"]

    T1 -.->|"ESP-NOW: events"| GWB
    T2 -.->|"ESP-NOW: events"| GWB
    GWB -->|"USB serial"| LINK
    LINK --> UI
    LINK --> ST
    UI --> OP
    T1 -->|"SD card, collected by hand"| AN
    F1 -->|"SD card, collected by hand"| AN
    ST -->|"event exports"| AN
```

Only trap nodes and one gateway board join the network, and every board is pinned to the same
compiled-in `TRIGGER_LINK_CHANNEL` (`trigger_link.h`) — a gateway flashed on a different channel
boots, logs that it is up, and silently hears nothing. Feeders without a trap keep their Feather
loggers and are not part of this project: every requirement R1-R6 is about traps, and rebuilding
loggers that already work buys nothing.

**The gateway is a third board, and it is not at a feeder.** It sits at the station with a USB cable
into it and bridges the station link in both directions: ESP-NOW on the field side, USB serial on the
station side, which the station reads as `--transport serial` without knowing a gateway exists. It is
one per site, not one per trap — `components/gateway_route` maps up to ten traps onto that one USB
port. It was missing from this document entirely until 2026-09-27, which is the
expensive kind of omission: a station cannot speak ESP-NOW by itself, so anyone who provisioned
hardware from the diagram above ended up with a station that hears nothing from any trap and no hint
of what the missing piece was.

### 3.2 Responsibilities

| Component | Owns | Does not own |
|-----------|------|--------------|
| Device 1, reader | Reading tags, timestamping, the SD record, the target list, the armed state, the decision to fire, both radio links | The servo. It asks; it does not move anything. |
| Device 2, release | Moving the servo when its paired reader says so, and reporting its own health | Any decision. It has no tag list, no clock and no opinion. |
| Device 3, gateway | Bridging the station link: ESP-NOW frames to USB serial and back, COBS only on the USB hop | Any interpretation of what it carries. It reads only `node_id`, to route a downlink, and originates one message of its own (`GATEWAY_PRESENT`) |
| Field station | The station end of the station link, operator UI, alert delivery, event storage, config distribution | Scientific analysis, and firing traps |
| Analysis app | Visits, presence, returns, exports, quality reporting | Anything real-time or device-facing |

**Amended 2026-09-27 — the live configuration is one board, and this table describes the
alternative.** The trap built as `[env:trap]` (`-DREADER_LOCAL_SERVO`) is a single ESP32: the same
board reads tags, timestamps, writes the SD record, holds the target list, runs the arm/fire cycle
(`components/trap_cycle` through `components/local_trap`) and drives the servo itself on GPIO26. For
that build, every "Owns" cell above belongs to the one board, and the reader's "Does not own" cell —
"The servo. It asks; it does not move anything" — is false: it moves it directly.

The two-board split still builds (`[env:reader_gateway]` plus `[env:release]`), but its ownership is
the **reverse** of the rows above, which is worse than merely stale. The release board holds the
arm/fire cycle and therefore the armed state: a person places the cord and presses the button on that
board, and only that board can know its own servo is holding against its stop. The reader mirrors the
state the release reports. The reader still decides which tag is a target and when to send `FIRE`,
and the release still has no tag list and no clock. Both halves of that are stated in the two files'
own header comments (`apps/reader/main.c`, `apps/release/main.c`).

Getting this wrong costs a wrong edit or a wrong review: this is the table someone consults to decide
which component may touch PWM, and the rows above say the reader must not — while the live build's
reader is the only thing driving the servo.

Keeping the decision in device 1 is what makes device 2 cheap: no reader, no card, no RTC, no LoRa,
and firmware small enough to be obviously correct.

### 3.3 Design rulings

1. **The trigger crosses exactly one dedicated link, never the mesh and never the station.** The
   servo lives in a second device, so a radio hop in the trigger path is unavoidable — but it is one
   hop, between two devices metres apart, over ESP-NOW: milliseconds, paired by MAC, acknowledged and
   retried immediately. Routing a trigger through relays or through the station would add hundreds of
   milliseconds and a chance to lose the packet exactly while the animal is in position. The decision
   itself never leaves device 1: no station, no operator and no network is consulted to fire, and an
   armed trap stays armed through a reboot and through a dead uplink.

   **Amended 2026-09-27 — the hop is gone, not merely fast.** The servo moved onto the reader's own
   GPIO26, so in the live `[env:trap]` build the trigger path is a synchronous in-process call,
   `trap_cycle_on_fire()` against the local cycle, in the same pass the tag was read: no hop, no ack,
   nothing that can time out, and no `pending_capture` to hold a fire in flight. The one-hop
   reasoning above is not wrong, it is now about the two-board alternative, which still builds as
   `[env:reader_gateway]` plus `[env:release]` — the ESP-NOW trigger link was never deleted, only
   Wi-Fi was. Left unamended, this ruling reads as a live constraint: it keeps an engineer defending
   and tuning a latency budget, a millisecond retry loop and a capture-timeout machinery that the
   flashed build does not contain.
2. **The radio carries events, never raw readings.** A feeding animal produces dozens of reads per
   visit; the node collapses them into one visit event. The raw record stays on the SD card, which
   remains the source of truth. Section 2.3 is why.

   **Amended 2026-09-26 — the node no longer collapses anything.** This ruling was made to fit LoRa,
   where a visit costs 0.37 s of airtime and sending thirty reads for one hummingbird is impossible.
   The deployment is not LoRa: the flashed transport is ESP-NOW to a gateway ESP32 and a USB cable
   from there, where a frame costs about 4 ms. The constraint that justified aggregating is gone, so
   the node reports **every read**, and computing visits from them belongs to the analysis application
   on the computer.

   The reason that is the right place, and not merely the affordable one: **the gap that ends a visit
   is a biological parameter, not a firmware constant.** Twenty seconds of silence may end a visit
   for one species and not another, and nobody knows the right value yet. Buried in an ESP32,
   changing it means reflashing feeders in the field; in the analysis application, it can be tried
   several ways against the same data.

   ~~No new message is needed. A single read is a `VISIT` with `duration_s = 0` and
   `read_count = 1`, so the protocol and the station's schema are unchanged.~~ **Corrected
   2026-09-27: a new message was needed, and it was built.** Per-read reporting landed as `READS`
   (0x06), a batch that keeps each read's own tag and its own epoch — one frame per 17 reads rather
   than one frame per read, which is exactly what a `VISIT` with `duration_s = 0` could not do.
   `VISIT` (0x03) stayed unimplemented on the node and is not needed. Left as written, this sentence
   was an invitation to delete `READS` as a protocol mistake: an engineer reads "the radio carries
   events, never raw readings" above, finds a message in the catalogue that carries exactly raw
   readings, and removes the frame the analysis model now depends on — the same shape of argument
   that produced the rejected auto-disarm. If the client ever outruns ESP-NOW range (R1) and LoRa
   returns, aggregation comes back where it belongs, as a transport optimisation that lives wherever
   bandwidth is scarce and nowhere else — but it comes back as a change to `READS`, not as a `VISIT`
   nobody ever built.
3. **The SD card is the buffer, not just the archive.** Events are pushed as they happen, and what
   the station has not acknowledged stays on the card behind a cursor. A node that spends three
   hours unreachable sends its backlog afterwards; nothing is lost because the radio was down.
4. **The station schedules, the nodes do not.** Catch-up happens when the station asks a node what
   it has after event *X*. No node needs to know when its turn is, so no clock synchronisation
   between nodes is required. Adding a node means adding it to the rotation.
5. **Star first, mesh as a documented fallback.** Relaying is available because nothing sleeps, and
   it is the answer for a trap that cannot reach the station on its own. It is not the default: a
   single LoRa hop covers kilometres, and every relayed packet multiplies airtime. Add hops only for
   traps that measure a bad link — but reserve the hop field in the frame now, because adding it
   later breaks the protocol version.
6. **The radio sits behind an interface.** ESP-NOW is the cheapest way to get two nodes talking on
   the bench; LoRa is what reaches across the site. The protocol is defined independently of both.
7. **Sleep is a network-wide policy.** Either every node sleeps or none does, so a node is never
   asleep while its neighbours relay.

### 3.4 Transmission: push now, reconcile later

The arithmetic says real time is affordable and batching is not needed for capacity:

- a visit event is ~20 bytes, ~50 with the header, which is **0.37 s of airtime** at Long Fast;
- ten nodes at ~200 events a day each is ~740 s of airtime per day, under **1% channel occupancy**.

With the channel idle 99% of the time, collisions are rare and an ack with retry handles them. So
events go out **when they happen**, and the scheduled turn exists as the *recovery* path, not the
main one: the station polls each node in rotation for anything after the last acknowledged event.

A capture never waits for a turn. It is the one message with a live animal behind it.

### 3.5 What happens on a capture

**Amended 2026-09-27 — the live trap is one board.** `[env:trap]`, `-DREADER_LOCAL_SERVO`, servo on
GPIO26. The live sequence is first; the two-board sequence keeps its place below it, labelled,
because it still builds.

```mermaid
sequenceDiagram
    participant A as Tagged animal
    participant R as RFID reader
    participant T as The trap — one ESP32
    participant S as Field station
    participant P as Operator

    A->>R: PIT tag
    R->>T: frame on TXD
    T->>T: validate CRC, extract the tag
    T->>T: timestamp it
    T->>T: match against the target list, check armed
    T->>T: fire the local cycle — the servo moves on GPIO26
    T->>S: CAPTURED (ack required)
    S-->>T: ACK
    S->>P: alert — which trap, which tag, when
    T->>T: append the reading to the SD card
    Note over T,S: no ack from the station? retry with backoff,<br/>and keep reporting state = fired in every heartbeat
```

There is no `FIRE` here, no `FIRED`, and no confirmation timeout. `CAPTURED` is emitted straight off
the local cycle's own ARMED → FIRED transition, in the same pass as the read, so nothing is awaited
and nothing can expire. That matters for whoever debugs a missing or a spurious `CAPTURED`: there is
no release confirmation to wait for and none to go looking for, because this build does not contain
one.

**The SD write comes after the fire decision, and that reverses what this section used to claim.** It
read "writing the reading comes before the match on purpose"; `sd_record_append()` is called strictly
after the fire decision has already run for that same read, deliberately, so the record is never
bought at the price of delaying a release while an animal is in position. That is true in **both**
builds — the two-board sequence below was drawn the wrong way round too. The rationale that survives
is the one that was actually load-bearing: **every read the module reports gets a line** — target or
not, armed or not — which is what makes the card the source of truth. Its position in the order never
was.

#### The same capture in the two-board build (`[env:reader_gateway]` plus `[env:release]`)

```mermaid
sequenceDiagram
    participant A as Tagged animal
    participant R as RFID reader
    participant D1 as Device 1 — reader
    participant D2 as Device 2 — release
    participant S as Field station
    participant P as Operator

    A->>R: PIT tag
    R->>D1: frame on TXD
    D1->>D1: validate CRC, extract the tag
    D1->>D1: match against the target list, check armed
    D1->>D2: FIRE (ESP-NOW, acked)
    D1->>D1: append the reading to the SD card
    D2->>D2: move the servo
    D2-->>D1: FIRED
    D1->>S: CAPTURED (ack required)
    S-->>D1: ACK
    S->>P: alert — which trap, which tag, when
    Note over D1,D2: no ack in milliseconds? retry at once.<br/>The animal is still there.
    Note over D1,S: no ack from the station? retry with backoff,<br/>and keep reporting state = fired in every heartbeat
```

Only this build gates `CAPTURED` on the release's `FIRED` confirmation, through
`components/pending_capture`: the reader sends `FIRE` and reports a capture when — or if — the
release actually confirms it, never on send alone. The two retry loops are deliberately different —
the trigger link retries in milliseconds because an animal is in position, the uplink retries for as
long as it takes because an animal is in the trap. That argument is why the split was chosen and it
stays here with the diagram it belongs to.

### 3.6 State, and which device holds it

The trap's state lives in **device 1**, because that is where the decision lives. Device 2 keeps only
what it needs to move an arm.

**Amended 2026-09-27:** in the live single-board build there is no device 2, and the state lives in
that one board's own `trap_cycle`. In the two-board build the state lives in **device 2**, which owns
the cycle, and device 1 mirrors what the release reports — the opposite of the sentence above. The
transitions themselves are the cycle's transitions either way, which is why the diagram still stands.

```mermaid
stateDiagram-v2
    state "Device 1 — the trap's state" as D1 {
        [*] --> Idle
        Idle --> Armed: arm button at the trap on device 2, mirrored here
        Armed --> Idle: DISARM
        Armed --> Fired: target tag read, FIRE acked
        Fired --> Idle: serviced on site
        Idle --> Fault: reader silent · SD write failed · clock unset · release unreachable
        Armed --> Fault: reader silent · release unreachable
        Fault --> Idle: cleared
    }
```

**`release unreachable` is a fault, not a detail.** A trap whose release stops answering is not
armed, whatever it believes: device 1 pings its release on a heartbeat, and a silent release makes
the trap report `Fault` rather than pretend it can still catch something.

Device 2's own machine is three states wide: idle, moving, fault (servo stalled or pack too low to
move it). It reports them to device 1 and does nothing else with them.

**In this two-device configuration the station's `ARM` cannot arm anything.** It is answered with
`FAULT` / `STATION_FAULT_ARM_REQUIRES_PRESENCE` (`apps/reader/main.c`), because only a person placing
the cord and pressing the button on device 2 can wind the servo, and device 1 mirrors whatever the
release reports. The diagram above said `ARM from the station` until 2026-09-27, which is the shape
of mistake that costs twice: once when somebody flashes `[env:reader14]` plus `[env:release]`,
presses Arm on the station page, gets a `FAULT` and files it as a bug — and worse when somebody
designs on top of a remote-arming capability this build deliberately refuses on the grounds that a
person must be at the trap.

**The live single-board configuration differs on exactly this.** In `[env:trap]`
(`-DREADER_LOCAL_SERVO`, servo on GPIO26) `ARM` from the station **does** arm: the sweep runs on this
board, `DISARM` releases locally, and a FIRED trap can be re-armed remotely with nobody at the
mechanism (open question 5, and `messages.md` question 3). `release unreachable` cannot occur there
at all, because there is no remote release to be unreachable — so the fault arrows above, and the
heartbeat ping they rest on, belong to the two-device diagram and not to the live trap.

### 3.7 The two contracts

Four repositories, two contracts. Everything else is internal to one of them.

1. **[The wire protocol](protocol/messages.md)** — between nodes and the station. The nodes are
   written in C and the station in Python, so the contract lives as a versioned document, not as a
   shared library.
2. **The raw file format** — between the node and the analysis app. See
   `feeder-analysis/openspec/changes/rfid-pipeline-refactor/specs/raw-ingest/`.

   ~~The node does not invent a format: it writes the CSV layout the analysis app already ingests and
   validates against the legacy pipeline.~~ **Corrected 2026-09-27: it does invent one, on purpose,
   and the two ends do not meet.** The node writes a single `/sdcard/tag_reads_v2.csv`, header
   `tag,timestamp_utc,clock_trusted`, ISO-8601 timestamps with an explicit `Z`
   (`components/sd_record/sd_record.h`, `apps/reader/main.c`). The spec pins `DD.MM.YYYY HH:MM:SS`,
   derives unit, date and deployment from the path `rfid/<deployment>/<YYYYMMDD>_UnitNN.CSV`, and
   treats any other root as unparseable. There is no dimension in which the node's card satisfies it.

   **The node's side is argued, not careless, and closing this gap by flattening it would destroy
   real work.** `sd_record.h` spends sixty lines on why: an untrusted read gets an **empty**
   `timestamp_utc` rather than a rendered 1970 date, because a plausible-looking default standing in
   for a fact the system does not have is this project's named defect; `clock_trusted` is a separate
   column so "no clock yet" cannot be read as "the clock said 1970"; and the column was *renamed*
   from `epoch_utc` so that an old numeric parser fails loudly instead of silently reading an ISO
   string as a number. Anyone who "fixes" the divergence by emitting `DD.MM.YYYY` from the node loses
   all three.

   **Which side moves is not decided, and this document should stop implying that it has.** Three
   options: the node adopts the legacy layout and gives up the argument above; the ingest spec grows
   a second raw convention, which it is already shaped for (it carries two roots, `rfid/` and
   `backup/`); or a converter sits between them — the obvious candidate, because the station already
   exports CSV and it is the only option that changes neither honest record. Open question 8.

The second contract used to be the Feather's problem. It is ours now, which is what R8 says.

---

## 4. Roadmap

```mermaid
flowchart LR
    P0["P0<br/>Read tags"] --> P1["P1<br/>Trigger link"]
    P1 --> P2["P2<br/>Logging"]
    P2 --> P3["P3<br/>Talking to the station"]
    P3 --> P4["P4<br/>Field station"]
    P4 --> P5["P5<br/>Range and scale"]
    P5 --> P6["P6<br/>Power and solar"]
    P2 -.->|"gates"| DEPLOY(["A Feather may be<br/>retired from a feeder"])
    P4 --> P7["P7<br/>Board and enclosure"]
    P7 --> P5
    P7 -.->|"gates"| OUTSIDE(["A trap may go<br/>outside, in a box"])
```

| Phase | Goal | Done when | Covers |
|-------|------|-----------|--------|
| P0 | Read tags | Device 1 parses the reader's frames, checks the CRC and prints tags | — |
| P1 | Trigger link | A tag in device 1's NVS target list makes device 2 fire its servo over a paired, acknowledged ESP-NOW link, with no station involved | R2 |
| P2 | Logging | Readings land on the SD card with RTC time and survive power cuts — **and land in a file an analysis run can read**. The first two are built. The third is not: the node's format and the ingest spec diverge in every dimension (§3.7 contract 2), and "in the ingest format" sat in this cell as though it were already true, which is the cell somebody reads before signing P2 off and pulling a Feather | R8 |
| P3 | Talking to the station | Capture alert, heartbeat and release health, acknowledged and retried, cursor-based catch-up | R4, R5 |
| P4 | Field station | A Raspberry Pi station with a local UI — arm and disarm, edit targets, see alerts and armed state, poll for backlog — reached by the traps through a USB-attached gateway ESP32 (`[env:gateway]`), flashed on the same `TRIGGER_LINK_CHANNEL` as every other board. The Pi is not the gateway: it cannot speak ESP-NOW | R3, R4, R5 |
| P5 | Range and scale | The site is surveyed, the transport is chosen on that evidence, ten feeders in the field | R1, R6 |
| P6 | Power | Budget measured, solar, charging, configurable sleep policy | R7 |
| P7 | Board and enclosure | The jumpered prototype becomes soldered or crimped connections with strain relief on a board that stops being rewired, in a box that can sit in the weather. Numbered last, ordered earlier: P0-P6 are cited by name in other documents, so inserting a phase would break those citations, but this one has to finish before P5 puts ten feeders in the field | — |

P1 comes before logging on purpose: it is the riskiest unknown in the whole design, because it puts
a radio hop where a wire used to be. Prove it early, with a tag in one hand and a stopwatch on the
servo.

**The prototype uses only the ESP32's own radio. No LoRa is bought yet.** P5 starts with a range
survey, not a purchase: two ESP32s with `WIFI_PROTOCOL_LR` enabled — Espressif's proprietary Long
Range mode, about a kilometre line of sight, usable here because every device in the network is an
ESP32 — one left where the station would sit, the other walked around the site, noting where the
link dies.

That survey decides the spend. Three outcomes: it covers every feeder and no radio is bought; it
covers some, and only the far readers get LoRa; it covers little, and LoRa is bought for all
readers, knowing exactly why. Note that **2.4 GHz is absorbed by foliage**, which is precisely where
915 MHz earns its price — so the survey has to be walked in the real vegetation, not across a car
park. Releases never need LoRa: they only ever talk to the reader beside them.

**P2 gates deployment, not development.** Radio work can proceed on the bench in parallel, but no
Feather comes out of a feeder until this firmware writes files the pipeline accepts.

**The jumpers are a chosen stage, and until 2026-09-27 this roadmap had no exit from them at all.**
There was no board or enclosure phase in P0-P6, while three other documents described the current
wiring as a deficiency to fix — which is how somebody ends up soldering a rig that is still being
rewired most weeks — the reader's RX pin has already moved once and the servo landed on a board that
had no servo before, both of which would have been desoldering jobs. It stays reversible on purpose
and gets committed to copper when it stops moving; that is what P7 is, and it turns pending.md's
soldering requirement into a condition on a phase instead of a bench item somebody could start today.
What the stage genuinely costs is worth carrying as a standing diagnostic rule, not as a wiring
complaint: **a loose jumper disguises itself as a software bug.** It cost three false diagnoses in
one day — three hunts through firmware for a fault that was a connector — so on this prototype,
reseat before you read code.

### 4.1 How P2 gets validated cheaply

The Feather is not thrown away: it becomes the reference. Run both on the same reader for a few
days, then diff the two SD cards. The format is documented and `feeder-analysis` already has a
parity gate, so "our logger agrees with the proven one" is a test that can actually be run, not a
hope.

**Amended 2026-09-27 — it cannot be run yet, and that is the gate rather than a detail of it.** The
parity gate compares what the ingest can read, and the ingest cannot read the node's card at all
(§3.7 contract 2). Diffing the two cards today means spending the few days, collecting both, and
discovering there is nothing to compare: one file the pipeline parses by path and one it refuses at
the first segment. The validation stays cheap, but it starts after one side of contract 2 moves, not
before.

### 4.2 Worth doing early even though it looks premature

- **Reserve the hop field in the protocol header** in P3, before any node is deployed.
- **Keep the two links apart in the code** from P1. The trigger link and the station link have
  opposite priorities — milliseconds versus reliability over hours — and merging them later is much
  harder than keeping them separate from the start.
- **~~Measure the trigger latency in P1~~ — measured, 2026-09-23: 6.3 ms and 6.9 ms** from the tag
  being parsed to the release confirming, over ESP-NOW on the bench. The radio hop that ruling 1
  worried about costs almost nothing against an animal that feeds for seconds.
  **The caveat that keeps this honest:** that figure ends when the servo is *commanded*, not when the
  arm has *moved*. A servo takes on the order of a hundred milliseconds to travel, and **nothing on
  this board can see it happen** — which is a stronger statement than the "that has not been
  measured" this bullet carried until 2026-09-27, and the correction matters more than the missing
  number. A hobby servo closes its position loop *inside the servo*, on a potentiometer with no wire
  out: three wires, PWM in, nothing back. `wall_reached()` in `components/trap_cycle` compares the
  firmware's own commanded angle against a constant, so what the firmware knows is the angle it
  *asked for*, permanently. A blocked arm answers by drawing more current and saying nothing at all;
  the two servos this project has already killed are the evidence that the feedback never reaches the
  code. "Not measured" reads as an invitation to go and measure it — stall-current sensing, travel
  timing heuristics, reading the servo back — which is a week of instrumentation aimed at a signal
  that is not present on the board. The one route that exists is a **limit switch on a spare GPIO**,
  and the code is already shaped for it: a single function decides whether the wall was reached, and
  it is the only thing that would have to start asking a pin. The electrical path is proven fast; the
  mechanical one is not slow-and-unknown, it is unobservable from here until that switch is wired.
- **Keep the station link behind an interface** from P3, so P5 swaps ESP-NOW or Wi-Fi for LoRa
  instead of rewriting the device.
- **Flush every reading to the SD card** rather than buffering in RAM, and treat a failed write as a
  `Fault`. A logger that silently stops logging is worse than one that reports it cannot.
- **~~Hold the armed position mechanically, not with servo torque~~ — done, and it was already true:
  verified on the bench 2026-09-27** by de-energising the servo with the trap armed, repeatedly, and
  watching the over-centre linkage hold the cord with no signal at all. The item was right about the
  cost — it does change the mechanism — but this mechanism turned out to have the property already,
  and nobody had tried the one-minute test that shows it. The firmware now stops driving the PWM
  while `ARMED` because of it (commit `6773e51`), which removes the sustained stall this bullet, the
  power section and three hardware notes were all written around. Open question 1 carries the
  evidence and what it does not prove.
