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
Adafruit Feather M0 Adalogger: it reads an external RFID reader module over UART (19200 8E1, Modbus
RTU), timestamps readings with GPS time and writes them to an SD card that somebody walks out to
collect. The analysis pipeline that consumes those CSVs is `feeder-analysis`, and it is proven
against the legacy pipeline by a parity gate.

Traps are separate boxes. A trap is an ESP32 with a servo and two buttons: a person arms it by hand
and fires it by hand, standing at the feeder.

### 1.2 What must change

A trap fires on its own when a target animal is read, and a person finds out without walking to the
feeder.

**The loggers are left alone for now.** A trap-equipped feeder keeps its Feather, its reader and its SD
card exactly as they are, and gains a second board — an ESP32 — that listens to the same reader,
drives the servo and carries the radio. Feeders without a trap need no change at all. This is a choice made for speed, not a rule: see ruling 1 for what it costs and when to revisit it.

That split is the central decision of this design, and section 3 explains why.

### 1.3 Site

The study site is in Fusagasugá, Colombia. There is Wi-Fi coverage in the feeder area, but the
client wants to place traps beyond its reach. Every node runs on battery; solar panels are planned
for a later iteration.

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

### 2.1 What each requirement implies

- **R1** rules out Wi-Fi as the only transport. Extending Wi-Fi by mesh hops costs roughly half the
  throughput per hop and needs a powered relay at every hop. A sub-GHz link (LoRa, 915 MHz for this
  region) reaches kilometres in a single hop and is the cheaper answer to distance.
- **R2** is a downlink, operator to trap. Arming is not time critical: minutes of latency are
  acceptable. The *firing* decision is a different thing entirely — see ruling 2.
- **R3** is versioned configuration state per trap. A trap reports which version of the target-tag
  list it is running, so an operator can tell a delivered edit from a pending one.
- **R4** is the only latency-critical uplink in the system. An animal held in a trap is an animal
  welfare problem, so a capture alert is acknowledged end to end and retried until it is.
- **R5** is periodic state: armed, disarmed or fired, plus battery, clock and config version.
- **R6** fits inside the radio limits. ESP-NOW allows 20 peers (7 encrypted by default, up to 17).
  Meshtastic scales past 40 nodes before it throttles broadcast intervals.
- **R7** removes the night sleep window the original firmware uses (`NIGHT_START_HR` in `defs.h`)
  and goes further: nodes stay awake permanently. Radio latency stops being a design problem in both
  directions, and **battery life becomes the binding constraint of the whole system**.

### 2.2 Power constraints

**Three independent supplies, one ground.** Ruling 1 applies to power as much as to firmware: what
is proven must not be endangered by what is new.

| Domain | Powers | Supply | Status |
|--------|--------|--------|--------|
| Logging | Feather M0, RFID reader, GPS, SD | Its own LiPo, through the existing chain | Works today, left as it is |
| Trapping and network | ESP32 and its radio | Its own LiPo + buck-boost to 3.3 V | To build |
| Release | Servo | 4×AA pack | Works today |

Grounds are tied together, because the PWM line between the ESP32 and the servo is a signal and a
signal needs a reference. Nothing else crosses between the domains.

The ESP32 does **not** hang off the Feather's 3.3 V rail. It peaks at hundreds of milliamps when its
radio transmits, and a brownout there would take down the logger — exactly the failure ruling 1
exists to prevent.

**The ESP32's cell.** A single 8870129 LiPo pouch, 3.7 V nominal, sold as 10,000 mAh. Treat that
rating as unproven: the code means 8.8 × 70 × 129 mm, which is 79.4 cm³. 10 Ah at 3.7 V is 37 Wh, or
**466 Wh/L**, well above what a LiPo pouch delivers (250-300 Wh/L is typical). The honest planning
figure is **20-24 Wh, i.e. 5,400-6,400 mAh**, pending a discharge test. 1S is fixed: the packs were
already bought.

**Its rail is regulated down, never boosted up.** A buck-boost from the cell to 3.3 V runs ~90% and
uses the cell all the way to 3.0 V. Going up to 5 V and back down through the board's AMS1117 costs
~59%, and that regulator cannot work from a LiPo anyway: it needs roughly 4.4 V in. Feed the board's
3V3 pin from the buck-boost and bypass its regulator. A board with onboard LiPo management (Heltec,
T-Beam) does this for you and adds a charger.

