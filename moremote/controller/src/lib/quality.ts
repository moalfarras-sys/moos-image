/**
 * Choosing the FIRST picture, from what the device already knows about itself.
 *
 * The stream used to open at Balanced on every device, always. The RTT ladder then corrected
 * it — but a ladder is a correction, not an opening move, and its timings are deliberately
 * slow in the direction of "more": four agreeing samples at 2s each, then a 20s cooldown per
 * step. So a phone on a fast link spent roughly half a minute looking at a picture worse than
 * it could have had from the first frame, and a phone on a metered 3G plan spent the first
 * seconds pushing bytes it could not afford before latency told the ladder to back off.
 *
 * Neither of those needed guessing. The platform hands us the answer: Network Information
 * tells us the class of link and whether the user asked for Data Saver, and deviceMemory /
 * hardwareConcurrency say whether this phone can decode a big picture at all. Reading them is
 * the difference between "it adapts eventually" and "it opens correct".
 *
 * WHAT THIS IS NOT: a bandwidth measurement. `downlink` is the browser's own rough estimate
 * and effectiveType is a bucket, so both are treated as evidence for a STARTING RUNG, never as
 * a licence to skip the ladder. The ladder still owns every step after the first, and it can
 * take the picture straight back down within ~4s if this opening guess was optimistic.
 */

export interface DeviceHints {
  /** navigator.connection.saveData — an explicit user request, not a hint. */
  saveData?: boolean;
  /** navigator.connection.effectiveType — "slow-2g" | "2g" | "3g" | "4g". */
  effectiveType?: string;
  /** navigator.connection.downlink, in Mbit/s (browser estimate, coarse). */
  downlink?: number;
  /** navigator.deviceMemory, in GB (Chrome caps this at 8). */
  deviceMemory?: number;
  /** navigator.hardwareConcurrency — logical cores. */
  hardwareConcurrency?: number;
  /** The widest picture this display can actually show, in physical pixels. */
  displayWidthPx?: number;
}

/** Indices into QUALITY_PRESETS: 0 Data saver, 1 Balanced, 2 Sharp, 3 Ultra. */
export const PRESET_DATA_SAVER = 0;
export const PRESET_BALANCED = 1;
export const PRESET_SHARP = 2;

/**
 * The rung to open on. Never returns Ultra: that is 2560px and ~13 Mbit/s, a decision the user
 * makes by hand (see AUTO_MAX_PRESET). Automatic behaviour tops out at Sharp.
 */
export function pickStartPreset(hints: DeviceHints = {}): number {
  const {
    saveData,
    effectiveType,
    downlink,
    deviceMemory,
    hardwareConcurrency,
    displayWidthPx,
  } = hints;

  // 1. Data Saver is a setting the user turned on, not a signal to weigh against others.
  //    Overriding it to send a sharper picture would be spending their data against their
  //    stated wish, which no amount of available bandwidth justifies.
  if (saveData === true) return PRESET_DATA_SAVER;

  // 2. A link the browser classes below 4g cannot hold Balanced's 1366px without the ladder
  //    immediately pulling it down, and that round trip is visible as a stutter on open.
  if (effectiveType === "slow-2g" || effectiveType === "2g" || effectiveType === "3g") {
    return PRESET_DATA_SAVER;
  }

  // 3. A weak device is a decode problem, not a network one, and no amount of bandwidth fixes
  //    it. Chrome reports deviceMemory in coarse steps and caps it at 8; <= 2GB together with
  //    few cores is the shape of a phone that will drop frames decoding 1080p H.264.
  const weakDevice =
    (typeof deviceMemory === "number" && deviceMemory <= 2) ||
    (typeof hardwareConcurrency === "number" && hardwareConcurrency <= 2);
  if (weakDevice) return PRESET_DATA_SAVER;

  // 4. A display that cannot show the pixels should not be sent them. Sharp is 1920 wide; a
  //    phone with less than ~1400 physical pixels across gains nothing from it but bytes and
  //    a longer decode.
  const narrowDisplay = typeof displayWidthPx === "number" && displayWidthPx > 0 &&
    displayWidthPx < 1400;

  // 5. Everything says fast: a 4g-class link with real headroom, a device that can decode, and
  //    a display wide enough to show it. Open at Sharp instead of climbing to it over ~28s.
  const capableDevice =
    (deviceMemory === undefined || deviceMemory >= 4) &&
    (hardwareConcurrency === undefined || hardwareConcurrency >= 4);
  const fastLink = effectiveType === "4g" && (downlink === undefined || downlink >= 5);
  if (fastLink && capableDevice && !narrowDisplay) return PRESET_SHARP;

  // 6. A browser that reports NO link class at all. Network Information is Chromium-only, so
  //    this is every desktop Firefox and every Safari — and it used to fall straight through to
  //    Balanced. On a phone that is right. On a computer it is a picture that is permanently
  //    soft, for two compounding reasons:
  //
  //      * Balanced is 1366px. The MoOS Cloud desktop being streamed is 1920 wide and the
  //        monitor showing it is usually wider still, so the viewer watches a 1366px source
  //        downscaled from 1920 and then upscaled again to fill the window. Detail is thrown
  //        away before the encoder ever sees it, and no bitrate puts it back.
  //
  //      * It does not correct itself. The ladder climbs only after four agreeing samples
  //        under 90ms at 2s each plus a 20s cooldown — and a Tailscale DERP relay jitters
  //        33..93ms on its own (the ladder's own comment says so). On the exact link this
  //        product is built for, `lat < 90` may never hold four times running, so the session
  //        can sit at 1366 for its whole life.
  //
  //    A wide display on a capable device is not a bandwidth guess: it is the SHAPE of a
  //    desktop or laptop, and those are on wifi or ethernet, not a metered cellular plan. The
  //    asymmetry settles it — being wrong here costs ~4s of a too-sharp picture, because
  //    dropping needs only two agreeing samples and a 6s cooldown; being wrong the old way
  //    cost ~30 seconds, or the entire session.
  //
  //    displayWidthPx is the physical width of the SCREEN (screen.width x devicePixelRatio),
  //    so a phone stays out of this: an iPhone reports ~1179 and lands on Balanced as before.
  const wideDisplay = typeof displayWidthPx === "number" && displayWidthPx >= 1400;
  if (effectiveType === undefined && capableDevice && wideDisplay) return PRESET_SHARP;

  // 7. Anything else keeps the old behaviour. Balanced is the safe opening move and the ladder
  //    takes it from there.
  return PRESET_BALANCED;
}

