# Node ↔ station protocol, v1

Status: v1, implemented on both sides as of 2026-09-27. This document is the contract: the firmware
(C) and the station (Python) each implement it, and neither owns it. Changing a row below changes
running code on both halves.

This line read "draft, 2026-09-22. Not implemented yet." until 2026-09-27, days after both halves had
shipped and run on hardware. That is worse than untidy. A reader told at the top of the file that
nothing implements the contract reads every row below as a proposal still open to change, and so never
goes looking for the C encoder and the Python decoder that will silently misread the change.

Implemented on both sides: `HELLO`, `HEARTBEAT`, `CAPTURED`, `FAULT` and `READS` uplink
(`components/station_proto` encodes, `feeder_station.domain.payloads` decodes) and `ARM`, `DISARM`,
`SET_TARGETS`, `TIME_SYNC` downlink (the station encodes, the node decodes and dispatches in
`apps/reader/main.c`).

`ACK` (0x7F) is asymmetric. The station acknowledges uplink frames that ask for one, and the node
decodes an `ACK` to resolve `HELLO`'s own retry (`components/hello_announce`). The node does **not**
yet send an `ACK` for a downlink command it obeys — there is no `station_encode_ack()` — so the
station's command resends run on backoff plus `HEARTBEAT` reconciliation, not on a node
acknowledgement.

Station-only, no node implementation: `VISIT` (0x03), `GET_STATE` (0x84) and `GET_BACKLOG` (0x86). The
station already decodes `VISIT` and sends `GET_BACKLOG` on its rotation (`adapters/scheduler.py`); a
node receiving either `GET_` still ignores it without a word. `GET_TARGETS` (0x87) and its answer
`TARGETS` (0x07) left this list the same day they joined it: the station sends `GET_TARGETS` on its
rotation and decodes `TARGETS` when it arrives, and the node now answers too —
`dispatch_station_frame()` in `apps/reader/main.c` calls `send_targets_reply()`.

## Two links, one frame format

Every trap is one ESP32 that reads the antenna, drives its own latch servo and talks to the station
(`[env:trap_pcb]`). There is one radio, ESP-NOW on one pinned channel (`TRIGGER_LINK_CHANNEL`), and
two layers on it:

| | Gateway link | Station link |
|---|---|---|
| Between | a trap and the gateway ESP32 at the station, directly or through one relay trap | a trap and the field station |
| Frames | `0xA6`–`0xAA`, at the end of this document | `0x01`–`0x09` up, `0x81`–`0x8B` down, `0x7F` `ACK` both ways: the rest of this document |
| Carries | discovery, relay offers, and station frames as opaque payloads | heartbeats, reads, captures, faults; arm, lists, time, capture mode |
| Transport | ESP-NOW, MAC to MAC, link-layer acked, **not encrypted, not authenticated** | inside the gateway link over the air; COBS over USB serial between the gateway and the station |

The gateway parses none of the station frames it carries, in either direction (the envelope rule,
below), so the station sees exactly the frames this document defines.

**Neither link is encrypted or authenticated.** `components/trigger_link/trigger_link.c` sets
`info.encrypt = false`, and no key is set anywhere in the firmware. Frames are link-layer acknowledged
and nothing more: a MAC is not a credential and a source MAC is trivially forged. Open questions 1
and 6 record the decision and what it does not cover. (This table claimed "encrypted" until
2026-09-27; a security guarantee is the one kind of claim a reader cannot catch by observation.)

Until December 2026 there was also a **trigger link**: one hop between a reader and a separate
release board with the servo (`FIRE`, `FIRED`, `RELEASE_STATE`, ...). The release board left the
field on 2026-09-27 and the firmware in December 2026; its message values are retired, not reused
(see the end of this document).

## Scope and principles

- **Transport agnostic.** The same frames travel over ESP-NOW on the bench and LoRa in the field.
  Nothing here assumes a transport beyond a maximum frame size.
- **Over Wi-Fi, the node dials the station on TCP port 8765.** Pinned here 2026-09-26 because it has
  to be pinned *somewhere*: the firmware and the station implemented this transport in parallel, each
  read "transport agnostic" as licence to pick a port, and chose 5555 and 8765 respectively. Neither
  was wrong and neither could connect. A port is not a transport detail when two implementations have
  to agree on it. The node connects out and the station listens, so the station needs no knowledge of
  node addresses and nothing breaks when a node's lease changes. COBS framing applies exactly as it
  does on the serial line — TCP is a byte stream with no delimiters either.
