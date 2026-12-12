# What is missing

The bench demo works: a tag passes the antenna, the servo fires, and the capture appears on the
station's page. This is the list of everything between that and a box that survives a season in
Fusagasugá without anybody driving out to it.

Ordered by what it costs to leave undone, not by effort.

---

## Blocks a field deployment

### Anything within ESP-NOW range of a feeder can impersonate a trap

Added 2026-09-26 as *"Anything on the Wi-Fi can impersonate a trap"*, when the station gained
`--transport network` so nodes could dial in over the site's Wi-Fi instead of a USB cable.
**Re-aimed 2026-09-27: the Wi-Fi is not on the path any more.** The permanent architecture is
trap → ESP-NOW → gateway ESP32 → USB serial → station, and the station's own network transport was
deleted (`e979a4d`). The old title is kept in this paragraph deliberately: the threat did not go
away with the transport, it changed *who can reach it*, and an entry whose heading still named the
Wi-Fi was the fastest way for a live risk to be dismissed as stale paperwork.

A frame's identity is whatever `node_id` it claims, and nothing checks it. `adapters/ingest.py` has
always believed that field, on every transport — the trust itself is not new. What moves every time
the transport moves is **reach**:

- before 2026-09-26, an attacker had to unplug a USB cable at the feeder;
- on 2026-09-26, they had to be on the site's Wi-Fi — a private Starlink link carrying about four of
  the study team's computers and their phones;
- today they need an ESP32 within ESP-NOW range of a feeder. Metres, outdoors, no credential of any
  kind: `components/trigger_link/trigger_link.c` sets `info.encrypt = false`, it is the only
  ESP-NOW sender in the firmware, and no key is set anywhere.

The gateway is now the single box that would carry a forged `node_id` onto the cable, and it relays
whatever it hears — it has no notion of which MAC is entitled to be trap 1. So the forged frame
still **displaces the real trap 1**, taking over its routing slot and writing into its history, and
every frame is still plaintext, so the traffic is readable and forgeable by anything in range.

**This wants re-deciding, not re-filing.** `docs/protocol/messages.md`'s open question 1 — *"Do
frames need encryption and authentication? Who could plausibly interfere at the site?"* — was
answered 2026-09-26, *"no, and deliberately"*, and that was a defensible answer **against the
threat model it was asked about**: a small known network, public observation data, and weeks of
cryptography better spent on a servo that was still stalling. The model was *a private Wi-Fi with
four laptops on it*. The live model is *anything within metres of a feeder*. `messages.md`'s open
question 6 already asks exactly this — whether question 1's answer survives the live transport — and
it is still open there, not here: this entry tracks the reach and the impersonation mechanism; that
one tracks the re-decision. The answer may well come out the same way. Note which way the stake runs
while asking it: the payload is public hummingbird data, but `ARM` and `FIRE` are actuator commands,
and the same missing check that lets a frame lie about `node_id` lets one spring a trap.

**Who owns this half.** The transport sentences above will keep changing as the uplink settles;
`pending.md` owns the **reach** — this entry must not be deleted along with the next round of
transport wording. The re-decision itself is `messages.md`'s open question 6, not this file's to
close.

**Fix**: depends entirely on that answer. If the range is trusted, record that as a decision, dated,
and taken against the ESP-NOW threat model rather than the Wi-Fi one. If it is not, the frame needs
authentication, and the honest place for it is the protocol, not the gateway.

### A node goes invisible after every power cut

**Station-side fix landed 2026-09-27.** `msg_id` restarts at 1 on every node boot, and the station
deduplicates uplinks by `(node_id, msg_id)`. After a restart the node's 1, 2, 3… collided with ids
the station already held, so every frame was discarded as a replay — while `/health` kept reporting
a healthy link and the page showed the trap as simply quiet. This was the worst shape a fault could
take here: the interface looked fine. Measured, repeatedly, on 2026-09-27: it forced the bench
database to be wiped roughly eight times in one day, and each time cost minutes to notice, because a
station receiving nothing looks identical to a station whose node is simply quiet — and it was
conditional (the collision only happens when the restarted ids overlap what is already stored), so
it showed up intermittently rather than reliably, which is the hardest shape to catch against a
green `/health`.

The station now remembers each node's `HELLO.boot_count` (a schema migration, `adapters/store.py`'s
`node_cursor` table, proven against a database the previous schema had already written real rows
into) and resets that node's dedup window the moment a `HELLO` reports a `boot_count` genuinely
higher than the one on file — never on a merely equal value (the expected retry, since the firmware
resends `HELLO` until acknowledged) or a lower one (a stale retransmission, or a replaced board's
counter starting over — either would let old data wipe a live node's cursor instead of protecting
it). `HELLO` itself is now exempt from the ordinary dedup check, unconditionally, so a retried
`HELLO` is never mistaken for a duplicate of an earlier one and dropped before it can do its job.

**Both halves landed, and the pair was measured end to end on the bench 2026-09-27.** The firmware
now keeps a `boot_count` in NVS, increments it once per start-up, and announces it in `HELLO` with a
1/2/4/8/30 s repeating backoff until the station acknowledges — a retry loop rather than a single
post-boot uplink, because a single one can vanish into exactly the fault this entry describes.

What the bench actually showed, on the whole chain (trap → ESP-NOW → gateway → USB → station),
against a database that was never wiped between the two halves of the test:

| | before the reboot | after |
| --- | --- | --- |
| `node_cursor.last_msg_id` | 286 | **1** |
| `node_cursor.boot_count` | 4 | **5** |
| rows in `event` | 8 | 32 |

`msg_id` fell from 286 to 1 and every frame after it was stored. The two `HELLO` payloads recorded
either side of the restart differ in exactly one byte — `…03 00 04 00` against `…03 00 05 00`, the
`boot_count` — which is the byte that reset the dedup window. The trap stayed `reachable` and
`trustworthy` throughout, with `last_seen` current to the second.

That is the failure that cost roughly eight database wipes in one day, reproduced deliberately and
survived. What remains open is narrower and is recorded separately below: the station still cannot
*read* a node's target list (`GET_TARGETS`), so a fresh station shows an empty `targets` array for a
node that is in fact hunting a tag.

### ~~The servo holds the trap armed by stalling against its stop~~ Closed by measurement 2026-09-27

`design.md`'s own first open question, and the most expensive item this file has carried: a servo
pushing against its mechanical end draws stall current for as long as the trap is armed — hours or
days — and the prescribed fix was a mechanical latch nobody had built, with "everything else on this
list is cheaper than it" written underneath.

