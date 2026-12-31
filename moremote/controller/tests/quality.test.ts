import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {dirname, resolve} from "node:path";
import {fileURLToPath} from "node:url";
import {
  pickStartPreset, describeHints, encodeWidth, fitEncodeWidth, hostMaxPreset, hostEncodeCeiling, presetEncodeCeiling, autoPresetLimit,
  PRESET_DATA_SAVER, PRESET_BALANCED, PRESET_SHARP, ladderTick, sampleDetailProbe, LADDER, WEAK_LINK,
} from "../src/lib/quality.ts";
import { QUALITY_PRESETS, AUTO_MAX_PRESET } from "../src/types.ts";

// The owner's local iPhone must be allowed to sharpen after actual video progress,
// and a healthy 50-60 ms relay must not be stuck at Data Saver merely for its RTT.
const phoneHints = { hardwareConcurrency: 6, displayWidthPx: 1179 };
const local = {good:0,bad:0,responsive:false};
for(let n=0;n<3;n++) assert.equal(sampleDetailProbe(local,6,20,0,true),false);
assert.equal(sampleDetailProbe(local,6,20,0,true),true);
assert.equal(autoPresetLimit(QUALITY_PRESETS,null,AUTO_MAX_PRESET,phoneHints,local.responsive),PRESET_BALANCED);
assert.equal(autoPresetLimit(QUALITY_PRESETS,null,AUTO_MAX_PRESET,phoneHints,local.responsive,true),PRESET_SHARP,
  'a zoomed/typing view on a responsive link can request readable detail');
assert.equal(autoPresetLimit(QUALITY_PRESETS,null,AUTO_MAX_PRESET,{...phoneHints,saveData:true},true,true),PRESET_DATA_SAVER);
assert.equal(autoPresetLimit(QUALITY_PRESETS,null,AUTO_MAX_PRESET,{...phoneHints,hardwareConcurrency:2},true,true),PRESET_DATA_SAVER);
assert.equal(sampleDetailProbe(local,45,20,0,true),true,'one interaction jitter sample cannot undo detail');
assert.equal(sampleDetailProbe(local,6,4100,0,true),false,'a stale pong retires the trial immediately');
const relay = {good:0,bad:0,responsive:false};
for(let n=0;n<20;n++) sampleDetailProbe(relay,55,100,0,true);
assert.equal(relay.responsive,true);
assert.equal(autoPresetLimit(QUALITY_PRESETS,null,AUTO_MAX_PRESET,phoneHints,relay.responsive),PRESET_BALANCED);
assert.equal(sampleDetailProbe(relay,110,100,0,true),true,'ordinary relay jitter retains the earned trial');
sampleDetailProbe(relay,160,100,0,true);
assert.equal(sampleDetailProbe(relay,160,100,0,true),false,'sustained congestion retires the trial');
const congested = {good:0,bad:0,responsive:false};
for(let n=0;n<20;n++) sampleDetailProbe(congested,180,100,0,true);
assert.equal(autoPresetLimit(QUALITY_PRESETS,null,AUTO_MAX_PRESET,phoneHints,congested.responsive,true),PRESET_DATA_SAVER);
const stalled = {good:0,bad:0,responsive:false};
for(let n=0;n<4;n++) sampleDetailProbe(stalled,5,20,0,true);
sampleDetailProbe(stalled,5,20,900,true);
assert.equal(sampleDetailProbe(stalled,5,20,1200,true),false,'low RTT with a stalled decoder cannot request more pixels');
const absent = {good:0,bad:0,responsive:false};
for(let n=0;n<20;n++) assert.equal(sampleDetailProbe(absent,5,20,0,false),false,'pongs without a picture prove no video headroom');

// ── A failed measurement must not become a request for full size ─────────────────────────
// Every distinct encode width costs the helper a full GStreamer teardown and rebuild, which the
// viewer sees as the screen cutting out. `shown === 0` means "cannot measure right now", and
// answering it with the ceiling made the request ping-pong. Measured on the live cloud server,
// one viewer, three minutes, from the agent's own log:
//
//   1100 -> 1920 -> 1690 -> 1920 -> 1616 -> 1194 -> 1788 -> 1920 -> 1440 -> 1920 -> 1378 -> 1920
//
// Every 1920 in that sequence is the unmeasurable branch, and the 12% dead band could not damp it
// because 1440 and 1920 are 33% apart.
assert.equal(encodeWidth(1440, 1920, 1440), 1440, "a good measurement is used as-is");
assert.equal(encodeWidth(0, 1920, 1440), 1440,
  "an unmeasurable moment must HOLD the last width, not jump to the ceiling");