- **Small.** A frame fits in 250 bytes, the ESP-NOW v1 limit and a sane LoRa payload.
- **Events, and — since 2026-09-25 — readings too.** This bullet read "**Events, not readings.** Raw
  readings never cross this protocol. Visits and captures do." until 2026-09-27, while `READS` (0x06)
  sat in the uplink catalogue below it, built, shipped and running on hardware. The principle was true
  of the transport it was written against and of nothing else: it is a LoRa bandwidth argument
  (`design.md` 2.3, reversed in 3.3 ruling 2), and on a USB cable at ~4 ms a frame the constraint that
  justified collapsing reads into visits is gone. Two halves of it do survive, and they are the halves
  worth keeping: the **card** is the raw record, written and `fsync`'d per read and never batched; and
  nothing crossing this protocol is ever *interpreted* — a `READS` batch is unpacked back into
  individual rows and nothing is collapsed into a visit anywhere in it (see "Batching is transport, not
  interpretation"). What does not survive is the word "never". Left standing as an absolute, this line
  is the file's own recurring failure shape aimed at its own catalogue — a fact that was true once,
  read as true now — and the expensive version of it is an engineer who reads the principle, concludes
  `READS` violates the contract, and proposes deleting the message the analysis application is now
  built on.
- **Every message is acknowledged.** The sender retries until it sees an ACK or gives up loudly. Read
  this as a requirement: today only `HELLO` meets it. The `CAPTURED` correction under Reliability
  records what is actually built, and whether this principle stands as written or narrows is a
  decision still to make, not one this line should be read as having already made.
- **The node is the authority on its own state.** The station asks; the node reports what is true.

## Frame

| Offset | Size | Field | Notes |
|--------|------|-------|-------|
| 0 | 1 | `proto_ver` | 1 for this document. A node rejects frames it does not understand and says so. |
| 1 | 1 | `msg_type` | See the catalogue below. |
| 2 | 2 | `node_id` | Sender for uplink, target for downlink. `0xFFFF` broadcasts. |
| 4 | 2 | `msg_id` | Increments per sender, starting at 1 on every boot and wrapping at `0xFFFF` — so it is **not** unique for the life of a node. The pair (`node_id`, `msg_id`) identifies a message, and doubles as the backlog cursor, but only within one boot and within the receiver's dedup window; `HELLO.boot_count` below is what separates a restart from a replay. This cell said "never reused" until 2026-09-27, and that premise cost a day — see Deduplication. |
| 6 | 1 | `flags` | bit0 `ack_required`, bit1 `retransmission`. |
| 7 | 1 | `hops` | **Reserved.** High nibble: hop limit. Low nibble: hops taken. Both 0 in v1, where every link is direct. |
| 8 | 1 | `payload_len` | ≤ 200. |
| 9 | n | `payload` | Little-endian fields. |

`hops` is reserved rather than omitted on purpose. The network starts as a star and may never need
relaying, but adding a header field to deployed nodes means a protocol version bump and a reflash of
every trap in the field. One byte now costs nothing.

Timestamps are UTC seconds since the Unix epoch, `uint32`. Tags are the reader's 7 raw bytes, the
same bytes the logger writes as 14 hex characters.

## Uplink, node to station

Every multi-byte field is little endian. Widths are pinned below and are part of the contract: an
implementation that picks its own width produces frames the other side silently misreads.

| Type | Name | Payload, in order, with widths |
|------|------|--------------------------------|
| `0x01` | `HELLO` | `fw_version[3]`, `app` (1, always 1 trap; 0 was a reader paired with a release board, retired), `targets_version` (2), `boot_count` (2) |
| `0x02` | `HEARTBEAT` | `state` (1), `battery_mv` (2, 0 = no reading), `clock_epoch` (4), `clock_source` (1), `targets_version` (2), `reads_today` (2), `last_read_epoch` (4), `flags` (1), `pause_at_utc_min` (2) — the last two added 2026-12-07, see `SET_CAPTURE` below |
| `0x03` | `VISIT` | `tag[7]`, `start_epoch` (4), `duration_s` (2), `read_count` (2) |
| `0x04` | `CAPTURED` | `tag[7]`, `epoch` (4), `state_after` (1), `cause` (1) — `cause` added 2026-12-07: 0 the target list, 1 the operator's `CLOSE_NOW` |
| `0x05` | `FAULT` | `code` (1), `detail` (the remainder of the payload) — `code` is a reserved registry, numbered below |
| `0x06` | `READS` | `count` (1), `clock_trusted` (1), then `count` × [`tag[7]`, `epoch` (4)] — a batch of individual reads, each keeping its own tag and time |
| `0x07` | `TARGETS` | `targets_version` (2), `seq` (2), `seq_total` (2), `count` (1), `tag[7] × count` — answered to a `GET_TARGETS`; mirrors `SET_TARGETS`'s own payload exactly (see below) |
| `0x08` | `CALIBRATION` | `answers_msg_id` (2), `action` (1), `result` (1), `calibrating` (1), `angle` (1), `released` (1), `armed` (1) — answers `CALIBRATE`, and is sent unsolicited after each `HELLO` (added 2026-12-05, see below) |
| `0x09` | `LINK_REPORT` | `reason` (1), `via_relay` (1), `parent` (2), `parent_rssi` (1), `child_count` (1), then `child_count` × [`node_id` (2), `rssi` (1), `frames` (2)] — how the trap reaches the gateway and whom it relays for (added 2026-12-05, see below) |
| `0x7F` | `ACK` | `acked_msg_id` (2), `status` (1) |

`state`: 0 idle, 1 armed, 2 fired, 3 fault. `clock_source`: 0 unset, 1 RTC.

`battery_mv`: 0 means **no reading**, never a measured 0 V. As of 2026-09-27 no firmware measures a
pack — battery sensing is deliberately deferred, and `docs/pending.md`'s "There is no battery reading"
records that along with the order the fix has to happen in. Like `clock_trusted` below, this is a
value neither side may infer a measurement from: 0 is not a flat cell, and neither implementation may
render or threshold it as a voltage until sensing exists. This field carried no note here at all while
`pending.md` described it as "reserved in the protocol" — two documents disagreeing about a
protocol-level fact, and the one that was wrong is the contract both implementations are written
against.

**`FAULT.code` is a reserved registry, pinned here 2026-09-27.** The numbers lived only in
`components/station_proto/station_proto.h` until now, while the station already keys behaviour off one
of them: `domain/commands.py`'s `FAULT_CODE_REFUSES` cancels a pending `ARM` on the literal 5. That is
the 5555/8765 shape again — a number two implementations have to agree on, written down in only one of
them. The firmware reasoned the ordering out twice on its own, appending 4 and then 6 rather than
slotting either in beside the condition it resembles, so the rule below is that reasoning promoted to
contract.

**The rule: a number, once sent by a fielded node, is never reused and never renumbered.** A retired
condition keeps its number and is marked retired. Without that sentence this table is only a snapshot,
and the next reader tidies it.

| Code | Name | Emitted by |
|------|------|------------|
| 0 | `READER_SILENT` | reserved — defined, no firmware path sends it |
| 1 | `SERVO_STALLED` | live |
| 2 | `SD_FAILURE` | live |
| 3 | `CLOCK_UNSET` | reserved — defined, no firmware path sends it |
| 4 | `RELEASE_UNREACHABLE` | reserved — retired with the release board (December 2026); no firmware path emits it |
| 5 | `ARM_REQUIRES_PRESENCE` | live as "ARM refused", with the reason in `detail`: in calibration, uncalibrated (2026-12-05). The trap otherwise **obeys** `ARM` — open question 3. The name is from the retired two-board trap, which refused every remote `ARM` |
| 6 | `TARGET_LIST_TOO_LARGE` | live |
| 7 | `TRIGGER_LINK_CHANNEL_MISMATCH` | reserved — the number is held and not to be reused; not a live condition |
| 8 | `ARM_EXPIRED` | reserved — retired 2026-09-27 by the position-command correction below; no firmware path emits it |
| 9 | `ARM_EXPIRY_UNVERIFIABLE` | reserved — retired 2026-09-27 by the position-command correction below; no firmware path emits it |
| 10 | `ARM_INTERRUPTED` | live: the board reset while sweeping to armed, and stays released |
| 11 | `CLOSE_NOT_ARMED` | live (2026-12-07): a `CLOSE_NOW` arrived while the trap was not armed; nothing moved, `detail` says why |

Codes 0–3 are the four conditions the `FAULT` row listed in prose before anything was numbered —
reader silent, servo stalled, SD failure, clock unset — in that order. That is the provenance, and it
is why 4 and 6–9 were appended rather than inserted.

Some codes name a **command the node refused** rather than a hardware condition, and the station acts
on the difference: `FAULT_CODE_REFUSES` cancels the pending command a code names, which today means
5 → `ARM`. Note what was deliberately *not* in that map — 9, `ARM_EXPIRY_UNVERIFIABLE`, which reported
that the node could not judge the deadline and **obeyed anyway**. The command was applied, so
cancelling it would have been a second lie stacked on the first.

**Retired 2026-09-27, along with 8** — see the position-command correction under Downlink. The verdict
that could raise either code no longer exists on the node, so neither is emitted any more. This
paragraph is left standing, past tense, rather than deleted: the *reason* 9 was deliberately excluded
from `FAULT_CODE_REFUSES` — an accepted-but-late order is not a refusal, and cancelling it would have
been a second lie — is exactly the same reasoning that now argues for removing the deadline check
altogether, not merely evidence about a mechanism this document no longer describes as live.

**`READS` (0x06), added 2026-09-25.** The node reports every tag it reads, not only the ones on the
target list, and it does **not** aggregate them into visits — see `design.md` 3.3 ruling 2's amendment
for why that ruling was reversed. A feeding animal produces dozens of reads in seconds, so one frame
per read would spend a 9-byte header on 11 bytes of content; a batch spends it once on up to 17.

That pointer said "3.2's amendment" until 2026-09-27, and a wrong section number is not a typo when the
section it names has an amendment of its own: `design.md` 3.2's amendment is about single-board
ownership of the servo, so a reader who followed this sentence arrived at a confident, correct,
unrelated answer and had no reason to suspect they were in the wrong place. Cite a ruling by its
number, not only by its section.

**Batching is transport, not interpretation.** Every read keeps its own tag and its own epoch: the
batch is unpacked back into individual rows at the station and nothing is collapsed. Computing visits
from those rows belongs to the analysis application, where the gap that ends a visit can be a
parameter somebody tries several ways — not a constant buried in a feeder that has to be reflashed in
the field to change it.

Flush on **17 reads or 3 seconds, whichever comes first**, and also whenever `clock_trusted` would
change mid-batch, so the flag always describes every read it covers.

`clock_trusted` is one byte for the whole batch rather than a bit per read, because the clock cannot
change state inside a window the node flushes on. It has to exist at all because `epoch = 0` is
ambiguous in a binary payload — it is also a real midnight in 1970 — and the SD record's answer (an
empty field) has no equivalent here. Trust is never inferred from the epoch's value, on either side.

