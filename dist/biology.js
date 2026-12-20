/* Colony physiology: food, ageing, death, temperature and trail pheromone.
   Pure helpers only; index.html owns the colony state and calls these. */
(() => {
 'use strict';
 const DAY = 86400, tau = 2 * Math.PI;
 const clamp = (v, l, h) => Math.max(l, Math.min(h, v));
 // Display-tuning assumptions informed by harvester-ant literature, not
 // measurements of one species. Rates are per day of open (running) time.
 const RULES = Object.freeze({
  workerLifeDays: [150, 260], // adult worker lifespan range
  eatWorker: .4, eatQueen: 1, eatLarva: .09, // seed units per day
  reserveDays: 3, // food held in workers' crops before the stores matter
  starveHazard: .25, // fraction of workers lost per day once crops and stores are empty
  seedFallMinutes: [30, 70], // wind-blown seeds landing near the entrance
  trailHalfLife: 15 * 60, trailCap: 6,
  room: 21, swing: 2.5, warmest: 15 * 3600, heatMat: 6, // °C
  refTemp: 24, q10: 2.2, // brood development reference and temperature sensitivity
  middenDays: 5, // corpses on the refuse pile disappear after this
  dayStart: 6.5, dayEnd: 20 // local hours when foragers go out unless hungry
 });
 // Room air follows the local clock: coolest before dawn, warmest mid-afternoon.
 function airTemp(sec) { return RULES.room + RULES.swing * Math.cos(tau * (sec - RULES.warmest) / DAY); }
 // Soil damps and delays the daily swing with depth; a heat mat warms the base.
 // depth is 0 at the surface and 1 at the bottom of the Home frame.
 function soilTemp(sec, depth, heat = false) {
  const d = clamp(depth, 0, 2), damp = Math.exp(-2.2 * d), lag = d * 8 * 3600;
  return RULES.room + RULES.swing * damp * Math.cos(tau * (sec - RULES.warmest - lag) / DAY) +
   (heat ? RULES.heatMat * Math.min(1, .3 + .7 * d) : 0);
 }
 // Worker speed relative to a 21 °C room. Ants are ectotherms and slow when cool.
 function activity(T) { return T < 8 ? .15 : clamp(1 + .045 * (T - 21), .35, 1.3); }
 // Brood development rate relative to the 24 °C reference (Q10 ≈ 2.2), stalling
 // when too cold and falling off above ~32 °C.
 function devRate(T) {
  if (T < 12 || T > 38) return 0;
  const r = RULES.q10 ** ((T - RULES.refTemp) / 10);
  return T > 32 ? r * (38 - T) / 6 : r;
 }
 // Seed units eaten per second by the whole colony.
 function demand(workers, larvae) { return (RULES.eatWorker * workers + RULES.eatQueen + RULES.eatLarva * larvae) / DAY; }
 function cropCapacity(workers, larvae) { return Math.max(1, demand(workers, larvae) * DAY * RULES.reserveDays); }
 function daylight(sec) { const h = (sec / 3600) % 24; return h >= RULES.dayStart && h < RULES.dayEnd; }
 // Returning foragers mark the entrance; a stronger trail recruits more of them.
 function recruits(trail) { return 1 + Math.min(3, Math.floor((trail || 0) / 1.5)); }
 function decayTrail(trail, dt) {
  const k = Math.pow(.5, dt / RULES.trailHalfLife);
  for (let i = 0; i < trail.length; i++) if (trail[i]) { const v = trail[i] * k; trail[i] = v < .02 ? 0 : v; }
 }
 function mark(trail, node, amount) {
  if (!Number.isInteger(node) || node < 0) return;
  trail[node] = Math.min(RULES.trailCap, (trail[node] || 0) + amount);
 }
 globalThis.AntBiology = Object.freeze({ RULES, airTemp, soilTemp, activity, devRate, demand, cropCapacity, daylight, recruits, decayTrail, mark });
})();