assert.equal(encodeWidth(0, 1920, 0), 1920,
  "a viewer that has never measured still opens at the ceiling, not at a floor");

// A deliberate preset DROP must still take effect immediately, even while unmeasurable —
// otherwise a struggling link could not be relieved until the next successful layout.
assert.equal(encodeWidth(0, 1024, 1920), 1024,
  "the held width is still clamped to the current ceiling");

// The 720 floor survives: below it, text on a 1080p desktop is unreadable on any phone.
assert.equal(encodeWidth(320, 1920, 1440), 720, "the 720 floor still applies to a real measurement");
// ...but the floor is a floor, not a target: it must never raise a held width.
assert.equal(encodeWidth(2400, 1920, 1920), 1920, "a measurement above the ceiling is clamped");

// The opening rung, which the RTT ladder cannot supply because a ladder is a correction and
// not an opening move. Every case here is a real device shape, not an abstract branch.

// ── Data Saver is a decision, not a hint ──────────────────────────────────────────────────
// The user turned it on. Sending a sharper picture because bandwidth happens to be available
// spends their data against their stated wish, so it outranks every other signal.
assert.equal(
  pickStartPreset({ saveData: true, effectiveType: "4g", downlink: 50, deviceMemory: 8,
                    hardwareConcurrency: 8, displayWidthPx: 3000 }),
  PRESET_DATA_SAVER,
  "Data Saver must win over every fast-link signal");
assert.equal(autoPresetLimit(QUALITY_PRESETS, null, AUTO_MAX_PRESET,
  { saveData: true, effectiveType: "4g", downlink: 50 }), PRESET_DATA_SAVER,
  "the Auto ladder must not later undo the browser's Data Saver request");
assert.equal(autoPresetLimit(QUALITY_PRESETS, null, AUTO_MAX_PRESET,
  { effectiveType: "3g" }), PRESET_DATA_SAVER,
  "low RTT alone must not promote a throughput-limited link");
assert.equal(autoPresetLimit(QUALITY_PRESETS, null, AUTO_MAX_PRESET,
  { effectiveType: "4g", downlink: 20 }), AUTO_MAX_PRESET,
  "a capable link keeps the normal host-bounded Auto ceiling");

// ── A slow link opens light, so the ladder is not immediately dragging it back down ───────
for (const effectiveType of ["slow-2g", "2g", "3g"]) {
  assert.equal(
    pickStartPreset({ effectiveType, deviceMemory: 8, hardwareConcurrency: 8, displayWidthPx: 3000 }),
    PRESET_DATA_SAVER,
    `${effectiveType} must open at Data saver`);
}

// ── A weak device is a DECODE problem; bandwidth does not fix it ──────────────────────────
assert.equal(
  pickStartPreset({ effectiveType: "4g", downlink: 50, deviceMemory: 2, hardwareConcurrency: 8,
                    displayWidthPx: 3000 }),
  PRESET_DATA_SAVER,
  "2GB of RAM must open light however fast the link is");
assert.equal(
  pickStartPreset({ effectiveType: "4g", downlink: 50, deviceMemory: 8, hardwareConcurrency: 2,
                    displayWidthPx: 3000 }),
  PRESET_DATA_SAVER,
  "a two-core phone must open light however fast the link is");

// ── The fast case, which is the whole point: correct on the first frame ───────────────────
// Without this the same phone spends ~28s climbing (4 agreeing samples at 2s, then a 20s
// cooldown) while looking at a picture worse than it could have had immediately.
assert.equal(
  pickStartPreset({ effectiveType: "4g", downlink: 20, deviceMemory: 8, hardwareConcurrency: 8,
                    displayWidthPx: 2400 }),
  PRESET_SHARP,
  "a capable device on a fast link must OPEN at Sharp, not climb to it");

