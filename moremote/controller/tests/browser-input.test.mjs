// Real browser integration with an isolated, intercepted transport. No live input.
// MO_REMOTE_PLAYWRIGHT points to an optional external Playwright installation.
import assert from 'node:assert/strict';
import {readFile, mkdir} from 'node:fs/promises';
import {createRequire} from 'node:module';
const require = createRequire(import.meta.url);
const {chromium} = require(process.env.MO_REMOTE_PLAYWRIGHT || 'playwright');
const browser = await chromium.connectOverCDP(process.env.MO_REMOTE_CDP || 'http://127.0.0.1:9228');
const origin = process.env.MO_REMOTE_TEST_URL || 'http://127.0.0.1:5178';
const evidence = process.env.MO_REMOTE_EVIDENCE;
const frame = await readFile(new URL('./fixtures/synthetic-desktop-frame.png', import.meta.url));
const contexts = [];
const errors = [];
// `orient` is seeded, not left to the app's default, so a test that cares about geometry gets the
// same picture every run. "off" is the Upright LOCK; the seed used to be the string "upright",
// which is not one of the three values the app writes — it fell through to Auto's branch and
// behaved the same, but it meant no test ever ran against a value the app could actually store.
// Pass null to leave the preference unset and get the shipped default (Auto).
async function viewer(options, mode, language = 'en', cursorEmbedded = false, orient = 'off',
                      encode = null, linkClass = 'default', h264Fixture = false, liveRtt = null,
                      backend = 'KWin EIS', preLogin = false, picture = null) {
  const context = await browser.newContext({...options, serviceWorkers: 'block'});
  contexts.push(context);
  await context.addInitScript(({mode, language, orient, preLogin}) => {
    // pickStartPreset reads this browser's cores, and a 2-core runner (the Oracle A1) is a
    // "weak device" that opens at Data saver. Pin the count so the geometry and quality
    // assertions mean the same thing on every machine that runs them.
    Object.defineProperty(navigator, 'hardwareConcurrency', {value: 8, configurable: true});
    Object.defineProperty(navigator, 'deviceMemory', {value: 8, configurable: true});
    localStorage.setItem('mo_remote_token', 'isolated-browser-test');
    if (preLogin) localStorage.setItem('mo_remote_token_greeter', 'isolated-greeter-test');
    localStorage.setItem('moremote.mode', JSON.stringify(mode));
    localStorage.setItem('moremote.seenGestureHint', '1');
    localStorage.setItem('mo-remote-lang', language);
    sessionStorage.setItem('h264Failures', '3'); // upgrading from the failed controller
    if (orient) localStorage.setItem('moremote.orient', JSON.stringify(orient));
    else localStorage.removeItem('moremote.orient');
  }, {mode, language, orient, preLogin});
  // Geometry assertions require a declared capable device/link, not this
  // workstation's live bandwidth estimate. The real Chromium1247 control
  // reported4g/1.45Mbps and correctly opened at68, contrary to the old80
  // expectation. Preserve both the fast and constrained-link assertions.
  assert.ok(['default', 'silent', 'constrained'].includes(linkClass));
  await context.addInitScript(link => {
    Object.defineProperty(navigator, 'connection', {
      value: link === 'silent' ? undefined : {
        effectiveType: '4g', downlink: link === 'constrained' ? 1.45 : 10, saveData: false,
      }, configurable: true,
    });
  }, linkClass);
  if (h264Fixture) await context.addInitScript(() => {
    // A browser decoder that accepts chunks silently; transport remains alive.
    window.testDecoders = [];
    window.VideoDecoder = class {
      decodeQueueSize = 0;
      closed = false;
      chunks = 0;
      constructor(callbacks) { this.callbacks = callbacks; window.testDecoders.push(this); }
      configure() {}
      decode() { this.chunks++; }
      close() { this.closed = true; }
    };
  });
  const page = await context.newPage();
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/api/**', route => {
    const path = new URL(route.request().url()).pathname;
    const body = path === '/api/status'
      ? {name:'Mo PC Remote', version:'test', firstRun:false, locked:false, lockoutSeconds:0,
          hostPowerAllowed:!preLogin, preLogin, credentialScope:preLogin ? 'greeter' : undefined}
      : path === '/api/devices' ? {devices:[]} : {ok:true, kind:'empty'};
    return route.fulfill({json:body});
  });
  const packets = [];
  const sockets = [];
  let holdPongs = false;
  let autoHello = true;
  const keyframe = Buffer.from([0,0,0,1,0x67,0x64,0,0x28,0x51,0,0,0,1,0x65,0x88,0x84]);
  const sendFrame = ws => ws.send(h264Fixture ? keyframe : (picture?.bytes ?? frame));
  const hello = ws => {
    ws.send(JSON.stringify({type:'hello', screen:picture?.screen ?? {w:1920,h:1080}, paused:false,
      preLogin, hostLocked:preLogin, cursorEmbedded, input:{ready:true,secureText:true,backend},
      clipboard:{ready:!preLogin}, monitors:[], encode}));
    if (h264Fixture) ws.send(JSON.stringify({type:'codec',codec:'h264'}));
    sendFrame(ws);
  };
  await page.routeWebSocket('**/ws', ws => {
    sockets.push(ws);
    ws.onMessage(message => {
      const msg = JSON.parse(String(message));
      packets.push(msg);
      if (msg.type === 'auth') {
        if (autoHello) hello(ws);
      } else if (msg.type === 'ping') {
        if (holdPongs) return;
        if (liveRtt !== null) setTimeout(() => {
          ws.send(JSON.stringify({type:'pong',t:msg.t})); sendFrame(ws);
        }, liveRtt);
        else ws.send(JSON.stringify({type:'pong',t:msg.t}));
      }
      else if (msg.type === 'keyframe') sendFrame(ws);
    });
  });
  await page.goto(origin);
  await page.locator('.toolbar-primary').waitFor();
  await page.locator('.status-orb.ok').waitFor();
  await page.waitForTimeout(100);
  return {page, packets, sockets, hello, sendFrame, pausePongs: paused => { holdPongs = paused; }, holdHello: () => { autoHello = false; }};
}
// Everything that MOVES OR TYPES ON THE REMOTE PC. `scroll` and `dblclick` were missing, so
// every "this must never reach the remote" assertion below was blind to a stray wheel event, and
// no test could see the sign the wheel put on the wire at all.
function input(packets) {
  return packets.filter(p => ['text','key','combo','down','up','click','dblclick','scroll','move','moveRelative','downCurrent','upCurrent','clickCurrent','dblclickCurrent'].includes(p.type));
}
async function capture(page, name) {
  if (!evidence) return;
  await mkdir(evidence, {recursive:true});
  await page.screenshot({path:`${evidence}/${name}.png`});
}
try {
  const recovery = await viewer({viewport:{width:393,height:852},isMobile:true,hasTouch:true},
    'touch','en',false,'off',null,'silent',true);
  const rp = recovery.page;
  await rp.waitForFunction(() => window.testDecoders.length > 0);
  assert.equal(recovery.packets.find(p => p.type === 'video')?.h264, true,
    'the upgraded phone must try the new recovery implementation despite the retired revision verdict');
  // Check the visible and background event paths in the same browser turn, so a
  // periodic heartbeat cannot be mistaken for the controller's network-return probe.
  const onlineProbes = await rp.evaluate(() => {
    const send = WebSocket.prototype.send;
    const hidden = Object.getOwnPropertyDescriptor(document, 'hidden');
    let count = 0;
    WebSocket.prototype.send = function (packet) {
      if (typeof packet === 'string' && JSON.parse(packet).type === 'ping') count++;
      return send.call(this, packet);
    };
    try {
      window.dispatchEvent(new Event('online'));
      const visible = count;
      Object.defineProperty(document, 'hidden', {configurable: true, value: true});
      window.dispatchEvent(new Event('online'));
      return [visible, count - visible];
    } finally {
      WebSocket.prototype.send = send;
      if (hidden) Object.defineProperty(document, 'hidden', hidden);
      else delete document.hidden;
    }
  });
  assert.deepEqual(onlineProbes, [1, 0], 'network return probes only a visible phone session');
  const beforeRestart = await rp.evaluate(() => window.testDecoders.length);
  recovery.sockets.at(-1).send(JSON.stringify({type:'codec',codec:'h264',sequence:2}));
  recovery.sendFrame(recovery.sockets.at(-1));
  await rp.waitForFunction(count => window.testDecoders.length > count, beforeRestart, {timeout:3000});
  assert.equal(await rp.evaluate(count => window.testDecoders[count - 1].closed, beforeRestart), true,
    'an identical-format portal restart must close the old phone decoder before its next frame');
  const afterRestart = await rp.evaluate(() => window.testDecoders.length);
  recovery.sockets.at(-1).send(JSON.stringify({type:'codec',codec:'h264',sequence:2}));
  recovery.sendFrame(recovery.sockets.at(-1));
  await rp.waitForTimeout(100);
  assert.equal(await rp.evaluate(() => window.testDecoders.length), afterRestart,
    'repeated metadata for the same video sequence must not churn the decoder');
  recovery.pausePongs(true);
  const oldPing = await rp.evaluate(() => performance.now() - 150);
  recovery.sockets.at(-1).send(JSON.stringify({type:'pong',t:oldPing}));
  const hasLatency = () => /[0-9]+ ms/.test(document.querySelector('.status-orb')?.getAttribute('aria-label') || '');
  await rp.waitForFunction(hasLatency);
  await rp.evaluate(() => window.dispatchEvent(new PageTransitionEvent('pagehide')));
  assert.equal(await rp.evaluate(() => window.testDecoders.at(-1).closed), true,
    'Safari pagehide must retire the decoder even without visibilitychange');
  assert.equal(recovery.packets.filter(p => p.type === 'video').at(-1)?.watching, false);
  const hiddenCount = await rp.evaluate(() => window.testDecoders.length);
  recovery.hello(recovery.sockets.at(-1));
  await rp.waitForTimeout(100);
  assert.equal(await rp.evaluate(() => window.testDecoders.length), hiddenCount,
    'frames arriving after pagehide must not reopen a background decoder');
  await rp.evaluate(() => window.dispatchEvent(new PageTransitionEvent('pageshow')));
  await rp.waitForFunction(count => window.testDecoders.length > count, hiddenCount);
  recovery.sockets.at(-1).send(JSON.stringify({type:'pong',t:oldPing}));
  await rp.waitForTimeout(100);
  assert.equal(await rp.evaluate(hasLatency), false, 'a previous connection RTT must not survive resume');
  recovery.pausePongs(false);
  await rp.evaluate(() => window.dispatchEvent(new Event('online')));
  await rp.waitForFunction(hasLatency);
  const resumedCount = await rp.evaluate(() => window.testDecoders.length);
  recovery.sockets.at(-1).close();
  await rp.waitForFunction(count => window.testDecoders.length > count, resumedCount);
  assert.equal(await rp.evaluate(count => window.testDecoders[count - 1].closed, resumedCount), true,
    'reconnect must retire the old H.264 history even when codec and dimensions match');
  const beforeStall = await rp.evaluate(() => window.testDecoders.length);
  await rp.waitForTimeout(3100);
  recovery.sockets.at(-1).send(Buffer.from([0,0,0,1,0x41,0x9a,0x22]));
  await rp.waitForFunction(count => window.testDecoders.length > count, beforeStall);
  assert.equal(await rp.evaluate(count => window.testDecoders[count - 1].closed, beforeStall), true,
    'a silent decoder must recover while pongs continue and its queue stays empty');
  assert.equal(recovery.packets.filter(p => p.type === 'video' && p.h264 === false).length, 0,
    'silent recovery must not vote a weak-link phone onto JPEG');
  console.log('PASS: real browser mobile hide/resume, identical-codec reconnect and silent decoder recovery');

  {
    const control = await viewer({viewport:{width:393,height:852},isMobile:true,hasTouch:true}, 'touch');
    const cp = control.page;
    // Pad only is a Trackpad option: dock Trackpad, then Settings ▸ Control ▸ Pad only.
    await cp.getByRole('button', {name:'Trackpad',exact:true}).click();
    await cp.getByRole('button', {name:'Settings',exact:true}).click();
    await cp.getByRole('tab', {name:'Control'}).click();
    await cp.getByRole('switch', {name:'Pad only, no picture'}).click();
    await cp.locator('.sheet-close').click();
    const pad = cp.getByTestId('remote-touchpad');
    const box = await pad.boundingBox();
    assert.ok(box && box.height >= 160);
    assert.equal(control.packets.filter(p=>p.type==='video').at(-1)?.watching, false,
      'touchpad input stops unneeded screen streaming');
    control.packets.length = 0;
    const cdp = await cp.context().newCDPSession(cp);
    const x = box.x + box.width*.4, y = box.y + box.height*.4;
    await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{id:3,x,y}]});
    await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{id:3,x:x+45,y:y+12}]});
    await cp.waitForTimeout(60);
    await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
    await cp.waitForTimeout(60);
    assert.ok(input(control.packets).some(p=>p.type==='moveRelative'),
      'dedicated touchpad moves the pointer without a captured picture');
    assert.equal(input(control.packets).filter(p=>['move','click','down','scroll'].includes(p.type)).length,0,
      'one finger on the dedicated touchpad cannot become absolute screen input');
    await cp.getByRole('button',{name:'Right click',exact:true}).click();
    assert.ok(control.packets.some(p=>p.type==='clickCurrent' && p.button==='right'));
    await capture(cp,'touchpad-en-light');
    await cp.setViewportSize({width:852,height:393});
    await capture(cp,'touchpad-en-landscape');
    await cp.setViewportSize({width:393,height:852});
    await cp.getByRole('button',{name:'Screen',exact:true}).click();
    assert.equal(control.packets.filter(p=>p.type==='video').at(-1)?.watching,true,
      'leaving pad only brings the picture back');
    await cp.getByRole('button',{name:'Keyboard',exact:true}).click();
    assert.equal(control.packets.filter(p=>p.type==='video').at(-1)?.watching,true,
      'keyboard typing keeps the actual computer screen streaming');
    assert.equal(await cp.locator('.screen-canvas').evaluate(el=>getComputedStyle(el).visibility),'visible',
      'the real screen remains visible above the typing controls');
    await cp.getByRole('button',{name:'Password typing',exact:true}).click();
    const secret = cp.locator('.kbinput');
    assert.equal(await secret.getAttribute('type'),'password');
    control.packets.length = 0;
    await secret.fill('private-fixture');
    await cp.waitForTimeout(300);
    assert.ok(control.packets.some(p=>p.type==='text' && p.value==='private-fixture' && p.secure===true),
      'password typing explicitly selects native keyboard delivery');
    let clipboardWrites=0;
    await cp.route('**/api/clipboard',route=>{
      if(route.request().method()!=='GET') clipboardWrites++;
      return route.fulfill({json:{ok:true}});
    });
    await cp.evaluate(()=>Object.defineProperty(navigator,'clipboard',{configurable:true,value:{
      readText:async()=> 'private-paste',
    }}));
    control.packets.length=0;
    await cp.getByRole('button',{name:'Paste from this device',exact:true}).click();
    await cp.waitForTimeout(100);
    assert.ok(control.packets.some(p=>p.type==='text' && p.value==='private-paste' && p.secure===true),
      'pasting into password typing uses native input');
    assert.equal(clipboardWrites,0,'a password paste never writes the PC clipboard');
    assert.equal(control.packets.filter(p=>p.type==='combo').length,0,'password paste never sends Ctrl+V');
    await cp.evaluate(()=>{navigator.clipboard.readText=()=>new Promise(resolve=>{window.finishSecretPaste=resolve;});});
    await cp.getByRole('button',{name:'Paste from this device',exact:true}).click();
    control.holdHello();
    const socketCount = control.sockets.length;
    control.sockets.at(-1).close();
    await cp.waitForTimeout(100);
    assert.equal(await secret.inputValue(),'','a password is cleared on connection loss');
    control.packets.length=0;
    await secret.fill('offline-secret');
    assert.equal(await secret.inputValue(),'','offline password input cannot become a reconnect draft');
    for (let n=0;n<40 && control.sockets.length<=socketCount;n++) await cp.waitForTimeout(100);
    control.hello(control.sockets.at(-1));
    await cp.waitForTimeout(300);
    await cp.evaluate(()=>window.finishSecretPaste('late-secret'));
    await cp.waitForTimeout(100);
    assert.equal(control.packets.filter(p=>p.type==='text').length,0,'reconnection never replays a password');
    assert.equal(clipboardWrites,0,'an interrupted clipboard read cannot publish a password');
    await capture(cp,'secure-keyboard-en');
    control.sockets.at(-1).send(JSON.stringify({type:'hostState',locked:true}));
    await cp.getByText('Computer locked',{exact:true}).waitFor();
    assert.equal(await secret.getAttribute('type'),'password');
    await capture(cp,'locked-keyboard-en');
    await cp.getByRole('button',{name:'Done',exact:true}).click();
    control.packets.length=0;
    await cp.getByRole('button',{name:'Keyboard',exact:true}).click();
    await cp.waitForTimeout(100);
    assert.equal(control.packets.filter(p=>p.type==='key'&&p.key==='Shift').length,1,
      'opening the locked keyboard wakes the real prompt with one non-printing key');
    assert.equal(control.packets.filter(p=>p.type==='combo').length,0,
      'waking the prompt does not erase an existing password field');
    control.sockets.at(-1).send(JSON.stringify({type:'hostState',locked:false}));
    await cp.getByText('Computer locked',{exact:true}).waitFor({state:'hidden'});
    await cp.getByRole('button',{name:'Done',exact:true}).click();
    await cp.getByRole('button',{name:'Touch',exact:true}).click();
    assert.ok(!control.packets.some(p=>p.type==='video' && p.watching===false),
      'switching modes on the picture never stops the stream');
    assert.equal(await cp.locator('.screen-canvas').evaluate(el=>getComputedStyle(el).visibility),'visible');
    console.log('PASS: independent touchpad, workspace switching and live-only password keyboard');
  }

  const phone = await viewer({viewport:{width:390,height:844}, deviceScaleFactor:3,
    isMobile:true, hasTouch:true}, 'touch', 'ar');
  const {page, packets} = phone;
  assert.equal(phone.packets.filter(p => p.type === 'settings').at(-1)?.quality,68,
    'a portrait phone starts at Balanced instead of mistaking its long edge for desktop width');
  const touchLaptop = await viewer({viewport:{width:1920,height:1080},hasTouch:true},'desktop');
  assert.equal(touchLaptop.packets.filter(p => p.type === 'settings').at(-1)?.quality,80,
    'a wide touchscreen laptop remains Sharp instead of being mistaken for a phone');
  const constrainedLaptop = await viewer({viewport:{width:1920,height:1080},hasTouch:true},
    'desktop','en',false,'off',null,'constrained');
  assert.equal(constrainedLaptop.packets.filter(p => p.type === 'settings').at(-1)?.quality,68,
    'the same wide laptop respects a constrained link instead of forcing Sharp');
  {
  const desktopPhone = await viewer({viewport:{width:390,height:844},isMobile:true,hasTouch:true},'desktop');
  const dp = desktopPhone.page;
  const db = await dp.locator('.screen-canvas').boundingBox();
  const tx = db.x + db.width * .35, ty = db.y + db.height * .5;
  desktopPhone.packets.length = 0;
  await dp.touchscreen.tap(tx,ty);
  await dp.waitForTimeout(80);
  assert.equal(desktopPhone.packets.filter(p=>p.type==='click').length,1,
    'a phone retaining Mouse + Keys gets one finger click');
  assert.equal(desktopPhone.packets.filter(p=>p.type==='down'||p.type==='up').length,0,
    'compatibility mouse presses cannot duplicate the finger click');
  desktopPhone.packets.length = 0;
  const dc = await desktopPhone.page.context().newCDPSession(dp);
  const contact = (x,y) => [{id:7,x,y}];
  await dc.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:contact(tx,ty)});
  await dc.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:contact(tx+50,ty+20)});
  await dp.waitForTimeout(40);
  await dc.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
  await dp.waitForTimeout(80);
  const dw = input(desktopPhone.packets);
  assert.equal(dw.filter(p=>p.type==='down').length,1,'finger movement starts one desktop drag');
  assert.equal(dw.filter(p=>p.type==='up').length,1,'finger drag releases once');
  assert.equal(dw.filter(p=>p.type==='click'||p.type==='scroll').length,0,'drag is not a tap or scroll');
  assert.ok(dw.findIndex(p=>p.type==='move') < dw.findIndex(p=>p.type==='down'));
  assert.equal(dw.at(-1)?.type,'up','queued compatibility movement cannot land after the release');
  desktopPhone.packets.length = 0;
  await dp.mouse.click(tx,ty);
  await dp.waitForTimeout(80);
  assert.deepEqual(input(desktopPhone.packets).filter(p=>p.type==='down'||p.type==='up').map(p=>p.type),
    ['down','up'],'a physical mouse still has exactly one press/release after finger input');
  console.log('PASS: phone touch and real mouse coexist in saved desktop mode, with one click and an ordered drag');
  }
  await capture(page, 'phone-ar');
  await page.getByRole('button', {name:'كيبورد', exact:true}).click();
  const field = page.locator('.kbinput');
  assert.ok(await field.evaluate(el=>document.activeElement===el),'typing tap must focus synchronously');
  await field.fill('ab😀');
  await page.waitForTimeout(300);
  packets.length = 0;
  await field.press('Backspace');
  await page.waitForTimeout(100);
  assert.equal(input(packets).filter(p => p.type === 'key' && p.key === 'Backspace').length, 1,
    'deleting one emoji must send one Backspace');
  packets.length = 0;
  await page.getByRole('button', {name:'Backspace', exact:true}).click();
  await field.fill('س');
  await page.waitForTimeout(300);
  assert.deepEqual(input(packets).map(p => p.type === 'text' ? ['text',p.value] : [p.type,p.key]),
    [['key','Backspace'], ['text','س']], 'toolbar Backspace resets the phone typing baseline');

  await field.fill('');
  await page.waitForTimeout(100);
  packets.length = 0;
  await field.evaluate(el => {
    el.dispatchEvent(new CompositionEvent('compositionstart', {bubbles:true,data:''}));
    el.value = 'سلام';
    el.dispatchEvent(new InputEvent('input', {bubbles:true,inputType:'insertCompositionText',data:'سلام',isComposing:true}));
    el.dispatchEvent(new KeyboardEvent('keydown', {bubbles:true,cancelable:true,key:'Enter',code:'Enter',isComposing:true}));
  });
  await page.waitForTimeout(300);
  assert.equal(input(packets).length, 0, 'IME confirmation must not submit Enter or incomplete text');
  await field.evaluate(el => el.dispatchEvent(new CompositionEvent('compositionend', {bubbles:true,data:'سلام'})));
  await page.waitForTimeout(300);
  assert.deepEqual(input(packets).map(p => [p.type,p.value]), [['text','سلام']], 'composition commits exactly once');
  // A network break while an IME word is marked preserves it as a local draft.
  await field.fill('');
  await page.waitForTimeout(100);
  packets.length = 0;
  await field.evaluate(el => {
    el.dispatchEvent(new CompositionEvent('compositionstart', {bubbles:true}));
    el.value = 'مسودة';
    el.dispatchEvent(new InputEvent('input', {bubbles:true,isComposing:true,data:'مسودة'}));
  });
  phone.holdHello();
  const socketCount = phone.sockets.length;
  phone.sockets.at(-1).close({code:1011,reason:'isolated network interruption'});
  await page.waitForTimeout(100);
  await field.fill('مسودة جديدة');
  assert.equal(input(packets).length,0,'offline edits stay local until authenticated hello');
  for (let n=0; n<40 && phone.sockets.length<=socketCount; n++) await page.waitForTimeout(100);
  assert.ok(phone.sockets.length>socketCount,'recoverable close reconnects automatically');
  phone.hello(phone.sockets.at(-1));
  await page.waitForTimeout(350);
  assert.deepEqual(input(packets).map(p=>[p.type,p.value]), [['text','مسودة جديدة']],
    'recovery commits the complete interrupted IME draft exactly once');
  await page.getByRole('button', {name:'تم', exact:true}).click();
  // The dock is permanent now: it must still be there, uncovered, after the keyboard closes.
  await page.locator('.toolbar:not(.under-keyboard)').waitFor();

  for (const [width,height] of [[844,390],[390,844],[844,390],[390,844]]) {
    await page.setViewportSize({width,height});
    await page.waitForTimeout(100);
    const boxes = await page.evaluate(() => {
      const a = document.querySelector('.remote-stage').getBoundingClientRect();
      const b = document.querySelector('.toolbar').getBoundingClientRect();
      const canvas = document.querySelector('canvas');
      const data = canvas.getContext('2d').getImageData(canvas.width/2,canvas.height/2,1,1).data;
      return {overlap:Math.max(0,Math.min(a.right,b.right)-Math.max(a.left,b.left))*
        Math.max(0,Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)), pixel:[...data]};
    });
    assert.equal(boxes.overlap,0,'phone rotation must keep controller chrome outside the desktop');
    assert.ok(boxes.pixel.some((n,i) => i < 3 && n > 13),'rotation must retain the decoded desktop frame');
  }
  await page.setViewportSize({width:844,height:390});
  await capture(page, 'phone-landscape-ar');

  const desktop = await viewer({viewport:{width:1366,height:900}},'desktop');
  const dp = desktop.page;
  await dp.getByRole('button', {name:'Settings',exact:true}).click();
  await dp.getByRole('dialog').waitFor();
  desktop.packets.length=0;
  await dp.keyboard.press('Tab');
  await dp.keyboard.press('ArrowDown');
  await dp.keyboard.press('Escape');
  await dp.waitForTimeout(100);
  assert.deepEqual(input(desktop.packets),[],'modal navigation must never reach the remote PC');
  await dp.locator('canvas').click({position:{x:500,y:350}});
  desktop.packets.length=0;
  await dp.keyboard.press('ArrowLeft');
  await dp.waitForTimeout(100);
  assert.equal(input(desktop.packets).filter(p=>p.type==='key').length,2,
    'physical keyboard must resume after the modal closes');

  // A REAL MOUSE WHEEL AND A REAL FINGER MUST AGREE ON WHICH WAY IS DOWN.
  //
  // desktop.test.ts already exercised DesktopInput on its own, and passed the whole time the
  // browser scrolled backwards: the inversion was not in DesktopInput, it was in the callback
  // RemoteScreen hands it, and nothing tested the two together. So this asserts the SIGN THAT
  // LEAVES THE PAGE, from the production bundle, for both input paths at once.
  //
  // The wire contract is InputInjector.Scroll's: "dx/dy arrive in wheel notches, positive =
  // right / down". Turning the wheel down and swiping a finger up (with natural scrolling, the
  // default) are the same intent — scroll down — so both must put a POSITIVE dy on the wire.
  desktop.packets.length = 0;
  await dp.mouse.move(500,350);
  await dp.mouse.wheel(0,120);
  await dp.waitForTimeout(150);
  const wheelDown = input(desktop.packets).filter(p => p.type === 'scroll');
  assert.ok(wheelDown.length > 0, 'a wheel turn must reach the wire');
  assert.ok(wheelDown.every(p => p.dy > 0),
    `wheel down must scroll the remote down (positive dy), got ${wheelDown.map(p=>p.dy)}`);
  desktop.packets.length = 0;
  await dp.mouse.wheel(120,0);
  await dp.waitForTimeout(150);
  const wheelRight = input(desktop.packets).filter(p => p.type === 'scroll');
  assert.ok(wheelRight.length > 0 && wheelRight.every(p => p.dx > 0),
    `wheel right must scroll the remote right (positive dx), got ${wheelRight.map(p=>p.dx)}`);

  // The same intent through the touch path, on the phone viewer, at its current size.
  packets.length = 0;
  await page.evaluate(async () => {
    const c = document.querySelector('canvas.screen-canvas');
    const r = c.getBoundingClientRect();
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    const ev = (type, py, buttons) => c.dispatchEvent(new PointerEvent(type, {bubbles:true,
      cancelable:true, pointerId:31, pointerType:'touch', isPrimary:true, clientX:x, clientY:py,
      button:0, buttons}));
    ev('pointerdown', y, 1);
    for (let i = 1; i <= 8; i++) {
      await new Promise(r => setTimeout(r, 16));
      ev('pointermove', y - i * 12, 1);
    }
    ev('pointerup', y - 96, 0);
  });
  await page.waitForTimeout(250);
  const swipeUp = input(packets).filter(p => p.type === 'scroll');
  assert.ok(swipeUp.length > 0, 'a finger swipe must reach the wire');
  assert.ok(swipeUp.every(p => p.dy > 0),
    `swiping up with natural scrolling must scroll the remote down (positive dy), got ${swipeUp.map(p=>p.dy)}`);
  await capture(dp, 'desktop-en');
  const trackpad = await viewer({viewport:{width:390,height:844},deviceScaleFactor:3,
    isMobile:true,hasTouch:true,colorScheme:'dark'}, 'trackpad', 'ar', true);
  await trackpad.page.waitForFunction(() => document.querySelector('.remote-cursor').hidden);
  const cdp = await trackpad.page.context().newCDPSession(trackpad.page);
  const touch = (type,points) => cdp.send('Input.dispatchTouchEvent',{type,touchPoints:points});
  trackpad.packets.length = 0;
  await touch('touchStart',[{x:160,y:400}]);
  await touch('touchMove',[{x:190,y:400}]);
  await touch('touchMove',[{x:220,y:400}]);
  await touch('touchEnd',[]);
  await trackpad.page.waitForTimeout(80);
  assert.ok(trackpad.packets.some(p=>p.type==='moveRelative' && p.dx>0),'trackpad uses real relative motion');
  assert.ok(!trackpad.packets.some(p=>p.type==='move' || p.type==='click'),'trackpad never warps the cursor');
  trackpad.packets.length = 0;
  await touch('touchStart',[{x:160,y:400}]);
  await touch('touchEnd',[]);
  await trackpad.page.waitForTimeout(80);
  assert.equal(trackpad.packets.filter(p=>p.type==='clickCurrent').length,1,'tap clicks the actual host cursor');
  await capture(trackpad.page,'phone-dark-ar');
  await trackpad.page.getByRole('button',{name:'الإعدادات',exact:true}).click();
  await trackpad.page.locator('.sheet').evaluate(async el => {
    await Promise.all(el.getAnimations().map(animation=>animation.finished));
  });
  const headingClear = await trackpad.page.locator('.sheet').evaluate(sheet => {
    const close = sheet.querySelector('.sheet-close').getBoundingClientRect();
    const range = document.createRange(); range.selectNodeContents(sheet.querySelector('h3'));
    const title = range.getBoundingClientRect();
    return close.width >= 44 && close.height >= 44 &&
      (close.right <= title.left || title.right <= close.left || close.bottom <= title.top);
  });
  assert.ok(headingClear, 'Arabic sheet title and 44px close target must not overlap');
  await capture(trackpad.page,'settings-dark-ar');
  await trackpad.page.locator('.sheet-close').click();
  await trackpad.page.getByRole('button',{name:'الإعدادات',exact:true}).click();
  await trackpad.page.getByRole('tab',{name:'الصورة'}).click();
  await capture(trackpad.page,'display-dark-ar');
  await trackpad.page.getByRole('button',{name:/توفير البيانات 576p/}).click();
  await trackpad.page.getByRole('button',{name:'تلقائي',exact:true}).click();
  assert.equal(await trackpad.page.evaluate(() => JSON.parse(localStorage.getItem('moremote.presetIdx'))),1,
    'Auto starts at the same phone-appropriate rung as a new session instead of keeping manual 576p');
  await trackpad.page.locator('.sheet-close').click();

  // Both clipboard directions stay local to this isolated test. Prove that a failed
  // PC clipboard write never sends Ctrl+V with whatever used to be on that PC.
  const cp = trackpad.page;
  await cp.evaluate(() => {
    window.phoneClipboard = 'MoOS العربية 😀';
    Object.defineProperty(navigator, 'clipboard', {configurable:true,value:{
      readText: async () => window.phoneClipboard,
      writeText: async text => { window.phoneClipboard = text; },
    }});
  });
  let pcText = 'من الكمبيوتر 😀';
  let rejectWrite = false;
  await cp.route('**/api/clipboard', async route => {
    if (route.request().method() === 'GET') return route.fulfill({json:{kind:'text',text:pcText}});
    if (rejectWrite) return route.fulfill({status:503,json:{error:'isolated failure'}});
    pcText = route.request().postDataJSON().text;
    return route.fulfill({json:{ok:true}});
  });
  await cp.getByRole('button',{name:'الحافظة والملفات',exact:true}).click();
  await cp.locator('textarea[readonly]').filter({visible:true}).waitFor();
  await cp.waitForFunction(() => document.querySelector('textarea[readonly]')?.value === 'من الكمبيوتر 😀');
  await cp.getByRole('button',{name:'نسخ',exact:true}).click();
  assert.equal(await cp.evaluate(() => window.phoneClipboard),pcText,'PC text copies to phone');
  await cp.evaluate(() => { window.phoneClipboard = 'MoOS العربية 😀'; });
  await cp.getByRole('button',{name:'لصق من حافظة الهاتف',exact:true}).click();
  const draft = cp.locator('textarea:not([readonly])');
  assert.equal(await draft.inputValue(),'MoOS العربية 😀','phone clipboard becomes an editable draft');
  trackpad.packets.length = 0;
  await cp.getByRole('button',{name:'إرسال ولصق',exact:true}).click();
  await cp.waitForTimeout(150);
  assert.equal(pcText,'MoOS العربية 😀');
  assert.equal(input(trackpad.packets).filter(p=>p.type==='combo').length,1);
  rejectWrite = true;
  trackpad.packets.length = 0;
  await cp.getByRole('button',{name:'إرسال ولصق',exact:true}).click();
  await cp.waitForTimeout(150);
  assert.deepEqual(input(trackpad.packets),[],'failed clipboard upload must never paste stale PC data');
  await cp.locator('.toast').waitFor({state:'hidden'});
  await capture(cp,'clipboard-dark-ar');

  // Emulate the visual viewport keyboard contract (Chromium headless has no OS
  // keyboard). Verify geometry for suggestion/emoji-panel heights and iOS panning.
  for (const [height,offsetTop] of [[480,0],[370,20],[844,0]]) {
    await cp.evaluate(({height,offsetTop}) => {
      Object.defineProperties(window.visualViewport, {
        height:{configurable:true,value:height}, offsetTop:{configurable:true,value:offsetTop},
      });
      window.visualViewport.dispatchEvent(new Event('resize'));
    },{height,offsetTop});
    const box = await cp.locator('.sheet').boundingBox();
    assert.ok(box.y >= offsetTop && box.y + box.height <= height + offsetTop + 1,
      'clipboard sheet must fit above the phone keyboard');
  }
  await cp.evaluate(() => { navigator.clipboard.readText = async () => { throw new Error('denied'); }; });
  await cp.getByRole('button',{name:'لصق من حافظة الهاتف',exact:true}).click();
  assert.equal(await draft.evaluate(el=>document.activeElement===el),true,'denied clipboard read focuses manual paste');
  assert.equal(await draft.inputValue(),'MoOS العربية 😀','denied read preserves the draft');
  await cp.locator('.sheet-close').click();
  // The old Settings Copy/Paste buttons forwarded PC shortcuts only. They never
  // transferred anything to/from the phone although their labels promised it.
  rejectWrite = false;
  pcText = 'Selected on PC';
  await cp.evaluate(() => { navigator.clipboard.readText = async () => window.phoneClipboard; });
  await cp.getByRole('button',{name:'الحافظة والملفات',exact:true}).click();
  await cp.locator('textarea[readonly]').filter({visible:true}).waitFor();
  trackpad.packets.length = 0;
  await cp.getByRole('button',{name:'نسخ إلى هذا الجهاز',exact:true}).click();
  await cp.waitForFunction(() => window.phoneClipboard === 'Selected on PC');
  assert.equal(input(trackpad.packets).filter(p=>p.type==='combo').length,1,
    'Copy sends one PC shortcut then copies the resulting PC clipboard to this device');
  trackpad.packets.length = 0;
  await cp.evaluate(() => { window.phoneClipboard = 'Phone to PC'; });
  await cp.getByRole('button',{name:'لصق من هذا الجهاز',exact:true}).click();
  await cp.waitForFunction(() => document.querySelector('.toast')?.textContent?.includes('تم لصق النص على الكمبيوتر'));
  assert.equal(pcText,'Phone to PC');
  assert.equal(input(trackpad.packets).filter(p=>p.type==='combo').length,1,
    'Paste transfers phone text before one PC Paste');
  rejectWrite = true;
  trackpad.packets.length = 0;
  await cp.getByRole('button',{name:'لصق من هذا الجهاز',exact:true}).click();
  await cp.waitForTimeout(150);
  assert.deepEqual(input(trackpad.packets),[],
    'failed transfer must not paste stale PC clipboard from the Settings button');
  await cp.locator('.sheet-close').click();
  await cp.getByRole('button',{name:'كيبورد',exact:true}).click();
  assert.ok(await cp.locator('.kbinput').evaluate(el=>document.activeElement===el));
  for (const [height,offsetTop] of [[480,0],[370,20],[844,0]]) {
    await cp.evaluate(({height,offsetTop}) => {
      Object.defineProperties(window.visualViewport, {
        height:{configurable:true,value:height}, offsetTop:{configurable:true,value:offsetTop},
      });
      window.visualViewport.dispatchEvent(new Event('resize'));
    },{height,offsetTop});
    const box = await cp.locator('.kbbar').boundingBox();
    assert.ok(box.y >= offsetTop && box.y + box.height <= height + offsetTop + 1,
      'typing and shortcuts must remain above the phone keyboard');
  }
  await cp.locator('.toast').waitFor({state:'hidden'});
  await capture(cp,'keyboard-dark-ar');

  // THE UPRIGHT DESKTOP ON AN UPRIGHT PHONE, AND THE ONE TAP OUT OF IT.
  //
  // A 16:9 desktop fitted to a 9:19.5 phone covers a measured 28.6% of the stage; the rest is
  // black and the text is about a pixel tall. Auto deliberately does NOT turn the picture (that
  // shipped once and was reported as a fault), so the fix is an offer — and an offer is only
  // worth anything if it is present exactly when the picture is small and gone otherwise.
  const fill = await viewer({viewport:{width:390,height:844}, deviceScaleFactor:3,
    isMobile:true, hasTouch:true}, 'touch', 'ar', false, null);
  // Accepting or dismissing writes a preference; clear both so each case starts from the default
  // the app actually ships. The init script above leaves `orient` unset for this viewer.
  const unseed = () => fill.page.evaluate(() => {
    localStorage.removeItem('moremote.orient');
    localStorage.removeItem('moremote.fillOfferHidden');
  });
  const coverage = () => fill.page.evaluate(() => {
    const c = document.querySelector('canvas.screen-canvas');
    // The drawn picture's extent down the middle of the canvas, read off the canvas itself.
    const row = c.getContext('2d').getImageData(Math.round(c.width / 2), 0, 1, c.height).data;
    let top = -1, bottom = -1;
    for (let y = 0; y < c.height; y++) {
      const i = y * 4;
      if (!(row[i] < 10 && row[i+1] < 12 && row[i+2] < 18)) { if (top < 0) top = y; bottom = y; }
    }
    return top < 0 ? 0 : (bottom - top + 1) / c.height;
  });
  await fill.page.locator('.fill-offer-act').waitFor();
  const beforeShare = await coverage();
  assert.ok(beforeShare < 0.42,
    `an upright desktop on an upright phone must be the small case (was ${beforeShare})`);
  await fill.page.locator('.fill-offer-act').click();
  await fill.page.waitForTimeout(400);
  const afterShare = await coverage();
  assert.ok(afterShare > 0.8, `one tap must fill the phone with the desktop (was ${afterShare})`);
  assert.equal(await fill.page.locator('.fill-offer').count(), 0,
    'the offer must withdraw once it has been accepted');
  // Landscape has no problem to solve, so it must never be asked about one.
  await unseed();
  await fill.page.setViewportSize({width:844,height:390});
  await fill.page.reload();
  await fill.page.locator('.toolbar-primary').waitFor();
  await fill.page.waitForTimeout(400);
  assert.equal(await fill.page.locator('.fill-offer').count(), 0,
    'a landscape phone already fills and must not be offered a rotation');
  // Dismissal is a decision, and it has to outlive the tab.
  await fill.page.setViewportSize({width:390,height:844});
  await fill.page.reload();
  await fill.page.locator('.fill-offer-dismiss').click();
  await fill.page.reload();
  await fill.page.locator('.toolbar-primary').waitFor();
  await fill.page.waitForTimeout(400);
  assert.equal(await fill.page.locator('.fill-offer').count(), 0,
    'a dismissed offer must stay dismissed after a reload');

  // THE HOST'S OWN ENCODE BUDGET, END TO END.
  //
  // moos-visual-tier publishes "1280x720@30" for the maintainer's 2-core A1 and the agent now
  // relays it in `hello`. What matters is the number that leaves the page: Auto must never ask a
  // box for more pixels than it has said it can make, and a preset chosen by hand must still be
  // honoured or the button is a lie.
  //
  // The comparison is made against a viewer of the SAME shape with no ceiling, rather than
  // against a literal width: pickStartPreset reads this browser's own cores and link, so the
  // unbounded answer legitimately differs between machines (the CI runner and the 2-core A1 that
  // this is about do not agree). The ceiling's EFFECT is the claim.
  const settingsWidth = async v => {
    await v.page.waitForTimeout(400);
    const last = v.packets.filter(p => p.type === 'settings').at(-1);
    assert.ok(last, 'the viewer must push settings after hello');
    return last.width;
  };
  const desktopVp = {viewport:{width:1366,height:900}};
  const uncapped = await viewer(desktopVp, 'desktop', 'en');
  const plainWidth = await settingsWidth(uncapped);
  assert.ok(plainWidth >= 720, `an unbounded viewer still asks for a real width, got ${plainWidth}`);

  const LOW = 960;   // under every preset's width, and over encodeWidth()'s 720 floor
  const capped = await viewer(desktopVp, 'desktop', 'en', false, 'off',
    {maxWidth:LOW, maxHeight:540, maxFps:30});
  const autoWidth = await settingsWidth(capped);
  assert.ok(autoWidth <= LOW, `Auto must respect the host ceiling, asked for ${autoWidth}`);
  assert.ok(autoWidth < plainWidth,
    `the ceiling must actually change the request (${autoWidth} vs ${plainWidth} unbounded)`);

  // It has to SAY so. A limit that acts without explaining itself is indistinguishable from the
  // app being bad at its job.
  await capped.page.getByRole('button', {name:'Settings', exact:true}).click();
  await capped.page.getByRole('tab', {name:'Picture'}).click();
  await capped.page.getByRole('dialog').waitFor();
  assert.match(await capped.page.locator('.sheet').innerText(), /960×540@30/,
    'the Picture settings must name the host limit they are applying');

  // And a preset chosen by hand goes past it, or the button is a dead control.
  capped.packets.length = 0;
  await capped.page.getByRole('button', {name:/^Sharp/}).click();
  const manualWidth = await settingsWidth(capped);
  assert.ok(manualWidth > LOW,
    `choosing Sharp by hand must go past the host ceiling, asked for ${manualWidth}`);

  // The host can be upright even when its published budget is landscape.
  // Keep the decoded frame distinct from the host's logical desktop.
  const bytes = Buffer.from(await uncapped.page.evaluate(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 720;
    canvas.height = 1200;
    return canvas.toDataURL().split(',')[1];
  }), 'base64');
  const upright = await viewer({viewport:{width:390,height:844},deviceScaleFactor:3,
    isMobile:true,hasTouch:true}, 'touch', 'en', false, 'off',
    {maxWidth:1280,maxHeight:720,maxFps:30}, 'default', false, null, 'KWin EIS', false,
    {screen:{w:960,h:1600}, bytes});
  assert.equal(await settingsWidth(upright), 720, 'Auto fits the portrait capture');
  upright.packets.length = 0;
  await upright.page.waitForTimeout(2600);
  assert.equal(upright.packets.filter(p => p.type === 'settings').length, 0,
    'stable viewport above the cap must not keep resending the same width');
  await upright.page.getByRole('button', {name:'Settings', exact:true}).click();
  await upright.page.getByRole('tab', {name:'Picture'}).click();
  await upright.page.getByRole('button', {name:/^Balanced/}).click();
  assert.ok(await settingsWidth(upright) > 720, 'manual choice releases the portrait cap');
  upright.packets.length = 0;
  await upright.page.locator('.quality-auto').click();
  assert.equal(await settingsWidth(upright), 720, 'Auto reapplies even on the same rung');
  await upright.page.context().close();

  // A manual Data saver choice must stay pinned while low-RTT pongs keep arriving. On the
  // owner's cellular relay, the About panel showed Data saver while the wire later climbed back
  // to Balanced, rebuilding the encoder and bringing back the freezes.
  const pinned = await viewer({viewport:{width:390,height:844},deviceScaleFactor:3,
    isMobile:true,hasTouch:true},'touch');
  await pinned.page.getByRole('button', {name:'Settings', exact:true}).click();
  await pinned.page.getByRole('tab', {name:'Picture'}).click();
  pinned.packets.length = 0;
  await pinned.page.getByRole('button', {name:/^Data saver/}).click();
  await pinned.page.waitForTimeout(400);
  assert.equal(pinned.packets.filter(p => p.type === 'settings').at(-1)?.width, 1024,
    'manual Data saver must immediately ask for at most 1024px');
  assert.equal(await pinned.page.evaluate(() => JSON.parse(localStorage.getItem('moremote.autoQuality'))), false,
    'a manual quality choice must disable Auto');
  await pinned.page.waitForTimeout(22000);
  assert.equal(pinned.packets.filter(p => p.type === 'settings').at(-1)?.width, 1024,
    'the Auto ladder must not silently undo a manual Data saver choice');

  const safariPhone = await viewer({viewport:{width:393,height:852},deviceScaleFactor:3,
    isMobile:true,hasTouch:true},'touch','en',false,'off',null,'silent');
  await safariPhone.page.waitForTimeout(400);
  assert.ok(safariPhone.packets.filter(p => p.type === 'settings').at(-1)?.width <= 1024,
    'Auto on a phone with no link class must not send Balanced over a cellular relay');
  assert.equal(safariPhone.packets.filter(p => p.type === 'settings').at(-1)?.quality, 52,
    'Auto on Safari-shaped phone must use Data saver from its first hello');

  // Fresh video can earn detail over both direct and healthy relay-shaped links.
  // Both receive freshly decoded pictures, so this exercises the actual settings wire.
  // Finished scenarios must not keep their decoders, pings and renderer processes
  // competing with this measured 60 ms link on a two-core native runner.
  for (const context of contexts.splice(0)) await context.close();
  const directPhone = await viewer({viewport:{width:393,height:852},deviceScaleFactor:3,
    isMobile:true,hasTouch:true},'touch','en',false,'off',null,'silent',false,6);
  const relayPhone = await viewer({viewport:{width:393,height:852},deviceScaleFactor:3,
    isMobile:true,hasTouch:true},'touch','en',false,'off',null,'silent',false,60);
  const congestedPhone = await viewer({viewport:{width:393,height:852},deviceScaleFactor:3,
    isMobile:true,hasTouch:true},'touch','en',false,'off',null,'silent',false,180);
  await directPhone.page.waitForTimeout(30000);
  assert.equal(directPhone.packets.filter(p => p.type === 'settings').at(-1)?.quality,68,
    'fresh low RTT and decoded video must permit one bounded detail upgrade');
  assert.equal(relayPhone.packets.filter(p => p.type === 'settings').at(-1)?.quality,68,
    'fresh decoded video over a healthy relay must permit readable detail');
  assert.equal(congestedPhone.packets.filter(p => p.type === 'settings').at(-1)?.quality,52,
    'congestion must retain the conservative phone ceiling');
  assert.ok(directPhone.packets.filter(p => p.type === 'settings').every(p => p.width <= 1366),
    'an unzoomed narrow phone must not jump to Sharp or Ultra');
  for (const context of contexts.splice(0)) await context.close();

  // ---------------------------------------------------------------------------------------------
  // THE GLASS CONSOLE (v56): the three modes in the dock, the desktop's own commands, the frame
  // rate as its own choice, sticky modifiers, and a Windows host getting Windows shortcuts.
  {
    const gc = await viewer({viewport:{width:390,height:844},deviceScaleFactor:3,isMobile:true,hasTouch:true},
      'touch','en');
    const gp = gc.page;
    assert.equal(await gp.locator('.toolbar-primary').getAttribute('aria-orientation'),'horizontal',
      'a portrait phone gets the bottom dock');

    // Trackpad: the picture goes to the top of the portrait stage and the space below is the pad.
    await gp.getByRole('button',{name:'Trackpad',exact:true}).click();
    await gp.locator('.pad-zone:not([hidden])').waitFor();
    const topPixel = await gp.evaluate(() => {
      const c = document.querySelector('canvas.screen-canvas');
      return [...c.getContext('2d').getImageData(Math.round(c.width / 2), Math.round(c.height * 0.04), 1, 1).data];
    });
    assert.ok(topPixel.some((n,i) => i < 3 && n > 13), 'Trackpad anchors the picture to the top of a portrait stage');
    const zone = await gp.locator('.pad-zone').boundingBox();
    const stage = await gp.locator('.remote-stage').boundingBox();
    assert.ok(zone.height >= 116 && zone.y + zone.height <= stage.y + stage.height + 1,
      'the pad outline fills the free space below the picture, inside the stage');
    gc.packets.length = 0;
    const gcd = await gp.context().newCDPSession(gp);
    const zx = zone.x + zone.width / 2, zy = zone.y + zone.height / 2;
    await gcd.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{id:11,x:zx,y:zy}]});
    await gcd.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{id:11,x:zx+40,y:zy-12}]});
    await gp.waitForTimeout(40);
    await gcd.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{id:11,x:zx+70,y:zy-20}]});
    await gp.waitForTimeout(40);
    await gcd.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
    await gp.waitForTimeout(80);
    const padInput = input(gc.packets);
    assert.ok(padInput.some(p => (p.type === 'move' || p.type === 'moveRelative') && p.mode === 'trackpad'),
      'a finger in the pad zone drives the pointer');
    assert.equal(padInput.filter(p => ['click','down','scroll'].includes(p.type)).length, 0,
      'sliding in the pad zone is neither a click, a drag nor a scroll');
    await capture(gp,'glass-trackpad-en');

    await gp.getByRole('button',{name:'Mouse & keys',exact:true}).click();
    assert.equal(await gp.locator('.remote.mouse-mode').count(), 1, 'the dock switches to Mouse & keys');
    await gp.getByRole('button',{name:'Touch',exact:true}).click();
    assert.equal(await gp.locator('.pad-zone:not([hidden])').count(), 0, 'Touch does not draw a pad');

    // The desktop's own commands: a media key keeps the sheet up, a desktop command closes it.
    await gp.getByRole('button',{name:'MoOS commands',exact:true}).click();
    await gp.getByRole('dialog',{name:'MoOS commands'}).waitFor();
    await capture(gp,'glass-moos-en');
    // All requests in this context terminate at the fixture above, never at the host.
    const powerRequests = [];
    gp.on('request', req => {
      if (new URL(req.url()).pathname === '/api/power') powerRequests.push(req.postDataJSON());
    });
    for (const action of ['Restart', 'Restart', 'Sleep']) {
      await gp.getByRole('button',{name:action,exact:true}).click();
      const confirmation = gp.getByRole('alertdialog');
      const confirm = confirmation.locator('button.danger');
      const recovery = confirmation.getByRole('checkbox');
      assert.equal(await confirm.isDisabled(), true);
      assert.equal(await recovery.isChecked(), false);
      await recovery.check();
      assert.equal(await confirm.isEnabled(), true);
      await confirmation.locator('#power-confirm-cancel').click();
      await gp.getByRole('dialog',{name:'MoOS commands'}).waitFor();
    }
    assert.deepEqual(powerRequests, [], 'cancellation and reopening never submit power');

    gc.packets.length = 0;
    await gp.getByRole('button',{name:'Volume up',exact:true}).click();
    assert.ok(gc.packets.some(p => p.type === 'key' && p.code === 'AudioVolumeUp' && p.down === undefined),
      'Volume up taps the physical media key');
    assert.equal(await gp.getByRole('dialog').count(), 1, 'volume keeps the sheet open for repeated presses');
    await gp.getByRole('button',{name:'Mira',exact:true}).click();
    assert.deepEqual(gc.packets.filter(p => p.type === 'combo').at(-1)?.keys, ['Meta','Space'],
      'Mira is MoOS\'s own Meta+Space');
    assert.equal(await gp.getByRole('dialog').count(), 0, 'a desktop command closes the sheet so its result shows');
    await gp.getByRole('button',{name:'MoOS commands',exact:true}).click();
    gc.packets.length = 0;
    await gp.getByRole('button',{name:'List open windows',exact:true}).click();
    assert.deepEqual(gc.packets.filter(p => p.type === 'combo').at(-1)?.keys, ['Meta','Space']);
    assert.ok(!gc.packets.some(p => p.type === 'text'));
    await gp.getByRole('button',{name:'Insert in focused field'}).click();
    assert.deepEqual(gc.packets.filter(p => p.type === 'text').map(p => p.value), ['List open windows']);
    assert.ok(!gc.packets.some(p => p.type === 'key' && p.code === 'Enter'));
    await gp.getByRole('button',{name:'MoOS commands',exact:true}).click();
    gc.packets.length = 0;
    await gp.getByRole('button',{name:'Overview',exact:true}).click();
    assert.deepEqual(gc.packets.filter(p => p.type === 'combo').map(p => p.keys), [['Meta','w']]);

    // Frame rate is its own choice on top of the resolution, and the readout follows it.
    await gp.getByRole('button',{name:'Settings',exact:true}).click();
    await gp.getByRole('tab',{name:'Picture'}).click();
    assert.match(await gp.locator('.live-main').innerText(), /640×360/);
    await gp.getByRole('button',{name:/^Sharp/}).click();
    gc.packets.length = 0;
    await gp.getByRole('button',{name:'60 fps',exact:true}).click();
    await gp.waitForTimeout(300);
    const fast = gc.packets.filter(p => p.type === 'settings').at(-1);
    assert.equal(fast?.fps, 60, '60 fps reaches the encoder request');
    assert.equal(fast?.quality, 80, 'the resolution choice is kept');
    assert.match(await gp.getByRole('button',{name:/^Sharp/}).getAttribute('aria-label'), /60 fps/,
      'the preset card states the frame rate and cost it will actually use');
    await capture(gp,'glass-picture-en');
    await gp.getByRole('button',{name:'From quality',exact:true}).click();
    await gp.waitForTimeout(300);
    assert.equal(gc.packets.filter(p => p.type === 'settings').at(-1)?.fps, 30, 'From quality restores the preset rate');
    await gp.locator('.sheet-close').click();

    // One-shot modifiers on the phone keyboard.
    await gp.getByRole('button',{name:'Keyboard',exact:true}).click();
    gc.packets.length = 0;
    await gp.getByRole('button',{name:'Ctrl',exact:true}).click();
    await gp.locator('.kbinput').fill('c');
    await gp.waitForTimeout(150);
    assert.deepEqual(input(gc.packets).filter(p => p.type === 'combo').map(p => p.keys), [['Control','c']],
      'Ctrl then c sends one Ctrl+C');
    assert.equal(input(gc.packets).filter(p => p.type === 'text').length, 0, 'the modified letter is not also typed');
    await gp.getByRole('button',{name:'F5',exact:true}).click();
    assert.ok(input(gc.packets).some(p => p.type === 'key' && p.key === 'F5'), 'function keys are on the panel');
    await capture(gp,'glass-keyboard-en');
    await gp.getByRole('button',{name:'Done',exact:true}).click();

    const win = await viewer({viewport:{width:1366,height:900}},'desktop','en',false,'off',null,'default',
      false,null,'Win32 SendInput');
    assert.equal(await win.page.locator('.toolbar-primary').getAttribute('aria-orientation'),'vertical',
      'a computer gets the side rail');
    await win.page.getByRole('button',{name:'Windows commands',exact:true}).click();
    await win.page.getByRole('dialog',{name:'Windows commands'}).waitFor();
    assert.equal(await win.page.getByRole('button',{name:'Mira',exact:true}).count(), 0,
      'a Windows host is not offered MoOS-only commands');
    win.packets.length = 0;
    await win.page.getByRole('button',{name:'Task Manager',exact:true}).click();
    assert.deepEqual(win.packets.filter(p => p.type === 'combo').at(-1)?.keys, ['Control','Shift','Escape']);
    console.log('PASS: Glass Console modes, pad zone, desktop commands, frame rate, sticky keys and Windows host');
  }

  // A local draft must not survive lock, unknown lock state, or an input revocation.
  const arabic = await viewer({viewport:{width:393,height:852},isMobile:true,hasTouch:true,
    reducedMotion:'reduce'}, 'touch', 'ar');
  const ar = arabic.page;
  for (const state of [{type:'hostState',locked:true}, {type:'hostState'}, {type:'inputState',ready:false}]) {
    await ar.getByRole('button',{name:'أوامر MoOS',exact:true}).click();
    arabic.packets.length = 0;
    await ar.getByRole('button',{name:'اضبط الشاشة الافتراضية الآن على 1920×1080',exact:true}).click();
    const draft = ar.locator('.mira-draft');
    await draft.waitFor();
    const socket = arabic.sockets.at(-1);
    socket.send(JSON.stringify(state));
    await draft.waitFor({state:'detached',timeout:3000});
    socket.send(JSON.stringify({type:'hostState',locked:false}));
    socket.send(JSON.stringify({type:'inputState',ready:true,secureText:true}));
    await ar.waitForTimeout(100);
    assert.equal(await draft.count(),0);
    assert.ok(!arabic.packets.some(p => p.type === 'text' || (p.type === 'key' && p.code === 'Enter')));
  }
  console.log('PASS: Arabic Mira display drafts expire on lock, unknown lock and loss of input');

  for (const language of ['ar', 'en']) {
    const greeter = await viewer({viewport:{width:393,height:852},isMobile:true,hasTouch:true,
      reducedMotion:'reduce'}, 'touch', language, false, 'off', null, 'default', false, null, 'KWin EIS', true);
    const p = greeter.page;
    const title = language === 'ar' ? 'تسجيل الدخول إلى MoOS' : 'Sign in to MoOS';
    await p.getByText(title, {exact:true}).waitFor();
    assert.equal(await p.getByRole('button',{name:language === 'ar' ? 'أوامر MoOS' : 'MoOS commands',exact:true}).count(),0);
    assert.equal(await p.getByRole('button',{name:language === 'ar' ? 'الحافظة والملفات' : 'Clipboard & files',exact:true}).count(),0);
    await capture(p, `prelogin-phone-${language}`);
    const passwordAction=p.getByRole('button',{name:language === 'ar' ? 'كتابة كلمة مرور' : 'Password typing',exact:true});
    greeter.sockets.at(-1).send(JSON.stringify({type:'inputState',ready:true,secureText:false}));
    await p.waitForTimeout(50);assert.equal(await passwordAction.isDisabled(),true);
    greeter.sockets.at(-1).send(JSON.stringify({type:'inputState',ready:true,secureText:true}));
    await p.waitForTimeout(50);assert.equal(await passwordAction.isEnabled(),true);
    await p.getByRole('button',{name:language === 'ar' ? 'كيبورد' : 'Keyboard',exact:true}).click();
    assert.equal(await p.locator('.kbinput').getAttribute('type'), 'password');
    assert.equal(await p.getByRole('button',{name:language === 'ar' ? 'نسخ إلى هذا الجهاز' : 'Copy to this device',exact:true}).count(),0);
    greeter.packets.length=0;
    await p.locator('.kbinput').fill('private-greeter-fixture');
    await p.waitForTimeout(150);
    assert.ok(greeter.packets.some(packet=>packet.type==='text' && packet.secure===true));
    await p.getByRole('button',{name:language === 'ar' ? 'تم' : 'Done',exact:true}).click();
    assert.equal(await p.locator('.kbinput').inputValue(), '', 'closing a greeter keyboard clears its secret');
    await p.setViewportSize({width:852,height:393});
    await capture(p, `prelogin-landscape-${language}`);
  }
  console.log('PASS: greeter AR/EN portrait/landscape, scoped auth, restricted actions and native-only password keyboard');

  const light = await viewer({viewport:{width:360,height:800},deviceScaleFactor:2,
    isMobile:true,hasTouch:true,colorScheme:'light',reducedMotion:'reduce'},'touch','ar');
  await capture(light.page,'phone-light-ar');
  await light.page.getByRole('button',{name:'الإعدادات',exact:true}).click();
  await capture(light.page,'settings-light-ar');
  assert.equal(await light.page.locator('.sheet').evaluate(el=>getComputedStyle(el).animationName),'none');
  assert.deepEqual(errors, [], 'browser must have no uncaught application errors');
  console.log('PASS: real Chromium phone Unicode/IME/shortcuts, rotation geometry, frame continuity and desktop modal input isolation');
} finally {
  for (const context of contexts) await context.close();
  await browser.close();
}