The SD record is **not** batched: every read is written and `fsync`'d immediately. A power cut with a
half-full batch costs the transmission, never the record.

**Where these widths came from, and what it means for the firmware.** The station implemented these
decoders first (`feeder-field-station`, `domain/payloads.py`), and the widths above were chosen
there and then pinned here: one byte for small enums, two for counters that can exceed 255, four for
every epoch.

**Both sides implement these payloads as of 2026-09-27, and the shared-vector guarantee now covers
payload contents and not only the frame header.** This paragraph used to say the firmware had not
implemented payloads yet, and instructed it, when it got there, to adopt the station's vectors as its
own test data. It did exactly that: `components/station_proto`'s host suite
(`test/test_station_proto/test_station_proto.c`) takes its `HELLO`, `HEARTBEAT`, `CAPTURED` and `ACK`
vectors from the station's own decoders, and its `ARM`/`DISARM` vectors from `domain/payloads.py`'s
encoders. `READS` (0x06) ran the other way: `station_encode_reads()` shipped and ran on hardware
before a station decoder existed, so `tests/domain/test_payloads.py` ports the firmware's own
`READS_SINGLE`/`READS_MULTI`/`READS_UNTRUSTED` byte arrays rather than deriving those bytes from this
file a second time — two independent readings of the same prose is exactly how the halves drift while
both look right.

Two exceptions, on purpose. `FAULT` has no shared vector because the station stores `code` as an
opaque byte it never interprets, so there is no station-side output to pin against. `VISIT` has none
because the firmware does not encode it. The widths above remain the source for all of it: a change
here has to be regenerated into both suites' vectors, never typed into them.

`HEARTBEAT` answers requirement R5: the station knows which traps are armed because every node keeps
saying so, not because the station remembers what it once commanded.

## Downlink, station to node

| Type | Name | Payload, in order, with widths |
|------|------|--------------------------------|
| `0x81` | `ARM` | `expires_epoch` (4, always `0` as of 2026-09-27 — no deadline on the order, and the node ignores it) |
| `0x82` | `DISARM` | — |
| `0x83` | `SET_TARGETS` | `targets_version` (2), `seq` (2), `seq_total` (2), `count` (1), `tag[7] × count` |
| `0x84` | `GET_STATE` | —, answered with `HEARTBEAT` |
| `0x85` | `TIME_SYNC` | `epoch` (4) |
| `0x86` | `GET_BACKLOG` | `after_msg_id` (2), `max_events` (2) — "send me what I have not acknowledged" |
| `0x87` | `GET_TARGETS` | —, answered with `TARGETS` |
| `0x88` | `RESOLVE_CAPTURE` | —, no answer (added 2026-11-07, see below) |
| `0x89` | `CALIBRATE` | `action` (1), `angle` (1), `released` (1), `armed` (1) — answered with `CALIBRATION` (added 2026-12-05, see below) |
| `0x8A` | `SET_CAPTURE` | `capture` (1: 0 pause, 1 capture, `0xFF` keep), `pause_at_utc_min` (2, `0xFFFF` none) — answered by the next `HEARTBEAT` (added 2026-12-07, see below) |
| `0x8B` | `CLOSE_NOW` | `close_id` (2, never 0) — answered with `CAPTURED` cause 1, or `FAULT` 11 (added 2026-12-07, see below) |
| `0x7F` | `ACK` | `acked_msg_id` (2), `status` (1) |

**`0x88` `RESOLVE_CAPTURE`, added 2026-11-07.** After a release, the trap refuses to fire again on
the same tag, so a bird held in the net next to the antenna does not cycle the servo. That refusal now
ends when the operator answers the capture in the app ("Capturado" or "Sin colibrí"): the station sends
`RESOLVE_CAPTURE` to that trap, twice, and the trap forgets the tag it last fired on. Nothing answers
it and a repeat only clears the same memory again. If nobody answers, the refusal still ends after
`LOCAL_TRAP_SAME_TAG_HOLDOFF_MS` (10 min), so an unattended trap can catch a bird that got away. A
node built before this date drops 0x88 silently, like any other type it does not know.

**`0x8A` `SET_CAPTURE`, added 2026-12-07.** Pausing a trap used to mean `DISARM`, which released the
latch: the trap sat open and had to be armed again the next morning. A paused trap now stays **armed,
servo still**, and simply does not fire on its list. It keeps reading and reporting every tag, and it
can still be closed by hand (`CLOSE_NOW`). `DISARM` is left for maintenance only.

- `capture`: 0 pause, 1 capture, `0xFF` leave as it is (change only the schedule). `pause_at_utc_min`:
  the UTC minute of the day at which the trap pauses itself, 0-1439, or `0xFFFF` for never. Any other
  value is refused and changes nothing.
- The automatic pause runs **on the trap**, so it holds with the station off: at the first moment its
  trusted clock is at or past `pause_at_utc_min` in a UTC day it has not acted on yet, a capturing trap
  pauses. Resuming is always the operator's. A trap that was off at that time pauses as soon as it is
  back with a trusted clock; without a trusted clock nothing happens.
- An operator's `capture` (0 or 1), or a new `pause_at_utc_min`, received at or after that day's pause
  time counts as that day's decision: a resume at 18:00 is not undone by the 17:00 schedule, nor by a
  reboot. A bare resend (`0xFF` and the same time) decides nothing.
- A trap with nothing stored — new, or flashed with this firmware for the first time — **starts paused**
  with no schedule. The mode and the schedule are kept in NVS.
- Nothing answers `SET_CAPTURE` but the `HEARTBEAT`, which the trap sends at once: `flags` bit 0 is
  "capturing", `pause_at_utc_min` the schedule it holds.
- `flags` bits 1-3 say what the trap is doing that `state` cannot: bit 1 arming (sweeping to armed, or
  about to start on its own after boot or a calibration), bit 2 in calibration, bit 3 released for
  maintenance (stays released until an `ARM`). Before them, a trap arming itself after a calibration
  reported `idle` for up to ~12 s and the station offered "Armar" for a trap that was already armed.
- Since the same date the trap sends a `HEARTBEAT` as soon as `state` or `flags` change (at most one
  every 200 ms), not only every 5 s. A single-board trap reports `idle` when it is released even after a
  `fired` (before, a trap that fired and was then calibrated or released for maintenance kept reporting
  `fired` until it armed again); a re-arm after a capture still reports `fired` through the sweep, with
  bit 1 set.