// ── A narrow display gains nothing from Sharp's 1920 but bytes and decode time ────────────
assert.equal(
  pickStartPreset({ effectiveType: "4g", downlink: 50, deviceMemory: 8, hardwareConcurrency: 8,
                    displayWidthPx: 1170 }),
  PRESET_BALANCED,
  "a phone that cannot show 1920 physical pixels must not be sent them");

// ── 4g with a weak estimate is not evidence of headroom ──────────────────────────────────
assert.equal(
  pickStartPreset({ effectiveType: "4g", downlink: 2, deviceMemory: 8, hardwareConcurrency: 8,
                    displayWidthPx: 3000 }),
  PRESET_BALANCED,
  "4g at 2 Mbit/s must not open at Sharp — effectiveType is a bucket, not a measurement");

// ── A browser that reports NOTHING AT ALL keeps the old, safe behaviour ──────────────────
// Silence with no display measurement either must not be read as fast or slow. This is the
// floor case, and it stays exactly as it was.
assert.equal(pickStartPreset({}), PRESET_BALANCED,
  "no signals at all must fall back to Balanced, exactly as before this existed");
assert.equal(pickStartPreset(), PRESET_BALANCED, "no argument at all must be safe too");

// ── A COMPUTER whose browser hides the link must still open sharp ────────────────────────
// Network Information is Chromium-only, so desktop Firefox and every Safari report no
// effectiveType. They used to fall through to Balanced — 1366px of a 1920px cloud desktop,
// upscaled again to fill a big monitor — and the RTT ladder could not reliably rescue them:
// it climbs only on four consecutive samples under 90ms, and a Tailscale DERP relay jitters
// 33..93ms by itself. That is the "الصورة مو واضحة" case, and it could last the whole session.
//
// The screen width is the evidence. A 1400px+ physical display on a 4-core machine is a
// desktop or a laptop, which is on wifi or ethernet.
assert.equal(
  pickStartPreset({ hardwareConcurrency: 8, displayWidthPx: 2560 }),
  PRESET_SHARP,
  "desktop Firefox on a 1440p monitor must open at Sharp, not climb for 30s or never");
assert.equal(
  pickStartPreset({ hardwareConcurrency: 10, displayWidthPx: 3840 }),
  PRESET_SHARP,
  "desktop Safari on a 4K monitor must open at Sharp");

// ...but the same silence on a PHONE-shaped device must not. iOS Safari reports no
// effectiveType either, and an iPhone 15 Pro is 393 CSS px x 3 = 1179 physical.
assert.equal(
  pickStartPreset({ hardwareConcurrency: 6, displayWidthPx: 1179 }),
  PRESET_BALANCED,
  "a phone whose browser hides the link must NOT be promoted on screen width alone");

// A weak machine stays out of it whatever its monitor says: this is a decode limit.
assert.equal(
  pickStartPreset({ hardwareConcurrency: 2, displayWidthPx: 2560 }),
  PRESET_DATA_SAVER,
  "a two-core machine on a big monitor is still a decode problem");

// Data Saver still outranks the new branch, exactly as it outranks the fast-link one.
assert.equal(
  pickStartPreset({ saveData: true, hardwareConcurrency: 8, displayWidthPx: 2560 }),
  PRESET_DATA_SAVER,
  "Data Saver must win over the wide-display promotion too");

// A 4g device that reports no downlink and no memory is still allowed to open Sharp: absent
// fields are unknown, not bad, and effectiveType 4g is the browser's own verdict on the link.
assert.equal(
  pickStartPreset({ effectiveType: "4g", displayWidthPx: 2400 }), PRESET_SHARP,
  "4g with unknown-but-not-bad device fields may open at Sharp");

// ── Never Ultra automatically ─────────────────────────────────────────────────────────────
// Ultra is 2560px and roughly 13 Mbit/s. AUTO_MAX_PRESET exists because RTT is not bandwidth;
// this function must respect the same rule, so no input may produce it.
for (const hints of [
  { effectiveType: "4g", downlink: 1000, deviceMemory: 8, hardwareConcurrency: 16, displayWidthPx: 5120 },
  { effectiveType: "4g", downlink: 100, deviceMemory: 8, hardwareConcurrency: 8, displayWidthPx: 3840 },
]) {
  assert.ok(pickStartPreset(hints) <= PRESET_SHARP,
    "nothing may open at Ultra automatically — that rung is a deliberate user choice");
}