/**
 * The encode width to ask the helper for, given what we can measure RIGHT NOW.
 *
 * WHY A FAILED MEASUREMENT MUST NOT BECOME A REQUEST
 *
 * `shown` is 0 whenever the picture cannot be measured — no canvas, no layout, a hidden tab, a
 * frame between teardown and rebuild. The old rule was "0 means fall back to the preset ceiling",
 * which sounds harmless and is not: it makes a MEASUREMENT FAILURE indistinguishable from a
 * deliberate request for full size, and every distinct width costs the helper a complete GStreamer
 * teardown and rebuild (~200ms of no picture, then a fresh IDR).
 *
 * Measured on the MoOS Cloud server, one viewer, three minutes, from the agent's own log:
 *
 *     1100 -> 1920 -> 1690 -> 1920 -> 1616 -> 1194 -> 1788 -> 1920 -> 1440 -> 1920
 *     -> 1378 -> 1920 -> 1904 -> 1920 -> 1436 -> 1100 -> 1704 -> 1920 ...
 *
 * Every jump back to exactly 1920 is this branch firing, and every arrow is a rebuild the person
 * watching sees as the screen cutting out. The 12% dead band cannot damp it, because 1440 and 1920
 * are 33% apart — the guard is doing its job on a request that should never have been made.
 *
 * It also explains why the room never held H.264. Each rebuild emits a new SPS, so the client's
 * decoder is torn down and rebuilt on every one; a decode error anywhere in that churn votes the
 * whole room down to JPEG, which is what the log shows on EVERY session: h264 at connect, jpeg
 * 1-23 seconds later, without exception.
 *
 * So: when we cannot measure, do not change the request. Keep the last width we asked for, still
 * clamped to the current ceiling so a deliberate preset DROP is honoured immediately. Only a
 * viewer that has never once measured falls back to the ceiling, which is the original intent —
 * the first seconds must not be a deliberately small picture.
 */
export function encodeWidth(shown: number, ceiling: number, lastPushed: number): number {
  if (shown > 0) return Math.min(ceiling, Math.max(720, shown));
  return lastPushed > 0 ? Math.min(ceiling, lastPushed) : ceiling;
}

/** Read what this browser will tell us. Every field is optional by design. */
export function readDeviceHints(displayWidthPx?: number): DeviceHints {
  const nav = navigator as Navigator & {
    connection?: { saveData?: boolean; effectiveType?: string; downlink?: number };
    deviceMemory?: number;
  };
  const conn = nav.connection;
  return {
    saveData: conn?.saveData,
    effectiveType: conn?.effectiveType,
    downlink: conn?.downlink,
    deviceMemory: nav.deviceMemory,
    hardwareConcurrency: nav.hardwareConcurrency,
    displayWidthPx,
  };
}

