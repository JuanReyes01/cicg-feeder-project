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

**The node becomes a single board.** An ESP32 takes over everything the Feather did — reading the
RFID module, timestamping, writing the SD card — and adds what is new: the target-tag list, the
servo and the radio. The **Adalogger FeatherWing is reused as is**: it carries no microcontroller,
only a microSD socket on SPI and a PCF8523 RTC on I²C, so it wires straight to the ESP32.

What leaves the node:

| Part | Why it goes | What replaces it |
|------|-------------|------------------|
| Feather M0 | A second MCU to power, house and maintain | The ESP32 does its work |
| Ultimate GPS | Only there to discipline the clock offline | NTP over Wi-Fi, `TIME_SYNC` from the station, and the FeatherWing's RTC in between |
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
  and folder layout all come from `feeder-analysis`'s ingest spec, and the parity gate is the
  acceptance test.

### 2.2 Power

Autonomy is explicitly **not** a goal for this iteration. Cells are charged off the node and swapped;
solar comes later. The numbers below are recorded so they are ready when it matters, not to drive
decisions now.

**Two supplies, one ground.**

| Domain | Powers | Supply |
|--------|--------|--------|
| Node | ESP32, RFID reader, SD, RTC, radio | 1S LiPo + boost to 5 V for the reader |
| Release | Servo | 4×AA pack, already working |

The servo keeps its own pack on purpose: it pulls hundreds of milliamps the instant it moves, and
that must not sag the rail the node runs on at the exact moment a trap fires. Grounds are tied
together, because the PWM line is a signal and a signal needs a reference.

**The cell.** A single 8870129 LiPo pouch, 3.7 V nominal, sold as 10,000 mAh. Treat that rating as
unproven: the code means 8.8 × 70 × 129 mm, which is 79.4 cm³. 10 Ah at 3.7 V is 37 Wh, or
**466 Wh/L**, well above what a LiPo pouch delivers (250-300 Wh/L is typical). The honest planning
figure is **20-24 Wh**, pending a discharge test. 1S is fixed: the packs were already bought.