// ── The About line must say something in every case, including total silence ──────────────
assert.match(describeHints({}), /not reported/,
  "a browser that reports nothing must still produce a readable line, not an empty one");
assert.match(describeHints({ saveData: true, effectiveType: "4g", downlink: 12,
                             deviceMemory: 8, hardwareConcurrency: 8 }),
  /Data Saver on.*4g.*12.*8 GB.*8 cores/,
  "the About line must name every signal that was actually available");

console.log("PASS: opening-quality choice (device + link aware)");

// The live RTT ladder has a second cap in RemoteScreen. A wide monitor used to bypass it and let
// RTT promote the stream to Ultra, even though RTT says nothing about the available bandwidth.
const here = dirname(fileURLToPath(import.meta.url));
const remote = readFileSync(resolve(here, "../src/ui/RemoteScreen.tsx"), "utf8");
assert.match(remote, /const autoMaxPreset = \(\) => autoPresetLimit\(QUALITY_PRESETS, hostEncodeRef\.current,\s*AUTO_MAX_PRESET, deviceHints, detailProbeRef\.current\.responsive,/,
  "the RTT ladder must stop at Sharp, the host cap and the browser's Data Saver policy");
assert.match(remote, /const limit = autoPresetLimit\(QUALITY_PRESETS, cap, AUTO_MAX_PRESET, deviceHints\);/,
  "a persisted manual preset must be capped when Auto reconnects on a slow link");
assert.equal(autoPresetLimit(QUALITY_PRESETS,null,AUTO_MAX_PRESET,
  {displayWidthPx:3840},true,true),PRESET_SHARP,
  "responsive video and a large/zoomed view must still stop at Sharp");

console.log("PASS: Auto quality cannot promote a wide display to Ultra from RTT");

// ── The HOST's own encode budget, which had no reader at all ──────────────────────────────
//
// moos-visual-tier publishes `budget.remote_encode` and documents it as "Mo PC Remote
// software-encode ceiling"; on the maintainer's 2-core Oracle A1 it reads "1280x720@30" while
// the agent log said `Video stream: 1920x1080`, because nothing consumed the value.
const PRESETS = QUALITY_PRESETS.map((p) => ({ width: p.width, fps: p.fps }));
const A1 = { maxWidth: 1280, maxHeight: 720, maxFps: 30 };
assert.equal(fitEncodeWidth(1280, A1, {w:960,h:1600}), 720, "upright 720×1200");
assert.equal(fitEncodeWidth(1280, A1, {w:1600,h:960}), 1200, "wide 1200×720");
assert.equal(fitEncodeWidth(1280, A1, {w:1080,h:1920}), 720, "upright 720×1280");
assert.equal(fitEncodeWidth(1280, A1, {w:1080,h:2400}), 576, "tall capture fits long edge");
assert.equal(encodeWidth(1200, 576, 720), 576, "text floor cannot override fitted height");
assert.equal(fitEncodeWidth(1280, A1, {w:1920,h:1080}), 1280);
assert.equal(fitEncodeWidth(1280, A1, {w:0,h:0}), 1280);
assert.equal(fitEncodeWidth(1920, null, {w:960,h:1600}), 1920, "manual remains available");
assert.equal(fitEncodeWidth(854, A1, {w:1920,h:1080}), 854, "weak link stays bounded");


// The rung: frame rate only, because fps belongs to the preset and width does not.
assert.equal(hostMaxPreset(PRESETS, null, AUTO_MAX_PRESET), AUTO_MAX_PRESET,
  "a host with no published opinion must not change the automatic ceiling");
assert.equal(hostMaxPreset(PRESETS, undefined, AUTO_MAX_PRESET), AUTO_MAX_PRESET,
  "an older agent that sends no `encode` must behave exactly as before");
assert.equal(hostMaxPreset(PRESETS, A1, AUTO_MAX_PRESET), PRESET_SHARP,
  "a 30fps host still reaches Sharp — its 1280 limit is spent on pixels, not on the rung");
assert.equal(hostMaxPreset(PRESETS, {maxWidth: 2560, maxHeight: 1440, maxFps: 60}, AUTO_MAX_PRESET),
  AUTO_MAX_PRESET, "a capable host must never lift Auto above Sharp — that is still manual");
assert.equal(hostMaxPreset(PRESETS, {maxWidth: 1920, maxHeight: 1080, maxFps: 15}, AUTO_MAX_PRESET),
  PRESET_DATA_SAVER,
  "15fps cannot serve a 30fps preset at any width, so the rung is what has to give");
assert.equal(hostMaxPreset(PRESETS, {maxWidth: 0, maxHeight: 0, maxFps: 0}, AUTO_MAX_PRESET),
  AUTO_MAX_PRESET, "a malformed ceiling is no opinion, not a ceiling of zero");

// The pixels: clamped, never rounded down to a smaller preset. Demoting Sharp (1920px, q80) to
// Data saver (1024px, q52) to fit 1280 would send a picture WORSE than the host's own limit.
assert.equal(hostEncodeCeiling(1920, A1), 1280, "Auto must ask for no more pixels than the host has");
assert.equal(hostEncodeCeiling(1024, A1), 1024, "a request already under the ceiling is untouched");
assert.equal(hostEncodeCeiling(2560, null), 2560, "no published opinion leaves the request alone");
assert.equal(hostEncodeCeiling(2560, A1), 1280, "the 100%/zoom escape is still bounded while Auto is on");
assert.equal(presetEncodeCeiling(1024, A1, false), 1024,
  "manual Data Saver remains 1024px even when the layout is zoomed or 100%");
assert.equal(presetEncodeCeiling(1024, A1, true), 1024,
  "Auto Data Saver keeps its bandwidth limit");
assert.equal(presetEncodeCeiling(1920, A1, true), 1280,
  "Auto also respects the host encode budget");
assert.equal(presetEncodeCeiling(2560, A1, false), 2560,
  "manual Ultra retains its explicit width");
assert.equal(autoPresetLimit(QUALITY_PRESETS, null, AUTO_MAX_PRESET,
  { displayWidthPx: 1170, effectiveType: "4g", downlink: 20 }), PRESET_BALANCED,
  "a fast RTT or coarse 4g hint must not promote a phone to 1080p automatically");
assert.equal(autoPresetLimit(QUALITY_PRESETS, null, AUTO_MAX_PRESET,
  { displayWidthPx: 1179 }), PRESET_DATA_SAVER,
  "Safari's silent link class must keep a phone on Data saver rather than trusting DERP RTT");
assert.equal(autoPresetLimit(QUALITY_PRESETS, null, AUTO_MAX_PRESET,
  { displayWidthPx: 2560, effectiveType: "4g", downlink: 20 }), PRESET_SHARP,
  "a wide viewer can still use Sharp automatically");
assert.ok(encodeWidth(1600, hostEncodeCeiling(1920, A1), 0) <= 1280,
  "the clamp must survive the measured-width path, which is what actually reaches the wire");

// The chosen preset always bounds bandwidth. Only Auto also obeys the host ceiling.
const remoteAuto = remote.replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");
assert.match(remoteAuto, /presetEncodeCeiling\(p\.width, hostEncodeRef\.current, autoRef\.current\)/,
  "the preset bandwidth limit must be wired into RemoteScreen");
assert.match(remoteAuto, /choosePreset: \(i: number\) => \{ setAuto\(false\); selectPreset\(i\); \}/,
  "choosing a preset by hand must leave the automatic ceiling behind");
const settingsSheet = readFileSync(new URL("../src/ui/remote/SettingsSheet.tsx", import.meta.url), "utf8");
assert.match(settingsSheet, /onClick=\{\(\) => m\.choosePreset\(i\)\}/,
  "every preset card must go through the manual-choice path");

console.log("PASS: the host's published encode budget bounds Auto and nothing else");

// ── A weak link must leave the picture somewhere to go, and must not be read as healthy ──────────
// Before this, Data saver (~1.1 Mbit/s at 1024px/30) was the floor: on a link with less, the ladder
// had nowhere left to go and the session froze and reconnected in a loop.
{
  const st = { up: 0, down: 0, last: 0 };
  let t = 100_000;
  const tick = (rtt: number, idx: number, weak: boolean, pongAge = 100) =>
    ladderTick(st, rtt, pongAge, (t += LADDER.SAMPLE_MS), idx, PRESET_SHARP, weak);

  // The existing counters are unchanged: Sharp backs off after two bad samples.
  assert.equal(tick(500, PRESET_SHARP, false), null, "one bad sample is jitter");
  assert.equal(tick(500, PRESET_SHARP, false), "down", "two agreeing bad samples step Sharp down");
  // At Data saver, four more agreeing samples take the weak-link rung instead of stopping.
  for (let i = 0; i < 3; i++) assert.equal(tick(500, PRESET_DATA_SAVER, false), null);
  t += LADDER.COOLDOWN_DOWN;
  assert.equal(tick(500, PRESET_DATA_SAVER, false), "weak",
    "a congested Data saver must go below itself, not stay where the link cannot carry it");
  assert.equal(tick(500, PRESET_DATA_SAVER, true), null, "there is nothing below the weak rung");

  // Recovery uses the same slow, agreeing climb as any step up.
  t += LADDER.COOLDOWN_UP;
  for (let i = 0; i < 3; i++) assert.equal(tick(40, PRESET_DATA_SAVER, true), null);
  assert.equal(tick(40, PRESET_DATA_SAVER, true), "recover", "a healthy link leaves the weak rung");
}
{
  // A collapsing link acts on ONE sample, and a pong four seconds overdue counts as a slow one.
  const st = { up: 0, down: 0, last: 0 };
  assert.equal(ladderTick(st, 2000, 100, 50_000, PRESET_SHARP, PRESET_SHARP, false), "down",
    "a 2-second round trip cannot wait eight seconds of agreement");
  assert.equal(ladderTick(st, 2000, 100, 50_500, PRESET_BALANCED, PRESET_SHARP, false), null,
    "the severe path still has a cooldown");
  const stale = { up: 0, down: 0, last: 0 };
  assert.equal(ladderTick(stale, 30, 5000, 60_000, PRESET_BALANCED, PRESET_SHARP, false), "down",
    "a stale 30 ms sample must not read as healthy while the reply is stuck behind the backlog");
  assert.equal(ladderTick({ up: 0, down: 0, last: 0 }, 0, 0, 60_000, PRESET_SHARP, PRESET_SHARP, false), null,
    "no measurement is never a reason to move");
}
// The rung itself: about 0.4 Mbit/s, legible, and never a manual choice.
assert.equal(WEAK_LINK.fps, 15);
assert.ok(WEAK_LINK.width >= 720, "the weak rung keeps the 720 px legibility floor");
assert.ok(!QUALITY_PRESETS.some(p => p.width === WEAK_LINK.width && p.fps === WEAK_LINK.fps),
  "the weak rung is not a preset anyone has to pick");
assert.match(remoteAuto, /const lean = autoRef\.current && weakRef\.current;/,
  "only the automatic ladder may put the stream on the weak rung");
console.log("PASS: the ladder reaches a weak-link rung, acts on collapse at once, and reads an overdue pong as slow");

// ---- the cost readout and the frame-rate choice ----
{
  const { estimateMbps, effectiveFps, WEAK_LINK: weak } = await import("../src/lib/quality.ts");
  // The helper's own numbers: Data saver is ~1.1 Mbit/s (MOOS_REMOTE_ARCHITECTURE.md), the
  // weak-link rung sits on the 15 fps floor of 0.4, and Ultra is held at the 12 Mbit/s ceiling.
  assert.equal(estimateMbps(52, 1024, 30), 1.1);
  assert.equal(estimateMbps(weak.quality, weak.width, weak.fps), 0.4);
  assert.equal(estimateMbps(85, 2560, 60), 12);
  assert.ok(estimateMbps(68, 1366, 30) > estimateMbps(52, 1024, 30));
  assert.ok(estimateMbps(80, 1920, 60) > estimateMbps(80, 1920, 30), "60 fps costs more than 30");
  // An explicit rate replaces the preset's; the weak-link rung keeps its own 15 fps.
  assert.equal(effectiveFps(30, 0, false), 30);
  assert.equal(effectiveFps(30, 60, false), 60);
  assert.equal(effectiveFps(60, 30, false), 30);
  assert.equal(effectiveFps(15, 60, true), 15);
  assert.equal(effectiveFps(30, 45, false), 30, "an unknown stored value falls back to the preset");
  console.log("PASS: stream cost readout mirrors the helper budget; frame-rate choice is bounded");
}