/** A short human description of why the opening rung was chosen — shown in Settings ▸ About. */
export function describeHints(h: DeviceHints): string {
  const bits: string[] = [];
  if (h.saveData) bits.push("Data Saver on");
  if (h.effectiveType) bits.push(h.effectiveType);
  if (typeof h.downlink === "number") bits.push(`~${h.downlink} Mbit/s`);
  if (typeof h.deviceMemory === "number") bits.push(`${h.deviceMemory} GB`);
  if (typeof h.hardwareConcurrency === "number") bits.push(`${h.hardwareConcurrency} cores`);
  return bits.length ? bits.join(" · ") : "not reported by this browser";
}

/** What the host said it can encode, as `hello.encode` delivers it. */
export interface HostEncode { maxWidth: number; maxHeight: number; maxFps: number; }

function usable(host: HostEncode | null | undefined): HostEncode | null {
  return host && host.maxWidth > 0 && host.maxFps > 0 ? host : null;
}

/**
 * The highest preset the automatic ladder may climb to, given what the HOST said it can encode.
 *
 * pickStartPreset asks what the phone can decode and what the link can carry. Neither question
 * reaches the other end of the wire, and on a cloud desktop the other end is the constraint: a
 * 2-core Oracle A1 with a virtual display encodes H.264 in software, and MoOS's own probe
 * (`moos-visual-tier` -> `budget.remote_encode`) says so in as many words — "1280x720@30". The
 * stream ran at 1920x1080 anyway, because that value had no reader, and the cost was not
 * abstract: the portal helper sat at ~15% of one core of two, continuously, encoding pixels the
 * machine could not spare while the person was trying to use the desktop those cores belong to.
 *
 * This caps by FRAME RATE only, and the pixels are handled by hostEncodeCeiling below. The two
 * are deliberately separate. A preset is a bundle of {width, fps, JPEG quality}, so demoting a
 * whole rung to fit a width throws away the quality and the frame rate as well: the A1's 1280
 * ceiling would drop Sharp (1920px, q80) all the way to Data saver (1024px, q52) — a picture
 * WORSE than the host's own limit, for no reason. Clamping the requested width instead keeps
 * Sharp's quality at exactly the number of pixels the box said it can make.
 *
 * Frame rate cannot be clamped the same way because it belongs to the rung: Ultra is 60fps, and a
 * host that says 30 cannot serve it at any width.
 */
export function hostMaxPreset(
  presets: readonly { width: number; fps: number }[],
  host: HostEncode | null | undefined,
  fallback: number,
): number {
  const cap = usable(host);
  if (!cap) return fallback;
  let best = -1;
  for (let i = 0; i < presets.length; i++) if (presets[i].fps <= cap.maxFps) best = i;
  if (best < 0) best = 0;   // a ceiling below every preset still gets the smallest real one
  return Math.min(fallback, best);
}

/** The automatic ladder must keep respecting an explicit Data Saver request or a slow link.
 * RTT can look excellent on a congested/mobile connection while available throughput is poor;
 * only a manual preset selection may overrule those browser signals.
 */
export function autoPresetLimit(
  presets: readonly { width: number; fps: number }[],
  host: HostEncode | null | undefined,
  fallback: number,
  hints: DeviceHints,
  responsiveVideo = false,
  needsDetail = false,
): number {
  if (hints.saveData || hints.effectiveType === "slow-2g" ||
      hints.effectiveType === "2g" || hints.effectiveType === "3g") return PRESET_DATA_SAVER;
  if ((hints.deviceMemory !== undefined && hints.deviceMemory <= 2) ||
      (hints.hardwareConcurrency !== undefined && hints.hardwareConcurrency <= 2))
    return PRESET_DATA_SAVER;
  // Safari starts conservatively, then permits a bounded detail trial after
  // fresh pongs AND successful picture decoding. A healthy 50-60 ms relay
  // can earn readable detail too. Congestion still steps down on the same ladder.
  if (hints.displayWidthPx && hints.displayWidthPx < 1400 && !hints.effectiveType && !responsiveVideo)
    return PRESET_DATA_SAVER;
  // A reported link class still does not make 1080p useful on a phone's short edge.
  if (hints.displayWidthPx && hints.displayWidthPx < 1400 && !(responsiveVideo && needsDetail))
    return Math.min(PRESET_BALANCED, hostMaxPreset(presets, host, fallback));
  return hostMaxPreset(presets, host, fallback);
}