**Rails.** The reader needs 5 V, so it gets a boost straight from the cell. The ESP32 needs 3.3 V,
so its rail is regulated **down** and never routed through 5 V: a buck-boost from the cell is ~90%,
while boosting to 5 V and dropping through the board's AMS1117 is ~59%, and that regulator cannot
work from a LiPo anyway. Details and part choices are in [wiring](hardware/wiring.md#power).

**Order of magnitude, for later:** an ESP32 on Wi-Fi draws ~80-100 mA continuously, on LoRa ~40-50,
and the reader is somewhere under 400 mA — bounded by the 0.4 A converter that carries it today,
still unmeasured. LoRa roughly doubles the runtime of the same pack, which is worth remembering when
autonomy does become a goal.

### 2.3 Bandwidth

The existing corpus holds 8,225,579 readings in 1,326 files: about **6,200 readings per unit per
day**, ~74 KB raw. At Meshtastic's Long Fast preset (1.07 kbps theoretical) that is ~9 minutes of
airtime per unit per day before headers, hops or retransmissions. With ten units sharing one
channel, **raw readings never go over the radio**. Events do, and comfortably — see ruling 2.

### 2.4 Open questions

| # | Question | Why it matters |
|---|----------|----------------|
| 1 | What holds a trap armed — the servo or a mechanical latch? | Today the servo holds against its stop, drawing stall current for as long as the trap is armed. It has to become mechanical before a trap goes outside. |
| 2 | What is the reader's range on the coil, in centimetres? | It decides whether the trap fires while the animal is in position or after it has left. The whole system's hit rate depends on it. |
| 3 | Is there a location with permanent power for the station? | The station listens continuously and is the one device that should not be on battery. |
| 4 | Does a trap fire on any tag in a shared list, or does each trap have its own? | Decides whether `SET_TARGETS` is ever broadcast. |
| 5 | Can a fired trap be re-armed remotely, or does it always need a person? | Affects the state machine and the mechanism. |
| 6 | How fast must a capture alert reach a person, and on what device? | Sets how hard the retry path works and whether the station needs SMS or LTE. |
| 7 | What does the RFID reader module draw, and what model is it? | Still unidentified. Now on the node's own cell, so it matters again for autonomy. |

---

## 3. Architecture

### 3.1 The node

One board does everything at the feeder.

```mermaid
flowchart LR
    RDR["RFID reader module<br/>emits a frame per tag read"]
    ESP["ESP32"]
    WING["Adalogger FeatherWing<br/>microSD + PCF8523 RTC"]
    SRV["Servo"]
    GW["Field station"]

    RDR -->|"UART 19200 8E1"| ESP
    ESP <-->|"SPI + I²C"| WING
    ESP -->|"PWM"| SRV
    ESP <-.->|"radio"| GW
```

The FeatherWing is reused rather than replaced: it has no microcontroller of its own, just a microSD
socket on SPI and an RTC on I²C, so it is a breakout like any other.

At the network level:

```mermaid
flowchart TB
    subgraph field["Field — battery powered"]
        T1["Trap node"]
        T2["Trap node<br/>…up to 10"]
        F1["Plain feeder<br/>still a Feather logger, untouched"]
    end

    subgraph station["Field station — permanently powered"]
        GW["Gateway"]
        UI["Local UI<br/>arm · targets · alerts"]
        ST["Storage"]
    end

    OP(["Operator"])
    AN["Analysis app<br/>desktop, off-site"]

    T1 -.->|"radio: events"| GW
    T2 -.->|"radio: events"| GW
    GW --> UI
    GW --> ST
    UI --> OP
    T1 -->|"SD card, collected by hand"| AN
    F1 -->|"SD card, collected by hand"| AN
    ST -->|"event exports"| AN
```

Only trap nodes join the network. Feeders without a trap keep their Feather loggers and are not part
of this project: every requirement R1-R6 is about traps, and rebuilding loggers that already work
buys nothing.

### 3.2 Responsibilities

| Component | Owns | Does not own |
|-----------|------|--------------|
| Trap node | Reading tags, timestamping, the SD record, matching the target list, firing the servo, the radio link | Deciding *whether* it is armed — the station tells it, and it remembers |
| Field station | Gateway to the nodes, operator UI, alert delivery, event storage, config distribution | Scientific analysis, and deciding when a trap fires |
| Analysis app | Visits, presence, returns, exports, quality reporting | Anything real-time or device-facing |

### 3.3 Design rulings

1. **The firing decision is local.** The node that reads the tag moves its own servo and decides on
   its own. No network hop sits in the trigger path: a lost packet or a restarted access point must
   never cost a capture. An armed trap stays armed through a reboot and through a dead link.
2. **The radio carries events, never raw readings.** A feeding animal produces dozens of reads per
   visit; the node collapses them into one visit event. The raw record stays on the SD card, which
   remains the source of truth. Section 2.3 is why.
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

```mermaid
sequenceDiagram
    participant A as Tagged animal
    participant R as RFID reader
    participant N as Trap node
    participant S as Field station
    participant P as Operator

    A->>R: PIT tag
    R->>N: frame on TXD
    N->>N: validate CRC, extract the tag
    N->>N: append the reading to the SD card
    N->>N: match against the local target list
    N->>N: fire servo
    N->>S: CAPTURED (ack required)
    S-->>N: ACK
    S->>P: alert — which trap, which tag, when
    Note over N,S: unacknowledged? retry with backoff,<br/>and keep reporting state = fired in every heartbeat
```

Writing the reading comes before the match on purpose: the record is what survives everything else.

### 3.6 Trap states

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Armed: ARM
    Armed --> Idle: DISARM
    Armed --> Fired: target tag read
    Fired --> Idle: serviced on site
    Idle --> Fault: reader silent · servo stalled · SD write failed · clock unset
    Armed --> Fault: reader silent · servo stalled
    Fault --> Idle: cleared
    note right of Armed
        Survives a reboot and a dead link.
        An armed trap stays armed.
    end note
```

### 3.7 The two contracts

Four repositories, two contracts. Everything else is internal to one of them.

1. **[The wire protocol](protocol/messages.md)** — between nodes and the station. The nodes are
   written in C and the station in Python, so the contract lives as a versioned document, not as a
   shared library.
2. **The raw file format** — between the node and the analysis app. The node does not invent a
   format: it writes the CSV layout the analysis app already ingests and validates against the legacy
   pipeline. See `feeder-analysis/openspec/changes/rfid-pipeline-refactor/specs/raw-ingest/`.

The second contract used to be the Feather's problem. It is ours now, which is what R8 says.

---

## 4. Roadmap

```mermaid
flowchart LR
    P0["P0<br/>Read tags"] --> P1["P1<br/>Local trapping"]
    P1 --> P2["P2<br/>Logging"]
    P2 --> P3["P3<br/>Two nodes talking"]
    P3 --> P4["P4<br/>Field station"]
    P4 --> P5["P5<br/>Range and scale"]
    P5 --> P6["P6<br/>Power and solar"]
    P2 -.->|"gates"| DEPLOY(["A Feather may be<br/>retired from a feeder"])
```

| Phase | Goal | Done when | Covers |
|-------|------|-----------|--------|
| P0 | Read tags | The ESP32 parses the reader's frames, checks the CRC and prints tags | — |
| P1 | Local trapping | A tag in the NVS target list fires the servo, no radio involved | R2 (local half) |
| P2 | Logging | Readings land on the SD card in the ingest format, with RTC time, and survive power cuts | R8 |
| P3 | Two nodes talking | ESP-NOW link, capture alert and heartbeat, acknowledged and retried, cursor-based catch-up | R2, R4, R5 |
| P4 | Field station | Raspberry Pi gateway with a local UI: arm and disarm, edit targets, see alerts and armed state, poll for backlog | R3, R4, R5 |
| P5 | Range and scale | LoRa behind the same interface, ten traps in the field | R1, R6 |
| P6 | Power | Budget measured, solar, charging on the node, configurable sleep policy | R7 |

**P2 gates deployment, not development.** Radio work can proceed on the bench in parallel, but no
Feather comes out of a feeder until this firmware writes files the pipeline accepts.

### 4.1 How P2 gets validated cheaply

The Feather is not thrown away: it becomes the reference. Run both on the same reader for a few
days, then diff the two SD cards. The format is documented and `feeder-analysis` already has a
parity gate, so "our logger agrees with the proven one" is a test that can actually be run, not a
hope.

### 4.2 Worth doing early even though it looks premature

- **Reserve the hop field in the protocol header** in P3, before any node is deployed.
- **Keep the radio behind an interface** from P3, so P5 swaps the transport instead of rewriting.
- **Flush every reading to the SD card** rather than buffering in RAM, and treat a failed write as a
  `Fault`. A logger that silently stops logging is worse than one that reports it cannot.
- **Hold the armed position mechanically, not with servo torque** — open question 1. It changes the
  mechanism, so the later it is found, the more it costs.
