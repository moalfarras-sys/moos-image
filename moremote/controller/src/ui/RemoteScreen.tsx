import { useCallback, useEffect, useRef, useState } from "react";
import { RemoteConnection } from "../lib/ws";
import { GestureController } from "../lib/gestures";
import { DesktopInput } from "../lib/desktop";
import { Touchpad } from "./Touchpad";
import {normalizeContentPoint, normalizeRotatedPoint, projectPoint} from "../lib/coordinates";
import { drawableSize, closeDrawable, canDecodeH264, H264Stream, JpegStream, type Drawable } from "../lib/decode";
import {
  getClipboard, setClipboard, setClipboardImage, listFiles, fileDownloadUrl, audioStreamUrl, uploadFile, powerAction,
  listTrustedDevices, revokeTrustedDevice, SessionExpiredError,
  type ClipResult, type FileListing, type FileEntry, type PowerAction, type TrustedDeviceInfo,
} from "../lib/api";
import { pickStartPreset, readDeviceHints, encodeWidth, autoPresetLimit, effectiveFps,
  fitEncodeWidth, presetEncodeCeiling, ladderTick, sampleDetailProbe, LADDER, WEAK_LINK, type HostEncode } from "../lib/quality";
import { hostKindFrom, type HostAction, type HostKind } from "../lib/hostActions";
import { h264Failures, noteH264Failure, H264_MAX_FAILURES } from "../lib/h264state.ts";
import { diffToOps } from "../lib/typing.ts";
import { remoteAlertPermission, requestRemoteAlertPermission, showRemoteAlert } from "../lib/notifications";
import { makeT, type Lang, type StringId } from "../lib/i18n";
import { QUALITY_PRESETS, AUTO_MAX_PRESET, MAX_DPR, POINTER_BAR_QUERY, BUILD, type GestureMode, type ViewMode, type MonitorInfo } from "../types";
import { IconClose, IconConnection, IconLock, IconPause, IconPower, IconRotate, IconTrackpad } from "./icons";
import { SheetPanel } from "./kit";
import { Dock } from "./remote/Dock";
import { KeyboardPanel } from "./remote/KeyboardPanel";
import { SettingsSheet } from "./remote/SettingsSheet";
import { ActionsSheet } from "./remote/ActionsSheet";
import { TransferSheet } from "./remote/TransferSheet";
import type { Conn, ControlMode, Orient, RemoteModel, SettingsTab, TransferTab } from "./remote/model";

type Sheet = null | "settings" | "actions" | "transfer";
type PendingPower = { action: PowerAction; label: string; recoveryConfirmed?: boolean };
/** The phone-on-its-side rail. Declared after POINTER_BAR_QUERY in styles.css, where it must win. */
const SHORT_LANDSCAPE_QUERY = "(orientation: landscape) and (max-height: 520px)";
/** The least room below a top-anchored picture worth calling a trackpad, in CSS px. */
const PAD_ZONE_MIN = 140;
/**
 * The on-screen rectangle the picture occupies, and whether it is drawn turned a quarter turn
 * inside it. `dispW`/`dispH` are always the SCREEN box — so letterboxing, panning, zoom clamping
 * and hit-testing keep working on a plain axis-aligned rectangle, and only the draw call and the
 * two coordinate helpers ever need to know about the rotation.
 */
interface Layout { dispW: number; dispH: number; ox: number; oy: number; rot: boolean; }

// Copy text to the phone's clipboard. navigator.clipboard only exists in a *secure context*
// (HTTPS / localhost) — over Tailscale we're served on plain http://100.x, so it's undefined
// and the old code failed silently. Fall back to a legacy selection + execCommand("copy"),
// written the iOS-Safari-compatible way (contentEditable + Range) so it works on iPhone too.
async function copyTextToClipboard(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch { /* fall through to the legacy path */ }
  let ta: HTMLTextAreaElement | null = null;
  const priorFocus = document.activeElement;
  try {
    ta = document.createElement("textarea");
    ta.value = text;
    ta.contentEditable = "true";
    ta.readOnly = false;
    ta.style.position = "fixed";
    ta.style.top = "0";
    ta.style.left = "0";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    // Safari and Chromium require an actual focused selection for the legacy
    // copy command. Selecting a Range around an unfocused textarea can return
    // success while leaving the phone clipboard untouched.
    ta.focus({ preventScroll: true });
    const range = document.createRange();
    range.selectNodeContents(ta);
    const sel = window.getSelection();
    sel?.removeAllRanges();
    sel?.addRange(range);
    ta.setSelectionRange(0, text.length);
    return document.execCommand("copy");
  } catch {
    return false;
  } finally {
    ta?.remove();
    if (priorFocus instanceof HTMLElement && priorFocus.isConnected) priorFocus.focus({ preventScroll: true });
  }
}

/**
 * A setting that survives a reload.
 *
 * These are feel preferences, and scroll direction is the one that matters: it was state that
 * reset to its default on every reconnect, so toggling it appeared to do nothing that lasted. A
 * preference the user cannot make stick is worse than no preference at all — it reads as the app
 * ignoring them, which is exactly how "the scrolling is inverted" survived a toggle that existed
 * and worked.
 */
function usePref<T>(key: string, initial: T): [T, (v: T | ((prev: T) => T)) => void] {
  const [value, setValue] = useState<T>(() => {
    try {
      const raw = localStorage.getItem("moremote." + key);
      return raw === null ? initial : (JSON.parse(raw) as T);
    } catch {
      return initial;   // private mode, or a value written by an older build
    }
  });
  const set = useCallback((v: T | ((prev: T) => T)) => {
    setValue((prev) => {
      const next = typeof v === "function" ? (v as (p: T) => T)(prev) : v;
      try { localStorage.setItem("moremote." + key, JSON.stringify(next)); } catch { /* not fatal */ }
      return next;
    });
  }, [key]);
  return [value, set];
}

/**
 * Which control mode a first-time viewer should land in.
 *
 * The touch modes exist to reconstruct a mouse out of a finger. A viewer who HAS a mouse should
 * never meet them: on a computer, "touch" mode turns a click-and-drag into a scroll instead of a
 * text selection, which reads as the REMOTE being broken rather than as a mode being wrong.
 *
 * The test is "is there evidence of a TOUCHSCREEN", and it is phrased that way round on purpose.
 * The obvious version — `(pointer: fine) && !(any-pointer: coarse)` — was written first and the
 * visual check killed it: a headless Firefox answers FALSE to every pointer query, having no input
 * device to describe, so `fine` was false and a 1280x860 desktop window silently came up in touch
 * mode. Any browser that declines to answer lands in the same hole, and the symptom is not an error
 * — it is a computer that drags when it should select, which gets blamed on the server.
 *
 * So require positive evidence for the SPECIAL case (a touchscreen) and let the ordinary case (a
 * mouse) be the default. maxTouchPoints leads because it is a count rather than a capability
 * negotiation, and a device reporting zero touch points is not a phone.
 *
 * A touchscreen laptop therefore starts in touch mode. That is the pre-existing behaviour and it is
 * the safer way to be wrong: the toolbar switches modes in one tap, and this is only the value used
 * when nothing was ever stored.
 */
function defaultMode(): GestureMode {
  try {
    const touch =
      (navigator.maxTouchPoints ?? 0) > 0 ||
      "ontouchstart" in window ||
      (window.matchMedia?.("(any-pointer: coarse)").matches ?? false);

    // A MACHINE WITH A TOUCHSCREEN **AND** A MOUSE IS A COMPUTER, AND MUST GET THE COMPUTER PATH.
    //
    // The note above used to end "A touchscreen laptop therefore starts in touch mode... the safer
    // way to be wrong". It is not the safer way to be wrong, and the owner reported exactly what it
    // costs, on a computer browser: the keyboard and the mouse "do not really work".
    //
    // Touch mode is not a cosmetic preference. DesktopInput — the REAL mouse and keyboard path — is
    // constructed always but ATTACHED only in "desktop" mode, because its window-level keydown
    // listener would otherwise steal every keystroke from the phone's hidden-textarea path. So a
    // touchscreen laptop got no real mouse buttons, no wheel, no physical key codes, no pointer
    // lock and no keyboard lock; click-and-drag became a scroll instead of a selection — which
    // reads as the REMOTE being broken, exactly as the note above predicted, on the machine class
    // the note then chose to be wrong about. Windows laptops with touchscreens are ordinary, and
    // two Windows machines are enrolled on this tailnet.
    //
    // `any-pointer: fine` is the honest question — is a fine pointer AVAILABLE — and it is the same
    // fix and the same reasoning as POINTER_BAR_QUERY in types.ts, which was the toolbar half of
    // this identical misdiagnosis.
    //
    // THE HEADLESS-BROWSER HOLE THE NOTE ABOVE WARNS ABOUT STAYS CLOSED. That hole was
    // `(pointer: fine) && !(any-pointer: coarse)`, which REQUIRED positive evidence of a mouse and
    // so failed on a browser that answers nothing. Here the mouse test only ever RESCUES a device
    // that already looked like touch, so a browser answering false to everything still has `touch`
    // false and still lands on desktop, byte for byte as before.
    const mouse = window.matchMedia?.("(any-pointer: fine)").matches ?? false;
    return touch && !mouse ? "touch" : "desktop";
  } catch {
    return "desktop";
  }
}

/** QUALITY_PRESETS is fixed order (data saver, balanced, sharp, ultra); translate its labels by index. */
const QUALITY_LABEL_KEYS: StringId[] = ["qualityDataSaver", "qualityBalanced", "qualitySharp", "qualityUltra"];

/**
 * Below this share of the stage, an upright desktop is too small to work in and the quarter turn
 * is worth offering. 0.42 sits well clear of both cases that matter: a phone in portrait covers
 * 0.28 and gets the offer; the same phone in landscape covers 0.99 and never sees it. A tablet or
 * a browser window at 4:3 lands around 0.75 and is left alone, which is correct — nothing there
 * is unreadable.
 */
const SMALL_PICTURE = 0.42;