export interface DetailProbeState { good: number; bad: number; responsive: boolean; }

/** Permit one-step detail trials, with hysteresis; this is not a bandwidth estimate. */
export function sampleDetailProbe(state: DetailProbeState, rtt: number, pongAge: number,
                                  decodeLag: number, hasPicture: boolean): boolean {
  const fresh = rtt > 0 && pongAge < 3500 && hasPicture;
  if (fresh && rtt <= 90 && decodeLag < 350) {
    state.good++; state.bad = 0;
    if (state.good >= 4) state.responsive = true;
  } else if (!fresh || rtt > 150 || decodeLag > 800) {
    state.good = 0; state.bad++;
    if (state.bad >= 2 || pongAge >= LADDER.PONG_STALE_MS || rtt >= LADDER.SEVERE_MS)
      state.responsive = false;
  } else { state.good = 0; state.bad = 0; }
  return state.responsive;
}

/**
 * The widest picture to ask this host for, in encoder pixels.
 *
 * Applied to the AUTOMATIC choice only. A viewer who picks Sharp or Ultra by hand has made a
 * decision about their own link and their own eyes, and a preset button that silently refused to
 * change anything would be a dead control.
 */
export function hostEncodeCeiling(ceiling: number, host: HostEncode | null | undefined): number {
  const cap = usable(host);
  return cap ? Math.min(ceiling, cap.maxWidth) : ceiling;
}

/** Fit the source axes, independent of how the viewer rotates the canvas.
 * hello supplies an initial aspect. Decoded pixels take over on monitor changes.
 * The protocol carries width only and the portal produces even dimensions.
 */
export function fitEncodeWidth(ceiling: number, host: HostEncode | null,
                                source: { w: number; h: number }): number {
  const cap = usable(host);
  if (!cap || !Number.isFinite(cap.maxHeight) || cap.maxHeight <= 0 ||
      !(source.w > 0 && source.h > 0)) return ceiling;
  const portrait = source.h > source.w;
  const short = Math.min(cap.maxWidth, cap.maxHeight);
  const long = Math.max(cap.maxWidth, cap.maxHeight);
  const fit = Math.min(portrait ? short : long,
    (portrait ? long : short) * source.w / source.h);
  // Below 480 the Linux encoder itself clamps the request to 480.
  return Math.min(ceiling, Math.max(480, 2 * Math.floor(fit / 2)));
}

/** A quality preset remains a bandwidth limit at 100% layout or while zoomed. */
export function presetEncodeCeiling(presetWidth: number, host: HostEncode | null | undefined,
                                    auto: boolean): number {
  const ceiling = Math.min(presetWidth, 2560);
  return auto ? hostEncodeCeiling(ceiling, host) : ceiling;
}

/**
 * The rung below Data saver, reachable only by the automatic ladder.
 *
 * Data saver is 1024 px at 30 fps, about 1.1 Mbit/s. A phone on a weak cell, a crowded hotel
 * Wi-Fi or a Tailscale relay can have less than that, and until now the ladder had nowhere left
 * to go: the queue kept overflowing, the picture kept freezing on keyframe waits, and the socket
 * was eventually closed into a reconnect that met the same link again. Here the picture gives
 * way to control: half the frame rate, a smaller frame and a lower quality, about 0.4 Mbit/s
 * (the helper's bitrate floor scales with frame rate for exactly this), which keeps the pointer
 * and the keyboard responsive. 854 px is still above the 720 px floor that keeps desktop text
 * legible. It is never a manual preset: nobody should have to choose it, and nobody is left in
 * it once the link recovers.
 */
export const WEAK_LINK = { quality: 40, fps: 15, width: 854 } as const;

/** What one tick of the automatic ladder decided. */
export type LadderMove = "down" | "up" | "weak" | "recover" | null;

export interface LadderState { up: number; down: number; last: number; }

/**
 * The automatic ladder's thresholds. The first seven are the ones RemoteScreen has used since the
 * oscillation fix (see the long comment there); the last three are the weak-link additions.
 */