**The mechanism already latches.** Verified on the bench 2026-09-27 by disconnecting the servo's
power with the trap armed, repeatedly: the linkage sits over-centre and the cord stays trapped with
no signal and no supply at all. The latch was never owed as a build step. What was owed was the
measurement, and it cost nothing but somebody finally trying it — against a requirement ("a trap
cannot go outside until the mechanism holds without power") that had been treated as a hardware
purchase for weeks.

Two separate measurements close this:

- **The geometry was inherited, and being wrong cost two servos.** `TRAP_CYCLE_ANGLE_ARMED` came
  from the two-button prototype as `0` — the servo's own mechanical end. Measured by hand on this
  mechanism 2026-09-27, jogging one step at a time from rest with the servo watched rather than
  commanding a guess: it rests at **70** and arms at **50**, so the real travel is **20 degrees,
  downward from rest**, and the inherited `0` was three and a half times that. Every arming sweep
  therefore ended stalled against a stop the arm could never reach. `[env:trap]` in
  `platformio.ini` sets `-DTRAP_CYCLE_ANGLE_ARMED=50`; `TRAP_CYCLE_ANGLE_REST` 70 and
  `TRAP_CYCLE_HOLD_BACKOFF_DEG` 0 are `components/trap_cycle/trap_cycle.h`'s defaults, which this
  mechanism happens to match. Those two files are where the numbers live — a board flashed from a
  document is a board flashed from a copy.
- **ARMED no longer drives the servo at all.** `6773e51`: the firmware drives through the
  `LOCAL_TRAP_SETTLE_MS` window (3 s) and then releases, the same as IDLE and FIRED, *because* the
  latch holds without it. ARMING keeps driving unconditionally — the arm is still travelling and has
  nowhere to hold yet.

What this does **not** prove, and is the part to keep: the latch is a property of *this* linkage,
found by measurement, not a designed part with a tolerance. A rebuilt mechanism, a second arm, a
different horn mounting — each has to be re-verified the same way, de-energised while armed and
watched, before anyone relies on it. (The two-board builds, `[env:release]` and
`[env:release_selftest]`, compiled the header default `0` and stalled; they were removed in December
2026 with the release board.)

One correction worth making explicit, because the old wording is the kind an engineer costs a fix
against: this entry said "on a 4×AA pack that is not a deployment, it is a countdown". **The 4×AA
pack is retired** — the node runs from one 1S LiPo cell (3.0–4.2 V), with the servo on a 5 V boost —
so the countdown is gone twice over: nothing sustains the draw, and the pack it would have drained
does not exist any more.

### Nothing knows whether the arm actually reached the wall

`wall_reached()` in the trap firmware is a placeholder: it returns true when the commanded sweep
finishes, not when the arm meets the stop. An arm that jams halfway still reports `armed`, and the
station will show a trap that is primed when it is not.

**The reason is physical, and it is not a measurement anybody still owes.** A hobby servo closes its
position loop *inside its own case*: the potentiometer on the output shaft is wired to the servo's
own control chip, and there is no wire out. Three wires leave it — ground, supply, PWM in — and
nothing comes back. So `wall_reached()` compares the firmware's own record of where it *commanded*
the arm (`tc->angle`) against a constant (`TRAP_CYCLE_ANGLE_ARMED`), and it cannot compare anything
else, because there is nothing else on this board to compare against. A blocked servo never reports
the block; it answers by drawing more current, silently. The two servos this mechanism has already
killed are the evidence that the feedback does not reach the ESP32.

Worth stating plainly, because the alternative wording invites the wrong work: this is **not
observable from this board**, rather than unmeasured. "Nobody has measured it yet" reads as an
invitation to infer the arm's position from the node — stall-current sensing, or a timing heuristic
that calls a jam from how long a sweep took. That is a week of instrumentation, and a fragile
inference, spent to approximate what a 40-cent switch simply states.

**Fix**: a limit switch on a spare GPIO with an internal pull-up — the prototype's own comment says
so. `wall_reached()` is the single function it lands in, and the code is already shaped for it:
`trap_cycle.c`'s own header names the seam, where a switch replaces the angle comparison with a
reading the caller resolves, the same split `button_debounce.h` already uses to keep GPIO reads out
of a host-tested component.

### A release board that reboots while armed frees the animal in silence

**Closed for the trap, and the board it was written about is retired (December 2026).** The trap
keeps its arm state in NVS and parks at the restored angle on boot, not at rest
(`restore_trap_state_from_nvs()` in `apps/reader/main.c`, requirement R5); a reset in the middle of
an arming sweep is reported as `FAULT` `ARM_INTERRUPTED`. The entry is kept as the record of why.

`trap_cycle_init()` always yields IDLE at rest, "regardless of whatever was in memory before", and
the caller then commands the servo there. So a release board that loses power while genuinely armed —
holding the net, possibly with an animal already caught but not yet reported — drives the servo back
to rest on boot. **That is the same physical motion as firing.** The net opens, and nothing calls
`mark_fired()` on that path, so no `FIRED` and no `CAPTURED` are ever sent.

An animal released with nobody told. Found by reasoning, not measured — and the mechanical latch
verified elsewhere in this file does **not** rescue this case: the latch holds the arm against an
external force with the servo de-energised, but `trap_cycle_init()`'s boot sequence actively commands
the servo back to rest, the same motion as firing, whether or not the linkage is latched. "Does the
mechanism hold without power" and "what does the firmware command on boot" are different questions,
and only the second is this entry's hazard.

**Fix**: the arm state has to survive a reboot (NVS), so boot does not command a fresh sweep to rest.
A mechanism that latches without power does not, by itself, answer this.

### The prototype runs on jumpers, and a loose one fails silently

Measured 2026-09-26. The reader stopped parsing tags entirely while every check a person
would think to run came back clean: the RFID module's own LED blinked on every pass, the data
wire had continuity end to end, and the module's ground had continuity to the ESP32's. The node
was receiving bytes on GPIO14 the whole time — they were simply garbage, a flood of `00` with
occasional `FF`, and `tags so far: 0` after thousands of LED edges.

The line measured **0.87 V at rest**. A serial line idles *high*; a line sitting near ground
makes the UART see a permanent start bit, which is exactly the byte pattern observed. The cause
was a **loose connection**, fixed by reseating the jumpers — nothing was on the wrong pin.

**The jumpers themselves are a chosen stage, not an oversight, and `wiring.md`, `design.md` and the
README now all say so.** The prototype stays on jumpers **until it becomes a PCB**. A rig still being
rewired weekly is the wrong thing to solder — the reader's RX pin has already moved (GPIO27 → GPIO14),
and the servo has already landed on GPIO26 on a board that did not previously have one; both would
have been desoldering jobs. So this entry is not a standing complaint to act on at the bench. It is
the price of that stage, stated once, with the exit named: **a board**, which is now its own roadmap
phase — `design.md` §4's P7, gating P5's ten-feeder field deployment — rather than work somebody could
start at the bench today.

Three things worth keeping:

- **Continuity is not contact quality.** A multimeter's continuity test passes through a
  marginal joint: it answers "is there a path", not "is there a good path". The idle-level
  measurement is what found this, and `wiring.md` already prescribes it.
- **The failure is invisible from every indicator.** The module looked alive because its LED is
  driven independently of its serial output, so the one thing an operator can see kept saying
  "working". Nothing upstream reported a fault — the station showed a quiet, healthy trap.
- **A loose jumper disguises itself as a software bug.** This is the durable half, and it is
  diagnostic rather than mechanical: that one day cost **three false diagnoses**, each a plausible
  firmware theory, each wrong. It reads as software because the bytes arriving *are* real bytes and
  the code reading them *is* correct. On a jumpered rig, measure the idle level of the line before
  suspecting the parser that reads it.

**Fix**: the board. Soldered or crimped connections with strain relief are a property of that step
rather than a bench task to squeeze in ahead of it — on the bench a resolder costs a morning; in
Fusagasugá a marginal joint costs a season of reads that were never recorded, with a node that looks
fine the whole time.

### There is no battery reading

**Deferred by decision 2026-09-27.** The reading is consciously postponed, not merely unfinished. It
stays in this section anyway, because the cost of leaving it undone has not changed — nobody can tell
when to drive out and swap the cell — and this file is ordered by that cost, not by what is scheduled.
Recording the deferral is the point: without it, the next person planning a slice reads the top entry
of the top section and spends a day wiring a divider that was deliberately postponed.

`HEARTBEAT.battery_mv` is reserved in the protocol, `wiring.md` picks GPIO34 through a divider, and
no firmware measures anything. The page shows `0 mV`. That zero is the interim contract, and it is an
honest one: `apps/reader/main.c` writes the constant and `station_proto.h` documents it as the node
reporting that it cannot measure its own cell. Nothing in between dresses it up as a measurement.

**When it is picked up, in order**: a divider on the **cell**, before the 3→5 V booster — after it you
read a flat 5 V until the pack dies. Then, ideally, an I²C fuel gauge: a LiPo's voltage is nearly flat
from 80 % to 20 % of charge, so a voltage reading is a poor gauge for a box nobody can check. Verify
whether the Adalogger already carries one before buying anything.

---

## Blocks the study, not the hardware

### The node's SD card is not in the format the analysis pipeline ingests

**`design.md` recorded this requirement as already met, in five places, and it was false in every
dimension.** Recorded here 2026-09-27, having never been recorded anywhere; the five `design.md`
sentences were corrected later the same day, and the decision they assumed had already been made
still has not been. This is the more dangerous direction of the defect at the bottom of this file: not
work listed as missing, but work listed as done.

`design.md` §3.7 names exactly two contracts. The first is the wire protocol. The second is the raw
file format between the node and the analysis pipeline, and §3.7 said of it, until that sentence was
struck and answered in place on 2026-09-27: *"The node does not invent a format: it writes the CSV
layout the analysis app already ingests and validates against the legacy pipeline."* It does invent
one, deliberately and with a sixty-line argument. Side by side:

| | what the node writes | what the ingest spec requires |
|---|---|---|
| path | one ever-growing `/sdcard/tag_reads_v2.csv` | `rfid/<deployment>/<YYYYMMDD>_UnitNN.CSV`; any other first path segment is *unparseable* |
| unit, date, deployment | nowhere on the card — not a column, not in the filename | derived from that path and filename, never from the rows; a file with no unit token is ledgered `unit_unparseable` |
| time column | `timestamp_utc`, ISO-8601 with a trailing `Z` | `time`, parsed as `DD.MM.YYYY HH:MM:SS`, month/day order *"MUST NOT be inferred"* |
| a read taken with no clock | an **empty** timestamp field, on purpose | dropped, ledgered `empty_time_or_tag` |
| `clock_trusted` | a third column carrying exactly that fact | no such column; dedup keys on `(tag, unit, time)` |
| tag | 14 uppercase hex characters | the one dimension that already agrees — BioMark splits those 14 as 4 + 10 |

(`components/sd_record/sd_record.h:86` and `apps/reader/main.c`'s `SD_RECORD_PATH` for the left
column; the raw-ingest spec of the desktop analysis app for the right. That app was dropped
unfinished on 2026-12-12; the same legacy layout is what `feeder-rfid-legacy`'s `data_cleanup/`
parses.)

**Neither side is wrong on its own, which is why this is a decision and not a bug.** `sd_record.h`
argues its format at length and the arguments hold: ISO-8601 sorts lexicographically in the same
order it sorts chronologically, and an empty cell is the honest rendering of *"this happened and
nobody knows when"* — writing `1970-01-01T00:00:00Z` there would be this file's closing rule wearing
a new hat, a default standing in for a fact the system does not have. The ingest spec pins
`DD.MM.YYYY` because it is reading files a Feather wrote for years, against a parity gate that proves
it agrees with the legacy pipeline. What nobody has decided is **which side moves** — and five
sentences in `design.md` say the decision was never needed.

What the claim costs, which is why this sits in this section rather than lower: **P2 is the phase
that gates retiring the Feathers** (*"no Feather comes out of a feeder until this firmware writes
files the pipeline accepts"*), its "Done when" read *"readings land on the SD card in the ingest
format"*, R8 states the CSV layout is inherited rather than invented, and §4.1 nominates
the analysis app's parity gate as the acceptance test. Read as written, one of three things happens:
somebody declares P2 done and pulls a Feather; or somebody spends the multi-day parity run diffing
two SD cards that cannot be compared at all, and reads the result as a firmware bug; or somebody
"fixes" the firmware to match the spec and destroys the empty-timestamp and `clock_trusted` design on
the way out, because no document said it was deliberate.

Nothing on the receiving side knows a second producer exists, either: the pipeline that reads the
legacy layout, `feeder-rfid-legacy`, parses only the legacy logger's files and has never been told
the other end of this contract changed hands.

**Fix**: the decision, recorded, before any parity run is scheduled. Three candidates, none free:

1. **The node writes the legacy layout** — one file per unit per day under `rfid/<deployment>/`, with
   `DD.MM.YYYY`. Cheapest for analysis, and it costs the honest empty timestamp, because the legacy
   format has no way to say "no clock yet" that is not a lie about the date.
2. **A converter on the station or analysis side** — the station already exports CSV and is the one
   box with a trusted clock and a node identity for every row. The card stays honest; the pipeline
   gains a second entry point to keep working.
3. **The ingest spec grows a third raw convention** — it already carries two (`rfid/` and `backup/`),
   so this is a known shape of change there rather than a new one.

**The five places were corrected on 2026-09-27. The decision was not.** R8, §3.7, P2's "Done when",
§4.1 and `design.md`'s new open question 8 all now say the two ends diverge and point at the table
above, so every `design.md` sentence quoted in this entry is quoted as it read *before* that date —
which is the only way a quotation stays checkable once its source has been amended in place. What has
not moved is the thing that gates the work: nobody has decided which side of the contract changes.
Until that is decided, the honest statement is that the node's card is not yet the scientific record
the pipeline ingests, and no Feather can be retired on the strength of it.

### ~~The station has one kind of storage and needs two~~ Station half built 2026-09-26

Decided 2026-09-26, built the station side the same day. The study wants two things: **which
specimens approach and for how long**, and **a trap that fires on a specimen of interest**. Those are
different kinds of data and the station used to only have room for one of them.

**Observations are immutable** and already fit: a read, a capture, a fault — every one is a row in
the append-only `event` log, unchanged by this fix.

**Specimens are mutable reference data and now have their own table.** `adapters/store.py`'s
`specimen` table holds `tag`, `species`, `band_number`, `of_interest` — nothing else. The instruction,
written out here because `adapters/store.py`'s `_SPECIMEN_EDITABLE_FIELDS` quotes it from this file, and
until 2026-09-27 this file only referred to it without ever stating it:
**keep the set small and obvious; do not invent a taxonomy.**
A station that grows a field per question somebody asks once ends up with an operator form nobody fills
in honestly, and the study's real taxonomy lives in CICG's own list of marked individuals, not here. Added as
`SCHEMA_VERSION` 2, migrated in place: a station opened against a database a schema-version-1 station
already wrote real rows into backfills the roster once from every tag `event` already held, gated on
the stored version so it never re-scans the log on every later boot.

Two consequences, both built exactly as decided:

- **The roster grows from the data.** `Store.append`/`append_batch` insert an `INSERT OR IGNORE` row
  for any event carrying a tag, inside the very same transaction the event itself commits in — one
  fsync, not two, and no window where a read is durable but the roster has not noticed. The first
  appearance of an unknown tag *is* a new specimen, not yet of interest, exactly as decided. Nothing
  has to be pre-registered, and nothing can be pre-registered through the edit route either: `PATCH
  /api/specimens/{tag}` 404s on a tag the antenna has never produced.
- **"Of interest" is a flag on the specimen, not a list per feeder** (`messages.md` open question 2,
  answered 2026-09-26). `GET`/`PATCH /api/specimens` are the new interface: an operator manages the
  roster and marks who is wanted, in Spanish, 44px targets, no build step — the per-trap hex textarea
  is gone from the page. See "Target lists are a `#define`" below for how a mark reaches a trap.
  That roster model is what **dissolves the 81-tag-per-trap ceiling into a selection over a roster** —
  the wording `app.py`, `tests/test_app_specimens.py` and `components/target_list/target_list.h` all
  quote from this file, restored here verbatim 2026-09-27 because it had gone missing from this
  document while three files elsewhere went on citing it. **Dissolves, not removes.** 81 is still the
  bound, now on the one shared list: `int(pacing.DEFAULT_CAPACITY) × TAGS_PER_SET_TARGETS_FRAME`,
  3 × 27, the most the station can ever budget tokens for in one chunked send. The node's own ceiling
  is **135** (`TARGET_LIST_MAX_PARTS × TARGET_LIST_FRAME_MAX_TAGS`, 5 × 27), and `target_list.h`
  records that it was set a full frame *above* this document's 81 on purpose, citing that phrase by
  name — a comment, not a computation: nothing in either file computes against the other side's
  constant. So the two limits are coupled in one direction only, and only in prose. Raise
  `pacing.DEFAULT_CAPACITY` past 5 — plausible now the link is a USB cable rather than LoRa — and the
  station emits six parts, the node refuses that whole generation before staging a tag of it
  (`TARGET_LIST_PART_TOO_LARGE`, reported as `FAULT` `TARGET_LIST_TOO_LARGE`) and keeps hunting its
  previous list while the page shows the edit as sent. The number that would have warned whoever
  touched `DEFAULT_CAPACITY` is the number this file had stopped carrying.

**Analysis shapes stayed views, not tables.** `times_seen`/`last_seen` are `specimen_activity`, a real
SQL `VIEW` over `event`, never columns on `specimen` — a denormalised pair of columns here would have
been "the rule these mostly come back to" (bottom of this file) all over again, so it is guarded by a
test that fails if a stored count is ever substituted for the live query
(`tests/adapters/test_specimens.py::test_last_seen_tracks_a_new_event_with_no_update_to_the_specimen_row`).

### ~~The antenna only reports captures, not visits~~ Built 2026-09-27

The node no longer discards a non-target read. Every tag the module produces goes into
`components/reads_batch` and leaves as a `READS` (0x06) uplink — batched, flushed on 17 reads, 3 s, or
a change in whether the node's clock can be trusted, so a feeder visited steadily does not spend one
frame per bird. The station unpacks each batch into its own row (`Store.append_batch`, one dedup per
frame and N inserts in one transaction) and serves them at `GET /api/reads`, grouped by tag on the
page.

That is the difference this entry was asking for: the feeder is now a permanent observation
instrument, not only a trap that announces catches. `VISIT` (0x03) as a distinct per-read message
stayed unimplemented and is not needed — `READS` carries the same information in fewer frames.

**What this reversed, and why — because until 2026-09-27 three documents told three stories about it.**
`messages.md` stated as a principle that *"**Events, not readings.** Raw readings never cross this
protocol. Visits and captures do."* `design.md` §2.3 said the same, and ruling 2's own amendment went
further: *"No new message is needed. A single read is a `VISIT` with `duration_s = 0` and
`read_count = 1`, so the protocol and the station's schema are unchanged."* All three are amended or
struck in place as of 2026-09-27, each with its own dated correction, so the quotations here are of
what those sentences said and not of what their documents say now — they are kept because the argument
below is the reason the sentences moved, and deleting them would leave the reversal unexplained.

`READS` (0x06) is a new message, it carries raw readings, it is in the uplink catalogue, and it is what
the study's analysis now rests on. The principle was not wrong — it was **conditional on the
transport**, and never said so. It was
argued from LoRa airtime: a 1 % occupancy budget, ≈0.027 frames per second, where per-read frames are
unaffordable. The link is now a USB cable behind a gateway ESP32 at ≈230.4 frames per second, and the
same arithmetic gives the opposite answer. What survives is the half that was about the record rather
than the radio: **the card is the raw source of truth**, and the radio collapses reads into events
whenever the radio is the scarce thing. Written down here because of what the unqualified version
invites: an engineer reads the principle, sees the catalogue contradicting it, and proposes removing
`READS` — argued from a sentence that stopped being true when the transport changed, which is the
`ARM.expires_epoch` shape again.

### ~~Target lists are a `#define`~~ Node half built 2026-09-27

The gap as this entry stated it, restored verbatim because `components/target_list`'s own host suite
cites the sentence as the regression it tests (`test/test_target_list/test_target_list.c`):
*"`SET_TARGETS` (0x83) is not implemented on the node; the tag it hunts is compiled in."*
It was dropped when this entry was rewritten for the fix, which left a test citing a document that no
longer contained its stated reason for existing.

**The node half landed 2026-09-27.** `SET_TARGETS` (0x83) is implemented in
`components/target_list` — `seq`/`seq_total` reassembly, applied only on a complete set, and persisted
in NVS rather than held in RAM. NVS was chosen deliberately: a list kept only in RAM has to be
re-pushed after every power cut, and that post-boot uplink is exactly what used to vanish into the
`msg_id` fault above. Proven on the bench the same day — the reader prints `targets: restored version
3, 1 tags, from NVS` on a cold boot.

What is still missing is the other direction: nothing on the node answers a `GET_TARGETS` — the
station half of it is being built 2026-09-27, the node half does not exist, and the entry below
carries the detail. So the station can *detect* a `targets_version` mismatch but cannot read back what
a node actually holds, and a freshly-started station shows an empty `targets` array for a trap that is
in fact hunting a tag. That is the remaining gap, it is smaller than this entry's original one, and it
now has its own heading directly below so a reader scanning headings can see it.

What changed on the station side 2026-09-26 (previous section): the "operator side" this line used to
describe was one hex textarea per trap. It is now a shared specimen roster — `messages.md`'s open
question 2, answered the same day: target lists are shared by the whole network, so marking one
specimen wanted recomputes the full list and pushes it to *every* trap the station has ever heard
from, not one at a time. R3 (`messages.md`) is unchanged by this: the list is one, but the *version
reconciliation and resend stay exactly as per-trap as before* — `adapters/command_sender.py` still
reads back one trap's own stored tags and sends one trap its own chunked frames, called once per
known trap instead of once for an operator's single edit. Until a node actually applies what it
receives, every frame this sends is still correct-and-unconfirmed, never correct-and-delivered — the
same honest distance `adapters/command_sender.py`'s own docstring already names. That docstring has
itself narrowed since it was written: the receiving firmware now exists and was bench-proven the same
day (first paragraph above), so what is missing is no longer a wire with no firmware behind it. It is
the station's own test suite, which still cannot prove delivery end to end — `station_link` is absent
from *this* repository, which is all that docstring can honestly claim about it.

### The station cannot read back what a node is hunting (`GET_TARGETS`)

Given its own heading because the entry above is struck, and this file is triaged by scanning headings.
The half that landed and the half that did not were sharing one title, so the landed half was being
re-proposed and the missing half was invisible.

**Both sides answered this, 2026-09-27.** The station side landed first: `domain/payloads.py` encodes
`GET_TARGETS` and decodes `TARGETS`, `adapters/command_sender.py` sends `GET_TARGETS` when a trap's
reported list is stale, and `adapters/store.py`'s `SCHEMA_VERSION 4` caches what comes back. The node
side followed the same day: `dispatch_station_frame()` in `apps/reader/main.c` now branches on
`GET_TARGETS`, and `send_targets_reply()` answers with the node's own committed list, chunked the same
way `SET_TARGETS` already is. The station reassembles the reply (`domain/targets_reassembly.py`) and
applies it to the registry (`adapters/ingest.py`); a mismatch between what was commanded and what came
back is enough on its own to trigger another `GET_TARGETS`, rather than sitting stale until someone
notices.

What this closes: a freshly-started station no longer has to render an empty `targets` array as though
it meant "this trap holds nothing" — it can ask, and get back the tags a node is actually hunting,
distinct from what was last commanded.

`SET_TARGETS` (0x83), in the other direction, is implemented and NVS-persisted — see the struck entry
above. The two lists stay deliberately separate (`messages.md`, "Two lists, kept separate, on
purpose"): a `TARGETS` reply is not a receipt for `SET_TARGETS`, so a disagreement between them is
still something the operator sees, not something the station quietly resolves on its own.

---

### ~~A command the node refuses is retried forever~~ Fixed 2026-09-25

The node cannot arm itself — a person has to place the cord — so an `ARM` downlink was answered with a
`FAULT` (`ARM_REQUIRES_PRESENCE`) rather than left silently pending. That was the right half of an
earlier fix. The missing half — **answering a command with a fault did not cancel the command** — is
closed: `Registry.fault()` now takes the wire `code`, and cancels `pending_command` when
`domain/commands.py::FAULT_CODE_REFUSES` names it as the kind that code refuses (today, one entry:
`ARM_REQUIRES_PRESENCE` → `ARM`). The rule is general, not an `ARM` special case — the next fault code
that names a command extends the same dict. `messages.md` itself does not number `FAULT.code` at all, so
this correlation is only as reliable as that one firmware-only convention; an unrecognised code cancels
nothing, the conservative default.

The second gap — recorded here in these exact words, **"There is no way to cancel a pending command"**,
and no way to cancel one from the interface at all — is also closed: `POST
/api/traps/{node_id}/cancel`, unconditional, for a command the node never answers at all (not
confirmed, not refused). Survives a restart too: an operator's cancel now has its own place in the
rehydration race, so a restart cannot silently reinstate a command the operator already cancelled.

That sentence is restored verbatim 2026-09-27, and the reason is worth stating because it applies to
every heading in this file. Eight places in the station quote it as the record of *why* the cancel
route exists — `app.py`, `adapters/store.py`, `domain/traps.py`, `domain/events.py`, and four more in
the test suite —
and the phrase had been rewritten out of this document while they went on citing it. A citation that
no longer resolves reads as an invented rationale, and the natural response to one is to delete the
comment or rewrite the code it was guarding. Restyling a heading here is an edit to that graph.

The remote `Armar` affordance went with it, not patched: on the two-board bench, arming a trap meant a
person placing the cord over the mechanism, and no downlink could stand in for that — settled by the
hardware of the day. `POST /api/traps/{node_id}/arm` was removed in `029b80c`.

**Superseded 2026-09-26 — the affordance is back.** What changed is the premise, not the reasoning: the
bench became one ESP32 with the servo on GPIO26 (`[env:trap]`, `-DREADER_LOCAL_SERVO`), so the firmware
runs the arming sweep itself on an `ARM` downlink (`apps/reader/main.c`, `apply_local_trap_arm()` — the
`ARM_REQUIRES_PRESENCE` fault now lives in the `#else`, two-board branch only), and the route and the
button were restored (`2553d8e`, `941c6a1`). The *other* half of `029b80c` is why restoring it is safe
now and was not before: `034720b`, the fix this entry documents, makes a `FAULT` naming a refused
command cancel it — so an older two-board node that still answers `ARM` with `ARM_REQUIRES_PRESENCE`
has its pending command cancelled after one refusal instead of retried forever.

`messages.md`'s open question 3 is **already answered there — "remotely, on the client's decision",
2026-09-26** — and needs no further edit. This paragraph used to instruct the next reader to go write
the opposite into it; that instruction is deleted, because following it would have overwritten a
correct protocol answer with a false one. That is the `ARM.expires_epoch` shape exactly — a stale
document an engineer then argues from — and it is why the removal above is marked superseded rather
than simply rewritten: the two-board build refused `ARM` for the reason recorded here until it was
removed in December 2026.

`Registry.command_arm`/`OPERATOR_ARM` are therefore the live path, not the compatibility shim this
entry called them. The restored route writes an `OPERATOR_ARM` row itself and then calls `command_arm`,
which additionally records `Trap.armed_via_remote_command_at`. They still make sense of a pre-existing
row from a database older than `029b80c` (`adapters/store.py`'s rehydration), but that is no longer
their only reason to exist.

What the restore does **not** claim: pressing `Armar` sets a *pending command*, and can only ever
produce a *commanded* `armed`, never a verified one — the trap's own `HEARTBEAT` is what marks it armed,
and `wall_reached()` still compares the firmware's own commanded angle against a constant. So a remote
arm can report a confident `armed` for a trap nobody prepared. The page says so beside any remotely
armed trap (*nadie verificó que el mecanismo llegara al tope*), and "Nothing knows whether the arm
actually reached the wall", above, stays open exactly as written.

One thing this fix does **not** touch: `Registry.fault()` still discards `detail`, and a `code` that
does cancel a command is never stored anywhere a person can read — "The station discards the reason for
a fault", below, is unaffected, still open, still its own fix.

### ~~Raising the channel budget hangs the station~~ Fixed 2026-09-25

The default airtime budget used to be sized for LoRa — `LORA_CHANNEL_BUDGET_FRACTION /
LORA_LONG_FAST_AIRTIME_PER_FRAME_S` ≈ **0.027 frames/s**, the 1 % occupancy that protects a battery —
and that number was being applied to a USB cable, where airtime costs nothing. Raising it was the
obvious move, and `--channel-budget-frames-per-s 20` **hung the station**. Measured: the process stayed
alive, uvicorn reported startup, one `/health` succeeded, and then nothing responded and no event was
ingested again; back at the default it was immediately healthy. It bit exactly where it hurt — a
cable-connected station, or a faster radio, is precisely the case where you would raise it.

**The mechanism this entry used to name was never real, and that is worth recording.** It said the
token bucket is mutated under `registry_lock`, and that with tokens always available the scheduler loop
"stops waiting and spins" holding that lock. The loop never spun: `stop.wait(tick_s)` runs once per
tick, unconditionally and outside the lock, and did so before the fix exactly as it does now. Anyone
who had picked this entry up would have gone hunting a spin that does not exist. What was actually
wrong: `poll_node` and `attempt_time_sync` called `gateway.write_frame()` *inside* the same `with
registry_lock:` block that read `registry.traps()`, although neither touches `Registry` at all, and
`SerialGateway` opens the port with pyserial's `write_timeout=None` — so at a high budget the first
write onto a full TX buffer blocked *forever* while holding the lock, starving the HTTP handlers and
the gateway thread's own `ingest_frame`. A bench report's guess at a cause is not a cause; this one
survived in writing for two days.

The lesson survives the correction intact, and is the part to keep: **the budget decides what may be
*sent*, never how often the loop runs, and never how long it holds a lock other threads need.**

Fixed on both halves the same day. `23697d4`: `adapters/workers.py::run_scheduler_loop` now takes
`registry_lock` only for the one read the tick needs up front — the tuple of `node_id`s — and both sends
run outside it. Guarded by two tests in `tests/adapters/test_workers.py`,
`test_a_blocked_poll_send_does_not_monopolise_the_registry_lock` and
`test_a_blocked_time_sync_send_does_not_monopolise_the_registry_lock`, which assert the lock is still
*acquirable* from another thread while a write is deliberately blocked, rather than timing a duration
against a threshold. `b2350e0`: the default became the link actually deployed,
`DEFAULT_CHANNEL_BUDGET_FRAMES_PER_S = DEFAULT_CHANNEL_BUDGET_FRAMES_PER_S_SERIAL` ≈ **230.4 frames/s**,
which is the cable's own raw ceiling — `SERIAL_DUTY_CYCLE_FRACTION / SERIAL_AIRTIME_PER_FRAME_S`, i.e.
50 bytes × 10 bits at 115 200 baud ≈ 4.3 ms per frame, with no shared-channel allowance to divide.
`DEFAULT_CHANNEL_BUDGET_FRAMES_PER_S_LORA` ≈ 0.027 frames/s stays named and computed beside it on
purpose, so moving to LoRa is passing a value rather than re-deriving one. Note what that does to this
entry's own warning: `20` is now *below* the default, so the flag it warned an operator away from is a
throttle **down** on the deployed cable.

One thing this fix does **not** cover, deliberately: `send_due_commands` is still dispatched under
`registry_lock`, because unlike the other two it genuinely reads and writes `Trap.pending_command`,
shared with `Registry.heartbeat`. Splitting its read/send/commit needs `Command`'s frozen-dataclass
identity to guard against a concurrent heartbeat superseding `pending_command` mid-send, and is flagged
in that function's own docstring as a separate change. So "the token bucket is mutated under
`registry_lock`" stays literally true — for that one category, where a blocking write can still hold
the lock.

~~**Fix**: pace the loop on its own clock, not on token availability.~~ Struck, not deleted: the loop
was already paced on its own clock, so this prescription was never the work. It is left standing
because a plausible fix for a mechanism that does not exist is exactly the kind of thing that gets
re-proposed.

**What is not resolved, and was not measured**: the `TIME_SYNC` starvation recorded here — "a turn
roughly every two minutes, and it has not landed in several" — was the scarce-token arithmetic of the
LoRa default, and at 230.4 frames/s with `pacing.DEFAULT_CAPACITY` 3.0 tokens are never scarce. The
cause is gone; nobody has re-measured the effect. Whether the reader's RTC still reads honestly `unset`
is therefore an open question, not a fixed one — and if it does, the budget is no longer the place to
look: `attempt_time_sync` withholds the send entirely while `may_distribute_time(clock.trust())` is
false, which is exactly a station booted with no NTP.

### A node's own clock confidence never reaches the screen

The reader now has a real RTC and reports `clock_epoch` and `clock_source` honestly — `unset` when the
chip has never been set, rather than dressing up a year-2000 reading. The station decodes both fields
and stores them, and then **nothing ever reads them back**: `clock_source` appears exactly once in the
whole station, in `payloads.py`, where it is parsed.

So the page's amber "clock unconfirmed" banner is driven only by `/health`'s own `clock_trust` — the
*station's* NTP state. A node can have a perfect clock, or none at all, and the interface cannot tell
you which.

Found by checking, not assumed: the brief that ordered the RTC work claimed this banner would clear
on its own once the node's clock was good. It will not.

**Fix**: carry `clock_source` onto the `Trap` and show it, the same way `state_may_be_stale` already
marks a reading whose freshness is in doubt.

### The station discards the reason for a fault

The node sends `FAULT` (0x05) with a `code` and a `detail` string — "servo stalled", "pack too low".
`adapters/ingest.py` decodes both and passes only `code`: `Registry.fault(node_id, at, code)` uses it
for exactly one thing — cancelling a command the node named as refused
(`domain/commands.py::FAULT_CODE_REFUSES`, from the 2026-09-25 fix above) — and stores neither value on
the `Trap`. `detail` never leaves `ingest.py`: it survives inside the raw `event` row's `fields` JSON
and nowhere a person reads. The page renders `Trampa 1 · FAULT` with nothing else.

Note for whoever takes this: **the `code` parameter and its pass-through already exist.** Do not re-add
them. This entry used to describe the pre-fix signature, `Registry.fault(node_id, at)`, "takes no
reason" — and the named-refusal cancellation hangs off the very argument a reader would set about
adding, guarded by `tests/domain/test_traps.py`, `tests/test_app.py` and
`tests/adapters/test_command_sender.py`. The remaining work is narrower than the old wording: carry
both values somewhere a person can read them.

So the one message whose entire purpose is explaining what went wrong reaches the store complete and
stops one function short of the screen. Someone drives out to find out what a byte already said.

**Fix**: carry `code` and `detail` onto the `Trap` and render them beside the state.

---

## Operator-facing gaps

All four were the same defect: **the station shows what arrived, not what a person needs to read.** Two
landed 2026-09-26; the two still written plainly remain.

| Today | Should be |
|---|---|
| `Batería: 3920 mV` | a percentage, and only once a fuel gauge makes one honest |
| ~~`Últ. contacto: 2026-09-23T14:02:11-05:00`~~ **Built 2026-09-26** | `formatRelative` (`static/index.html`), with `nowEpoch` passed in by the caller so it stays pure. What remains is narrower: the capture banner still prints `capture.at` raw (`renderCaptureBanner`, fed by `Capture.at.isoformat()` in `domain/traps.py`) — the one place on the page an operator still reads an ISO string |
| ~~`armed` / `fired` / `idle` in English on a Spanish page~~ **Built 2026-09-26** | `STATE_ES` / `translateState` (`static/index.html`), applied to every state the operator reads; an unknown state falls back to its raw value rather than crashing |
| `Trampa 11` | a place: `Comedero quebrada alta` |

---

## Recorded, deliberately unscheduled

### A corrupt `station.db` bricks the boot

`Store.__init__` runs before the app exists, so a corrupt database raises out of `build_app` with no
`/health` to consult, and `Restart=always` loops every two seconds. A 300-trial single-bit-flip sweep
on a realistic store put this at **2.7 %** of flips, against **1.7 %** that the rehydration guard now
contains.

Descoped by decision: this is over-investment for a prototype that has not been deployed. It becomes
real the day a station lives on an SD card in the field, and `docs/requirements.md` already names SD
corruption as the system's top hardware risk.

### `pio test` reports PASSED on a stale binary

Not a defect in this project, but it changes how its tests must be run, and it caught three
different people — two agents and me — on 2026-09-26 alone.

PlatformIO's SCons cache sometimes reuses an existing `.pio/build/native` binary instead of
rebuilding after a source change. There is no error and no warning: the run prints a full,
green summary with an **out-of-date test count**. On that day it reported 219 when the true
count was 227, and later reported a failure at one build-flag value that a clean rebuild
showed passing twice in a row.

Two consequences worth holding on to:

- **A test count is evidence only if the build directory was removed first.** `rm -rf
  .pio/build/native && pio test -e native`. A count that changes when you delete the cache
  was never real.
- **A sudden drop in the reported total is the tell.** 250 falling to 235 is not fifteen tests
  disappearing; it is a partial or stale run. Treat any count that moves without a
  corresponding source change as the tool talking, not the code.

This project leans on its tests harder than most — every slice here is verified by them and by
mutation-testing them. A runner that can silently report green on yesterday's binary is the one
tool failure that could invalidate all of it at once.

### A transport mismatch is indistinguishable from a pairing failure

There are two ways a trap reaches the station, and the station has to be told which one:

- `[env:gateway]` is an **ESP-NOW ↔ USB-serial** bridge (`apps/gateway/main.c`'s own header states
  this, and it silences `ESP_LOGx` on UART0 because the framed protocol rides that same wire). It
  pairs with `feeder-station --transport serial --serial-device <the gateway's port>`.
- `[env:reader_wifi]` / `[env:reader27_wifi]` set `STATION_LINK_WIFI`, and the node dials the station
  itself. Those pair with `--transport network`, listening on TCP 8765.

**The second bullet is history as of 2026-09-27, and this entry is kept for the diagnosis, not the
choice.** Wi-Fi is out as the node uplink: the permanent architecture is trap → ESP-NOW → gateway
ESP32 → USB serial → station, the station's network transport was deleted (`e979a4d`), and `cli.py`
now answers `--transport network` with an explicit invalid-choice error rather than a socket. The
firmware's Wi-Fi builds are being removed to match. What survives is the failure *shape* below —
a station configured for a transport the flashed board does not speak, presenting as a radio fault —
because it will outlive these two particular builds.

Run a gateway build against `--transport network` and every symptom points at the radio: `/health`
reports `listening: true` with `nodes: []` and `unidentified_connections: 0`, the trap is absent from
the page, and the gateway's console is unreadable binary — because it is framed protocol, not a log.
On 2026-09-27 this cost most of an hour, spent reading `ensure_peer()` and `REDISCOVER_EVERY_MS` and
reflashing both boards, and it produced a claim to the operator that ESP-NOW discovery was fragile.
**It was not.** The reader had said `found gateway 08:D1:F9:27:97:18` on its first boot, every time.

The check that settles it in one line, before touching the radio: `/health`'s `link.transport`. If it
does not match the build that is flashed, nothing about the radio is in question yet. `frames_in`
climbing on the right transport is the positive confirmation.

**A third cause wears the same symptoms, and no runbook step anywhere covers it.** USB serial is now
the only uplink, so opening the serial device is the first thing a field install does — and the
shipped service may not be able to. `deploy/feeder-station.service` runs as `User=feeder-station` /
`Group=feeder-station` (the `--system` user `deploy.md` step 1 creates) with `ProtectSystem=strict`
and no `SupplementaryGroups=`; on Raspberry Pi OS `/dev/ttyUSB*` is `root:dialout`, mode 0660; and the
string `dialout` appears nowhere in the station repository. `deploy.md` step 5 says to add
`--serial-device /dev/serial/by-id/<the-real-one>` and stops there. A permission error then presents
exactly like the other two: `link.connected: false`, `/health` answering 200 and green-ish,
`workers.gateway.enabled` false — indistinguishable from a wrong `TRIGGER_LINK_CHANNEL`, an unflashed
gateway or a dead cable, and **worse than them**, because `link.transport` does match, so the one-line
check above clears the station and points the operator back at the radio. The runbook is silent on the
far end of the cable too: nothing in it says that end is a third ESP32 flashed `[env:gateway]` on the
same `TRIGGER_LINK_CHANNEL` as every trap. Both steps belong in
`feeder-field-station/docs/deploy.md`, which this document cannot edit for it; they are recorded here
so the hole does not quietly survive the change that made it matter.

Worth noting what this leaves open: `[env:trap]` — the single-board build, `READER_LOCAL_SERVO` — is
gateway-only, so it still needs a USB cable to reach the station. There is no environment combining
`READER_LOCAL_SERVO` with `STATION_LINK_WIFI`. The channel argument that justified the gateway
(`trigger_link.h`'s header comment: an associated STA drags its ESP-NOW channel to the AP's and can
strand the release board) does not apply to this build, because a local servo means there is no
release board to strand. So the cable is currently a consequence of a missing build environment, not
of a constraint.

**Decided the other way 2026-09-27, and that last sentence now reads as an invitation.** The paragraph
is kept because its reasoning holds, but Wi-Fi is out of the node uplink **by choice**, not for want of
a build flag: the gateway and its cable are the architecture, and the environment that would combine
`READER_LOCAL_SERVO` with `STATION_LINK_WIFI` is one nobody should add. What the paragraph still buys
is the knowledge that the *channel* argument never applied to this build — so if the cable ever has to
go, it goes by re-deciding the uplink, not by somebody noticing a missing `build_flags` line.

### ~~The reader's RX pin disagrees with the wiring document~~ Closed by `wiring.md` 2026-09-27

This entry read: *"`wiring.md` says the module's TXD lands on GPIO27. During bring-up the wire moved to
GPIO14 and the firmware follows it through a build flag. One of the two has to move."* The document
moved. `wiring.md`'s pinout row now reads **GPIO14**, and it carries a dated section of its own — "The
wire is on GPIO14" — for why: `-DREADER_RX_GPIO=14` is set by the live `[env:trap]` and by every other
flashed environment, and GPIO27 survives only as `apps/reader/main.c`'s compiled-in default, which the
unflagged `[env:reader]` falls through to.

Left standing, this entry was its own closing rule aimed at another document: it quoted `wiring.md`
saying GPIO27 after `wiring.md` had stopped saying it, and it asked for a disagreement to be resolved
that no longer existed. The cheap way to resolve the disagreement it described is to move the *wire*
back to the pin nothing flashed compiles for — a silent failure in both directions, since the module's
LED still blinks and the station still shows a healthy trap. Both ends agree now, and the history is
worth keeping only as the reason the pinout row names the build flag instead of a bare pin number.

### Proof gaps left open by the station's own verification

Recorded in `feeder-field-station/openspec/changes/field-station-p4/verify-report-*.md`. The code is
correct in each case; what is missing is a test that would notice if it stopped being.

---

## The rule these mostly come back to

Almost everything above is one defect wearing different clothes: **state that was true once,
presented as true now.** A default standing in for a fact the system does not have — `idle` for a
trap whose state was unreadable, `paired` for a peer that stopped answering, a capture reported
because a packet was sent rather than acknowledged.

The honest alternative always existed. For any fact on the screen, ask when it became true, and
whether anything would notice if it stopped.