export function RemoteScreen({ token, hostPowerAllowed, onExit, onAuthExpired, lang, onLangSwitch }: {
  token: string;
  hostPowerAllowed: boolean;
  onExit: () => void;
  /** The access token aged out mid-session. Distinct from onExit on purpose: Sign out revokes
   *  the trusted-device credential, and routing an EXPIRY through it destroyed the very
   *  credential that exists to survive expiry — every 60 minutes, a PIN prompt. */
  onAuthExpired: () => void;
  /** UI language (ar/en) + the switch that flips it from the Settings sheet. */
  lang: Lang;
  onLangSwitch: (next: Lang) => void;
}) {
  const tr = makeT(lang);
  /** The three real cursor models, translated. "direct" (one-finger drag) reads as "drag". */
  const modeName = (m: GestureMode) => tr(m === "touch" ? "touch" : m === "trackpad" ? "trackpad" : m === "desktop" ? "desktop" : "drag");
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const cursorRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const kbbarRef = useRef<HTMLDivElement>(null);
  const connRef = useRef<RemoteConnection | null>(null);
  const gestureRef = useRef<GestureController | null>(null);
  const desktopRef = useRef<DesktopInput | null>(null);
  const cursorEmbeddedRef = useRef(false);
  const relativeDragRef = useRef(false);
  const relativeDesktopButtons = useRef(new Set<string>());
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioRetryRef = useRef<number | null>(null);
  const audioGenerationRef = useRef(0);
  const refreshTimerRef = useRef<number | null>(null);
  const audioFailsRef = useRef(0);

  const frameRef = useRef<Drawable | null>(null);
  const jpegRef = useRef<JpegStream | null>(null);
  const watchingRef = useRef(!document.hidden);
  const [workspace, setWorkspace] = useState<"screen" | "touchpad" | "keyboard">("screen");
  const workspaceRef = useRef(workspace);
  workspaceRef.current = workspace;
  // What the agent is sending right now. A ref because the frame handler runs outside React's
  // render and must never route a frame to the decoder we have just left.
  const codecRef = useRef<"jpeg" | "h264">("jpeg");
  const h264Ref = useRef<H264Stream | null>(null);
  const [decoded, setDecoded] = useState<{ w: number; h: number } | null>(null);
  const dimensions = useRef<typeof decoded>(null);
  const [suggestion, setSuggestion] = useState("");
  const resetVideo = useCallback(() => {
    dimensions.current = null;
    setDecoded(null);
    setSuggestion("");
    fpsCount.current = 0;
    setFps(0);
    jpegRef.current?.reset();
    h264Ref.current?.reset();
  }, []);
  /**
   * How many times we have re-offered H.264 after a decode failure, and the pending re-offer.
   *
   * SEEDED FROM sessionStorage, BECAUSE A RECONNECT USED TO HAND OUT A FRESH BUDGET.
   *
   * The three-strikes rule below is correct and was defeated by the connection lifecycle. This is a
   * plain `useRef`, so it resets whenever the component remounts — and the log from the live cloud
   * server shows sessions ending and reconnecting every one to two minutes. Each reconnect started
   * the count at zero, so "give up after three" never arrived; the room re-entered the flap for as
   * long as anyone was watching:
   *
   *     06:06:38 h264 -> 06:06:52 jpeg     06:09:52 h264 -> 06:10:07 jpeg
   *     06:07:07 h264 -> 06:07:21 jpeg     06:10:51 h264 -> 06:11:05 jpeg
   *     06:08:35 h264 -> 06:08:52 jpeg     06:12:23 h264 -> 06:12:37 jpeg
   *
   * Fourteen to fifteen seconds every time — the periodic IDR interval at this desktop's real
   * damage-driven frame rate. EVERY arrow is a full GStreamer teardown and rebuild, which is what
   * the person watching experiences as the screen cutting out. The stream itself is not the
   * problem: captured from the shipping encoder settings, all SPS are byte-identical and an IDR is
   * only 2.0x the size of a P-frame, so there is no renegotiation and no bandwidth spike to blame.
   * The decode fails inside the browser, and this client cannot see why.
   *
   * So this does not pretend to fix H.264. It stops the DAMAGE: a browser that has already proven
   * three times that it cannot hold the stream settles on a picture that works instead of tearing
   * the pipeline down every fifteen seconds forever. sessionStorage is the right scope — per tab,
   * cleared when the tab closes — so a genuinely transient failure costs one tab and nothing more,
   * and a new tab is always allowed to try again from scratch.
   */
  const h264RetriesRef = useRef(h264Failures());
  const h264RetryTimer = useRef<number | null>(null);
  const view = useRef({ zoom: 1, panX: 0, panY: 0 });
  const fpsCount = useRef(0);
  const lastVal = useRef("");
  const [secureTyping, setSecureTyping] = useState(false);
  const [secureKeyboardAvailable, setSecureKeyboardAvailable] = useState(false);
  const secureTypingRef = useRef(false);
  const [hostLocked, setHostLocked] = useState<boolean | null>(null);
  const [preLogin, setPreLogin] = useState(false);
  const hostLockedRef = useRef<boolean | null>(null);
  secureTypingRef.current = secureTyping || hostLocked === true;
  const composingRef = useRef(false);
  const compositionStartRef = useRef("");
  const cursorNorm = useRef({ x: 0.5, y: 0.5 });
  // The remote desktop's pixel size, from `hello`. A ref because the input-geometry callback runs
  // outside React's render and needs it before the first frame exists — see that callback for why
  // being frameless there used to mean being ignored.
  const screenSizeRef = useRef({ w: 0, h: 0 });
  // Bumped by anything that changes what belongs on screen. The draw loop compares against it and
  // skips the blit when nothing has — see the draw loop for why that matters on a phone.
  const drawEpochRef = useRef(0);
  const invalidate = useCallback(() => { drawEpochRef.current++; }, []);
  const toastTimer = useRef<number | null>(null);

  const [status, setStatus] = useState<Conn>("connecting");
  const [mode, setMode] = usePref<GestureMode>("mode", defaultMode());
  const [viewMode, setViewMode] = usePref<ViewMode>("viewMode", "fit");
  // What this device says about itself, read once. Used for the OPENING rung only — the RTT
  // ladder below owns every step after that and can undo an optimistic guess within ~4s.
  // A portrait phone's LONG edge is not the width available to show the PC.
  // Using it made Safari (which reports no link class) look like a wide desktop
  // and start at 1080p even when its short edge is about 1170 physical pixels.
  const phoneSizedTouch = navigator.maxTouchPoints > 0 && Math.min(screen.width, screen.height) < 700;
  const displayWidth = (phoneSizedTouch
    ? Math.min(screen.width, screen.height)
    : Math.max(screen.width, screen.height)) * (window.devicePixelRatio || 1);
  const deviceHints = useRef(readDeviceHints(Math.round(displayWidth))).current;
  // A quality the owner picked by hand is a durable choice: reopening at the
  // device-hint guess every session was half of "it is always blurry".
  const [presetIdx, setPresetIdx] = usePref("presetIdx", pickStartPreset(deviceHints));
  // Auto quality ON by default. The complaint that keeps coming back is "the remote is slow",
  // and the usual cause is a fixed preset that is too heavy for the link the phone is actually
  // on — a DERP relay or mobile data, not the home LAN it was tuned for. Starting in auto lets
  // the stream drop to a lighter preset within a couple of seconds of high latency and climb
  // back up on a fast link, without the user ever opening the quality menu. They can still turn
  // it off and pin a preset by hand. This is the client half of Fast Remote (host half).
  const [auto, setAuto] = usePref("autoQuality", true);
  /** What the host told us it can encode, in `hello`. Null until it does, or if it never does. */
  const [hostEncode, setHostEncode] = useState<HostEncode | null>(null);
  const hostEncodeRef = useRef<HostEncode | null>(null);
  const latRef = useRef(0);
  /** When the last pong arrived (performance.now()), so an overdue one can count as a slow one. */
  const latAtRef = useRef(0);
  /** The automatic ladder's weak-link rung below Data saver (see WEAK_LINK). Never persisted. */
  const [weak, setWeak] = useState(false);
  const weakRef = useRef(false);
  const [kbOpen, setKbOpen] = useState(false);
  const [sheet, setSheet] = useState<Sheet>(null);
  const [settingsTab, setSettingsTab] = useState<SettingsTab>("picture");
  const [transferTab, setTransferTab] = useState<TransferTab>("clipboard");
  const openSettings = useCallback((tab: SettingsTab) => { setSettingsTab(tab); setSheet("settings"); }, []);
  const openTransfer = useCallback((tab: TransferTab) => { setTransferTab(tab); setSheet("transfer"); }, []);
  /** Which desktop is on the other end; it decides which quick-action shortcuts are offered. */
  const [hostKind, setHostKind] = useState<HostKind>("moos");
  /** What the encoder was last asked for, for the live readout in Settings. */
  const [stream, setStream] = useState({ width: 0, fps: 0, quality: 0 });
  /** 0 = the preset's own frame rate; 30 or 60 = the owner's explicit choice (see effectiveFps). */
  const [fpsPref, setFpsPref] = usePref<number>("fpsChoice", 0);
  const fpsPrefRef = useRef(fpsPref); fpsPrefRef.current = fpsPref;
  /** Touch mode's one-finger-drag flavour, remembered across a trip to Trackpad or Mouse. */
  const [touchDrag, setTouchDrag] = usePref("touchDrag", false);
  const padZoneRef = useRef<HTMLDivElement>(null);
  const [trustedDevices, setTrustedDevices] = useState<TrustedDeviceInfo[] | null>(null);
  const [trustedDevicesFailed, setTrustedDevicesFailed] = useState(false);
  const [deviceLoadAttempt, setDeviceLoadAttempt] = useState(0);
  const [deviceBusy, setDeviceBusy] = useState("");
  const closeSheet = useCallback(() => setSheet(null), []);
  const [powerConfirm, setPowerConfirm] = useState<PendingPower | null>(null);
  const [powerBusy, setPowerBusy] = useState(false);
  const powerInFlightRef = useRef(false);
  const cancelPowerConfirm = useCallback(() => {
    setPowerConfirm(null);
    setSheet("actions");
  }, []);
  const [mods, setMods] = useState<Set<string>>(new Set());
  const [fps, setFps] = useState(0);
  const decodedAtRef = useRef(0);
  const receivedAtRef = useRef(0);
  const detailProbeRef = useRef({ good: 0, bad: 0, responsive: false });
  const [latency, setLatency] = useState(0);
  const latencySince = useRef(0);
  const resetLatency = useCallback(() => {
    latencySince.current = performance.now();
    latRef.current = 0;
    latAtRef.current = 0;
    setLatency(0);
  }, []);
  const [toast, setToast] = useState<string | null>(null);
  /**
   * Does the desktop cover so little of the stage that the offer to turn it is worth making?
   *
   * A 16:9 desktop on a 9:19.5 phone held upright fits to the WIDTH, and the arithmetic is brutal:
   * measured on the shipped bundle at 390x844, the picture is 390x219 inside a 390x766 stage —
   * 28% of it. The other 72% is black, the desktop's text is about a pixel tall, and nothing on
   * screen says the quarter turn that fixes it exists.
   *
   * The picture is NOT turned automatically. That behaviour shipped once and the owner reported it
   * as a fault ("الشاشة عم تعمل عرضي" — a phone held upright showing a sideways desktop), so Auto
   * follows the phone and stays upright; see shouldRotate. What was missing was not the rotation,
   * it was the offer. This is the offer: one tap, in the dead space, only while the dead space is
   * real, dismissible for good.
   */
  const [pictureSmall, setPictureSmall] = useState(false);
  const pictureSmallRef = useRef(false);
  const [fillOfferHidden, setFillOfferHidden] = usePref("fillOfferHidden", false);
  const [sound, setSound] = useState<"off" | "connecting" | "on" | "unavailable">("off");
  const [codec, setCodec] = useState<"jpeg" | "h264">("jpeg");
  const [screenOk, setScreenOk] = useState(true);
  const [inputOk, setInputOk] = useState(false);
  const [clipboardOk, setClipboardOk] = useState(false);
  const [mouseSensitivity,setMouseSensitivity]=usePref("mouseSensitivity",1);
  const [scrollSensitivity,setScrollSensitivity]=usePref("scrollSensitivity",1);
  const [naturalScroll,setNaturalScroll]=usePref("naturalScroll",true);
  // Off by default: pointer lock hides the local cursor and swallows the mouse until Esc, which is
  // right for a 3D view and wrong for everything else. Opt in per taste, remembered per browser.
  const [pointerLock,setPointerLock]=usePref("pointerLock",false);
  const [haptics,setHaptics]=usePref("haptics",true);
  const [backgroundAlerts,setBackgroundAlerts]=usePref("backgroundAlerts",false);
  /**
   * Which way up the desktop is drawn — AND WHETHER THAT IS THE APP'S DECISION OR THE USER'S.
   *
   * This started as a boolean ("fill the screen: yes/no") and a boolean is the wrong shape, because
   * it conflates two different questions the user has: *should it turn?* and *may it change its mind
   * while I am using it?* An automatic rule that re-decides on every viewport change is exactly what
   * makes a remote desktop feel unstable — the address bar slides, the soft keyboard opens, and the
   * whole picture flips a quarter turn under your thumb. Nothing you did caused it and nothing tells
   * you why.
   *
   *   auto  — turn it when the phone is upright and turning genuinely wins (the default)
   *   on    — LOCKED turned. It stays sideways whatever the viewport does.
   *   off   — LOCKED upright. Never turned, even if that wastes most of the screen.
   *
   * The two locks are the point: "I decide when it turns, or I lock it" is the request, and a lock
   * that only holds in one direction is not a lock.
   */
  const [orient,setOrient]=usePref<Orient>("orient","auto");
  const mouseSensitivityRef=useRef(mouseSensitivity);mouseSensitivityRef.current=mouseSensitivity;
  const scrollSensitivityRef=useRef(scrollSensitivity);scrollSensitivityRef.current=scrollSensitivity;
  const naturalScrollRef=useRef(naturalScroll);naturalScrollRef.current=naturalScroll;
  const pointerLockRef=useRef(pointerLock);pointerLockRef.current=pointerLock;
  const hapticsRef=useRef(haptics);hapticsRef.current=haptics;
  const backgroundAlertsRef=useRef(backgroundAlerts);backgroundAlertsRef.current=backgroundAlerts;
  // One alert describes one outage. Reconnect attempts may fail every five seconds for hours;
  // only a successfully authenticated hello is allowed to arm the next alert.
  const connectionAlertedRef=useRef(false);
  const connectionEstablishedRef=useRef(false);
  /**
   * Magnify around the caret while the keyboard is up.
   *
   * OFF by default, and that is a deliberate reversal of where this started. The complaint being
   * answered is "the screen goes up and gets choked when I type" — it is a complaint about the
   * picture MOVING, and an automatic 2.2x zoom is more movement, not less. Tested against a real
   * session it also lands wherever the pointer happens to be, which is frequently a blank part of
   * an editor: the viewer loses the whole desktop and gains a magnified view of nothing.
   *
   * What typing needs unconditionally is the LIFT — the caret out from under the keyboard — and
   * that always happens. Magnification is a genuine help when you are editing text and a genuine
   * nuisance when you are not, so it is a switch the user owns rather than a decision made for them.
   */
  const [typingZoom,setTypingZoom]=usePref("typingZoom",false);
  const typingZoomRef=useRef(typingZoom);typingZoomRef.current=typingZoom;
  const orientRef=useRef(orient);orientRef.current=orient;
  /**
   * How much of the bottom of the canvas is hidden behind the soft keyboard and its bar, in CSS px.
   *
   * The canvas is NOT shrunk to fit above them any more (see the keyboard effect for why that was
   * the wrong shape), so this is the one number that tells the rest of the layout where the usable
   * screen actually ends: clampPan grants exactly this much extra upward travel, so a picture that
   * fits perfectly can still be lifted clear of the keyboard.
   */
  const kbInsetRef=useRef(0);
  /**
   * The rotation decision, frozen for as long as the keyboard is open.
   *
   * Opening the keyboard changes the shape of the visible area — on a 375x667 phone a 260px keyboard
   * leaves a band that is WIDER THAN IT IS TALL — and the automatic rule reads that as "landscape,
   * so stop turning the picture". So tapping into a text box flipped the entire desktop a quarter
   * turn, and closing the keyboard flipped it back. You cannot type into something that moves when
   * you reach for it. The answer is not a cleverer rule: it is to stop asking the question while the
   * user is mid-task. null = not latched.
   */
  const kbRotLatch=useRef<boolean|null>(null);
  /** The view to put back when the keyboard closes, saved when it opened. */
  const kbSavedView=useRef<{zoom:number;panX:number;panY:number}|null>(null);
  const [monitors, setMonitors] = useState<MonitorInfo[]>([]);
  const [selMonitor, setSelMonitor] = useState(0);
  const [pcClip, setPcClip] = useState<ClipResult>({ kind: "empty" });
  const [sendText, setSendText] = useState("");
  const [clipboardBusy, setClipboardBusy] = useState("");
  const phoneClipRef = useRef<HTMLTextAreaElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const imagePasteRef = useRef(false);
  const [fileList, setFileList] = useState<FileListing | null>(null);
  const [fileBusy, setFileBusy] = useState(false);
  const [uploadProgress, setUploadProgress] = useState("");
  const fileUpRef = useRef<HTMLInputElement>(null);

  const kbOpenRef = useRef(kbOpen); kbOpenRef.current = kbOpen;
  const modeRef = useRef(mode); modeRef.current = mode;
  const viewModeRef = useRef(viewMode); viewModeRef.current = viewMode;
  const presetIdxRef = useRef(presetIdx); presetIdxRef.current = presetIdx;
  const autoRef = useRef(auto); autoRef.current = auto;

  const showToast = (m: string) => {
    setToast(m);
    if (toastTimer.current) window.clearTimeout(toastTimer.current);
    toastTimer.current = window.setTimeout(() => {
      toastTimer.current = null;
      setToast((t) => (t === m ? null : t));
    }, 1900);
  };

  const toggleBackgroundAlerts = async () => {
    if (backgroundAlerts && remoteAlertPermission() === "granted") {
      setBackgroundAlerts(false);
      showToast(tr("backgroundAlerts") + " · " + (lang === "ar" ? "مطفأة" : "off"));
      return;
    }
    if (remoteAlertPermission() === "unsupported") {
      setBackgroundAlerts(false);
      showToast(lang === "ar" ? "تنبيهات الخلفية تحتاج التطبيق المثبت عبر HTTPS" : "Background alerts need the installed HTTPS app");
      return;
    }
    if (await requestRemoteAlertPermission()) {
      setBackgroundAlerts(true);
      showToast(tr("backgroundAlerts") + " · " + (lang === "ar" ? "مفعّلة" : "on"));
    } else {
      setBackgroundAlerts(false);
      showToast(tr("notifPermDenied"));
    }
  };

  useEffect(() => {
    if (preLogin || sheet !== "settings" || settingsTab !== "general") return;
    let live = true;
    setTrustedDevices(null);
    setTrustedDevicesFailed(false);
    void listTrustedDevices(token).then(devices => {
      if (live) setTrustedDevices(devices);
    }).catch(error => {
      // A failed request says nothing about which devices have access. Keep the
      // unknown state instead of falsely reporting that the list is empty.
      if (!live) return;
      if (error instanceof SessionExpiredError) onAuthExpired();
      else setTrustedDevicesFailed(true);
    });
    return () => { live = false; };
  }, [preLogin, sheet, settingsTab, token, deviceLoadAttempt, onAuthExpired]);

  const revokeDevice = async (device: TrustedDeviceInfo) => {
    if (deviceBusy) return;
    setDeviceBusy(device.id);
    try {
      if (!await revokeTrustedDevice(token, device.id)) throw new Error("revoke failed");
      if (device.current) { await onExit(); return; }
      setTrustedDevices(list => list?.filter(item => item.id !== device.id) ?? []);
      showToast(lang === "ar" ? `${tr("deviceRemoved")} ${device.name}` : `${device.name} ${tr("deviceRemoved")}`);
    } catch {
      showToast(tr("deviceRemoveFailed"));
    } finally {
      setDeviceBusy("");
    }
  };

  // ---------- layout / mapping ----------

  /**
   * Should the picture be turned a quarter turn?
   *
   * ORIENTATION IS THE USER'S TO CONTROL. The owner asked for exactly that, twice ("put a lock —
   * when I want it to rotate I turn it on, otherwise I lock it"), and reported that the picture was
   * "going landscape on the phone" on its own. So nothing here turns the phone or the picture behind
   * the user's back. There are three answers and the default is the calm one:
   *
   *   • Auto (default) — FOLLOW THE PHONE. The picture stays upright and simply fits however the
   *     phone is held: portrait letterboxes it, landscape fills it. It used to auto-rotate the
   *     desktop a quarter turn to fill a portrait phone, which made a phone held upright show a
   *     sideways desktop — the "الشاشة عم تعمل عرضي" the owner reported. That is gone.
   *   • 🔒 Sideways — turn the picture a quarter turn ON PURPOSE, for holding the phone upright but
   *     wanting the desktop big. This is the opt-in that replaces the old automatic behaviour.
   *   • 🔒 Upright — never turn it.
   */
  const shouldRotate = (_iw: number, _ih: number) => {
    // A locked orientation is a promise, answered before anything is measured.
    const mode = orientRef.current;
    if (mode === "off") return false;   // 🔒 Upright
    if (mode === "on") return true;     // 🔒 Sideways — the deliberate quarter turn
    // Auto. While the keyboard is open the answer stays whatever it was when the keyboard opened —
    // see kbRotLatch for why re-deciding mid-sentence is the worst possible moment.
    if (kbRotLatch.current !== null) return kbRotLatch.current;
    // Follow the phone: the picture stays upright and fits the viewport as it is. To get the big
    // rotated view, hold the phone in landscape, or choose 🔒 Sideways.
    return false;
  };

  const computeLayout = (): Layout | null => {
    const c = canvasRef.current, f = frameRef.current;
    if (!c || !f) return null;
    const cssW = c.clientWidth, cssH = c.clientHeight;
    const { w: iw, h: ih } = drawableSize(f);
    const rot = shouldRotate(iw, ih);
    // The source's dimensions AS THEY APPEAR ON SCREEN. Everything downstream — fitting, panning,
    // clamping, hit-testing — then works in screen space and never has to branch on the rotation.
    const sw = rot ? ih : iw, sh = rot ? iw : ih;
    const dpr = Math.min(window.devicePixelRatio || 1, MAX_DPR);
    const base = viewModeRef.current === "actual" ? 1 / dpr : Math.min(cssW / sw, cssH / sh);
    const z = view.current.zoom;
    const dispW = sw * base * z, dispH = sh * base * z;
    const ox = (cssW - dispW) / 2 + view.current.panX;
    const oy = fitTop(cssW, cssH, dispH) + view.current.panY;
    return { dispW, dispH, ox, oy, rot };
  };

  /**
   * Where a picture that fits sits vertically: centred, or at the TOP of a portrait stage while
   * the trackpad is in use.
   *
   * That second case is the laptop shape — the screen above, the trackpad below. A 16:9 desktop on
   * an upright phone leaves most of the stage empty, and in Trackpad mode a finger anywhere moves
   * the pointer, so lifting the picture to the top turns the whole empty half into a trackpad the
   * thumb can use without covering what it is pointing at. The pad's outline is drawn there (see
   * placePadZone); the canvas under it still owns the gesture.
   *
   * Only while the picture genuinely fits with room to spare: zoomed or turned, it goes back to the
   * centred geometry every pan and clamp rule was written for. Every consumer — draw, hit-test, the
   * frameless input geometry — calls this one function, so they cannot disagree.
   */
  const fitTop = (cssW: number, cssH: number, dispH: number) =>
    modeRef.current === "trackpad" && workspaceRef.current !== "touchpad"
      && cssH > cssW * 1.15 && dispH <= cssH - PAD_ZONE_MIN ? 0 : (cssH - dispH) / 2;

  /** Show the trackpad's outline in the space below a top-anchored picture, or hide it. */
  const placePadZone = (l: Layout | null) => {
    const zone = padZoneRef.current, c = canvasRef.current;
    if (!zone || !c) return;
    const top = l ? l.oy + l.dispH + 10 : 0;
    const room = c.clientHeight - top - 10;
    const show = !!l && !l.rot && modeRef.current === "trackpad" && workspaceRef.current !== "touchpad"
      && Math.abs(l.oy) < 0.5 && room >= PAD_ZONE_MIN - 24 && !kbOpenRef.current;
    zone.hidden = !show;
    if (show) { zone.style.top = `${top}px`; zone.style.height = `${room}px`; }
  };

  const toNorm = (clientX: number, clientY: number) => {
    const c = canvasRef.current, l = computeLayout();
    if (!c || !l) return { x: 0.5, y: 0.5 };
    const r = c.getBoundingClientRect();
    const box = {left:r.left+l.ox,top:r.top+l.oy,width:l.dispW,height:l.dispH};
    return l.rot ? normalizeRotatedPoint(clientX,clientY,box) : normalizeContentPoint(clientX,clientY,box);
  };

  /**
   * Is this screen point on the PICTURE, or in the black around it?
   *
   * normalizeContentPoint clamps rather than rejects, so a tap in the letterbox does not miss —
   * it lands on the nearest edge of the remote desktop, which is exactly where KDE keeps the
   * panel, the dock and the hot corners. In portrait the letterbox is 74% of the screen.
   *
   * Returns true when there is no frame yet, so the very first taps of a session are never eaten.
   */
  const inContent = (clientX: number, clientY: number) => {
    const c = canvasRef.current, l = computeLayout();
    if (!c || !l) return true;
    const r = c.getBoundingClientRect();
    const x = clientX - r.left - l.ox, y = clientY - r.top - l.oy;
    const T = 8;   // forgiveness, so aiming at the very first or last row still works
    return x >= -T && y >= -T && x <= l.dispW + T && y <= l.dispH + T;
  };

  /**
   * Which axes the picture actually overflows on. Two-finger drag pans an overflowing axis and
   * scrolls the remote desktop on one that fits — the honest test, where `zoom > 1.01` was not:
   * in "100%" view the base is 1/dpr, so a phone can be showing half the desktop at zoom exactly
   * 1.00 with panning locked out and no way to reach the other half.
   */
  const canPan = () => {
    const l = computeLayout(), c = canvasRef.current;
    if (!l || !c) return { x: false, y: false };
    return { x: l.dispW > c.clientWidth + 1, y: l.dispH > c.clientHeight + 1 };
  };

  const minZoom = () => (viewModeRef.current === "actual" ? 0.4 : 1);
  const clampPan = () => {
    const l = computeLayout(), c = canvasRef.current;
    if (!l || !c) return;
    if (view.current.zoom < minZoom()) view.current.zoom = minZoom();
    const maxX = Math.max(0, (l.dispW - c.clientWidth) / 2);
    const maxY = Math.max(0, (l.dispH - c.clientHeight) / 2);
    view.current.panX = Math.min(maxX, Math.max(-maxX, view.current.panX));
    // UPWARD TRAVEL IS ALLOWED PAST THE NORMAL LIMIT WHILE THE KEYBOARD IS UP.
    //
    // A picture that fits exactly has no overflow, so the symmetric clamp pins panY to 0 — and a
    // picture pinned at 0 has its bottom third behind the keyboard, which is where the text field
    // you are typing into invariably is. The old code solved that by SHRINKING the canvas to the
    // band above the keyboard, which is what made the picture "choke": on a 390-wide phone the
    // desktop collapsed into a 234x416 stamp with black on all four sides.
    //
    // Lifting is the honest fix. The canvas keeps its full size, the picture slides up by up to the
    // height of what is covering it, and the part you are working on comes out from underneath.
    // Downward travel is unchanged — there is nothing hidden at the top to reach.
    const lift = kbInsetRef.current;
    view.current.panY = Math.min(maxY, Math.max(-(maxY + lift), view.current.panY));
  };

  // ---------- setup ----------
  useEffect(() => {
    const canvas = canvasRef.current!;
    // desynchronized: let the canvas bypass the page's normal compositing lock-step.
    //
    // The default contract is that a canvas paint lands atomically with the rest of the DOM, which
    // costs this canvas a compositor round trip it does not need: nothing else on the page is
    // synchronised with the video, and a toolbar arriving one frame apart from a desktop frame is
    // not something anyone can see. The flag is designed for exactly this class of surface (it is
    // what low-latency ink and video canvases use) and is ignored where it is not supported, so the
    // worst case is the behaviour we already had. alpha:false stays: an opaque canvas skips
    // per-pixel blending on every blit.
    const ctx = canvas.getContext("2d", { alpha: false, desynchronized: true })!;
    let raf = 0, disposed = false;

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, MAX_DPR);
      canvas.width = Math.round(canvas.clientWidth * dpr);
      canvas.height = Math.round(canvas.clientHeight * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      // A pan that was legal before the rotation is not legal after it. Landscape at zoom 5 can
      // sit at panX 1311; portrait's legal maximum is 780, so without this the picture is blitted
      // entirely off the surface and the screen goes black with nothing to explain it.
      clampPan();
      drawEpochRef.current++;   // the surface itself changed size
    };
    resize();
    window.addEventListener("resize", resize);
    window.addEventListener("orientationchange", resize);

    // Repaint when there is something new to paint, not 60 times a second regardless.
    //
    // This loop cleared the canvas and re-drew a 1080p bitmap on every animation frame whether or not
    // a frame had arrived, whether or not the view had moved, and whether or not the desktop was even
    // changing. On a still screen — which is most of the time, and the case the whole
    // identical-frame-skipping design exists to make cheap — that is 60 full-surface blits a second
    // for an image identical to the one already on screen. On a phone it is the single largest battery
    // cost in the client, and it competes with the H.264 decode for the same main thread.
    //
    // Anything that changes what should be on screen bumps drawEpoch: a new frame, a zoom, a pan, a
    // resize, a cursor move. The rAF loop stays running — it is the cheapest way to stay in step with
    // the compositor — but it returns immediately when nothing has changed.
    const drawState = { epoch: -1 };
    const draw = () => {
      if (disposed) return;
      if (drawEpochRef.current === drawState.epoch) { raf = requestAnimationFrame(draw); return; }
      drawState.epoch = drawEpochRef.current;
      const f = frameRef.current;
      ctx.fillStyle = "#05070d";
      ctx.fillRect(0, 0, canvas.clientWidth, canvas.clientHeight);
      const l = computeLayout();
      if (f && l) {
        // Measured here because this is the one place that already knows the final geometry, and
        // it only runs when something actually changed. Zooming in counts: once the viewer has
        // magnified the picture themselves the offer has been answered and withdraws.
        const stage = Math.max(1, canvas.clientWidth * canvas.clientHeight);
        const small = !l.rot && (l.dispW * l.dispH) / stage < SMALL_PICTURE;
        if (small !== pictureSmallRef.current) { pictureSmallRef.current = small; setPictureSmall(small); }
        // Smoothing has to follow what the canvas ACTUALLY resamples at, not a zoom multiplier.
        // `zoom` multiplies `base`, and base is 0.20 on a portrait phone and 0.75 on a laptop — so
        // at zoom 1.5 a phone is still DOWNSCALING by 24% with smoothing switched off. Nearest
        // neighbour on downscaled text drops whole stems and shimmers every frame, which is why
        // pinching in to read something made it worse rather than better.
        const smoothDpr = Math.min(window.devicePixelRatio || 1, MAX_DPR);
        // The screen extent of the SOURCE'S WIDTH — which is the box's height once the picture is
        // turned. Comparing the wrong one against the source width would report a 2x downscale as a
        // 2x upscale on a rotated phone and switch smoothing exactly backwards.
        const alongSourceW = l.rot ? l.dispH : l.dispW;
        const sampling = (alongSourceW * smoothDpr) / drawableSize(f).w;
        ctx.imageSmoothingEnabled = sampling < 1.5;
        ctx.imageSmoothingQuality = "high";
        if (l.rot) {
          // A quarter turn ANTICLOCKWISE about the centre of the box, so that tilting the phone
          // clockwise — the instinctive direction, and the one that yields landscape-primary on
          // essentially every handset — brings the desktop upright. Drawn with the source's own
          // dimensions in the rotated frame, where the box's width and height are swapped.
          ctx.save();
          ctx.translate(l.ox + l.dispW / 2, l.oy + l.dispH / 2);
          ctx.rotate(-Math.PI / 2);
          ctx.drawImage(f, -l.dispH / 2, -l.dispW / 2, l.dispH, l.dispW);
          ctx.restore();
        } else {
          ctx.drawImage(f, l.ox, l.oy, l.dispW, l.dispH);
        }
        const dot = cursorRef.current;
        if (dot) {
          // The cursor is a DOM element over the canvas, so it is placed in screen space through
          // the same projection the hit-test inverts — never by multiplying out the box directly,
          // which is right in one orientation and silently wrong in the other.
          const p = projectPoint(cursorNorm.current.x, cursorNorm.current.y,
            { left: l.ox, top: l.oy, width: l.dispW, height: l.dispH }, l.rot);
          // Turn the arrow with the picture as well: an upright pointer over a turned desktop
          // points at nothing the desktop recognises as "up and left".
          dot.style.transform = `translate(${p.x}px, ${p.y}px)` + (l.rot ? " rotate(-90deg)" : "");
        }
      }
      placePadZone(l);
      raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);

    // One place where a new picture becomes THE picture, whichever codec produced it. The old one
    // is closed here and only here: an ImageBitmap or a VideoFrame that is never closed is a leak
    // the phone pays for in memory, thirty times a second.
    const show = (d: Drawable) => {
      if (disposed) { closeDrawable(d); return; }
      const old = frameRef.current;
      frameRef.current = d;
      decodedAtRef.current = performance.now();
      const size = drawableSize(d);
      if (dimensions.current?.w !== size.w || dimensions.current.h !== size.h) {
        dimensions.current = size;
        setDecoded(size);
      }
      fpsCount.current++;
      drawEpochRef.current++;   // a new picture is the whole point of repainting
      closeDrawable(old);
    };

    jpegRef.current = new JpegStream(show);

    // H.264 decodes synchronously into the decoder's own output callback — there is no promise to
    // await and no "still decoding" state to guard, because the frames must go in IN ORDER and the
    // decoder is what paces them.
    const h264 = new H264Stream(show, (why) => {
      // A phone whose decoder gave up must not be left looking at a frozen desktop. Tell the agent
      // this client can no longer take H.264 and it will put the whole room back on JPEG.
      console.warn("H.264 decode failed, falling back to JPEG:", why);
      codecRef.current = "jpeg";
      // Send the reason with the vote. Without it the agent's log says only "Video codec: jpeg"
      // and the cause of a mid-session collapse is gone the moment the tab is closed.
      connRef.current?.setH264(false, why);
      showToast(tr("videoFellBackJpeg"));

      // AND THEN TRY AGAIN, because "fell back" used to mean "for ever".
      //
      // This was a one-way door: one decode error and the flag stayed false for the whole session,
      // so the room ran at whole-picture JPEG — measured at 79 Mbit/s against H.264's 4.3 at 1080p —
      // until someone thought to reload the page. The trigger does not have to be a broken device:
      // a VideoDecoder can error transiently on a reload that lands mid-GOP, on a phone that
      // thermally throttled for a moment, on a tab that was backgrounded at the wrong instant. A
      // permanent penalty for a temporary condition is exactly the shape of "it was fine and then it
      // got worse and never recovered".
      //
      // Backed off and bounded: the first retry is generous enough that a device in real trouble has
      // stopped being in trouble, each subsequent one waits longer, and after three we accept that
      // this browser genuinely cannot decode H.264 and stop asking. A retry costs one keyframe.
      if (h264RetriesRef.current < H264_MAX_FAILURES) {
        const wait = 15000 * Math.pow(2, h264RetriesRef.current);
        // ONE shared fact, so the connect-time declaration in ws.ts cannot out-vote this.
        h264RetriesRef.current = noteH264Failure();
        if (h264RetryTimer.current) window.clearTimeout(h264RetryTimer.current);
        h264RetryTimer.current = window.setTimeout(() => {
          if (disposed || !canDecodeH264()) return;
          h264Ref.current?.reset();
          connRef.current?.setH264(true);
        }, wait);
      }
    }, () => connRef.current?.requestKeyframe());
    // A page opened in the background (a restored tab, a PWA launched behind another app) starts
    // suspended; the visibility handler resumes it when it is actually seen.
    if (document.hidden) h264.suspend();
    h264Ref.current = h264;
    let videoSequence: number | undefined;

    const conn = new RemoteConnection(token, {
      onHello: (h) => {
        // A replacement connection starts a new encoder history even if its
        // codec and dimensions match. Neither decoder may carry old work over.
        resetVideo();
        resetLatency();
        connectionEstablishedRef.current = true;
        connectionAlertedRef.current = false;
        setStatus(h.paused ? "paused" : "live");
        if (h.screen?.w && h.screen?.h) screenSizeRef.current = { w: h.screen.w, h: h.screen.h };
        setMonitors(h.monitors ?? []);
        setSelMonitor(h.monitor ?? 0);
        setInputOk(!!h.input?.ready);
        setHostKind(hostKindFrom(h.input?.backend));
        setSecureKeyboardAvailable(h.input?.secureText === true);
        hostLockedRef.current = h.hostLocked ?? null;
        setHostLocked(hostLockedRef.current);
        setPreLogin(h.preLogin === true);
        if (h.preLogin === true) setSheet(null);
        setClipboardOk(!!h.clipboard?.ready);
        cursorEmbeddedRef.current = h.cursorEmbedded === true;
        if (cursorRef.current) cursorRef.current.hidden = cursorEmbeddedRef.current;
        // The host's own encode budget, before the first settings push, so a session never opens
        // by asking a 2-core box for a picture it has already said it cannot make.
        const cap = h.encode && h.encode.maxWidth > 0 && h.encode.maxFps > 0 ? h.encode : null;
        hostEncodeRef.current = cap;
        setHostEncode(cap);
        if (autoRef.current) {
          const limit = autoPresetLimit(QUALITY_PRESETS, cap, AUTO_MAX_PRESET, deviceHints);
          if (presetIdxRef.current > limit) { presetIdxRef.current = limit; setPresetIdx(limit); }
        }
        pushSettings();
        syncTypingDraft();
      },
      onStatus: (paused) => setStatus(paused ? "paused" : "live"),
      onFrame: (buf) => {
        if (!watchingRef.current || document.hidden) return;
        receivedAtRef.current = performance.now();
        if (codecRef.current === "h264") { h264Ref.current?.push(buf); return; }
        jpegRef.current?.push(buf);
      },
      onCodec: (codec, sequence) => {
        if (codec === codecRef.current && sequence === videoSequence) return;
        videoSequence = sequence;
        codecRef.current = codec;
        // Whatever is half-decoded belongs to the codec we just left.
        resetVideo();
        h264.restart();
        setCodec(codec);
      },
      onStopped: () => setStatus("stopped"),
      onAuthFail: () => onAuthExpired(),
      onClose: (willReconnect) => {
        detailProbeRef.current = { good: 0, bad: 0, responsive: false };
        decodedAtRef.current = 0; receivedAtRef.current = 0;
        if (secureTypingRef.current) {
          if (inputRef.current) inputRef.current.value = "";
          lastVal.current = "";
          compositionStartRef.current = "";
        }
        resetVideo();
        resetLatency();
        gestureRef.current?.cancelAll();
        desktopRef.current?.releaseAll();
        // Keep the last accepted baseline and the local draft separately. Advancing
        // the baseline here loses an unfinished IME word; replay the remaining diff
        // only after the next authenticated hello, in normal input order.
        composingRef.current = false;
        setMods(new Set());
        setPowerConfirm(null); // A reconnect invalidates recovery consent.
        setStatus((s) => (s === "stopped" || s === "idle" ? s : "reconnecting"));
        if (willReconnect && connectionEstablishedRef.current && !disposed &&
            backgroundAlertsRef.current && !connectionAlertedRef.current) {
          connectionAlertedRef.current = true;
          void showRemoteAlert("connection-interrupted");
        }
      },
      onPong: (rtt, sentAt) => {
        // A delayed reply from before resume must not steer the new link or its readout.
        if (document.hidden || sentAt < latencySince.current) return;
        latencySince.current = sentAt;
        const v = Math.max(1, Math.round(rtt));
        setLatency(v);
        latRef.current = v;
        latAtRef.current = performance.now();
      },
      onIdle: () => setStatus("idle"),
      onScreen: (avail) => setScreenOk(avail),
      onInputState: (ready,error,secureText) => {
        setInputOk(ready);
        if (typeof secureText === "boolean") setSecureKeyboardAvailable(secureText);
        if(error)showToast(`${tr("inputPrefix")} ${error}`);
      },
      onHostState: locked => {
        if (hostLockedRef.current === true && locked !== true) {
          if (inputRef.current) inputRef.current.value = "";
          lastVal.current = ""; compositionStartRef.current = "";
        }
        if (locked !== false) setSuggestion("");
        hostLockedRef.current = locked; setHostLocked(locked);
      },
    }, () => {
      // Geometry for every input event. Returning {} here is not harmless: the agent's
      // ValidateEnvelope REQUIRES content and source on every absolute event and silently rejects
      // the ones without them — the live log has "Rejected input 'click': invalid remote content
      // geometry" to prove it. So a tap before the first frame lands was thrown away, and while the
      // video was broken there WAS no first frame, which is how "the screen does not respond to
      // touch" and "there is no picture" turned out to be the same outage twice.
      //
      // There is no reason to be frameless-blind: the agent tells us the desktop size in `hello`, so
      // the source dimensions are known before any pixel arrives, and the canvas rect is always
      // measurable. Fall back to those and the click lands where the user aimed it.
      const c = canvasRef.current;
      if (!c) return {};
      const r = c.getBoundingClientRect();
      const f = frameRef.current;
      const l = computeLayout();
      if (f && l) {
        return { content:{left:l.ox,top:l.oy,width:l.dispW,height:l.dispH},
          canvas:{left:r.left,top:r.top,width:r.width,height:r.height}, source:drawableSize(f) };
      }
      const src = screenSizeRef.current;
      if (!src.w || !src.h || r.width <= 0 || r.height <= 0) return {};
      // No frame yet: the whole canvas IS the content, letterboxed to the desktop's aspect ratio the
      // same way computeLayout would do it once a frame exists — including the quarter turn, so the
      // very first taps of a session land where they were aimed rather than transposed.
      const rot = shouldRotate(src.w, src.h);
      const sw = rot ? src.h : src.w, sh = rot ? src.w : src.h;
      const base = Math.min(r.width / sw, r.height / sh);
      const dispW = sw * base, dispH = sh * base;
      return { content:{left:(r.width-dispW)/2, top:fitTop(r.width, r.height, dispH), width:dispW, height:dispH},
        canvas:{left:r.left,top:r.top,width:r.width,height:r.height}, source:src };
    });
    connRef.current = conn;
    conn.setWatching(watchingRef.current && !document.hidden);
    conn.connect();

    const gest = new GestureController(canvas, toNorm, () => view.current.zoom, {
      dismissContext: () => conn.keyTap("Escape"),
      click: (b, x, y) => {
        resetTypingContext();
        if (modeRef.current === "trackpad" && cursorEmbeddedRef.current) conn.clickCurrent(b);
        else conn.click(b, x, y);
        // Tapping a DIFFERENT field while the keyboard is up should bring that field into view, not
        // leave the viewer looking at the last one. Deferred a frame so the click lands first and
        // the cursor position this reads is the one the user just chose.
        if (kbOpenRef.current) requestAnimationFrame(() => focusCursor());
      },
      dblclick: (x, y) => {
        resetTypingContext();
        if (modeRef.current === "trackpad" && cursorEmbeddedRef.current) conn.dblclickCurrent();
        else conn.dblclick(x, y);
      },
      moveCursor: (x, y) => conn.move(x, y),
      moveRelative: (dx, dy) => conn.moveRelative(dx, dy),
      dragStart: (x, y) => {
        resetTypingContext();
        relativeDragRef.current = modeRef.current === "trackpad" && cursorEmbeddedRef.current;
        if (relativeDragRef.current) conn.downCurrent("left");
        else conn.down("left", x, y);
      },
      dragMove: (x, y) => conn.move(x, y),
      dragEnd: (x, y) => {
        if (relativeDragRef.current) conn.upCurrent("left");
        else conn.up("left", x, y);
        relativeDragRef.current = false;
      },
      // GestureController reports finger travel. The remote input contract reports wheel travel:
      // positive Y scrolls down. Natural scrolling means the content follows the finger, so an
      // upward finger movement (negative dy) must become a positive wheel delta.
      scroll: (dx, dy) => {
        const direction = naturalScrollRef.current ? -1 : 1;
        conn.scroll(dx * scrollSensitivityRef.current * direction,
                    dy * scrollSensitivityRef.current * direction);
      },
      zoomAt: (factor, fx, fy) => {
        const before = toNorm(fx, fy);
        view.current.zoom = Math.min(5, Math.max(minZoom(), view.current.zoom * factor));
        const l = computeLayout(), c = canvasRef.current;
        if (l && c) {
          // Keep the pixel that was under the fingers under the fingers. Projected rather than
          // multiplied out, so the anchor holds in a rotated view too.
          const r = c.getBoundingClientRect();
          const p = projectPoint(before.x, before.y,
            { left: l.ox, top: l.oy, width: l.dispW, height: l.dispH }, l.rot);
          view.current.panX += (fx - r.left) - p.x;
          view.current.panY += (fy - r.top) - p.y;
        }
        clampPan();
        drawEpochRef.current++;
      },
      panBy: (dx, dy) => { view.current.panX += dx; view.current.panY += dy; clampPan(); drawEpochRef.current++; },
      cursorAt: (x, y) => { cursorNorm.current = { x, y }; drawEpochRef.current++; },
      haptic: () => {if(hapticsRef.current)navigator.vibrate?.(8);},
      zoomToggleAt: (fx, fy) => zoomToggleAt(fx, fy),
    }, () => mouseSensitivityRef.current, inContent, canPan,
       () => computeLayout()?.rot ?? false, () => cursorEmbeddedRef.current);
    gest.setMode(modeRef.current);
    gestureRef.current = gest;

    // The real-mouse/real-keyboard path. Constructed always, attached only in "desktop" mode (the
    // effect below), because its window-level keydown listener would otherwise steal every
    // keystroke from the phone's hidden-textarea path.
    const desk = new DesktopInput(canvas, toNorm, {
      move: (x, y) => conn.move(x, y),
      moveRelative: (dx, dy) => conn.moveRelative(dx * mouseSensitivityRef.current, dy * mouseSensitivityRef.current),
      down: (b, x, y) => {
        if (desktopRef.current?.pointerLocked) {
          relativeDesktopButtons.current.add(b);
          conn.downCurrent(b);
        } else conn.down(b, x, y);
      },
      up: (b, x, y) => {
        if (relativeDesktopButtons.current.delete(b)) conn.upCurrent(b);
        else conn.up(b, x, y);
      },
      // THE WIRE'S SIGN IS "POSITIVE Y SCROLLS DOWN", AND THIS USED TO SEND THE OPPOSITE.
      //
      // This line was `conn.scroll(dx, -dy)`, justified by "both backends consume the opposite
      // vertical convention at their injection boundary". They do — and InputInjector.Scroll is
      // where that conversion already happens ("dx/dy arrive in wheel notches, positive = right /
      // down"; it hands the portal `dy * PixelsPerNotch` and the uinput fallback `-y`, because
      // libinput/wl_pointer axis is positive-down while evdev REL_WHEEL is positive-up). Flipping
      // it a second time here made every real mouse scroll BACKWARDS: a wheel turned down moved
      // the remote page up.
      //
      // The two input paths prove it against each other. Measured on the production bundle in
      // Chromium against the same wire (tests/browser-input.test.mjs "wheel and swipe agree"):
      //
      //     swipe a finger UP  (natural scrolling: content follows the finger, so this is
      //                         "scroll down")            ->  dy = +0.42   <- always was correct
      //     turn the wheel DOWN (deltaY +100, also "scroll down") ->  dy = -6.67   <- backwards
      //
      // One intent, two signs. desktop.ts deliberately does no inversion of its own ("A wheel
      // already reports the direction the user turned it"), so the fix is to stop inverting here
      // and let the one conversion that belongs to the backend stay in the backend.
      //
      // Horizontal was never wrong and is unchanged: positive is right on every side of this.
      scroll: (dx, dy) => conn.scroll(dx, dy),
      keyCode: (code, down, produced) => conn.keyCode(code, down, produced),
      text: (v) => conn.text(v),
      cursorAt: (x, y) => { cursorNorm.current = { x, y }; drawEpochRef.current++; },
      pasteIntent: () => { pasteIntentAt.current = performance.now(); armPasteFallback(); },
    }, () => scrollSensitivityRef.current, () => pointerLockRef.current, inContent);
    desktopRef.current = desk;
    if (modeRef.current === "desktop") desk.attach();

    const fpsTimer = window.setInterval(() => {
      setFps(fpsCount.current);
      fpsCount.current = 0;
      // Preserve the overdue measurement for the quality ladder.
      if (latAtRef.current && performance.now() - latAtRef.current > LADDER.PONG_STALE_MS) setLatency(0);
    }, 1000);
    // No "Turn your phone sideways for a full-size desktop" nag on every portrait launch: nagging
    // the user about how to hold their phone is exactly the kind of pushiness the owner asked to be
    // rid of. The picture follows the phone (see shouldRotate); if they want it bigger they turn the
    // phone or pick 🔒 Sideways, on their own terms.
    //
    // What replaces it is said once, ever, and is about the thing that is genuinely not guessable:
    // the gesture. Two fingers do three different jobs here and none of them is discoverable by
    // looking, so the one hint that earns its space is the one naming them.
    let gestureHintTimer: number | null = null;
    let seenGestureHint = false;
    try { seenGestureHint = !!localStorage.getItem("moremote.seenGestureHint"); } catch { /* private mode */ }
    if (!seenGestureHint) {
      try { localStorage.setItem("moremote.seenGestureHint", "1"); } catch { /* private mode */ }
      gestureHintTimer = window.setTimeout(
        () => showToast(tr("gestureHelp")), 1400);
    }

    return () => {
      disposed = true;
      if (h264RetryTimer.current) window.clearTimeout(h264RetryTimer.current);
      h264RetryTimer.current = null;
      h264Ref.current?.reset();
      h264Ref.current = null;
      jpegRef.current?.reset();
      jpegRef.current = null;
      cancelAnimationFrame(raf);
      window.clearInterval(fpsTimer);
      if (gestureHintTimer) window.clearTimeout(gestureHintTimer);
      if (refreshTimerRef.current) window.clearTimeout(refreshTimerRef.current);
      refreshTimerRef.current = null;
      if (toastTimer.current) window.clearTimeout(toastTimer.current);
      toastTimer.current = null;
      window.removeEventListener("resize", resize);
      window.removeEventListener("orientationchange", resize);
      gest.destroy();
      desk.destroy();
      desktopRef.current = null;
      conn.disconnect();
      const f = frameRef.current;
      if (f && "close" in f) (f as ImageBitmap).close();
      frameRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  /**
   * Stop the stream while nobody is looking, and pick it back up cleanly.
   *
   * A hidden tab does not close its socket: the browser throttles rAF and timers to almost nothing
   * while the WebSocket keeps delivering at full rate, so frames pile up in a receive buffer the
   * page is not draining. Caught on the live machine on a tab that had merely been switched away
   * from — `ss -tn` reported Recv-Q 7301038, seven megabytes of desktop nobody watched. Returning to
   * that tab means several seconds of the past playing out before the present arrives, which is
   * precisely the "it freezes and then everything happens at once" report. On a phone the same thing
   * is battery and mobile data spent on a screen that is in a pocket, and it is why the remote makes
   * a phone hot.
   *
   * Three things happen on hide, and each is doing different work:
   *   - the agent is told nobody is watching, which (once every viewer agrees) tears the encode
   *     pipeline down and stops the compositor copying frames at all;
   *   - the H.264 decoder is SUSPENDED: closed, and fed nothing until the page is shown again.
   *     Merely resetting it reopened a decoder on the next keyframe while still hidden, and a phone
   *     refuses to decode for a page it has put away — two errors, and the room fell to JPEG (see
   *     H264Stream.suspend). Both hide events do this: iOS fires pagehide, not visibilitychange,
   *     when the app switcher sends Safari away;
   *   - nothing else. In particular the socket stays open, so the session, the token and the input
   *     path all survive a glance at another app.
   *
   * On show, the reverse plus a keyframe request: the pipeline has to start from an IDR, and asking
   * is far cheaper than waiting up to a full GOP staring at a frozen picture.
   */
  useEffect(() => {
    const onHide = () => {
      resetLatency();
      detailProbeRef.current = { good: 0, bad: 0, responsive: false };
      decodedAtRef.current = 0; receivedAtRef.current = 0;
      watchingRef.current = false;
      connRef.current?.setWatching(false);
      resetVideo();
      h264Ref.current?.suspend();
      gestureRef.current?.cancelAll();
      desktopRef.current?.releaseAll();
    };
    const onShow = () => {
      // pageshow can be delivered while another tab is still in front.
      if (document.hidden) return;
      watchingRef.current = workspaceRef.current !== "touchpad";
      if (watchingRef.current) h264Ref.current?.resume();
      const conn = connRef.current;
      if (!conn) return;
      resetLatency();
      conn.setWatching(watchingRef.current);
      if (watchingRef.current) conn.requestKeyframe();
      // iOS suspends the PWA whole while it is away, and the server has usually aborted the
      // socket by the time we return — but the phone's own object still reads OPEN. Probe it:
      // proof of life within 2s or it is closed and the reconnect runs NOW, instead of the
      // user staring at a frozen desktop for the full stall watchdog.
      conn.probe();
      // The canvas still holds the last frame from before, and the first new one may be a moment
      // away; repaint so the letterboxing is right for whatever size we came back at.
      drawEpochRef.current++;
    };
    const onVis = () => document.hidden ? onHide() : onShow();
    const onOnline = () => {
      if (!document.hidden) connRef.current?.probe();
    };
    // iOS fires pagehide rather than visibilitychange when Safari is backgrounded from the app
    // switcher. Same intent, different name; both are wired, and both are removed.
    document.addEventListener("visibilitychange", onVis);
    window.addEventListener("pagehide", onHide);
    window.addEventListener("pageshow", onShow);
    window.addEventListener("online", onOnline);
    return () => {
      document.removeEventListener("visibilitychange", onVis);
      window.removeEventListener("pagehide", onHide);
      window.removeEventListener("pageshow", onShow);
      window.removeEventListener("online", onOnline);
    };
  }, []);

  /**
   * COPY ON YOUR COMPUTER, PASTE INTO THE REMOTE — with the keys you already use.
   *
   * Ctrl+V is not forwarded as a chord (see DesktopInput.onKeyDown). Instead the browser's own
   * `paste` event delivers what is on the LOCAL clipboard, that text is pushed to the remote's
   * clipboard, and only then is Ctrl+V pressed over there. The result is what the user expected the
   * first time: the thing they copied here appears in the window they are looking at.
   *
   * Images use the same ordered path as text: upload image/* first, then emit the remote Paste.
   * If the browser exposes no clipboard payload at all, the bounded fallback still forwards the
   * chord. If a payload IS exposed but its transfer fails, we do not paste stale remote content.
   */
  const PASTE_WAIT_MS = 140;
  const pasteIntentAt = useRef(0);
  const pasteTimer = useRef<number | null>(null);

  const armPasteFallback = useCallback(() => {
    if (pasteTimer.current) window.clearTimeout(pasteTimer.current);
    pasteTimer.current = window.setTimeout(() => {
      pasteTimer.current = null;
      if (!pasteIntentAt.current) return;
      pasteIntentAt.current = 0;
      connRef.current?.combo(["Control", "V"]);   // the old behaviour, unchanged
    }, PASTE_WAIT_MS);
  }, []);

  useEffect(() => {
    if (mode !== "desktop") return;
    const onPaste = async (e: ClipboardEvent) => {
      // Only when the viewer actually asked for a paste on the REMOTE. A paste into the app's own
      // "Send text" box, or into the PIN field, is that field's business and must not be hijacked.
      if (!pasteIntentAt.current || performance.now() - pasteIntentAt.current > 1500) return;
      const items = Array.from(e.clipboardData?.items ?? []);
      const image = items.find((item) => item.kind === "file" && item.type.startsWith("image/"))?.getAsFile();
      const text = e.clipboardData?.getData("text") ?? "";
      if (!image && !text) return;                // let the fallback forward the chord
      e.preventDefault();
      pasteIntentAt.current = 0;
      if (pasteTimer.current) { window.clearTimeout(pasteTimer.current); pasteTimer.current = null; }
      setClipboardBusy(image ? tr("sendingImage") : tr("sendingText"));
      try {
        if (image) await setClipboardImage(token, image);
        else await setClipboard(token, text);
        // Ordering is load-bearing: Paste before the await used the previous PC clipboard.
        connRef.current?.combo(["Control", "V"]);
        showToast(image ? tr("imagePastedPc") : tr("textPastedPc"));
      } catch {
        showToast(image ? tr("imageSendFailedNothingPasted") : tr("textSendFailedNothingPasted"));
      } finally {
        setClipboardBusy("");
      }
    };
    window.addEventListener("paste", onPaste);
    return () => window.removeEventListener("paste", onPaste);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode, token]);

  /**
   * Which shape the reserved controller track has: a bottom dock (portrait phone) or a side rail
   * (a computer, a wide landscape window, a phone on its side).
   *
   * styles.css PLACES the track with these exact queries and this effect only mirrors the answer
   * for what CSS cannot say — the toolbar's aria-orientation and the vertical mode switch. One
   * exported constant, POINTER_BAR_QUERY, so the two can never disagree about which wall the
   * controls are on (test_remote_toolbar_edge.py holds both halves to it).
   *
   * The track is permanent now. It used to fade after six seconds and come back through a hover
   * strip or a "Controls" handle — but the track stayed reserved while hidden, so hiding bought
   * no pixels, and the way back was one more thing to learn. A calm, always-present dock is both
   * simpler and exactly as large as the picture allows: in portrait the 16:9 picture is limited
   * by width, and on a phone on its side by height, so the dock and the rail sit in space the
   * picture could never have used.
   */
  const [rail, setRail] = useState(false);
  useEffect(() => {
    const queries = [window.matchMedia(POINTER_BAR_QUERY), window.matchMedia(SHORT_LANDSCAPE_QUERY)];
    const update = () => setRail(queries.some((q) => q.matches));
    update();
    for (const q of queries) q.addEventListener?.("change", update);
    window.addEventListener("resize", update);
    return () => {
      for (const q of queries) q.removeEventListener?.("change", update);
      window.removeEventListener("resize", update);
    };
  }, []);

  useEffect(() => {
    gestureRef.current?.setMode(mode);
    connRef.current?.setInputMode(mode);
    // Exactly one of the two input layers is live at a time. Detaching also releases whatever the
    // remote currently thinks is held, so switching modes mid-drag cannot leave a button down.
    const desk = desktopRef.current;
    if (!desk) return;
    if (workspace !== "touchpad" && mode === "desktop" && !sheet && !powerConfirm && !kbOpen && status === "live")
      desk.attach();
    else desk.detach();
  }, [mode, sheet, powerConfirm, kbOpen, status, workspace]);

  useEffect(() => {
    gestureRef.current?.cancelAll();
    desktopRef.current?.releaseAll();
    watchingRef.current = workspace !== "touchpad" && !document.hidden;
    connRef.current?.setWatching(watchingRef.current);
    connRef.current?.setInputMode(workspace === "touchpad" ? "trackpad" : mode);
    if (watchingRef.current) {
      h264Ref.current?.resume();
      connRef.current?.requestKeyframe();
    } else {
      detailProbeRef.current = { good: 0, bad: 0, responsive: false };
      decodedAtRef.current = 0; receivedAtRef.current = 0;
      resetVideo();
      h264Ref.current?.suspend();
    }
  }, [workspace]);

  // Load the file listing whenever the Files sheet opens (avoids a race with the sheet mount).
  useEffect(() => {
    if (sheet !== "transfer" || transferTab !== "files") return;
    let cancelled = false;
    setFileBusy(true);
    listFiles(token, fileList?.path ?? null)
      .then((l) => { if (!cancelled) setFileList(l); })
      .catch(() => { if (!cancelled) showToast(tr("folderOpenFailed")); })
      .finally(() => { if (!cancelled) setFileBusy(false); });
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sheet, transferTab, token]);

  /**
   * TYPING ON A PHONE, AND WHY THIS IS NOT A LAYOUT PROBLEM.
   *
   * WHAT IT USED TO DO. When the keyboard came up, the canvas was shrunk to the band left above it
   * (`canvas.style.height = vv.height - barH`) so that nothing was hidden. That sounds right and it
   * is the source of both complaints:
   *
   *   - THE PICTURE CHOKES. A 390x844 phone with a 336px keyboard leaves a 390x416 band, and a 16:9
   *     desktop fitted into that is a 390x219 stamp — or, turned, a 234x416 sliver. The desktop's
   *     text was already 4x too small to read at full height; in a third of the height it is not
   *     text, it is texture. You cannot type into something you cannot read.
   *   - IT FLIPS. That band is often WIDER THAN IT IS TALL (on a 375x667 phone: 375x315), and the
   *     automatic rotation rule reads "wider than tall" as "landscape, stop turning the picture". So
   *     tapping a text box rotated the whole desktop a quarter turn, and dismissing the keyboard
   *     rotated it back.
   *
   * WHAT IT DOES NOW. The canvas keeps its full size and the PICTURE moves instead:
   *
   *   1. the rotation is latched, so nothing flips while you are mid-sentence;
   *   2. `kbInsetRef` records how much of the bottom is covered, which is what buys clampPan the
   *      extra upward travel to lift a fitted picture clear of the keyboard;
   *   3. the view zooms to a readable magnification and centres on the cursor — the one place on
   *      the desktop that matters while typing is where the caret is;
   *   4. all of it is put back exactly as it was when the keyboard closes.
   *
   * The whole screen stays the whole screen; the part you are working on comes to meet you.
   */
  useEffect(() => {
    const vv = window.visualViewport;
    if (!vv) return;
    const update = () => {
      const bar = kbbarRef.current;
      const canvas = canvasRef.current;
      if (!canvas) return;
      const kb = Math.max(0, window.innerHeight - vv.height - vv.offsetTop);
      if (bar) bar.style.transform = kbOpen ? `translateY(${-kb}px)` : "";
      const barH = bar?.offsetHeight ?? 92;
      // The canvas is deliberately NOT resized here any more; see the note above. What the rest of
      // the layout needs is not a smaller surface but an honest number for how much of it is buried.
      kbInsetRef.current = kbOpen ? Math.min(kb + barH, canvas.clientHeight * 0.75) : 0;

      // ASSIGNING canvas.width WIPES THE CANVAS — WHICH IS WHY THIS USED TO GO BLACK.
      //
      // Two bugs sat in the four lines this replaces, and together they made the picture disappear.
      //
      // First, the backing store was re-assigned on EVERY call, and this handler is wired to
      // visualViewport's `scroll` as well as its `resize` — so on iOS it fires while the address bar
      // slides, while the page rubber-bands, and on every keystroke that moves the keyboard. Writing
      // canvas.width is a full reallocate-and-clear even when the value is identical, so the picture
      // was being erased dozens of times a second for no reason at all.
      //
      // Second, and this is what made the erase permanent: the draw loop only repaints when
      // drawEpoch has moved, and nothing here moved it. So after the wipe the loop looked at an
      // unchanged epoch and returned immediately, leaving the cleared surface on screen until the
      // next FRAME arrived from the server. On a still desktop — which is most of the time, because
      // the capture is damage-driven and a screen nobody is changing produces no frames at all —
      // "the next frame" can be a long time coming. Open the keyboard on a quiet desktop and the
      // screen went black and stayed black.
      //
      // So: resize only when the pixel size genuinely changed, and invalidate unconditionally, since
      // even a pure CSS height change means the letterboxing has to be recomputed.
      const dpr = Math.min(window.devicePixelRatio || 1, MAX_DPR);
      const w = Math.round(canvas.clientWidth * dpr);
      const h = Math.round(canvas.clientHeight * dpr);
      if (w > 0 && h > 0 && (canvas.width !== w || canvas.height !== h)) {
        canvas.width = w;
        canvas.height = h;
        canvas.getContext("2d")?.setTransform(dpr, 0, 0, dpr, 0, 0);
      }
      // Keep the caret above the keyboard as the keyboard's own height changes — it does, on both
      // platforms, when a suggestion strip appears or an emoji panel opens.
      if (kbOpen) focusCursor();
      clampPan();   // the visible area just changed; see the note in resize()
      drawEpochRef.current++;
    };
    vv.addEventListener("resize", update);
    vv.addEventListener("scroll", update);
    update();
    return () => { vv.removeEventListener("resize", update); vv.removeEventListener("scroll", update); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [kbOpen]);

  /**
   * Bring the remote cursor into the band the keyboard has not covered, at a size you can read.
   *
   * ZOOM. At "fit" on a phone the desktop is reduced about four times, which is fine for finding a
   * window and useless for reading the line you are typing. ZOOM_SNAP (2.2x) is the same
   * magnification the two-finger double-tap uses, so "readable" means one thing in this app rather
   * than two. It only ever zooms IN — a viewer who had already pinched closer keeps their zoom.
   *
   * PLACEMENT. 0.42 of the free band, not 0.5: text sits ABOVE the caret, so leaving a little more
   * room below it puts the line you are writing and the two lines you just wrote all on screen.
   */
  const KB_FOCUS_Y = 0.42;
  const focusCursor = () => {
    // Embedded relative control has no absolute cursor telemetry to center on.
    if (cursorEmbeddedRef.current && modeRef.current === "trackpad") return;
    const c = canvasRef.current;
    if (!c) return;
    const band = Math.max(80, c.clientHeight - kbInsetRef.current);
    if (typingZoomRef.current) {
      view.current.zoom = Math.min(5, Math.max(view.current.zoom, minZoom() * ZOOM_SNAP));
    }
    const l = computeLayout();
    if (!l) return;
    const p = projectPoint(cursorNorm.current.x, cursorNorm.current.y,
      { left: l.ox, top: l.oy, width: l.dispW, height: l.dispH }, l.rot);
    view.current.panX += c.clientWidth / 2 - p.x;
    view.current.panY += band * KB_FOCUS_Y - p.y;
    clampPan();
    drawEpochRef.current++;
  };

  /**
   * Enter and leave the typing mode. Called from the two buttons, NOT from an effect on `kbOpen`.
   *
   * WHY NOT AN EFFECT, WHICH IS WHERE THIS WAS AND WHY THE RESTORE SILENTLY DID NOTHING
   *
   * Both this and the visualViewport handler above key off `kbOpen`, and React runs effects in the
   * order they are declared. The viewport one is declared first, so on open it ran first, called
   * focusCursor(), and zoomed — and only THEN did this one run and save "the view to put back",
   * which by that point was the zoomed view. Closing the keyboard restored the magnification it was
   * supposed to undo, and the viewer was left at 2.2x on a random part of the desktop with no way
   * back but a manual reset.
   *
   * The user's press is the only moment that unambiguously precedes every consequence of it. Saving
   * and restoring there removes the ordering question rather than answering it.
   */
  const enterTyping = () => {
    if (!kbSavedView.current) kbSavedView.current = { ...view.current };
    // Latch the rotation while the viewport still has the shape the user can see; see kbRotLatch.
    const f = frameRef.current;
    if (f) { const s = drawableSize(f); kbRotLatch.current = shouldRotate(s.w, s.h); }
  };

  const leaveTyping = () => {
    kbRotLatch.current = null;
    kbInsetRef.current = 0;
    const saved = kbSavedView.current;
    kbSavedView.current = null;
    if (saved) view.current = saved;
    clampPan();
    drawEpochRef.current++;
  };

  // ---------- settings (quality + view) ----------
  // Read the preset through a ref: onHello is wired once, so closing over presetIdx directly
  // would make every reconnect re-send the preset that was selected on first render.
  /** Measure the physical pixels occupied by the view. The selected quality preset remains the
   * encode ceiling even at 100% or while zoomed; changing the view cannot silently turn Data
   * Saver into a 2560px stream. The measurement may reduce width below that ceiling. */
  const displayWidthPx = () => {
    const c = canvasRef.current;
    if (!c) return 0;
    const dpr = Math.min(window.devicePixelRatio || 1, MAX_DPR);
    const l = computeLayout();
    // Before the first frame there is no layout; fit the known desktop size into the canvas the same
    // way, so the very first settings push is already the right size instead of a guess to be undone.
    let alongSourceWidth: number;
    if (l) alongSourceWidth = l.rot ? l.dispH : l.dispW;
    else {
      // ...and the estimate has to account for the quarter turn too, or the first request and the
      // one that replaces it a second later disagree — and every disagreement is a pipeline rebuild
      // the user watches as a blank screen. Measured before this branch knew about rotation, one
      // connection produced "Video stream: 974x548" immediately followed by "1366x768": two builds,
      // for one viewer, whose size never actually changed. `hello` carries the desktop's dimensions,
      // so there is nothing here that has to be guessed.
      const src = screenSizeRef.current;
      const cw = c.clientWidth, ch = c.clientHeight;
      if (!src.w || !src.h || cw <= 0 || ch <= 0) return 0;
      const rot = shouldRotate(src.w, src.h);
      const sw = rot ? src.h : src.w, sh = rot ? src.w : src.h;
      const base = Math.min(cw / sw, ch / sh);
      alongSourceWidth = rot ? sh * base : sw * base;
    }
    return Math.ceil(alongSourceWidth * dpr);
  };

  /**
   * How far the automatic ladder may climb.
   *
   * AUTO_MAX_PRESET is Sharp on every viewer. RTT measures round-trip delay, not available
   * bandwidth; a 4K display does not turn a low-latency 5 Mbit/s link into an Ultra-capable one.
   * Ultra remains available as an explicit choice, where its bitrate is a decision rather than a
   * guess made by the control loop.
   *
   * And the HOST gets a vote it never had. Every input to this decision used to be measured on
   * the phone — its cores, its memory, its link — while the thing doing the encoding sat at the
   * other end with a published opinion nobody read. `hello.encode` carries it now; see
   * hostMaxPreset. It bounds the automatic ladder only: choosing Sharp by hand on a host that
   * says 720p still gets Sharp, because a preset button that quietly does nothing is a defect.
   */
  const autoMaxPreset = () => autoPresetLimit(QUALITY_PRESETS, hostEncodeRef.current,
    AUTO_MAX_PRESET, deviceHints, detailProbeRef.current.responsive,
    view.current.zoom > 1.2 || viewModeRef.current === "actual" || displayWidthPx() >= 1400);

  /** The last width we asked for, and when — the dead band and the floor that protect the helper. */
  const lastPushedWidth = useRef(0);
  const lastWidthPushAt = useRef(0);

  const requestedSettings = () => {
    const preset = QUALITY_PRESETS[presetIdxRef.current] ?? QUALITY_PRESETS[1];
    // The weak-link rung replaces the preset's numbers wholesale, and it wins over "100%" and
    // zoom as well: on that link the question is whether the pointer still answers, not detail.
    const lean = autoRef.current && weakRef.current;
    const p = lean ? { ...preset, ...WEAK_LINK } : preset;
    // Layout and bandwidth are separate choices. Zoom or 100% must not silently turn
    // manual Data Saver's 1024 px stream into Ultra. Ultra remains an explicit choice.
    const limit = presetEncodeCeiling(p.width, hostEncodeRef.current, autoRef.current);
    const ceiling = fitEncodeWidth(limit, autoRef.current ? hostEncodeRef.current : null,
      dimensions.current ?? screenSizeRef.current);
    const shown = displayWidthPx();
    // A zero means we could not measure right now (no canvas, no size, a frame mid-relayout). That
    // is NOT a request for full size — treating it as one made the encode width ping-pong between
    // the fitted size and the ceiling, and every leg of that is a pipeline rebuild the viewer sees
    // as the screen cutting out. See encodeWidth() for the measured sequence and why it also cost
    // the room H.264 on every single session.
    //
    // Keep text legible up to the available host budget.
    return { p, lean, width: encodeWidth(shown, ceiling, lastPushedWidth.current), ceiling };
  };

  const pushSettings = () => {
    const { p, lean, width } = requestedSettings();
    if (width !== lastPushedWidth.current) lastWidthPushAt.current = Date.now();
    lastPushedWidth.current = width;
    // The owner's frame-rate choice rides on top of the resolution; the weak-link rung keeps its own.
    const fps = effectiveFps(p.fps, fpsPrefRef.current, lean);
    setStream({ width, fps, quality: p.quality });
    connRef.current?.settings(p.quality, fps, width, Math.min(1, width / 2560));
  };
  // `orient` belongs here: turning the picture swaps which of the source's axes runs across the
  // screen, so the number of encoded pixels this viewer can show changes with it.
  useEffect(() => { pushSettings(); /* eslint-disable-next-line */ }, [auto, presetIdx, viewMode, orient, weak, fpsPref]);

  /**
   * Re-ask when the size the picture is drawn at has genuinely moved.
   *
   * Every settings push that changes the width costs the helper a full GStreamer teardown and
   * rebuild (~200ms with no picture, then a fresh IDR), so this must never chase a pinch frame by
   * frame. Two guards: a 12% dead band, which is well inside "you would not notice the difference"
   * and well outside ordinary rounding; and a 1.5s floor, which is longer than any burst of resize
   * events a rotation or an address bar can produce.
   */
  useEffect(() => {
    const id = window.setInterval(() => {
      if (!connRef.current?.open) return;
      // Compare wire widths, not raw viewport pixels. A capped or zoomed
      // viewer must not resend identical settings every two seconds.
      const { width, ceiling } = requestedSettings();
      const prev = lastPushedWidth.current;
      if (prev > 0 && prev <= ceiling && Math.abs(width - prev) / prev < 0.12) return;
      if (Date.now() - lastWidthPushAt.current < 1500) return;
      lastWidthPushAt.current = Date.now();
      pushSettings();
    }, 700);
    return () => window.clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Auto quality: adapt to the network using round-trip latency (RTT). We deliberately do NOT
  // use fps — with identical-frame skipping, a still screen sends few frames, which is not lag.
  //
  // WHY THIS IS NOT A ONE-LINE THRESHOLD ANY MORE
  //
  // It was, and the loop it made was self-sustaining. Climbing to a richer preset raises the encode
  // cost and the bitrate, which raises the RTT, which trips the drop threshold, which lowers the RTT,
  // which trips the climb threshold — for ever. A preset change costs the server a full pipeline
  // rebuild, so the oscillation was not a cosmetic wobble: it was a stream that never held a keyframe.
  //
  // Three things make a control loop like this stable, and it had none of them:
  //   * a DEAD BAND wide enough that one step cannot carry the measurement across it (120..250 was
  //     narrower than the latency change a step itself causes);
  //   * CONSECUTIVE agreeing samples, so a single jittery ping cannot move anything — and on a
  //     Tailscale DERP relay the jitter is routinely 33..93ms all by itself;
  //   * a COOLDOWN after acting, so the loop observes the consequence of its last move before making
  //     another. Climbing needs a longer one than dropping: being slow to give someone more quality
  //     costs them nothing, being slow to relieve a struggling link costs them the session.
  //
  // The thresholds and the decision itself live in quality.ts (ladderTick, LADDER), where they are
  // tested; what stays here is when to ask and what to do with the answer. Two additions for a weak
  // link: a pong that is four seconds overdue counts as a slow one, and past Data saver the ladder
  // takes the weak-link rung (WEAK_LINK) instead of having nowhere left to go.
  const inputBurstAtRef = useRef(0);
  const autoStateRef = useRef({ up: 0, down: 0, last: 0 });
  useEffect(() => {
    if (!auto) {
      weakRef.current = false;
      setWeak(false);
      return;
    }
    autoStateRef.current = { up: 0, down: 0, last: Date.now() };
    const id = window.setInterval(() => {
      // Injection bursts (typing, drags) load the compositor and briefly inflate
      // RTT. That is the session working, not the network failing — stepping the
      // picture down on it is why quality cratered exactly while typing.
      // A suspended page or a socket between connections has no pongs for reasons that are not
      // the link; its silence must not be read as a collapse.
      if (document.hidden || !connRef.current?.open || !watchingRef.current) return;
      const pongAge = latAtRef.current ? performance.now() - latAtRef.current : 0;
      sampleDetailProbe(detailProbeRef.current, latRef.current, pongAge,
        Math.max(0, receivedAtRef.current - decodedAtRef.current),
        decodedAtRef.current > 0 && performance.now() - decodedAtRef.current < LADDER.PONG_STALE_MS);
      // Ordinary interaction jitter is not congestion. A stale/severe pong
      // must still relieve the stream even while the owner is typing.
      if (Date.now() - inputBurstAtRef.current < 1500 &&
          latRef.current < LADDER.SEVERE_MS && pongAge < LADDER.PONG_STALE_MS) return;
      const cap = autoMaxPreset();
      if (presetIdxRef.current > cap) { setPresetIdx(cap); return; }
      const move = ladderTick(autoStateRef.current, latRef.current, pongAge, Date.now(),
                              presetIdxRef.current, cap, weakRef.current);
      if (move === "down") setPresetIdx((idx) => Math.max(0, idx - 1));
      else if (move === "up") setPresetIdx((idx) => Math.min(autoMaxPreset(), idx + 1));
      else if (move === "weak") { weakRef.current = true; setWeak(true); showToast(tr("weakLinkOn")); }
      else if (move === "recover") { weakRef.current = false; setWeak(false); showToast(tr("weakLinkOff")); }
    }, LADDER.SAMPLE_MS);
    return () => window.clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [auto]);

  const selectPreset = (i: number) => { setPresetIdx(i); showToast(`${tr("qualityPrefix")} ${tr(QUALITY_LABEL_KEYS[i])} · ${QUALITY_PRESETS[i].detail}`); };
  /**
   * Turning the picture changes which way is "wide", so a pan and a zoom from the old orientation
   * mean nothing in the new one — reset them rather than clamp them into something arbitrary. The
   * settings push is what re-asks the encoder for the size the NEW layout will actually show.
   */
  const ORIENT_LABEL: Record<Orient, StringId> = {
    auto: "orientAutoToast",
    on: "orientOnToast",
    off: "orientOffToast",
  };
  const chooseOrient = (m: Orient) => {
    setOrient(m);
    orientRef.current = m;                    // the draw loop and the hit-test read the ref, now
    kbRotLatch.current = null;                // an explicit choice outranks a frozen one
    view.current = { zoom: 1, panX: 0, panY: 0 };
    // NONE of these three settings rotates the PHONE — they only decide how the picture is
    // drawn inside whatever the phone is doing. So every one of them also releases a
    // physical orientation lock, which gives the user a one-tap way out of a lock a
    // previously-installed version pinned at install time (see the unlock on startup).
    try {
      const so = (screen as any)?.orientation;
      if (so?.unlock) { so.unlock(); }
    } catch { /* nothing locked, or not permitted here */ }
    invalidate();
    showToast(tr(ORIENT_LABEL[m]));
  };

  const chooseView = (m: ViewMode) => {
    setViewMode(m);
    view.current = { zoom: m === "actual" ? 1 : 1, panX: 0, panY: 0 };
    invalidate();
    showToast(m === "fit" ? tr("fitToScreen") : tr("originalSize100"));
  };
  const zoomBy = (f: number) => { view.current.zoom = Math.min(5, Math.max(minZoom(), view.current.zoom * f)); clampPan(); invalidate(); };
  const resetZoom = () => { view.current = { zoom: 1, panX: 0, panY: 0 }; invalidate(); };

  /**
   * Snap between "the whole desktop" and "close enough to read", centred where the fingers were.
   *
   * There are only two magnifications anyone on a phone actually wants, and pinching between them is
   * a two-handed operation on a device usually held in one. 2.2x is the point at which 1080p-class
   * text on a 6" screen becomes readable rather than merely legible; going back is a single gesture
   * rather than the several pinches it takes to unwind one.
   *
   * Reads only refs, so the copy captured by the gesture controller on mount stays correct.
   */
  const ZOOM_SNAP = 2.2;
  const zoomToggleAt = (fx: number, fy: number) => {
    const c = canvasRef.current;
    const zoomedIn = view.current.zoom > minZoom() * 1.2;
    if (zoomedIn) {
      view.current = { zoom: minZoom(), panX: 0, panY: 0 };
    } else {
      const before = toNorm(fx, fy);
      view.current.zoom = Math.min(5, minZoom() * ZOOM_SNAP);
      const l = computeLayout();
      if (l && c) {
        const r = c.getBoundingClientRect();
        const p = projectPoint(before.x, before.y,
          { left: l.ox, top: l.oy, width: l.dispW, height: l.dispH }, l.rot);
        view.current.panX += (fx - r.left) - p.x;
        view.current.panY += (fy - r.top) - p.y;
      }
    }
    clampPan();
    invalidate();
  };

  // ---------- keyboard ----------
  useEffect(() => {
    // The owner can open the keyboard before the first host-state reply.
    // Prepare the real prompt once both that reply and native input are ready.
    if (kbOpen && hostLocked === true && secureKeyboardAvailable && status === "live") {
      connRef.current?.keyTap("Shift");
    }
  }, [kbOpen, hostLocked, secureKeyboardAvailable, status]);
  // A real visible input. Tapping it raises the iOS keyboard; we diff its value so typing
  // AND Backspace both work (the field must hold text for iOS to fire delete events).
  const openKeyboard = () => {
    enterTyping();          // before setKbOpen, so nothing has moved the view yet
    setKbOpen(true);
    // iOS needs focus inside the original tap. Unhide before React commits,
    // otherwise the closed bar's inert state rejects that synchronous focus.
    kbbarRef.current?.removeAttribute("inert");
    kbbarRef.current?.removeAttribute("aria-hidden");
    const el = inputRef.current;
    if (el) {
      // A reconnecting session may still hold an unsent draft.
      if (connRef.current?.open) resetTypingContext();
      el.focus();
    }
  };
  const closeKeyboard = () => {
    const el = inputRef.current;
    if (connRef.current?.open) resetTypingContext();
    // Nothing outside onCompositionEnd used to clear this, and a phone that dismisses its own
    // keyboard mid-word never sends one. While the latch is stuck true, onInput returns early and
    // EVERY keystroke is discarded silently: the field fills up and not one character reaches the
    // desktop. That is the shape of "typing from the phone just stopped working".
    composingRef.current = false;
    setMods(new Set());
    setKbOpen(false);
    el?.blur();
    leaveTyping();
  };
  /**
   * Keep the phone's keyboard OPEN when one of these buttons is pressed.
   *
   * THE BUG, WHICH IS MOST OF "I CANNOT TYPE ON THE PHONE". Every control in the keyboard bar is a
   * <button>, and on Android Chrome pressing a button moves focus away from the text field — which
   * closes the soft keyboard. So tapping Ctrl, or Esc, or an arrow key, or Backspace dismissed the
   * keyboard, and the user had to tap the field again for every single one. Sending Ctrl+C to the
   * remote desktop should not cost you your keyboard.
   *
   * It was guarded with `onMouseDown`, and that is the part that looks right and is not: on a touch
   * screen the compatibility mouse events are synthesised AFTER the touch has already moved focus,
   * so the handler runs too late to prevent anything. `pointerdown` is the first event in the
   * sequence and is the only one early enough. Preventing its default suppresses the focus change
   * (and the synthetic mouse events) while still delivering `click`, which is what these buttons
   * actually listen for.
   *
   * Spread onto every button in the bar rather than onto the bar itself: the shortcut row scrolls
   * sideways, and preventing the default on the scroll container would be preventing the scroll.
   */
  const keepFocus = { onPointerDown: (e: React.PointerEvent) => e.preventDefault() };

  const syncTypingDraft = () => {
    const el = inputRef.current;
    if (!el || !connRef.current?.open || composingRef.current) return;
    emitOps(lastVal.current, el.value);
    lastVal.current = el.value;
  };
  const resetTypingContext = () => {
    if (!connRef.current?.open) return;
    // A shortcut, remote click or caret move invalidates the phone's editable tail.
    // Commit any composition first, then stop autocorrect from rewriting an old field.
    const el = inputRef.current;
    if (composingRef.current && el) emitOps(lastVal.current, el.value);
    composingRef.current = false;
    compositionStartRef.current = "";
    lastVal.current = "";
    if (el) el.value = "";
  };
  const sendShortcut = (keys: string[]) => {
    const c = connRef.current; if (!c?.open) return;
    resetTypingContext();
    inputBurstAtRef.current = Date.now();
    c.combo(keys);
    setMods(new Set());
  };
  const sendKey = (key: string) => {
    const c = connRef.current; if (!c?.open) return;
    resetTypingContext();
    inputBurstAtRef.current = Date.now();
    if (mods.size > 0) { c.combo([...mods, key]); setMods(new Set()); } else c.keyTap(key);
  };
  const toggleMod = (m: string) => setMods((s) => { const n = new Set(s); n.has(m) ? n.delete(m) : n.add(m); return n; });

  // Both ordinary input and IME commits use the same Unicode-aware diff.
  const onInput = (event: React.FormEvent<HTMLInputElement>) => {
    const el = event.currentTarget, v = el.value, last = lastVal.current;
    const c = connRef.current;
    if (!c?.open) {
      if (secureTypingRef.current) { el.value = ""; lastVal.current = ""; }
      return;
    }
    if (composingRef.current || (event.nativeEvent as InputEvent).isComposing) return;
    inputBurstAtRef.current = Date.now();
    if (mods.size > 0 && v.startsWith(last) && v.length > last.length) {
      for (const ch of v.slice(last.length)) c.combo([...mods, ch]);
      setMods(new Set());
      el.value = ""; lastVal.current = "";
      return;
    }
    emitOps(last, v);
    lastVal.current = v;
    // Bound the context an autocorrection may rewrite.
    if (Array.from(v).length > 48) { el.value = ""; lastVal.current = ""; }
  };
  const onCompositionStart = () => {
    composingRef.current = true;
    compositionStartRef.current = lastVal.current;
  };
  /** Emit a diff as keystrokes, in order. One place, so both callers behave identically. */
  const emitOps = (before: string, after: string) => {
    const c = connRef.current;
    if (!c) return;
    for (const op of diffToOps(before, after)) {
      if (op.t === "text") {
        if (secureTypingRef.current) {
          if (!c.secretText(op.v)) showToast(tr("secureTypingUnavailable"));
        }
        else c.text(op.v);
      }
      else for (let i = 0; i < op.n; i++) c.keyTap(op.k);
    }
  };
  const onCompositionEnd = (_e: React.CompositionEvent<HTMLInputElement>) => {
    if (!composingRef.current) return; // a shortcut or reconnect retired this composition
    composingRef.current = false;
    if (!connRef.current?.open) {
      if (secureTypingRef.current) {
        if (inputRef.current) inputRef.current.value = "";
        lastVal.current = ""; compositionStartRef.current = "";
      }
      return;
    }
    const after = inputRef.current?.value ?? "";
    const before = compositionStartRef.current;
    // WAS: `after.startsWith(before) ? after.slice(before.length) : e.data`, which is correct only
    // for a composition that purely APPENDS. An iPhone Arabic keyboard breaks that twice a
    // sentence: a suggestion that REWRITES the stem took the `e.data` branch and sent the whole
    // composed word with no Backspaces for what it replaced ("السلام" in the field, "سلاالسلام" on
    // the desktop, and every later keystroke diffed against a baseline that no longer described
    // the remote); and backspacing through a marked word made `e.data` empty, so nothing was sent
    // at all and the word stayed on the desktop after it was gone from the phone.
    emitOps(before, after);
    lastVal.current = after;
    if (Array.from(after).length > 48) {
      if (inputRef.current) inputRef.current.value = "";
      lastVal.current = "";
    }
  };
  const onInputKeyDown = (e: React.KeyboardEvent) => {
    if (composingRef.current || e.nativeEvent.isComposing || e.nativeEvent.keyCode === 229) return;
    if (e.key === "Enter") {
      e.preventDefault();
      sendKey("Enter");
      const el = inputRef.current; if (el) el.value = "";
      lastVal.current = "";
    } else if (e.key === "Backspace" && (inputRef.current?.value.length ?? 0) === 0) {
      // field already empty — still forward the delete
      e.preventDefault();
      sendKey("Backspace");
    }
  };

  // ---------- clipboard (text + images) ----------
  const getPcClip = async () => {
    try {
      const r = await getClipboard(token);
      setPcClip(r);
      showToast(r.kind === "image" ? tr("gotPcImage") : r.kind === "text" ? tr("gotPcText") : tr("pcClipboardEmpty"));
    } catch { showToast(tr("pcClipboardReadFailed")); }
  };
  const sendToPc = async (paste = false) => {
    if (!sendText) return;
    setClipboardBusy(paste ? tr("sendingPastingText") : tr("settingPcClipboard"));
    try {
      await setClipboard(token, sendText);
      if (paste) connRef.current?.combo(["Control", "V"]);
      showToast(paste ? tr("textPastedPc") : tr("pcClipboardUpdated"));
    } catch { showToast(paste ? tr("textSendFailedNothingPasted") : tr("pcClipboardSetFailed")); }
    finally { setClipboardBusy(""); }
  };
  const copyToPhone = async () => {
    if (pcClip.kind !== "text" || !pcClip.text) return;
    if (await copyTextToClipboard(pcClip.text)) showToast(tr("copiedOnPhone"));
    else showToast(tr("longPressToCopy"));
  };
  const copyFromPc = async () => {
    const conn = connRef.current;
    if (!conn?.open) { showToast(tr("reconnectingStatus")); return; }
    // Ctrl+C changes the REMOTE selection. The GET must follow that input,
    // including on a link where the WebSocket and HTTP requests take different
    // paths. The sheet is the honest manual fallback if this browser refuses
    // writing its own clipboard (common on plain HTTP and iOS).
    conn.combo(["Control", "C"]);
    setClipboardBusy(tr("readingPcClipboard"));
    try {
      await new Promise(resolve => window.setTimeout(resolve, Math.max(120, Math.min(450, latRef.current * 1.5))));
      const result = await getClipboard(token);
      setPcClip(result);
      if (result.kind === "text" && result.text) {
        if (await copyTextToClipboard(result.text)) showToast(tr("copiedOnPhone"));
        else { openTransfer("clipboard"); showToast(tr("longPressToCopy")); }
      } else {
        openTransfer("clipboard");
        showToast(result.kind === "image" ? tr("gotPcImage") : tr("pcClipboardEmpty"));
      }
    } catch {
      openTransfer("clipboard");
      showToast(tr("pcClipboardReadFailed"));
    } finally { setClipboardBusy(""); }
  };
  const pasteFromDevice = async () => {
    const connection = connRef.current;
    if (!connection?.open) { showToast(tr("reconnectingStatus")); return; }
    const version = connection.connectionVersion;
    const secret = secureTypingRef.current;
    const manualPaste = () => {
      if (secret || secureTypingRef.current) {
        setSheet(null); setWorkspace("screen"); openKeyboard();
      } else openTransfer("clipboard");
      showToast(tr("pastePhoneManually"));
    };
    // readText must be called from this tap, not after opening a sheet. A
    // denied/unavailable browser API opens the editable manual-paste path.
    if (!window.isSecureContext || !navigator.clipboard?.readText) {
      manualPaste(); return;
    }
    let text: string;
    try {
      text = await navigator.clipboard.readText();
    } catch {
      manualPaste(); return;
    }
    if (secret || secureTypingRef.current) {
      // Reading the phone clipboard may outlive a connection or an unlock.
      // Never publish a password to the PC clipboard, or deliver it later.
      if (connRef.current !== connection || connection.connectionVersion !== version ||
          (secret && !secureTypingRef.current)) {
        showToast(tr("secureTypingUnavailable")); return;
      }
      resetTypingContext();
      if (!connection.secretText(text)) { showToast(tr("secureTypingUnavailable")); return; }
      showToast(tr("textTypedPc")); return;
    }
    if (!text) { manualPaste(); return; }
    setClipboardBusy(tr("sendingPastingText"));
    try {
      await setClipboard(token, text); // confirmed on the PC before Ctrl+V
      connRef.current?.combo(["Control", "V"]);
      showToast(tr("textPastedPc"));
    } catch {
      showToast(tr("textSendFailedNothingPasted"));
    } finally { setClipboardBusy(""); }
  };
  const readPhoneClip = async () => {
    try {
      if (!window.isSecureContext || !navigator.clipboard?.readText) throw new Error("manual paste");
      setSendText(await navigator.clipboard.readText());
    } catch {
      phoneClipRef.current?.focus();
      showToast(tr("pastePhoneManually"));
    }
  };
  const uploadImage = async (blob: Blob, paste = false) => {
    if (!blob) return;
    if (blob.size > 24_000_000) { showToast(tr("imageTooLarge")); return; }
    setClipboardBusy(paste ? tr("sendingPastingImage") : tr("settingPcImage"));
    try {
      await setClipboardImage(token, blob);
      if (paste) connRef.current?.combo(["Control", "V"]);
      showToast(paste ? tr("imagePastedPc") : tr("pcClipboardImageUpdated"));
    } catch { showToast(paste ? tr("imageSendFailed") : tr("pcImageSetFailed")); }
    finally { setClipboardBusy(""); }
  };
  const onPickPhoto = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (f) void uploadImage(f, imagePasteRef.current);
    e.target.value = "";
  };
  const onPasteBox = async (e: React.ClipboardEvent<HTMLDivElement>) => {
    const box = e.currentTarget;
    const items = e.clipboardData?.items;
    let handled = false;
    if (items) {
      for (const it of items) {
        if (it.type.startsWith("image/")) {
          const f = it.getAsFile();
          if (f) { e.preventDefault(); await uploadImage(f, true); handled = true; break; }
        }
      }
      if (!handled) {
        const text = e.clipboardData.getData("text");
        if (text) {
          e.preventDefault();
          setClipboardBusy(tr("sendingPastingText"));
          try { await setClipboard(token, text); connRef.current?.combo(["Control", "V"]); showToast(tr("textPastedPc")); }
          catch { showToast(tr("textSendFailedNothingPasted")); }
          finally { setClipboardBusy(""); }
          handled = true;
        }
      }
    }
    // Fallback: iOS often inserts the image into the box without exposing it above.
    if (!handled) setTimeout(() => scanPasteBox(box), 80);
  };
  // iOS may insert a pasted image asynchronously — scan the box and upload any <img>.
  const scanPasteBox = async (box: HTMLDivElement | null) => {
    if (!box) return;
    const img = box.querySelector("img");
    if (img?.src) {
      try { const blob = await (await fetch(img.src)).blob(); if (blob.type.startsWith("image/")) await uploadImage(blob, true); } catch { /* */ }
      box.innerHTML = "";
      return;
    }
    const txt = box.innerText.trim();
    if (txt) {
      setClipboardBusy(tr("sendingPastingText"));
      try { await setClipboard(token, txt); connRef.current?.combo(["Control", "V"]); showToast(tr("textPastedPc")); }
      catch { showToast(tr("textSendFailedNothingPasted")); }
      finally { setClipboardBusy(""); }
      box.innerHTML = "";
    }
  };
  const onPasteBoxInput = (e: React.FormEvent<HTMLDivElement>) => {
    const box = e.currentTarget;
    setTimeout(() => scanPasteBox(box), 40);
  };

  // ---------- file transfer ----------
  const fmtSize = (n: number) =>
    n < 1024 ? `${n} B` : n < 1048576 ? `${(n / 1024).toFixed(0)} KB` : n < 1073741824 ? `${(n / 1048576).toFixed(1)} MB` : `${(n / 1073741824).toFixed(2)} GB`;
  const navFiles = async (path: string | null) => {
    setFileBusy(true);
    try { setFileList(await listFiles(token, path)); }
    catch { showToast(tr("folderOpenFailed")); }
    setFileBusy(false);
  };
  const openFiles = () => openTransfer("files"); // the effect above loads the listing on open
  const downloadFile = async (en: FileEntry) => {
    const a = document.createElement("a");
    try { a.href = await fileDownloadUrl(token, en.path); }
    catch { showToast(tr("downloadAuthFailed")); return; }
    a.download = en.name;
    document.body.appendChild(a); a.click(); a.remove();
    showToast(`${tr("downloadingPrefix")} ${en.name}`);
  };
  const onUploadFiles = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files; const dir = fileList?.path;
    if (!files || !dir) { e.target.value = ""; return; }
    setFileBusy(true);
    try {
      for (const f of Array.from(files)) {
        await uploadFile(token, dir, f, (sent, total) =>
          setUploadProgress(`${f.name} · ${Math.floor(sent * 100 / total)}%`));
      }
      if (backgroundAlertsRef.current) {
        void showRemoteAlert("upload-complete");
      }
      showToast(`${tr("uploadedToPcPrefix")} ${files.length} ${tr("uploadedToPcSuffix")}`); await navFiles(dir);
    }
    catch { showToast(tr("uploadPaused")); }
    setUploadProgress("");
    setFileBusy(false);
    e.target.value = "";
  };

  // ---------- toolbar actions ----------

  // ---------- sound ----------
  //
  // The desktop stream carries no audio and never has (the agent has no capture and no encoder).
  // The machine's sound is a SEPARATE service — moos-cloud-audio, the default sink's monitor as
  // Opus-in-WebM — and this URL is how the phone reaches it.
  //
  // It used to be a bare `audio/stream.webm`, published beside this app by
  // `tailscale serve --set-path=/audio`. That service has no authentication of any kind, so the
  // result was an unauthenticated live stream of the machine's sound on the same host, port and
  // certificate as a desktop that demands a 6-digit PIN — measured at 200 while POST /api/login
  // returned 401. Every device on the tailnet could listen, silently.
  //
  // It now goes through the agent, which is the only thing here that owns authentication. Since an
  // <audio> element cannot send an Authorization header, the client asks for a short-lived,
  // single-use ticket. The reusable session bearer never enters browser or proxy URL history.

  const stopSound = useCallback(() => {
    audioGenerationRef.current++;
    if (audioRetryRef.current !== null) {
      window.clearTimeout(audioRetryRef.current);
      audioRetryRef.current = null;
    }
    const a = audioRef.current;
    if (a) { a.pause(); a.removeAttribute("src"); a.load(); }
    setSound("off");
  }, []);

  const startSound = useCallback(async () => {
    const a = audioRef.current;
    if (!a) return;
    const generation = ++audioGenerationRef.current;
    setSound("connecting");
    // Cache-busting is load-bearing, not superstition: the service spawns one encoder per listener
    // and kills it on disconnect, so the previous response is a DEAD stream. Safari will happily
    // re-use it from cache and play nothing at all, reporting no error.
    //
    try {
      const url = await audioStreamUrl(token);
      if (generation !== audioGenerationRef.current || audioRef.current !== a) return;
      a.src = `${url}&t=${Date.now()}`;
    }
    catch {
      if (generation !== audioGenerationRef.current) return;
      setSound("unavailable"); showToast(tr("soundAuthFailed")); return;
    }
    a.play().then(() => {
      if (generation === audioGenerationRef.current) setSound("on");
    }).catch(() => {
      if (generation !== audioGenerationRef.current) return;
      // Autoplay policy needs a gesture; this IS one (a click), so a rejection here means the
      // endpoint did not deliver: either the session token was rejected (401) or moos-cloud-audio
      // is not running (502).
      setSound("unavailable");
      showToast(tr("soundUnavailable"));
    });
  }, [token]);

  const toggleSound = () => { if (sound === "off" || sound === "unavailable") startSound(); else stopSound(); };

  // A live WebM stream never "ends" cleanly and has no duration, so the ordinary media events do not
  // mean what they usually mean. `error`/`stalled`/`ended` here mean the encoder went away — which
  // it does by design whenever a listener drops — and the only fix is a fresh URL.
  useEffect(() => {
    const a = audioRef.current;
    if (!a) return;
    const onPlaying = () => {
      if (!a.src) return;
      audioFailsRef.current = 0;
      setSound("on");
    };
    const onBroken = () => {
      if (!a.src) return;
      // One dead media response commonly raises `stalled`, `error` and `ended` as a burst.
      // Treat that burst as ONE failure. Without this guard every event scheduled its own
      // ticket request; the timers then raced, opened several Opus encoders and could resurrect
      // sound after Stop because only the most recently stored timer id was cancellable.
      if (audioRetryRef.current !== null) return;
      // Bounded, and the bound is the point. Retrying for ever is right for the case this was
      // written for — the encoder is respawned per listener, so a reconnect genuinely does fix it —
      // and wrong for the case that actually happens first: no /audio mount at all, because the
      // server has not been updated yet. Verified against the live server: that returns a clean 404
      // for the stream, so the element errors immediately and an unbounded loop would sit there
      // re-requesting a 404 twice a second for as long as the tab is open, showing "connecting…"
      // and never saying what is wrong.
      if (++audioFailsRef.current > 3) {
        audioFailsRef.current = 0;
        audioGenerationRef.current++;
        a.pause(); a.removeAttribute("src"); a.load();
        setSound("unavailable");
        showToast(tr("soundNoEndpoint"));
        return;
      }
      const generation = audioGenerationRef.current;
      audioRetryRef.current = window.setTimeout(async () => {
        // Keep the slot occupied while the ticket request is in flight: the OLD source can emit
        // more broken events during a slow fetch, and none of them may create a second request.
        if (!a.src || generation !== audioGenerationRef.current) return;
        try {
          const url = await audioStreamUrl(token);
          if (generation !== audioGenerationRef.current || audioRef.current !== a || !a.src) return;
          // Reopen immediately before activating the NEW source. Any failure after this point
          // belongs to the new attempt and may schedule exactly one successor.
          audioRetryRef.current = null;
          a.src = `${url}&t=${Date.now()}`;
          await a.play();
        }
        catch {
          if (generation === audioGenerationRef.current && a.src) {
            audioRetryRef.current = null;
            setSound("unavailable");
          }
        }
      }, 1200);
    };
    a.addEventListener("playing", onPlaying);
    for (const ev of ["error", "ended", "stalled"] as const) a.addEventListener(ev, onBroken);
    return () => {
      audioGenerationRef.current++;
      a.removeEventListener("playing", onPlaying);
      for (const ev of ["error", "ended", "stalled"] as const) a.removeEventListener(ev, onBroken);
      if (audioRetryRef.current !== null) window.clearTimeout(audioRetryRef.current);
      audioRetryRef.current = null;
      a.pause();
      a.removeAttribute("src");
      a.load();
    };
  }, [token]);

  const fullscreen = () => {
    const el = document.documentElement as any;
    if (document.fullscreenElement) {
      desktopRef.current?.releaseKeyboardLock();
      document.exitFullscreen?.();
      return;
    }
    if (el.requestFullscreen) {
      // ASK FOR THE KEYBOARD FIRST, THEN GO FULLSCREEN.
      //
      // Chrome's guidance for this exact pairing is to call lock() BEFORE entering fullscreen, to
      // avoid multiple user messages: since Chrome 131 both Keyboard Lock and Pointer Lock are
      // permission-gated, so locking after the transition prompts the user a second time, on a
      // screen that has just changed size under them. Requesting first collapses that into one.
      // The keys are only actually captured while fullscreen is active, which is why this still
      // lives in the fullscreen path and not at startup.
      //
      // Best-effort and Chromium-only: without it Esc, Tab, Ctrl+W and F11 stay the browser's and
      // everything else on the keyboard still reaches the desktop. Nobody is ever trapped — the
      // spec requires an escape hatch, and in Chrome that is a two-second Esc hold.
      desktopRef.current?.requestKeyboardLock();
      el.requestFullscreen()
        .then(() => {
          // Deliberately NOT locking the phone to landscape here. It used to call
          // screen.orientation.lock("landscape"), so tapping Fullscreen spun the phone sideways on
          // its own — the "الشاشة عم تعمل عرضي على الجوال" the owner reported, and the opposite of
          // the "let me control rotation" they asked for. Fullscreen now just goes fullscreen; the
          // user turns the phone (or picks 🔒 Sideways) if and when they want the wide view.
        })
        .catch(() => showToast(tr("addToHomeScreenFullscreen")));
    } else {
      // iOS has no Fullscreen API at all. Installing it is the only route, and it is the better
      // one anyway: standalone means no address bar and no Safari toolbar to reclaim the screen.
      showToast(tr("safariShareAddHome"));
    }
  };
  const refreshStream = () => {
    setStatus("connecting");
    connRef.current?.disconnect();
    if (refreshTimerRef.current) window.clearTimeout(refreshTimerRef.current);
    refreshTimerRef.current = window.setTimeout(() => {
      refreshTimerRef.current = null;
      connRef.current?.connect();
    }, 120);
    showToast(tr("refreshingEllipsis"));
  };
  const reconnect = () => {
    if (refreshTimerRef.current) window.clearTimeout(refreshTimerRef.current);
    refreshTimerRef.current = null;
    setStatus("connecting");
    connRef.current?.connect();
  };
  const disconnect = () => {
    if (refreshTimerRef.current) window.clearTimeout(refreshTimerRef.current);
    refreshTimerRef.current = null;
    stopSound();
    connRef.current?.disconnect();
    onExit();
  };

  const chooseMonitor = (i: number) => {
    if (i === selMonitor) return;
    setSelMonitor(i);
    connRef.current?.selectMonitor(i);
    view.current = { zoom: 1, panX: 0, panY: 0 }; // reset zoom/pan; the new screen may differ in size
    showToast(`${tr("screenNumberPrefix")} ${i + 1}`);
  };

  const runPower = async ({ action, label, recoveryConfirmed }: PendingPower) => {
    if (action !== "lock" && !recoveryConfirmed) return;
    if (powerInFlightRef.current) return;
    powerInFlightRef.current = true;
    setPowerBusy(true);
    try {
      const ok = await powerAction(token, action);
      setPowerConfirm(null);
      showToast(ok ? `${label}…` : `${label} failed`);
    } finally {
      powerInFlightRef.current = false;
      setPowerBusy(false);
    }
  };
  const doPower = (action: PowerAction, label: string, needConfirm = false) => {
    const pending = { action, label };
    if (needConfirm) {
      setSheet(null);
      setPowerConfirm(pending);
      return;
    }
    setSheet(null);
    void runPower(pending);
  };


  // ---------- the three control modes ----------
  //
  // Touch, Trackpad and Mouse & keys are what the owner chooses between; "direct" is Touch with
  // one-finger drag switched on, so it lives as a switch inside Touch (touchDrag) rather than as a
  // fourth button. The wire still carries all four GestureMode values, which the agent validates.
  const controlMode: ControlMode = mode === "trackpad" ? "trackpad" : mode === "desktop" ? "desktop" : "touch";
  const padOnly = workspace === "touchpad";
  useEffect(() => {
    // An older build stored "direct" as a mode of its own; keep the switch telling the truth.
    if (mode === "direct" && !touchDrag) setTouchDrag(true);
    else if (mode === "touch" && touchDrag) setTouchDrag(false);
    invalidate();   // the trackpad lifts the picture to the top of a portrait stage (fitTop)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode, workspace]);

  const MODE_LABEL_KEYS: Record<ControlMode, StringId> = { touch: "modeTouch", trackpad: "modeTrackpad", desktop: "modeMouse" };
  const chooseMode = (next: ControlMode) => {
    if (kbOpenRef.current) closeKeyboard();
    setMode(next === "touch" ? (touchDrag ? "direct" : "touch") : next);
    // Pad only belongs to the trackpad; any other mode needs the picture back.
    if (next !== "trackpad" && workspaceRef.current === "touchpad") setWorkspace("screen");
    if (next !== controlMode) showToast(tr(MODE_LABEL_KEYS[next]));
  };
  const setPadOnly = (on: boolean) => {
    if (on) setMode("trackpad");
    setWorkspace(on ? "touchpad" : "screen");
  };
  const setOneFingerDrag = (on: boolean) => {
    setTouchDrag(on);
    if (mode === "touch" || mode === "direct") setMode(on ? "direct" : "touch");
  };

  /**
   * Press one of the desktop's own shortcuts (lib/hostActions.ts). Sound and media tiles leave the
   * sheet open — volume is pressed several times in a row; everything else closes it so the result
   * is visible on the picture straight away.
   */
  const runAction = (action: HostAction, keepOpen = false) => {
    const conn = connRef.current;
    if (!conn?.open) { showToast(tr("reconnectingStatus")); return; }
    resetTypingContext();
    inputBurstAtRef.current = Date.now();
    const send = action.send;
    if (send.kind === "combo") conn.combo(send.keys);
    else if (send.kind === "tap") conn.keyTap(send.key);
    else conn.keyTapCode(send.code);
    if (hapticsRef.current) navigator.vibrate?.(8);
    if (!keepOpen) setSheet(null);
    showToast(`${tr("sentPrefix")} ${tr(action.label as StringId)}`);
  };

  const statusInfo = {
    connecting: { cls: "warn", text: tr("connecting") },
    live: { cls: "", text: tr("connectedStatus") },
    paused: { cls: "warn", text: tr("pausedOnPcStatus") },
    reconnecting: { cls: "warn", text: tr("reconnectingStatus") },
    stopped: { cls: "bad", text: tr("endedOnPc") },
    idle: { cls: "bad", text: tr("idleTimeout") },
  }[status];

  const terminalOverlay = status === "stopped" || status === "idle";
  const waitingOverlay = status === "connecting" || status === "reconnecting";
  // Nothing to say when it works. The orb names ONE problem when there is one — a list of ticks
  // is noise, "No video" is news.
  const canSuggest = status === "live" && hostKind === "moos" && !preLogin &&
    hostLocked === false && inputOk && screenOk && !padOnly && !secureTyping && !!decoded;
  useEffect(() => {
    if (!canSuggest || sheet) setSuggestion("");
    if (!suggestion) return;
    const timeout = window.setTimeout(() => setSuggestion(""), 30000);
    return () => window.clearTimeout(timeout);
  }, [canSuggest, suggestion, sheet]);

  const issue = status !== "live" ? "" : (!padOnly && !screenOk) ? tr("noVideo") : !inputOk ? tr("noInput") : "";
  const health: RemoteModel["health"] = status === "live" ? (issue ? "bad" : weak ? "warn" : "ok")
    : terminalOverlay ? "bad" : "warn";

  const m: RemoteModel = {
    tr, lang, onLangSwitch,
    status, statusText: statusInfo.text, health, issue, fps, latency, codec, weak, clipboardOk,
    stream, hostEncode, deviceHints, decoded,
    startMira: canSuggest ? (action, draft) => {
      if (!connRef.current?.open || hostLockedRef.current !== false) return;
      runAction(action);
      setSuggestion(draft);
    } : null,
    rail, mode, controlMode, chooseMode, padOnly, setPadOnly, touchDrag, setOneFingerDrag,
    kbOpen, openKeyboard, closeKeyboard,
    openSettings, openActions: () => setSheet("actions"),
    openTransfer: (tab: TransferTab) => { openTransfer(tab); if (tab === "clipboard") void getPcClip(); },
    closeSheet, settingsTab, setSettingsTab, transferTab, setTransferTab, fullscreen,
    auto,
    chooseAuto: () => {
      // Turning Auto back on after a manual Data saver choice should immediately use the
      // device/link hints, not stay at 576p until the slow upward ladder has climbed three rungs.
      if (!auto) setPresetIdx(Math.min(pickStartPreset(deviceHints), autoMaxPreset()));
      setAuto(true);
      showToast(tr("autoQuality"));
    },
    presetIdx,
    choosePreset: (i: number) => { setAuto(false); selectPreset(i); },
    qualityLabel: (i: number) => tr(QUALITY_LABEL_KEYS[i] ?? "qualityBalanced"),
    fpsPref,
    setFpsPref: (fps: number) => { setFpsPref(fps); fpsPrefRef.current = fps; },
    viewMode, chooseView, zoomBy, resetZoom, orient, chooseOrient, monitors, selMonitor, chooseMonitor,
    sound, toggleSound,
    pointerLock, togglePointerLock: () => setPointerLock(v => !v),
    mouseSensitivity, setMouseSensitivity, scrollSensitivity, setScrollSensitivity,
    naturalScroll, toggleNaturalScroll: () => setNaturalScroll(v => !v),
    haptics, toggleHaptics: () => setHaptics(v => !v),
    typingZoom, toggleTypingZoom: () => setTypingZoom(v => !v),
    backgroundAlerts, backgroundAlertsGranted: remoteAlertPermission() === "granted", toggleBackgroundAlerts,
    trustedDevices, trustedDevicesFailed, retryTrustedDevices: () => setDeviceLoadAttempt(attempt => attempt + 1),
    deviceBusy, revokeDevice, refreshStream, disconnect, build: BUILD,
    kbbarRef, inputRef, secureTyping, hostLocked, secureKeyboardAvailable,
    toggleSecureTyping: () => {
      resetTypingContext();
      if (inputRef.current) inputRef.current.value = "";
      lastVal.current = "";
      compositionStartRef.current = "";
      setSecureTyping(!secureTyping);
    },
    mods, toggleMod, sendKey, sendShortcut, keepFocus,
    onInput, onInputKeyDown, onCompositionStart, onCompositionEnd,
    onInputBlur: () => {
      // The bar used to outlive the keyboard that justified it. Every control inside it defends
      // focus (keepFocus preventDefaults the pointerdown), so a real blur means the PHONE dismissed
      // its own keyboard — swipe-down, its Done key, an app switch. It leaves when the keyboard leaves.
      window.setTimeout(() => {
        if (document.activeElement !== inputRef.current) closeKeyboard();
      }, 120);
    },
    hostKind, runAction, hostPowerAllowed: hostPowerAllowed && !preLogin, doPower,
    preLogin,
    copyFromPc, pasteFromDevice, pcClip, getPcClip, copyToPhone, sendText, setSendText, readPhoneClip, sendToPc,
    clipboardBusy, phoneClipRef,
    pickImage: (paste: boolean) => { imagePasteRef.current = paste; fileRef.current?.click(); },
    onPasteBox, onPasteBoxInput,
    fileList, fileBusy, uploadProgress, navFiles, downloadFile,
    pickUpload: () => fileUpRef.current?.click(),
    fmtSize,
  };

  return (
    // The stage and the controls are SIBLING grid tracks (styles.css): the dock never sits on the
    // streamed desktop, so the remote Horizon Bar stays visible and clickable in every layout.
    <div className={"remote workspace-" + workspace + " control-" + controlMode
      + (mode === "desktop" ? " mouse-mode" : "") + (rail ? " rail" : "") + (kbOpen ? " typing" : "")}>
      <main className="remote-stage" aria-label={tr("remoteMoosDesktopAria")}>
      <canvas ref={canvasRef} className="screen-canvas" tabIndex={padOnly ? -1 : 0}
        aria-hidden={padOnly} aria-label={tr("screen")} />
      {/* The trackpad below a top-anchored picture: only an outline and a hint, never a control —
          the canvas underneath owns every finger (see fitTop and placePadZone). */}
      <div ref={padZoneRef} className="pad-zone" hidden aria-hidden="true">
        <span className="pad-zone-icon"><IconTrackpad /></span>
        <b>{tr("padZoneHint")}</b>
        <span>{tr("touchpadInstructions")}</span>
      </div>
      {padOnly && <Touchpad connection={() => connRef.current}
        enabled={status === "live" && inputOk && !sheet} sensitivity={mouseSensitivity}
        scrollSensitivity={scrollSensitivity} naturalScroll={naturalScroll} tr={tr}
        onShowPicture={() => setPadOnly(false)} />}
      {/* The server's sound, on this same origin. Never `autoPlay` — the browser would refuse it
          without a gesture and the refusal is indistinguishable from the stream being broken. */}
      <audio ref={audioRef} hidden />
      {/* The video stream carries no cursor on every host, so this *is* the cursor there. It sits
          exactly where the next click will land; a host that embeds its own cursor hides it. */}
      <div ref={cursorRef} className="remote-cursor">
        <svg width="20" height="24" viewBox="0 0 20 24" aria-hidden="true">
          <path
            d="M0 0 L0 17.4 L4.4 13.3 L7.4 19.8 L10.3 18.5 L7.2 12.2 L12.8 11.9 Z"
            fill="#fff" stroke="#0b0f1a" strokeWidth="1.4" strokeLinejoin="round"
          />
        </svg>
      </div>

      {/* The dead space around an upright desktop on an upright phone, made to say something: one
          tap turns the picture to fill the screen. Live Touch sessions only, never while typing,
          and "not locked" rather than "=== auto" so an unrecognised stored value cannot withhold
          the only way out of a 28%-of-the-screen desktop. */}
      {pictureSmall && orient !== "on" && orient !== "off" && !fillOfferHidden && !kbOpen
        && controlMode === "touch" && !padOnly && status === "live" && (
        <div className="fill-offer">
          <button
            type="button"
            className="fill-offer-act"
            aria-label={tr("fillOfferAria")}
            onClick={() => chooseOrient("on")}
          >
            <IconRotate /> <span>{tr("fillOffer")}</span>
          </button>
          <button
            type="button"
            className="fill-offer-dismiss"
            aria-label={tr("fillOfferDismiss")}
            onClick={() => setFillOfferHidden(true)}
          >
            <IconClose />
          </button>
        </div>
      )}

      {waitingOverlay && (
        <div className="session-state waiting" role="status" aria-live="polite">
          <div className="state-orbit" aria-hidden="true"><IconConnection /></div>
          <div className="state-copy">
            <b>{status === "connecting" ? tr("openingDesktop") : tr("restoringConnection")}</b>
            <span>{status === "connecting" ? tr("preparingPicture") : tr("controlsAreSafe")}</span>
          </div>
          <div className="state-progress" aria-hidden="true"><i /></div>
        </div>
      )}

      {terminalOverlay && (
        <div className="session-state recovery" role="alert">
          <div className="state-icon"><IconPower /></div>
          <div className="state-copy">
            <b>{status === "idle" ? tr("pausedOnPc") : tr("notSharing")}</b>
            <span>{status === "idle" ? tr("idleReconnectBody") : tr("stoppedSignoutBody")}</span>
          </div>
          <div className="state-actions">
            <button type="button" className="btn" onClick={reconnect}>{tr("reconnect")}</button>
            <button type="button" className="btn ghost" onClick={onExit}>{tr("signOut")}</button>
          </div>
        </div>
      )}

      {status === "paused" && (
        <div className="session-state quiet" role="status">
          <div className="state-icon"><IconPause /></div>
          <div className="state-copy"><b>{tr("pausedOnPc")}</b><span>{tr("notSharing")}</span></div>
        </div>
      )}

      {hostLocked === true && status === "live" && (
        <div className="host-lock-note" role="status" aria-live="polite">
          <IconLock />
          <div><b>{tr(preLogin ? "preLoginTitle" : "hostLockedTitle")}</b><span>{tr(preLogin ? "preLoginHint" : "hostLockedHint")}</span></div>
          {!kbOpen && <button type="button" className="btn" disabled={!secureKeyboardAvailable}
            onClick={() => { setWorkspace("screen"); openKeyboard(); }}>{tr("secureTyping")}</button>}
        </div>
      )}
      {!screenOk && status === "live" && !padOnly && hostLocked !== true && (
        <div className="session-state recovery" role="status">
          <div className="state-icon"><IconLock /></div>
          <div className="state-copy">
            <b>{tr("notSharing")}</b>
            <span>{tr("pictureRecovery")}</span>
          </div>
        </div>
      )}
      </main>

      {canSuggest && suggestion && !sheet && (
        <aside className="mira-draft" aria-label={tr("miraTasks")}>
          <b dir="auto">{suggestion}</b>
          <div className="mira-options">
            <button type="button" className="chip primary" onClick={() => {
              if (hostLockedRef.current === false) connRef.current?.insertSuggestion(suggestion);
              setSuggestion("");
            }}>{tr("miraInsert")}</button>
            <button type="button" className="chip" onClick={() => setSuggestion("")}>{tr("cancel")}</button>
          </div>
        </aside>
      )}
      <Dock m={m} />
      <KeyboardPanel m={m} />

      {(sheet || powerConfirm) && (
        <div className="sheet-backdrop" aria-hidden="true"
             onClick={powerConfirm ? (powerBusy ? undefined : cancelPowerConfirm) : closeSheet} />
      )}

      {powerConfirm && (
        <SheetPanel
          label={`${tr("confirmPrefix")} ${powerConfirm.label}`}
          closeLabel={`${tr("closePrefix")} ${tr("confirmPrefix")} ${powerConfirm.label}`}
          role="alertdialog"
          descriptionId="power-confirm-description"
          initialFocusSelector="#power-confirm-cancel"
          onClose={cancelPowerConfirm}
          dismissible={!powerBusy}
          className="confirm-sheet"
        >
          <div className="confirm-panel">
            <div className="confirm-icon"><IconPower /></div>
            <h3>{powerConfirm.label} {tr("thisPcQuestion")}</h3>
            <p id="power-confirm-description">
              {powerConfirm.action === "shutdown"
                ? tr("shutdownConfirmBody")
                : powerConfirm.action === "restart"
                  ? tr("restartConfirmBody")
                  : powerConfirm.action === "sleep"
                    ? tr("sleepConfirmBody")
                    : tr("sessionEndConfirmBody")}
            </p>
            <label className="confirm-recovery">
              <input type="checkbox" disabled={powerBusy}
                     checked={powerConfirm.recoveryConfirmed === true}
                     onChange={event => {
                       const recoveryConfirmed = event.currentTarget.checked;
                       setPowerConfirm(current => current === powerConfirm ? { ...current, recoveryConfirmed } : current);
                     }} />
              {tr("recoveryConfirm")}
            </label>
            <div className="confirm-actions">
              <button id="power-confirm-cancel" type="button" className="btn ghost"
                      disabled={powerBusy} onClick={cancelPowerConfirm}>{tr("cancel")}</button>
              <button type="button" className="btn danger"
                      disabled={powerBusy || !powerConfirm.recoveryConfirmed} onClick={() => void runPower(powerConfirm)}>
                {powerBusy ? tr("workingEllipsis") : powerConfirm.label}
              </button>
            </div>
          </div>
        </SheetPanel>
      )}

      {sheet === "settings" && <SettingsSheet m={m} />}
      {sheet === "actions" && <ActionsSheet m={m} />}
      {sheet === "transfer" && <TransferSheet m={m} />}
      <input ref={fileRef} type="file" accept="image/*" hidden onChange={onPickPhoto} />
      <input ref={fileUpRef} type="file" multiple hidden onChange={onUploadFiles} />

      {toast && <div className={"toast" + (sheet || powerConfirm ? " in-sheet" : "")} role="status" aria-live="polite">{toast}</div>}
    </div>
  );
}