export const LADDER = {
  SAMPLE_MS: 2000,
  AGREE_UP: 4,          // ~8 s of consistently good latency before asking for more
  AGREE_DOWN: 2,        // ~4 s of bad latency backs off from Sharp or Ultra
  AGREE_DATA_SAVER: 4,  // ~8 s more before Data saver, and again before the weak-link rung
  COOLDOWN_UP: 20000,
  COOLDOWN_DOWN: 6000,
  HIGH_MS: 400,
  LOW_MS: 90,
  /** A round trip this long is not jitter: the link is collapsing, act on one sample. */
  SEVERE_MS: 1500,
  COOLDOWN_SEVERE: 3000,
  /** A pong this overdue is itself the measurement: the reply is stuck behind the backlog. */
  PONG_STALE_MS: 4000,
} as const;

/**
 * One tick of the automatic ladder. Pure apart from `st`, which it updates when it moves.
 *
 * `rtt` is the latest ping round trip and `pongAge` how long ago it arrived. The ping goes out
 * every two seconds and its pong queues behind the video on the same socket, so a pong that has
 * not come back for four seconds says the link is backed up — a stale low RTT used to keep
 * reading "healthy" through exactly that. Two faster paths sit in front of the existing counters:
 * a severe round trip steps down on one sample (a collapsing link cannot wait eight seconds), and
 * past Data saver the ladder takes the weak-link rung instead of stopping. Recovery from that rung
 * uses the same slow, agreeing climb as every other step up.
 */
export function ladderTick(st: LadderState, rtt: number, pongAge: number, now: number,
                           idx: number, cap: number, weak: boolean): LadderMove {
  const lat = pongAge > LADDER.PONG_STALE_MS ? Math.max(rtt, pongAge) : rtt;
  if (!lat) return null;                         // no measurement yet — never act on a zero
  const since = now - st.last;
  const moved = (move: LadderMove): LadderMove => {
    st.last = now; st.up = 0; st.down = 0;
    return move;
  };
  const stepDown = (): LadderMove => idx > 0 ? moved("down") : !weak ? moved("weak") : null;

  if (lat > LADDER.SEVERE_MS && since > LADDER.COOLDOWN_SEVERE) {
    const move = stepDown();
    if (move) return move;
  }
  if (lat > LADDER.HIGH_MS) { st.down++; st.up = 0; }
  else if (lat < LADDER.LOW_MS) { st.up++; st.down = 0; }
  else { st.up = 0; st.down = 0; }               // inside the dead band: forget, do not drift

  const downNeeded = idx <= 1 ? LADDER.AGREE_DATA_SAVER : LADDER.AGREE_DOWN;
  if (st.down >= downNeeded && since > LADDER.COOLDOWN_DOWN) return stepDown();
  if (st.up >= LADDER.AGREE_UP && since > LADDER.COOLDOWN_UP) {
    if (weak) return moved("recover");
    if (idx < cap) return moved("up");
  }
  return null;
}

/**
 * The most a stream can cost, in Mbit/s — the number to weigh before choosing a picture on
 * mobile data or a Tailscale relay.
 *
 * This is the HELPER's own budget (`h264_bitrate_bps` in mo-remote-portal.py), not a guess: bits
 * per pixel per frame rise from 0.03 at quality 10 to 0.10 at 95, multiplied by the encoded size
 * and frame rate, with a per-frame floor of 800 kbit/s at 30 fps and a 12 Mbit/s ceiling. It is
 * an UPPER bound. Capture is damage-driven, so a still desktop sends almost nothing and typing
 * sends a fraction of this; only full-screen motion reaches it. The height assumes a 16:9 desktop.
 */
export function estimateMbps(quality: number, width: number, fps: number): number {
  const q = Math.max(10, Math.min(95, quality));
  const bpp = 0.03 + (q - 10) / 85 * 0.07;
  const height = Math.round(width * 9 / 16);
  const floor = 800_000 * Math.min(fps, 30) / 30;
  const bps = Math.max(floor, Math.min(12_000_000, bpp * width * height * fps));
  return Math.round(bps / 100_000) / 10;
}

/**
 * Frame-rate choices the owner can make on top of a resolution. 0 keeps the preset's own rate.
 *
 * A separate choice because resolution and smoothness are separate needs: reading a document
 * wants pixels, watching a video or moving windows wants frames. The weak-link rung still wins
 * while Auto is relieving a collapsing link, because there the question is whether the pointer
 * answers at all.
 */
export const FPS_CHOICES = [0, 30, 60] as const;
export type FpsChoice = (typeof FPS_CHOICES)[number];

/** The frame rate that actually goes on the wire for a preset and the owner's choice. */
export function effectiveFps(presetFps: number, choice: number, weakLink: boolean): number {
  if (weakLink) return presetFps;
  return choice === 30 || choice === 60 ? choice : presetFps;
}
