/* ANTIVIUM appliance behaviour: two buttons, boot logo, autosave and automatic weather.
   Pure logic with no DOM, shared by the browser demo (?appliance) and mirrored in firmware/. */
(() => {
 'use strict';
 const RULES = Object.freeze({
  workers: 6,          // starting workers for every new farm
  holdOn: 2,           // seconds the power button is held to turn on
  holdOff: 3,          // seconds the power button is held to turn off (screens fade while held)
  resetShow: 1,        // seconds of reset hold before the progress bar appears
  resetHold: 5,        // seconds of reset hold that wipe the farm
  logo: 2.5,           // seconds the logo shows on every boot
  fade: 0.6,           // seconds for each dip to dark between scenes
  autosave: 60,        // seconds between automatic saves while the farm runs
  seedsFirst: [20 * 60, 40 * 60], seedsEvery: [2 * 3600, 6 * 3600], seedsCount: [5, 10], seedsMax: 50,
  rainFirst: [3600, 3 * 3600], rainEvery: [6 * 3600, 18 * 3600], rainLength: [120, 300],
 });
 const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), EPS = 1e-6; // EPS absorbs float drift in summed frame times

 // Weather and food come from the farm's own seed, so each farm keeps its rhythm across saves.
 function natureRandom(A) {
  let z = A.natureRng = ((A.natureRng ?? (A.seed ^ 0x1b873593)) + 0x6d2b79f5) | 0;
  z = Math.imul(z ^ z >>> 15, z | 1); z ^= z + Math.imul(z ^ z >>> 7, z | 61);
  return ((z ^ z >>> 14) >>> 0) / 4294967296;
 }
 const between = (A, [lo, hi]) => lo + (hi - lo) * natureRandom(A);
 /** Advance automatic food and rain. Call once per simulation step after A.time has moved. */
 function nature(A) {
  if (!Number.isFinite(A.nextSeeds)) A.nextSeeds = A.time + between(A, RULES.seedsFirst);
  if (!Number.isFinite(A.nextRain)) A.nextRain = A.time + between(A, RULES.rainFirst);
  const events = [];
  if (A.time >= A.nextSeeds) {
   A.food = Math.min(RULES.seedsMax, (A.food || 0) + Math.round(between(A, RULES.seedsCount)));
   A.nextSeeds = A.time + between(A, RULES.seedsEvery); events.push('seeds');
  }
  if (A.time >= A.nextRain) {
   A.rain = Math.max(A.rain || 0, between(A, RULES.rainLength));
   A.nextRain = A.time + between(A, RULES.rainEvery); events.push('rain');
  }
  return events;
 }

 /* Button and screen state machine.
    scene: 'dark' | 'logo' | 'farm'; light: 0..1 backlight; bar: null or 0..1 reset progress.
    step() returns events for the host: wake, sleep, save, reset, enter-farm. */
 function machine(wasOn) {
  return { state: wasOn ? 'logo' : 'off', t: 0, hold: 0, resetHold: 0, waitPower: false, waitReset: false,
   scene: wasOn ? 'logo' : 'dark', light: wasOn ? 1 : 0, bar: null, sinceSave: 0, booted: !!wasOn };
 }
 function step(m, input, dt) {
  const ev = [], power = !!input.power, reset = !!input.reset;
  if (!power) m.waitPower = false;
  if (!reset) m.waitReset = false;
  const pressPower = power && !m.waitPower, pressReset = reset && !m.waitReset;
  if (m.booted) { m.booted = false; ev.push('wake'); }
  switch (m.state) {
   case 'off':
    m.scene = 'dark'; m.light = 0; m.bar = null;
    if (pressPower) {
     m.hold += dt;
     if (m.hold >= RULES.holdOn - EPS) { m.hold = 0; m.waitPower = true; m.state = 'logo'; m.t = 0; m.scene = 'logo'; ev.push('wake'); }
    } else if (m.hold) { m.hold = 0; ev.push('sleep'); } // a short press: back to deep sleep
    break;
   case 'logo': {
    m.t += dt; m.bar = null;
    const end = RULES.logo, f = RULES.fade / 2;
    if (m.t < end) { m.scene = 'logo'; m.light = clamp(m.t / f, 0, 1); }
    else if (m.t < end + f) { m.scene = 'logo'; m.light = clamp(1 - (m.t - end) / f, 0, 1); }
    else if (m.t < end + 2 * f) { if (m.scene !== 'farm') ev.push('enter-farm'); m.scene = 'farm'; m.light = clamp((m.t - end - f) / f, 0, 1); }
    else { m.state = 'farm'; m.scene = 'farm'; m.light = 1; m.sinceSave = 0; }
    break;
   }
   case 'farm':
    m.sinceSave += dt;
    if (pressPower) {
     m.hold += dt; m.resetHold = 0; m.bar = null;
     m.light = clamp(1 - m.hold / RULES.holdOff, 0, 1);
     if (m.hold >= RULES.holdOff - EPS) {
      m.hold = 0; m.waitPower = true; m.state = 'off'; m.scene = 'dark'; m.light = 0; ev.push('save', 'sleep'); break;
     }
    } else {
     m.hold = 0; m.light = 1;
     if (pressReset) {
      m.resetHold += dt;
      m.bar = m.resetHold < RULES.resetShow ? null : clamp((m.resetHold - RULES.resetShow) / (RULES.resetHold - RULES.resetShow), 0, 1);
      if (m.resetHold >= RULES.resetHold - EPS) {
       m.resetHold = 0; m.bar = null; m.waitReset = true; m.state = 'logo'; m.t = 0; m.scene = 'logo'; m.light = 0; ev.push('reset'); break;
      }
     } else { m.resetHold = 0; m.bar = null; }
    }
    if (m.sinceSave >= RULES.autosave - EPS) { m.sinceSave = 0; ev.push('save'); }
    break;
  }
  return ev;
 }
 globalThis.AntAppliance = Object.freeze({ RULES, nature, natureRandom, machine, step });
})();