**The draw.** Under R7 nothing sleeps, so consumption is continuous:

| Load on the new cell | Estimate |
|------|----------|
| ESP32 associated to Wi-Fi, listening | ~80-100 mA → ~8 Wh/day → **2-3 days** |
| ESP32 with LoRa in continuous receive | ~40-50 mA → ~4 Wh/day → **5-6 days** |

**LoRa roughly doubles the runtime** versus Wi-Fi, which makes it the better transport even for a
trap that has the access point in range. Transmitting is not the problem — a LoRa packet is ~120 mA
for ~100 ms. Staying awake is.

The reader is no longer in this budget: it is the logger's load, on the logger's cell, as it already
is in the field. That existing chain is inefficient — cell → linear regulator → **PTM2-3-S5-S**
boost is about 63% end to end, and the PTM2's 0.4 A ceiling bounds the reader's draw from above —
but improving it means touching a working logger, which this iteration does not do. It is recorded
in [wiring](hardware/wiring.md#power) as a later optimisation.

**If runtime has to grow without changing the battery**, cells go in **parallel**: same voltage,
more capacity, and the packs are already on hand. Series needs a balancing BMS and turns a simple
node into a battery-management problem.

### 2.3 Bandwidth constraint

The existing corpus holds 8,225,579 readings in 1,326 files: about **6,200 readings per unit per
day**, ~74 KB raw. At Meshtastic's Long Fast preset (1.07 kbps theoretical) that is ~9 minutes of
airtime per unit per day before headers, hops or retransmissions. With ten units sharing one
channel, **raw readings do not fit over LoRa**. Visits do, and that is what ruling 3 is about.

### 2.4 Open questions

| # | Question | Why it blocks |
|---|----------|---------------|
| 1 | What battery capacity does each node carry, and how many days are expected between service visits? | Under R7 nothing sleeps. The estimate gives days, not weeks; if that does not match the expectation, R7 or the power source has to change. |
| 2 | Is there a location with permanent power for the gateway, near the access point or mains? | The gateway listens continuously and is the one node that should not be on battery. |
| 3 | How fast must a capture alert reach a person? Seconds, minutes, or within an hour? | Sets how hard the retry path has to work, and what happens when the gateway is unreachable. |
| 4 | What does the RFID reader module draw, and what model is it? | No longer blocking: the reader sits on the logger's cell, and the PTM2 it runs through bounds it below 0.4 A. It still decides how long a trap-equipped feeder lasts overall, and the module is still unidentified. |
| 8 | Does the tap disturb the logger? | Expected not to — an RX pin observes without loading the line — but it is the one assumption this design rests on, and P0 must prove it. |
| 5 | Who receives the capture alert, and on what device? | Decides whether the station needs a server, a phone app or SMS/LTE. |
| 6 | Does a trap fire on any tag in a shared list, or does each trap have its own? | Affects the configuration model in R3 and whether `SET_TARGETS` is ever broadcast. |
| 7 | Can a fired trap be re-armed remotely, or does it always need a person on site? | Affects the state machine and the servo mechanism. |

---

## 3. Architecture

### 3.1 Shape of the system

A trap-equipped feeder holds two boards that never talk to each other. They share one thing: the
serial line coming out of the RFID reader.

```mermaid
flowchart LR
    RDR["RFID reader module<br/>emits a frame per tag read"]
    FM0["Feather M0<br/>logs to SD, GPS time<br/><b>unchanged</b>"]
    SD[("SD card<br/>scientific record")]
    ESP["ESP32<br/>target list · servo · radio"]
    SRV["Servo"]
    GW["Field station"]

    RDR -->|"TXD"| FM0
    RDR -->|"same TXD, passively tapped"| ESP
    FM0 --> SD
    ESP --> SRV
    ESP -.->|"radio: events and commands"| GW
```

The reader's TXD is a serial line, and a serial line can drive more than one listener: an RX pin
observes without loading it. So the ESP32 sees **exactly the same tag frames, at the same instant**,
without the Feather knowing it is there and without a single line of the logger's firmware changing.

At the network level that gives:

```mermaid
flowchart TB
    subgraph field["Field — battery powered"]
        T1["Trap-equipped feeder<br/>Feather + reader + ESP32 + servo"]
        T2["Trap-equipped feeder<br/>…up to 10"]
        F1["Plain feeder<br/>Feather + reader only, unchanged"]
    end

    subgraph station["Field station — permanently powered"]
        GW["Gateway"]
        UI["Local UI<br/>arm · targets · alerts"]
        ST["Storage"]
    end

    OP(["Operator"])
    AN["Analysis app<br/>desktop, off-site, later"]

    T1 -.->|"radio"| GW
    T2 -.->|"radio"| GW
    GW --> UI
    GW --> ST
    UI --> OP
    F1 -->|"SD card, collected by hand"| AN
    ST -->|"raw files"| AN
```

Only trap-equipped feeders join the network. Every requirement R1-R6 is about traps; nothing asks
for the plain feeders to be online, and making them online would mean rewriting a logger that
already works.

### 3.2 Responsibilities

| Component | Owns | Does not own |
|-----------|------|--------------|
| Feather M0 logger | Reading tags, GPS time, writing the scientific record to its SD card | Anything about trapping or the network. It does not even know they exist. |
| ESP32 trap node | Matching reads against its target list, firing the servo, the radio link, reporting state | The scientific record. It stores no readings and is never in the data path. |
| Field station | Gateway to the nodes, operator UI, alert delivery, event storage, config distribution | Scientific analysis, and deciding when a trap fires |
| Analysis app | Visits, presence, returns, exports, quality reporting | Anything real-time or device-facing |

The two boards in one box are deliberately ignorant of each other. There is no inter-MCU protocol to
design, debug or keep in lockstep — only a shared serial line that one of them happens to overhear.

### 3.3 Design rulings

Treat these as decided unless the field says otherwise.

1. **Leave the logger alone — because it is the shortest path, not because it is sacred.** The
   Feather's firmware can be changed, and one day it may be worth changing. Today it is not: keeping
   it means the trap works without re-proving RFID reading, GPS timestamping, SD integrity and the
   CSV format the analysis pipeline validates. Two MCUs also mean a bug in brand-new radio firmware
   cannot cost a reading, which matters while that firmware is being written.

   **What this costs**, stated so it can be weighed later: a second board per trap, roughly 10 mA of
   extra idle draw, two firmwares to maintain and a fuller enclosure.

   **Revisit it when** the enclosure or the power budget cannot carry two boards, when the trap needs
   something the tapped line cannot give it, or when the logger has to change for its own reasons
   anyway. At that point consolidating onto one MCU becomes the cheaper option, and nothing here
   forbids it.
2. **The firing decision is local.** The board that hears the tag moves the servo, and decides on
   its own. No network hop sits in the trigger path: a lost packet or a restarted access point must
   never cost a capture.
3. **The radio carries events, never raw readings.** A feeding animal produces dozens of reads per
   visit; the ESP32 collapses them into one visit event. The raw record stays on the Feather's SD
   card, which remains the source of truth. Section 2.3 is why.
4. **Star first, mesh as a documented fallback.** Under R7 every node is awake, so relaying is
   technically available and is the answer for a trap that cannot reach the gateway on its own. It is
   not the default: a single LoRa hop already covers kilometres, and every relayed packet costs
   airtime on a shared channel. Add hops only for traps that measure a bad link.
5. **The radio sits behind an interface.** ESP-NOW is the cheapest way to get two nodes talking on
   the bench; LoRa is what reaches across the site. The protocol is defined independently of both, so
   the transport can change without touching trap logic.
6. **Sleep is a network-wide policy.** Either every node sleeps or none does, so a node is never
   asleep while its neighbours relay. Both modes must work without per-node exceptions.

### 3.4 What happens on a capture

```mermaid
sequenceDiagram
    participant A as Tagged animal
    participant R as RFID reader
    participant F as Feather M0
    participant N as ESP32 trap node
    participant S as Field station
    participant P as Operator

    A->>R: PIT tag
    R->>F: frame on TXD
    R->>N: the same frame, overheard
    F->>F: write the reading to SD
    N->>N: match against local target list
    N->>N: fire servo
    N->>S: CAPTURED (ack required)
    S-->>N: ACK
    S->>P: alert — which trap, which tag, when
    Note over N,S: unacknowledged? retry with backoff,<br/>and keep reporting state = fired in every heartbeat
```

The ESP32 never waits for the network to decide, and the Feather never waits for anything: it writes
the reading whether or not the trap, the radio or the station exist. Everything after "fire servo"
is reporting.

### 3.5 Trap states

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Armed: ARM
    Armed --> Idle: DISARM
    Armed --> Fired: target tag read
    Fired --> Idle: serviced on site
    Idle --> Fault: reader silent · servo stalled · clock unset
    Armed --> Fault: reader silent · servo stalled
    Fault --> Idle: cleared
    note right of Armed
        Survives a reboot and a dead link.
        An armed trap stays armed.
    end note
```

### 3.6 Data flow

**Real time, over the radio, small.** Tag read → visit event → station → operator UI. A capture
alert takes the same path, acknowledged and retried until the station confirms it.

**Bulk, over storage, large.** Every reading is written locally in the same CSV layout the analysis
app already ingests. The station collects those files when a node is reachable; until then the
node's card is the source of truth. This is the path that works today, and it must keep working when
the radio does not.

### 3.7 The two contracts

Four repositories, two contracts. Everything else is internal to one of them.

1. **[The wire protocol](protocol/messages.md)** — between nodes and the station. The nodes are
   written in C and the station in Python, so the contract lives as a versioned document, not as a
   shared library. It defines an 8-byte header, the uplink and downlink message catalogue,
   acknowledgement and retry rules, and `targets_version` as the configuration handshake.
2. **The raw file format** — between the station and the analysis app. The station does not invent a
   format: it writes the CSV layout the analysis app already ingests and validates against the legacy
   pipeline. See `feeder-analysis/openspec/changes/rfid-pipeline-refactor/specs/raw-ingest/`.

---

## 4. Roadmap

```mermaid
flowchart LR
    P0["P0<br/>ESP32 overhears the reader"] --> P1["P1<br/>Local trapping"]
    P1 --> P2["P2<br/>Two nodes talking"]
    P2 --> P3["P3<br/>Field station"]
    P3 --> P4["P4<br/>Range and scale"]
    P4 --> P5["P5<br/>Power"]
    P5 -.->|"unlocks"| P6["Sleep policy<br/>configurable"]
```

| Phase | Goal | Done when | Covers |
|-------|------|-----------|--------|
| P0 | The ESP32 overhears the reader | Tapping the reader's TXD, the ESP32 validates the frames and prints tags, while the Feather keeps logging normally | — |
| P1 | Local trapping | A tag in the NVS target list fires the servo, with no radio involved | R2 (local half) |
| P2 | Two nodes talking | ESP-NOW link, capture alert and heartbeat, acknowledged and retried | R2, R4, R5 |
| P3 | Field station | Raspberry Pi gateway with a local UI: arm and disarm, edit targets, see alerts and armed state | R3, R4, R5 |
| P4 | Range and scale | LoRa behind the same interface, ten traps in the field | R1, R6 |
| P5 | Power | ESP32 cell, buck-boost and enclosure closed; budget measured; solar; configurable sleep policy | R7 |

Phases P0 to P2 run on bench power. No schedule is attached to these phases on purpose: the
sequence is what matters, and the dates depend on hardware that has not been measured yet.

**P0 is smaller than it looks.** The reader is not polled: the original firmware never writes to it
(`rfid.cpp` contains no `Serial1.write`), it only enables the module and listens. So the ESP32 does
not need a Modbus master — it needs a frame parser and a CRC check.

### 4.1 What is worth doing early even though it looks premature

- **Verify the tap does not disturb the logger** in P0, before any trap logic exists. Watch the
  Feather's SD output with the ESP32 connected and disconnected: the files must be identical.
- **Keep the radio behind an interface from P2**, so P4 swaps the transport instead of rewriting the
  node.
- **Hold the armed position mechanically, not with servo torque** — see
  [wiring](hardware/wiring.md#open-issue-what-holds-the-trap-armed). It changes the mechanism, so
  the later it is found, the more it costs.

---

## Annexes

- [Node ↔ station protocol](protocol/messages.md) — message catalogue and reliability rules
- [Node wiring](hardware/wiring.md) — ESP32 pinout, level-shifting and the rules that protect the hardware
- [Repository map](../README.md) — what each repository owns