- `FAULT` 5 (`ARM_REQUIRES_PRESENCE`, e.g. "sin calibrar", "en calibracion") is a refusal: the station
  cancels the `ARM` and shows the reason, but no longer shows the trap as faulted. The station reads the mode from there, never
  from what it last sent. A trap built before this date sends a 16-byte `HEARTBEAT` and drops 0x8A; the
  station accepts both lengths and shows such a trap as not supporting pause.

**`0x8B` `CLOSE_NOW`, added 2026-12-07.** The operator closes the trap from the app, paused or not.

- The trap releases once per `close_id` and answers with `CAPTURED`, `cause` 1, carrying the tag read in
  the last 10 s (the bird at the antenna), or seven zero bytes if none. That tag is held off like a list
  fire until the capture is answered in the app.
- A resend of the last `close_id` only repeats that `CAPTURED`, never the release: the trap re-arms on
  its own after a release, so a lost answer must not cost a second close. The last close is kept in NVS
  for the same reason across a reboot.
- When the trap is not `ARMED` (released, still arming, in calibration, uncalibrated, in maintenance)
  nothing moves and it answers `FAULT` 11 `CLOSE_NOT_ARMED`, with the reason in `detail`. The station
  treats 11 as a refusal and stops resending.
- `CAPTURED.cause` was appended the same day; the station still accepts a 12-byte `CAPTURED` from an older
  trap, whose only cause is the list.

**`0x89` `CALIBRATE` and its answer `0x08` `CALIBRATION`, added 2026-12-05.** The latch is calibrated
from the station: the operator moves the servo a few degrees at a time, marks the released and the
armed angle, and saves them on the trap. `[env:calibrate]` over USB stays as the fallback and writes
the same NVS keys.

- `action`: 0 `REPORT` (only answer), 1 `START` (enter calibration), 2 `MOVE` (drive the servo to
  `angle`, entering calibration if needed), 3 `SAVE` (store `released`/`armed`), 4 `END` (leave
  calibration). Unused bytes are 0.
- In calibration the trap releases, never arms and never fires; `ARM` is refused with `FAULT` 5. The
  servo is driven for `LOCAL_TRAP_SETTLE_MS` after each `MOVE` and then left unpowered, as in the
  trap. With no `CALIBRATE` for 10 minutes the trap leaves calibration on its own and says so with an
  unsolicited `CALIBRATION`.
- `MOVE` carries an absolute angle, so the station can resend any `CALIBRATE` until it sees the
  answer: a repeat never moves the servo further, and `SAVE` of the same angles writes the same values.
- `SAVE` is refused (`result` 2) when the two angles are closer than
  `TRAP_CYCLE_GEOMETRY_MIN_TRAVEL_DEG` (5), as `[env:calibrate]` refuses it. A saved calibration clears
  the persisted trap state and the maintenance flag, as `trap_calibration_save()` always did.
- `END` leaves the trap released at its saved `released` angle; a calibrated trap then arms on its
  own a few seconds later, the same always-armed rule as at boot.
- `CALIBRATION`: `answers_msg_id` is the `msg_id` of the `CALIBRATE` it answers (0, with `action`
  `0xFF`, when unsolicited). `result`: 0 OK, 1 angle outside 0-180, 2 angles too close, 3 NVS write
  failed, 4 unknown action. `angle` is the last angle commanded in calibration and
  `released`/`armed` the angles saved on the trap; `0xFF` means none.
- The station keeps every `CALIBRATION` in its event log, so it remembers each trap's angles and
  offers them again the next time that trap is calibrated. A node built before this date drops 0x89
  silently and never sends 0x08: the station then shows the USB instructions instead.

**`0x09` `LINK_REPORT` and one-hop relaying, added 2026-12-05.** Open question 5 answered for the
ESP-NOW bench: yes, one hop. A trap that cannot reach the gateway sends through a trap that can.

- Discovery stays `GATEWAY_HELLO` (broadcast). The gateway answers `GATEWAY_PRESENT`; a trap that
  reaches the gateway itself answers the new trigger-link type `RELAY_PRESENT` (0xAA, empty). The
  asker takes the gateway whenever it answers and an offer (the strongest by RSSI) only when it does
  not within 1.5 s. Through a relay it keeps probing for the gateway every 20 s and goes back to it
  as soon as it answers.
- The relay passes `STATION_UPLINK` on to the gateway with the originating trap's `node_id` in the
  link header, so the gateway learns that trap through the relay's MAC and its downlinks go there; the
  relay passes those on. `hops` (low nibble) goes up by one in the link header and in the inner
  station frame. A trap that goes through a relay never relays: never more than one hop.
- A lost link is noticed from ESP-NOW's own acknowledgements (3 unicasts in a row) or 35 s without
  an answer to the 10 s keepalive; the trap then looks again, gateway or relay. A trap that reboots
  sends its `HELLO` as soon as it finds a way, and retries it every 5 s (was 30 s), so the station
  does not drop its frames as replays for long.
- `LINK_REPORT` goes every 30 s and at once on any change (`reason` 1): `via_relay`, `parent` (the
  relay's `node_id`, 0 for the gateway), `parent_rssi` (dBm, signed byte, 0 unknown), and each trap
  this one relays for with its RSSI and the frames relayed since the last report. The station shows
  per trap "Directa" or "Por relay: Trampa X" and logs every change.
- The gateway firmware does not change. Build a trap with `-DTRAP_NO_RELAY` to stop it relaying.

**`GET_STATE` (0x84) and `GET_BACKLOG` (0x86) have no node implementation, as of 2026-09-27.** Both
rows stay exactly as they are — the allocations are real and the station's encoders depend on those
widths — but both are station-side only. `components/station_proto` defines neither, its own header
scoping them to "a later slice", and `apps/reader/main.c`'s `dispatch_station_frame()` — the live
dispatch, since `[env:trap]` builds `-DAPP_READER` — branches on 0x81/0x82/0x83/0x85/0x87/0x7F and has
no `else`. An unrecognised `msg_type` is dropped with nothing on the link and no `FAULT`, so the station
cannot tell a command refused from a command never understood. That silence is the opposite of the
choice made one row up, where `ARM` deliberately answers with a `FAULT` rather than sitting pending.

The two are not in the same state on the station either. `GET_STATE` is encoded but no caller sends
it, so nothing is lost yet — it is the obvious wiring for a "refresh this trap now" control that
would do nothing at all, and do it silently. `GET_BACKLOG` **is** sent, today, on the rotation; the
Delivery section records what that costs.

**Corrected 2026-09-27: `ARM` and `DISARM` are position commands, not state transitions the node may
accept or refuse.** The paragraph this replaces described `local_trap_arm_expiry_verdict()` judging
whether an `ARM` had arrived too late to obey — a decision that no longer exists, on either side of the
wire. The node cannot observe where its own arm actually sits: a hobby servo closes its position loop
inside its own case, three wires in and nothing comes back out. A state machine sitting on top of that
hardware invited the firmware to hold opinions about its own state that nothing could justify — "did
this arrive in time", "am I really armed" — and every one of those opinions was a path an operator's
`ARM` or `DISARM` could enter and not come out the other side as a servo movement: an expiry, a clock,
or a fault check, each a place intent could quietly vanish. A position command deletes the opinion:
`ARM` means "drive the servo to the armed position", `DISARM` means "drive it to the disarmed
position", always obeyed, and idempotent by construction — sending either twice moves nothing the
second time, and neither is an error the first. `expires_epoch` keeps the meaning the row above already
gave it, `0 = no deadline on the order`, and is now *always* `0`: the station no longer computes a
deadline to send, because there is no verdict left on the node to judge one against, and the field
stays defined and pinned rather than reused for something else (this document's own rule: a number,
once sent, is never repurposed). `local_trap_arm_expiry_verdict()` is removed, and with it the only two
fault codes it could raise — `ARM_EXPIRED` (8) and `ARM_EXPIRY_UNVERIFIABLE` (9) — stop being emitted;
both numbers stay reserved, retired rather than reused, per this document's own fault-code rule. Nothing
re-reads `expires_epoch` afterwards, and nothing should — that sentence survives the correction
unchanged, true for a different reason now: not because a deadline was checked once and then forgotten,
but because there was never a deadline to check.

**This is not a reversal of the auto-disarm rejection immediately below — read them as one decision,
not two.** That paragraph refused to let *time* end an armed state on its own, for animal-welfare
reasons: a deadline silently releasing a trap is a promise nobody nearby can verify. This correction
refuses to let the *node* end — or withhold — an armed state on its own too, for the identical reason
one layer down: a state machine second-guessing an operator's own command is exactly the kind of
unverifiable promise the auto-disarm rejection already ruled out, just arriving from the
command-acceptance side rather than the timer side. Both say the same thing: only an operator's own
`ARM` or `DISARM`, obeyed exactly as sent, changes what a trap does.

**A scheduled auto-disarm was considered and deliberately rejected, 2026-09-27.** The earlier wording
here (`0 = until disarmed`) invited reading this field as "stay armed until T, then release", which is
worse than useless for the animals this project exists to handle:

- Disarm only acts on `ARMING` and `ARMED`. A trap that has already **fired** is in `FIRED`, holding an
  animal, and a deadline never touches it. So the field would release exactly the case that harms
  nothing, and do nothing in the case that harms something.
- It would then supply false reassurance about that second case. "It disarms at 18:00" is a sentence
  that stops someone driving out to look, while the animal caught at 17:00 is still waiting. That is
  this file's own recurring failure shape — a fact that was true once, read as true now.
- It is an affordance for unattended operation, and this trap's premise is the opposite: a person
  places the cord by hand, so a person is nearby and collects quickly.

The limit on how long an animal waits is a person, on purpose. Do not reimplement this as a timer.

A frame carries 26 tags, so a longer list is split with `seq`/`seq_total` and applied only
once every part has arrived. Until then the node keeps running its previous list.

**Corrected 2026-11-07: 26 tags per frame, not 27.** Through the gateway, a `SET_TARGETS` or
`TARGETS` frame travels whole, its own 9-byte header included, as the payload of one ESP-NOW link
frame, and that payload is also at most 200 bytes. So the station frame must be 200 bytes in
total: (200 − 9 − 7) / 7 = 26. With 27, the first part of any list longer than 26 was a 205-byte
frame the gateway's `link_frame_encode()` refused, dropped without a word, so those lists never
arrived. The station's limit per trap is therefore 3 × 26 = 78, and the node's buffer 5 × 26 = 130.
The numbers 27, 81 and 135 below are the earlier arithmetic.

**Corrected 2026-12-07: 32 parts, 832 tags, on both sides — the paragraphs below describe what this
replaced.** The CICG needs lists of interest in the hundreds. The node now holds 32 parts
(`TARGET_LIST_MAX_PARTS`, one bit of a 32-bit `received_mask` each) = 832 tags, kept in its own NVS
partition (`nvs_tgt`, `partitions.csv`) because a 5.8 KB blob does not fit the default one reliably.
The station's limit is the same number by definition: `domain/payloads.py::NODE_MAX_TARGET_PARTS = 32`,
and `app.py` refuses a longer list at the edit. The coupling below — station parts bounded by the
pacer's `DEFAULT_CAPACITY` — is gone: the station no longer charges a split list's N tokens at once.
It sends a list a part at a time, one token per frame, at most `SET_TARGETS_PARTS_PER_PASS` (2) parts per
scheduler tick across all traps, resuming where it stopped; the node already keeps every part it has
received until the set is complete, across any number of sends, so nothing in this message changes.
A full list takes about 16 s to go out. Two consequences worth knowing:

- The gateway used to drain its UART 64 bytes per 20 ms pass into a 256-byte ring, so a burst of three
  full parts overran it and the third part's COBS frame was lost. It now drains everything each pass into
  a 4 KB ring. The station's 2-parts-per-tick limit keeps the old gateway working too.
- `TARGETS` answers are now sent one frame every 40 ms from the node's main loop (32 frames back to back
  overrun ESP-NOW's transmit queue), and a `GET_TARGETS` that arrives while an answer for the same version
  is still going out does not restart it.

A trap still on firmware older than this holds 5 parts and answers a longer list with `FAULT`
`TARGET_LIST_TOO_LARGE`, keeping its previous list. Flash every trap before giving any of them more than
130 tags.

**A node's reassembly buffer is finite, and a list past it is refused whole.** This firmware holds
five parts, 135 tags (`TARGET_LIST_MAX_PARTS` × `TARGET_LIST_FRAME_MAX_TAGS`,
`components/target_list`). A generation whose own `seq_total` declares more than that is refused
before a single tag of it is staged: the committed list is left untouched and the node answers `FAULT`
`TARGET_LIST_TOO_LARGE`, rather than accepting the first 135 tags and silently dropping the rest. So a
roster past 135 produces a fault and a trap still hunting its previous list — the sentence above
working exactly as written, and reading to an operator like a failure.

The ceiling is a node-side refusal, not a jointly enforced limit.

**Corrected 2026-09-27: the station does bound the list too, at 81 — and that 81 has nothing to do
with this 135.** This paragraph said "the station applies no such bound", which is false and was the
wrong thing to act on in either direction: it invites adding a station-side check that already exists,
and it hides the coupling that is the real hazard. `app.py`'s `_MAX_TARGET_TAGS` is
`int(pacing.DEFAULT_CAPACITY) × TAGS_PER_SET_TARGETS_FRAME` = 3 × 27 = 81, refused with HTTP 422 on
both routes that can lengthen a list — a typed-in tag list, and marking one more specimen of interest.
What is genuinely unbounded is only the encoder underneath: `domain/payloads.py`'s
`encode_set_targets()` splits a list of any length and will emit `seq_total = 6` without complaint. The
bound lives in the routes, so anything that reaches the chunker without passing one is unbounded again.

**The two numbers are coupled on purpose, in one direction, and only in prose.** 135 was set a full
`SET_TARGETS` frame (27 tags) above 81, deliberately: `components/target_list`'s own header comment
defends it against this document's "81-tag-per-trap ceiling" by name, because broadcasting to the
whole network only ever grows the practical roster, never shrinks it. Five parts is **also** small
enough that the `received_mask` below fits in a single byte with headroom — a secondary convenience,
not the reason for the number. 81 is a *pacing allowance*: three frames, because the station's shared
token bucket never holds more than `DEFAULT_CAPACITY = 3.0` tokens, and a chunked send needing more
tokens than the bucket can ever hold would be refused forever rather than merely paced. Nothing in
either file computes against the other side's constant — the coupling is a comment, not an equation —
so a change on either side can still silently stop agreeing with the other. Compare them in **parts**
rather than tags and the coupling is one line: the station will emit at most `int(DEFAULT_CAPACITY)`
parts, the node accepts `TARGET_LIST_MAX_PARTS` = 5, and 3 ≤ 5 — today.

Raise the pacer's capacity past 5 — a plausible change now the link is a USB cable at ~230 frames/s
rather than LoRa Long Fast, and the pacer's own default is already sized to that cable — and the
station starts emitting six parts. At that point the node refuses the whole generation with `FAULT`
`TARGET_LIST_TOO_LARGE` and keeps hunting its previous list, while the station has accepted the edit
and the UI shows it as sent: a pacing tune, made for airtime reasons, silently becomes a protocol
violation. Whoever next touches `DEFAULT_CAPACITY` is changing a limit this contract pins, and has no
way to know it from that constant's own side. The station's `requirements.md` S16 records the 81 and
not the 5; `components/target_list` and `docs/pending.md` both already name the 81-to-135 relationship,
but neither carries the pacing-capacity hazard above — raising `DEFAULT_CAPACITY` past 5 is this
paragraph's own contribution, and it stays the one place that argument is written down.

**That 27 is a consequence, not a constant.** With the widths above, `SET_TARGETS`'s own header is
2 + 2 + 2 + 1 = 7 bytes, leaving 193 for tags, and `193 ÷ 7 = 27`. The number written here before the
widths were pinned and the number the widths produce agree, which is what makes these widths the
right reading of the original intent rather than a fresh invention. Change a width and 27 changes
with it.

**`0x87` `GET_TARGETS` and its answer `0x07` `TARGETS`, added 2026-09-27.** `SET_TARGETS` lets the
station push a list to a node; nothing before this pair let the station read one back. A station that
has just restarted, or one that has simply never sent this particular node a list of its own, had no
way to tell "this trap has no targets" from "this trap has targets I don't know about" — `GET
/api/traps` rendered the same empty array either way. That is the same "state that was true once,
presented as true now" shape this document keeps finding elsewhere, just facing the other direction:
here the missing fact is not a stale one, it is one the station never had.

`GET_TARGETS`'s own payload is empty, the same shape `GET_STATE` already uses: ask, and read the
answer's own message, rather than folding the answer into every `HEARTBEAT`. `TARGETS`'s payload
mirrors `SET_TARGETS`'s own exactly — `targets_version` (2), `seq` (2), `seq_total` (2), `count` (1),
`tag[7] × count` — deliberately, not by coincidence: the 27-tags-per-frame chunking above is already
derived from `SET_TARGETS`'s header, the station already has the chunking half of that arithmetic
(`adapters/command_sender.py`), and the firmware already has the reassembly half of it
(`components/target_list`). Reusing the identical header means each side gains only the mirror of code
it already has — the station gains a decoder and a reassembly rule for a header shape it already
encodes; the firmware, whenever it implements this side, gains an encoder and a chunker for a shape it
already decodes — and no new arithmetic is invented for the two to quietly disagree about.

**Two lists, kept separate, on purpose.** `TARGETS` reports what a node actually holds. It is not a
receipt for `SET_TARGETS`, and a station must not read it as one: the list a station last commanded and
the list a node reports are two different facts, checked against each other, never merged into one. A
node can be running an older list than the station believes it delivered, a list left over from before
the station's own database was lost, or — once anything can reflash or reconfigure a node without going
through the station at all — a list the station never sent in the first place. Every one of those is a
real disagreement this message exists to surface, not a race to average away. A station that let a
`TARGETS` reply overwrite the list it had asked for would erase the very evidence a mismatch is supposed
to produce, and `GET /api/traps` would go back to reporting an agreement that does not exist. This is a
protocol-level honesty property, not an implementation detail of one station: **any** implementation of
this contract must keep "what was asked for" and "what was reported" as two facts, never one column.
Applied only once every part of a generation has arrived, the same rule `SET_TARGETS` already follows
in the other direction (above) — a partial `TARGETS` reply is not a smaller true answer, it is not an
answer yet. A part that names a *different* `targets_version` than the reassembly already in progress
discards that in-progress reassembly outright rather than merging two generations: a part of a new
generation is proof the node has already moved past the old one, so the old, partial reassembly can
never complete, and completing it anyway would risk splicing a stale generation's tags in beside a
newer one's.

**Both sides implement this pair, as of 2026-09-27.** `apps/reader/main.c`'s `dispatch_station_frame()`
now branches on `GET_TARGETS` too (see the `GET_STATE`/`GET_BACKLOG` paragraph above, which is
unaffected — those two remain the only downlinks with no node side): `station_decode_get_targets()`
accepts the frame and `send_targets_reply()` answers with the node's own committed list, chunked the
same way `SET_TARGETS` already is. `adapters/command_sender.py`'s own docstring still calls a *sent*
`SET_TARGETS` correct-and-unconfirmed, never correct-and-delivered — reading a `TARGETS` reply back is
what closes that distance, the same shape `GET_TARGETS` exists for.

## Delivery: push first, reconcile on a turn

Events are **not** batched by default. A visit event is ~50 bytes on the wire, 0.37 s of airtime at
Long Fast; ten nodes at a couple of hundred events a day keep the channel under 1% occupied. With a
channel that idle, pushing immediately is cheaper than scheduling, and it gives real time for free.

**Correction, 2026-09-27: that 1% is the node *uplink* allocation, not the channel total.** The
arithmetic behind it is ten nodes × 200 events/day × 0.37 s ÷ 86400 s = 0.857%, which is uplink events
and nothing else. This document's own "every message is acknowledged" adds an `ACK` per ack-required
uplink, and station downlink — the `GET_BACKLOG` rotation, `ARM`/`DISARM`, `SET_TARGETS`, `TIME_SYNC`
— sits on top of both. At design load the channel total is nearer 2% than "under 1%". Partly offset
in practice, because 0.37 s models a ~50-byte frame while most downlinks are 12–16 bytes — except
`SET_TARGETS`, at ~200. `src/feeder_station/config.py` carries the same arithmetic and is the one
place it is derived; it also says plainly that a *correct* number needs a field measurement of this
deployment's own channel, which nobody has taken. The push-first argument above still holds on the
numbers it was derived from. It is the word "channel" that was wrong.

**The station enforces a budget this document never mentioned.** A shared frames-per-second token
bucket (`domain/pacing.py`, sized from `config.channel_budget_frames_per_s`) is drawn by `poll_node`
for `GET_BACKLOG`, by `send_due_commands` for `ARM`/`DISARM`/`SET_TARGETS` — charged per chunk — and
by `attempt_time_sync`. A refused frame is deferred to a later tick, never dropped and never silently
lost. Note the scope: **scheduled** downlinks only. `ACK`s are not paced, they go straight to the port
on receipt, so an `ACK` storm is not bounded by this budget. And the enforced default is sized to the
link actually in use, the USB serial cable (~4 ms per frame, a ~230 frames/s ceiling), not to LoRa
Long Fast, where 1% ÷ 0.37 s is ~0.027 frames/s. The LoRa value is opt-in, via
`--channel-budget-frames-per-s`.

The pacer exists because the station twice transmitted far over this budget before anyone measured it:
13.3–40 `GET_BACKLOG` frames/s at ten known traps, 400–1500× over and continuous, and separately a
command sweep driving 11.68% real occupancy. Both were bugs, both are fixed — the rotation now
persists across ticks and polls one node per `heartbeat_interval` (~0.12%), and the sweep checks the
budget per trap. They are recorded here as the regressions that produced the pacer, not as current
behaviour.

The scheduled turn exists as the **recovery** path:

**Steps 1–4 are the intended recovery path. As of 2026-09-27 the node implements none of it.**
`dispatch_station_frame()` in `apps/reader/main.c` has five branches — `ARM`, `DISARM`,
`SET_TARGETS`, `TIME_SYNC`, `ACK` — and `STATION_MSG_GET_BACKLOG` does not exist in
`components/station_proto`, whose own header says `GET_BACKLOG` "is still messages.md's job for a
later slice". The card is not the buffer step 1 claims: it holds the raw per-read CSV
(`components/sd_record` — `tag,timestamp_utc,clock_trusted`), written from the tag-read loop only,
with no `msg_id`, no cursor and no replay API. A `CAPTURED` never reaches it at all, which makes step
1's "every event" false for the one event class this project exists for. Nor is there a cursor to
replay from, as step 2 assumes: only `HELLO` sets `ack_required` and the station `ACK`s nothing else,
so the node never learns an acknowledged `msg_id`. That cursor lives only in the station's own
`node_cursor`.

**The station half is real and already transmitting.** It sends `GET_BACKLOG` to each polled node once
per `heartbeat_interval` (`adapters/scheduler.py::poll_node`) and gets no reply;
`config.DEFAULT_BACKLOG_RETRY_BUDGET` then gives up after three silent attempts and the rotation moves
on, so the skip is indistinguishable from a node that was out of radio range. A node offline for hours
therefore loses those events permanently and is recorded as silent — the opposite of what step 4
promises. Do not delete the station side to make this document true: it is the half that works, and
this section is the contract the node half still owes. Three things left to build — an event journal
on the card keyed by `msg_id`, `ack_required` on event uplinks so a cursor can advance, and a
`GET_BACKLOG` branch in dispatch.

1. Every event is written to the node's SD card before it is transmitted. The card is the buffer.
2. The station acknowledges by `msg_id`. Everything after the last acknowledged `msg_id` stays
   pending on the card.
3. In rotation, the station sends `GET_BACKLOG` with the last `msg_id` it holds for that node. The
   node replies with what came after it, oldest first, `max_events` at a time.
4. A node that was unreachable for hours is caught up by the next turn. Nothing is lost because the
   radio was down; it only arrives late.

**The station schedules; nodes never do.** No node needs to know when its turn is, so no clock
synchronisation between nodes is required, and adding a node means adding it to the rotation. A node
that does not answer is skipped and tried next round.

A `CAPTURED` message never waits for a turn.

## Reliability

- **Acknowledgement.** Any frame with `ack_required` is retried with exponential backoff: 1 s, 2 s,
  4 s, 8 s, then every 30 s.
- **`CAPTURED` is special.** It is retried until acknowledged, for as long as the node has power,
  because an animal is waiting. It is also repeated in every `HEARTBEAT` through `state = fired`, so
  a lost alert still surfaces at the next beat.

  **Correction, 2026-09-27.** The retry in that first sentence is a requirement, not a description,
  and the sentence welded it to a second clause that *is* true — which is what made it convincing. The
  node sends `CAPTURED` exactly once: `send_captured()` in `apps/reader/main.c` passes flags 0, with
  `ack_required` clear, and discards the return. `components/hello_announce` is the only ack-retry
  machine in the firmware and it is `HELLO`-only. The station, for its part, emits an `ACK` only for
  frames that carried `FLAG_ACK_REQUIRED` (`adapters/ingest.py`), so no `ACK` for a `CAPTURED` is ever
  sent — the retry could not terminate even if it existed. The mechanism is absent at both ends, not
  merely unwired at one.

  The second half of the bullet is real. `CAPTURED` carries `state_after`, `HEARTBEAT` carries
  `state`, and a fired trap keeps reporting `state = fired`. So today the heartbeat is the **only**
  delivery guarantee a capture alert has, which makes open question 4 below — still open — the period
  of the only guarantee an animal gets. Do not read this bullet the other way round, as licence to
  make the heartbeat generous because `CAPTURED` is retried anyway.
- **Deduplication.** Receivers keep the last N `(node_id, msg_id)` pairs and ignore repeats. Every
  message must be safe to apply twice. That pair alone is not sufficient, and this bullet said it was
  until 2026-09-27: `msg_id` restarts at 1 on every boot, so a restarted node's 1, 2, 3… collide with
  ids the receiver already holds and every frame it sends is discarded as a replay — while the link
  still reports healthy, which is why it took a day and roughly eight database wipes to find. Four
  more rules, the first three measured end to end on 2026-09-27 (`docs/pending.md`: `last_msg_id`
  fell from 286 to 1 across a reboot, against a database that was never wiped, and every frame after
  it was stored):
  - A `HELLO` reporting a **newer** `boot_count` retires that node's whole dedup window, and its
    backlog cursor with it. "Newer" is a modular comparison, not `>`: `boot_count` is two bytes and
    wraps like everything else here (`adapters/store.py::_boot_count_is_newer`).
  - An equal or lower `boot_count` resets nothing. A replayed old `HELLO` must not reopen a window a
    later boot has already closed.
  - A `HELLO` is never itself deduplicated. A retried `HELLO` would otherwise be discarded as a replay
    of itself, killing the reset it exists to trigger.
  - A `READS` batch counts as **one** message in the window, not one per read. The window is counted in
    messages (`DEDUP_WINDOW`), and a batch draws one sequence number for the whole frame.
- **`targets_version` is the configuration contract.** The station resends `SET_TARGETS` until the
  node's `HEARTBEAT` reports the version it expects. An edit that has not been delivered is visible
  in the UI as a pending change, never silently assumed.
- **A node never depends on the station to be safe.** If the link is down, an armed trap stays armed
  and keeps working, and a fired trap keeps re-reporting `state = fired` on every heartbeat until
  somebody hears it. It does not retry the `CAPTURED` frame itself — see the correction above.

## The gateway link

Same frame, different rules: these never reach the station. The gateway answers only for itself,
never on a trap's behalf, and a message type a board does not recognise is logged and ignored.

| Type | Direction | Name | Payload |
|------|-----------|------|---------|
| `0xA6` | trap → any | `GATEWAY_HELLO` | — — broadcast while no gateway (or relay) is known yet, and the keepalive once one is |
| `0xA7` | gateway → trap | `GATEWAY_PRESENT` | — — existence is the whole message. Only a gateway ever sends it |
| `0xA8` | trap → gateway | `STATION_UPLINK` | an entire, untouched station-protocol frame |
| `0xA9` | gateway → trap | `STATION_DOWNLINK` | an entire, untouched station-protocol frame |
| `0xAA` | trap → trap | `RELAY_PRESENT` | — — a trap that reaches the gateway directly offers to carry another; see `LINK_REPORT` (2026-12-05) |

A trap takes a gateway's `GATEWAY_PRESENT` over any relay offer, and an offer only when no gateway
answered; never more than one hop. These values were allocated in `components/link_frame/link_frame.h`
(2026-09-27, relay 2026-12-05).

**The envelope rule.** The payload of `0xA8`/`0xA9` is a whole frame exactly as this document's Frame
section defines it, `proto_ver` through `payload`, and the gateway parses none of it in either
direction. That has a budget consequence, and this is the document where `payload_len ≤ 200` is
pinned: the outer payload has to hold the worst-case inner frame. `apps/gateway/main.c` pins that with
a `_Static_assert` against `STATION_READS_MAX_PAYLOAD_BYTES` rather than trusting prose here, which is
the right way round.

**Retired: `0xA0`–`0xA5`.** The trigger link between a reader and its release board — `FIRE`,
`FIRED`, `FIRE_FAILED`, `PING`, `RELEASE_STATE`, `DISARM` — went with the release board (firmware
December 2026). The values are not reused: do not allocate anything in `0xA0`–`0xAA` again.

## Open questions

| # | Question |
|---|----------|
| ~~1~~ | ~~Do frames need encryption and authentication?~~ **Answered 2026-09-26: no, and deliberately.** The client's judgement, asked directly: the payload is public hummingbird observation data, and the site's network is a private Starlink link carrying about four of the study team's computers and their phones. Spending weeks on cryptography against an adversary who does not exist would be effort taken from the servo that still stalls on a weak cell. Three things this decision does **not** cover, recorded so nobody has to rediscover them: the trigger link is unauthenticated, so anything within ESP-NOW range (metres, at the site, with an ESP32 in hand) could forge a `FIRE` and spring a trap — the payload is public but the command is an actuator; the station link is unauthenticated too, so anything on the Wi-Fi can claim a `node_id` and displace the real trap holding it (`docs/pending.md`); and neither link is encrypted, so the traffic is readable. **What would reverse this**: the network stops being small and known, or a trap guards something worth springing. **Amended 2026-09-27 — the answer stands as recorded; the threat model underneath it does not.** Two of the three uncovered consequences above were written against a path the node no longer takes. "Anything on the Wi-Fi can claim a `node_id`" described who could reach the station when the station link was a socket on the site's network, and "a private Starlink link carrying about four of the study team's computers and their phones" described how many that was. The node uplink is now trap →ESP-NOW→ gateway ESP32 →USB serial→ station, and the Wi-Fi is not on it at all. The trigger-link consequence is unchanged, because ESP-NOW range was always its surface — except that no release board is deployed, so in the live `[env:trap]` build there is nothing in the field listening for a forged `FIRE`. It is the *station* link that moved onto that same surface: "on the Wi-Fi" is now "within ESP-NOW range of a feeder, with an ESP32 in hand". Do not read this amendment as re-deciding the question — it re-states what the question was answered *about*. The decision itself is question 6. |
| ~~2~~ | ~~Are target lists per trap or shared by the whole network?~~ **Answered 2026-09-26: shared by the whole network.** The study decides which animals are of interest, not the feeder — an animal worth catching is worth catching wherever it lands. `SET_TARGETS` may therefore be broadcast. Note this does not change R3's per-trap versioning: the list is one, the *confirmation* stays per trap, so the existing version reconciliation works untouched. |
| ~~3~~ | ~~Can a fired trap be re-armed remotely, or does the mechanism always need a person?~~ **Answered 2026-09-26: remotely, on the client's decision — and the answer moved twice that day, which is worth recording.** It was first closed as "a person always", because the release board's servo only winds a cord a human has already placed, and the node therefore refused `ARM` with `FAULT` (`ARM_REQUIRES_PRESENCE`). Then the bench was rewired: the servo moved to the reader board's GPIO26, one ESP32 became the whole trap, and the client chose to arm from the station — *"ahora todo se maneja desde la esp"*. **No message changes:** `ARM` (0x81) was always a defined downlink; the node stops refusing it and acts. What has **not** changed is that nothing proves the cord is on the mechanism: `wall_reached()` still returns true when the *commanded* sweep finishes, not when the arm meets the stop (`docs/pending.md`). So a remote arm can produce a confident `armed` for a trap nobody prepared, and the station therefore renders, beside any remotely-armed trap, that nothing verified the mechanism. The honest close for this question is not "remote arming works" but "remote arming works and says what it does not know" — the limit switch is what would let that caveat go away. |
| 4 | What is the heartbeat interval? It sets how fast the UI notices a dead node, and it costs airtime on a shared channel. **Still open — and already answered twice, differently, which is the reason to close it.** As of 2026-09-27 the node beats every 5 **seconds** (`STATION_HEARTBEAT_PERIOD_MS`, `apps/reader/main.c`, live in `[env:trap]`, which does not override it); that file's own comment calls it a bench choice, picked so "arm, then watch the page confirm on the next beat" reads as immediate, to be revisited with the radio-gateway piece. The station assumes 5 **minutes**, unreachable at 15 (`DEFAULT_HEARTBEAT_INTERVAL` / `DEFAULT_SILENCE_AFTER`, `src/feeder_station/config.py`, reaching the `Registry` through `app.py`), and paces `GET_BACKLOG` on that same interval (`adapters/workers.py`). Sixty times apart, and the station's silence threshold is *derived* from its own assumption — `tests/test_config.py` asserts `silence_after == heartbeat_interval * 3` — so against the real node "three missed beats" is 180, and a trap that dies is shown healthy for fifteen minutes. The same shape as the 5555/8765 split above: an unpinned shared value read by each half as licence to pick. **Whichever way this closes, the station's threshold has to be *derived* from the node's period, not from a second independent guess at it**, and the two code comments need reconciling too — one calls 5 minutes a user decision, the other calls the interval unpinned. Deliberately not closed here: the trade is UI latency against airtime on a link that is itself an open decision, and a 5 s beat is a bench cadence the LoRa budget in the Delivery section would not tolerate (0.37 s per frame, one frame per 5 s, ~7% per node). The number is the operator's to choose. |
| 5 | Does the station need to reach nodes through another node (relaying), and if so, does the frame need a hop count and a route field in v1? |
| 6 | Does question 1's answer survive the live transport? **Asked 2026-09-27, and open.** Question 1 closed against "a private Starlink link with about four laptops on it" — see its amendment. That was the whole reason it closed, and the node uplink is no longer on that network. The station-link half now reads: anything within ESP-NOW range of a feeder can send a well-formed frame claiming any `node_id`, and the gateway forwards it to the station unparsed (`0xA8`, the envelope rule) because not parsing it is the gateway's contract, so the station cannot tell it from the real trap — `adapters/ingest.py` believes the `node_id` in a frame and always has, on every transport. Two consequences this question needs costed and question 1 never looked at, both derivable from rows in this file: `node_id` is half the dedup key *and* the backlog cursor, so a forged `HELLO` bearing a higher `boot_count` retires the real node's dedup window and its cursor with it (see Deduplication) — one frame, and the station is primed to accept anything; and the gateway learns `node_id` → MAC from whichever uplink spoke last (`gateway_route_learn`, which logs a replaced mapping and keeps going, because a genuinely replaced board is indistinguishable from this), so a forged uplink also redirects that trap's **downlinks** — its `ARM` goes to the forger. This may well close the same way: the adversary is still hypothetical and the payload is still public hummingbird data. But it has to be *asked* against metres of open air rather than against a private network, and nobody has been asked it. **This document owns the security half of the transport change**; the wording of the transport itself is owned wherever the path is described. It is **not** closed by re-filing `pending.md`'s "Anything on the Wi-Fi can impersonate a trap" under a new transport name — that would keep the reach wrong in the one entry whose whole subject is reach. |
