// Winky mock: fakes /state, /route, /cmd and /intent so dashboard.html?mock=1 runs with no QNX server.
// It plays a scripted drive of the Baghdad route that walks through every dashboard state.
(function () {
'use strict';
const EMBED = {"name":"Baghdad: Tahrir Square to Mansour","length_m":10420.5,"points":[[33.341055,44.400793,0.0],[33.340998,44.400674,12.7],[33.340944,44.400596,22.2],[33.340831,44.400475,39.0],[33.340426,44.401094,112.0],[33.340201,44.40143,152.1],[33.339918,44.401853,202.4],[33.339806,44.402028,222.9],[33.339517,44.402474,275.3],[33.339505,44.402493,277.5],[33.339234,44.402893,325.4],[33.339075,44.403127,353.4],[33.338946,44.403316,376.1],[33.338859,44.403444,391.4],[33.338614,44.403804,434.5],[33.338553,44.403892,445.1],[33.338545,44.403904,446.6],[33.338417,44.404101,469.7],[33.3382,44.404435,509.1],[33.338029,44.404691,539.5],[33.338018,44.404707,541.4],[33.337828,44.404988,575.0],[33.337564,44.405378,621.6],[33.337271,44.405816,673.8],[33.336929,44.406338,735.4],[33.336643,44.406775,787.0],[33.336592,44.406845,795.6],[33.336496,44.40698,812.1],[33.336043,44.407614,889.6],[33.335804,44.407949,930.5],[33.335718,44.40807,945.2],[33.335694,44.408101,949.2],[33.335658,44.408148,955.1],[33.335628,44.408187,960.0],[33.335483,44.408375,983.8],[33.335276,44.408178,1013.2],[33.33507,44.407989,1042.1],[33.334538,44.407457,1119.1],[33.334497,44.407415,1125.1],[33.334057,44.406879,1194.9],[33.333726,44.406342,1256.9],[33.333197,44.40552,1353.3],[33.333089,44.405334,1374.4],[33.332969,44.40517,1394.6],[33.33293,44.405023,1409.0],[33.332853,44.404909,1422.6],[33.332747,44.404836,1436.2],[33.332652,44.404814,1446.9],[33.332555,44.404825,1457.8],[33.332465,44.404869,1468.6],[33.332361,44.404984,1484.3],[33.332322,44.405071,1493.5],[33.332206,44.405183,1510.1],[33.332098,44.405251,1523.6],[33.331407,44.405764,1614.1],[33.33069,44.4063,1708.1],[33.330237,44.406593,1765.3],[33.329914,44.406821,1807.0],[33.329868,44.406851,1812.8],[33.329841,44.406865,1816.1],[33.329814,44.406871,1819.2],[33.329786,44.406871,1822.3],[33.329754,44.406872,1825.8],[33.329722,44.406878,1829.4],[33.329684,44.40689,1833.8],[33.329647,44.406909,1838.3],[33.329613,44.406933,1842.7],[33.329474,44.407031,1860.6],[33.329119,44.407266,1905.7],[33.328723,44.407546,1956.9],[33.328317,44.407815,2008.5],[33.328254,44.407824,2015.5],[33.328202,44.407823,2021.3],[33.32815,44.407814,2027.1],[33.328099,44.407799,2033.0],[33.328073,44.407788,2036.0],[33.328032,44.407745,2042.1],[33.327989,44.407707,2048.1],[33.327885,44.407647,2060.9],[33.327772,44.407614,2073.8],[33.327717,44.407612,2079.9],[33.327656,44.407612,2086.7],[33.327543,44.407639,2099.5],[33.32746,44.407682,2109.6],[33.327225,44.407685,2135.7],[33.327161,44.407672,2142.9],[33.327102,44.407645,2150.0],[33.326928,44.407459,2175.9],[33.326593,44.407009,2231.9],[33.326364,44.406687,2271.2],[33.326212,44.406475,2297.1],[33.323516,44.402712,2757.7],[33.323502,44.402693,2760.1],[33.322369,44.40112,2953.0],[33.322262,44.400945,2973.2],[33.322102,44.400691,3002.7],[33.321553,44.399954,3094.5],[33.32148,44.399856,3106.6],[33.321363,44.399699,3126.2],[33.321225,44.399514,3149.2],[33.320722,44.398719,3241.9],[33.319479,44.396973,3455.0],[33.319172,44.396524,3508.9],[33.318146,44.395056,3686.7],[33.317951,44.394749,3722.6],[33.317634,44.394249,3780.9],[33.317563,44.394109,3796.1],[33.317488,44.393972,3811.3],[33.317408,44.393839,3826.6],[33.317324,44.39371,3841.8],[33.317288,44.39366,3847.9],[33.317142,44.393465,3872.2],[33.317082,44.393388,3882.0],[33.317025,44.393315,3891.3],[33.316835,44.393062,3922.9],[33.316793,44.393006,3929.9],[33.315214,44.390906,4192.4],[33.314783,44.390298,4266.5],[33.31451,44.389902,4314.2],[33.313754,44.388807,4446.1],[33.313405,44.388289,4508.0],[33.312838,44.387466,4607.1],[33.312558,44.387014,4659.4],[33.312453,44.386816,4681.2],[33.312358,44.386619,4702.3],[33.312252,44.386388,4726.8],[33.312126,44.386065,4759.9],[33.311986,44.385596,4806.2],[33.311885,44.385134,4850.6],[33.311811,44.384707,4891.1],[33.311761,44.384302,4929.1],[33.311747,44.384052,4952.4],[33.31172,44.382995,5050.7],[33.311714,44.382359,5109.8],[33.311656,44.381624,5178.4],[33.311605,44.381308,5208.3],[33.31154,44.381012,5236.7],[33.311378,44.38043,5293.7],[33.311011,44.379724,5371.0],[33.310881,44.379495,5396.7],[33.310729,44.379287,5422.4],[33.310522,44.379048,5454.4],[33.310311,44.378841,5484.7],[33.309961,44.378569,5531.1],[33.309604,44.378325,5576.9],[33.309243,44.378129,5620.9],[33.308935,44.378,5657.2],[33.307436,44.377515,5829.9],[33.306965,44.377341,5884.7],[33.306618,44.377201,5925.4],[33.30638,44.377078,5954.2],[33.306087,44.376906,5990.5],[33.305824,44.37672,6024.5],[33.305639,44.37658,6048.8],[33.305435,44.376408,6076.6],[33.305296,44.376284,6095.9],[33.305056,44.37605,6130.3],[33.304722,44.375672,6181.4],[33.304451,44.375323,6225.7],[33.303907,44.374576,6317.8],[33.303417,44.373846,6404.8],[33.302508,44.372608,6557.9],[33.3024,44.372453,6576.7],[33.302269,44.372256,6600.1],[33.30218,44.372084,6618.9],[33.302106,44.3719,6637.9],[33.302058,44.371737,6653.9],[33.302012,44.371543,6672.7],[33.301979,44.371343,6691.6],[33.30168,44.369065,6905.9],[33.301571,44.368186,6988.5],[33.301541,44.367913,7014.1],[33.301529,44.367687,7035.1],[33.301532,44.367498,7052.7],[33.30155,44.3673,7071.2],[33.301589,44.367094,7090.8],[33.301635,44.366924,7107.4],[33.301684,44.366771,7122.7],[33.301762,44.366589,7141.7],[33.301861,44.366391,7163.1],[33.302173,44.365821,7226.4],[33.302935,44.364459,7378.8],[33.303091,44.364142,7412.9],[33.303229,44.36381,7447.4],[33.303272,44.36366,7462.1],[33.303307,44.36354,7474.0],[33.303326,44.363474,7480.4],[33.30338,44.36324,7503.0],[33.303425,44.363,7525.9],[33.303745,44.361199,7697.0],[33.303865,44.360523,7761.2],[33.303955,44.360143,7797.9],[33.304014,44.359871,7824.0],[33.304086,44.359618,7848.9],[33.304176,44.359374,7873.6],[33.30434,44.358965,7915.8],[33.304391,44.358847,7928.1],[33.30443,44.358723,7940.5],[33.304457,44.358594,7952.8],[33.304463,44.358362,7974.4],[33.30444,44.358159,7993.4],[33.304402,44.35803,8006.1],[33.304359,44.357923,8017.2],[33.304254,44.35771,8040.2],[33.304123,44.357483,8065.8],[33.304066,44.357354,8079.3],[33.304029,44.357176,8096.4],[33.304026,44.356965,8116.0],[33.304218,44.355448,8258.6],[33.304321,44.354616,8336.8],[33.304453,44.353389,8451.7],[33.304552,44.352402,8544.1],[33.304652,44.351502,8628.5],[33.304693,44.351127,8663.6],[33.304701,44.351027,8673.0],[33.304717,44.350871,8687.6],[33.304912,44.348981,8864.5],[33.304939,44.348713,8889.6],[33.305303,44.345669,9175.4],[33.306103,44.345804,9265.2],[33.306544,44.345882,9314.8],[33.307373,44.346001,9407.6],[33.307516,44.346019,9423.6],[33.307818,44.346062,9457.5],[33.307877,44.34607,9464.1],[33.308758,44.34619,9562.7],[33.309777,44.346362,9677.1],[33.31051,44.346455,9759.0],[33.311778,44.346676,9901.5],[33.311774,44.34673,9906.6],[33.311742,44.34709,9940.2],[33.311686,44.347439,9973.2],[33.311673,44.34764,9992.0],[33.311727,44.347798,10007.8],[33.311798,44.348043,10031.9],[33.31229,44.348187,10088.2],[33.312657,44.348293,10130.2],[33.312746,44.348314,10140.3],[33.314559,44.348765,10346.2],[33.314992,44.348872,10395.4],[33.315213,44.348929,10420.5]],"maneuvers":[{"s_m":39.0,"side":"L","type":"left","osrm":"turn left","hdg_in":220,"hdg_out":126,"name":"شارع الملك غازي","lat":33.340831,"lon":44.400475},{"s_m":983.8,"side":"R","type":"right","osrm":"turn right","hdg_in":132,"hdg_out":217,"name":"شارع المعتصم","lat":33.335483,"lon":44.408375},{"s_m":1493.5,"side":"R","type":"right","osrm":"exit rotary slight right","hdg_in":116,"hdg_out":140,"name":"شارع الخلفاء","lat":33.332322,"lon":44.405071},{"s_m":1816.1,"side":"R","type":"right","osrm":"fork slight right","hdg_in":151,"hdg_out":175,"name":"شارع الخلفاء","lat":33.329841,"lon":44.406865},{"s_m":2109.6,"side":"R","type":"right","osrm":"exit rotary slight right","hdg_in":154,"hdg_out":178,"name":"جسر الجمهورية","lat":33.32746,"lon":44.407682},{"s_m":7761.2,"side":"R","type":"right","osrm":"fork slight right","hdg_in":281,"hdg_out":285,"name":"نفق بيروت","lat":33.303865,"lon":44.360523},{"s_m":9175.4,"side":"R","type":"right","osrm":"turn right","hdg_in":277,"hdg_out":7,"name":"شارع الفروسية","lat":33.305303,"lon":44.345669},{"s_m":9901.5,"side":"R","type":"right","osrm":"turn right","hdg_in":7,"hdg_out":95,"name":"","lat":33.311778,"lon":44.346676}]}; // fallback copy of data/route.json so file:// works
let R = EMBED;
const T0 = performance.now();
const now = () => Math.round(performance.now() - T0 + 100000); // fake QNX monotonic ms
const rnd = (a, b) => a + Math.random() * (b - a);
const r1 = v => Math.round(v * 10) / 10;
let st, sim;

function fresh() {
  const p = R.points[0];
  st = {
    t_ms: now(), playing: true, speed_x: 8,
    car: { lat: p[0], lon: p[1], hdg: 0, spd: 11.1, s: 0, off_route: false },
    next: null, phase: 'idle', lamp: 'off', lamp_by: 'none', lit: false, prompt: null,
    ear: { alive: true, hb_age_ms: 80, muted: false }, mode: 'voice',
    intent: { p_turn: 0.5, age_ms: 40, alive: true }, load: false, winky_on: true,
    metrics: {
      confirm_to_lamp_ms: { last: 0, max: 0, n: 0 }, cancel_ms: { last: 0, max: 0, n: 0 },
      blink_period_ms: { min: 0, max: 0, n: 0 },
      late_rejected: 0, wrong_side_rejected: 0, false_signal_ms: 0, driver_signalled: 0
    },
    events: []
  };
  (sim && sim.timers || []).forEach(clearTimeout);
  sim = { s: 0, lastT: now(), prompted: -1, quietFor: -1, active: null, lampT: 0, blinkN: 0,
          deviateArmed: false, dev: null, phaseUntil: 0, earDead: false, earDeadAt: 0,
          timers: [], done: {}, endAt: 0, p: 0.5, aiDead: false, withdrawn: -1, holdUntil: now() + 2500, // car waits at the start so the first prompt is readable
           promptId: 0, lastMode: 'voice' };
}

const later = (ms, f) => sim.timers.push(setTimeout(f, ms));
function ev(kind, text, extra) {
  st.events.push(Object.assign({ t_ms: now(), kind, text }, extra || {}));
  if (st.events.length > 20) st.events.shift();
}
function stat(m, v) { m.last = r1(v); m.max = r1(Math.max(m.max, v)); m.n++; }
const sideWord = s => (s === 'L' ? 'left' : 'right');

// route geometry
function at(s) {
  const P = R.points; let i = 1;
  while (i < P.length - 1 && P[i][2] < s) i++;
  const a = P[i - 1], b = P[i], f = Math.max(0, Math.min(1, (s - a[2]) / ((b[2] - a[2]) || 1)));
  return { lat: a[0] + (b[0] - a[0]) * f, lon: a[1] + (b[1] - a[1]) * f, hdg: bearing(a, b) };
}
function bearing(a, b) {
  const y = (b[1] - a[1]) * Math.cos(a[0] * Math.PI / 180), x = b[0] - a[0];
  return (Math.atan2(y, x) * 180 / Math.PI + 360) % 360;
}
function offset(lat, lon, hdg, d) {
  const h = hdg * Math.PI / 180;
  return { lat: lat + d * Math.cos(h) / 110540, lon: lon + d * Math.sin(h) / (111320 * Math.cos(lat * Math.PI / 180)) };
}
const M = () => R.maneuvers;
const nextIdx = s => M().findIndex(m => m.s_m > s);
const spdAt = s => (M().some(m => Math.abs(m.s_m - s) < 15) ? 5 : 11.1);
// mock-only demo pacing: at most 2x near a maneuver so the prompt/lamp is watchable at 8x
const pace = s => (M().some(m => s > m.s_m - 180 && s < m.s_m + 40) ? Math.min(st.speed_x, 2) : st.speed_x);

// lamp
function lampOn(side, by, m) {
  st.lamp = side; st.lamp_by = by; sim.lampT = now(); sim.blinkN = 0; sim.active = m;
  ev('lamp_on', `${sideWord(side)} indicator on (${by === 'stalk' ? 'stalk' : 'Winky'})`);
}
function lampOff(kind, text) {
  if (st.lamp === 'off') return;
  stat(st.metrics.cancel_ms, kind === 'stalk_off' ? rnd(0.3, 1.2) : rnd(3, 19));
  if (kind) ev(kind, text);
  st.lamp = 'off'; st.lamp_by = 'none'; st.lit = false; sim.active = null;
  ev('lamp_off', 'indicator off');
  if (st.phase === 'on') { st.phase = 'cancelled'; sim.phaseUntil = now() + 2500; }
}

// driver commands
function intent(cmd, src, age) {
  const t = now(), m = st.next && M()[st.next.i];
  if (src === 'stalk') {
    if (cmd === 'off') { lampOff('stalk_off', 'stalk back to centre'); return rep(true, 'ok'); }
    const side = cmd === 'left' ? 'L' : 'R';
    ev(cmd === 'left' ? 'stalk_left' : 'stalk_right', `stalk ${cmd}${st.lamp_by === 'winky' ? ' (overrides Winky)' : ''}`, { cmd, src });
    stat(st.metrics.confirm_to_lamp_ms, rnd(0.3, 1.0));
    lampOn(side, 'stalk', m);
    if (st.phase === 'prompt') st.phase = 'on';
    return rep(true, 'ok');
  }
  if (!st.winky_on) return rep(false, 'winky_off');
  if (st.lamp_by === 'stalk' && cmd !== 'no' && cmd !== 'cancel') return rep(false, 'stalk_active');
  if (cmd === 'yes') {
    const p = st.prompt;
    if (st.phase === 'on' && p && st.lamp === p.side) return rep(true, 'already_on');
    if (p && sim.withdrawn === p.i && st.phase === 'idle' && age <= 1500 && st.next && st.next.i === p.i && st.next.dist >= 15) {
      ev('confirm', `"yes" (${src}) overrules the AI's guess → ${sideWord(p.side)}`, { cmd, src });
      stat(st.metrics.confirm_to_lamp_ms, rnd(0.4, 1.3));
      lampOn(p.side, 'winky', M()[p.i]); st.phase = 'on'; sim.withdrawn = -1;
      return rep(true, 'ok');
    }
    if (st.phase === 'prompt' && p && t - age >= p.issued_ms && age <= 1500 && st.next && st.next.dist >= 15) {
      ev('confirm', `"yes" (${src}) → ${sideWord(p.side)}`, { cmd, src });
      stat(st.metrics.confirm_to_lamp_ms, rnd(0.4, 1.3));
      lampOn(p.side, 'winky', M()[p.i]); st.phase = 'on';
      return rep(true, 'ok');
    }
    st.metrics.late_rejected++;
    ev('late_rejected', st.phase === 'prompt' ? `"yes" heard ${(age / 1000).toFixed(1)} s ago: too late, lamp stays off` : '"yes" with no open prompt', { cmd, src });
    return rep(false, st.phase === 'prompt' ? 'late' : 'no_prompt');
  }
  if (cmd === 'left' || cmd === 'right') {
    const side = cmd === 'left' ? 'L' : 'R';
    const contra = st.phase === 'prompt' && st.prompt && st.prompt.side !== side;
    ev('confirm', `"${cmd}" (${src})${contra ? ', not the prompted side' : ''}`, { cmd, src });
    stat(st.metrics.confirm_to_lamp_ms, rnd(0.4, 1.3));
    lampOn(side, 'winky', m); st.phase = 'on';
    return rep(true, 'ok');
  }
  // no / cancel
  if (st.lamp !== 'off') lampOff('cancel_driver', `"${cmd}" (${src})`);
  else if (st.phase === 'prompt') { ev('cancel_driver', `"${cmd}" (${src}): no signal`, { cmd, src }); st.phase = 'idle'; }
  return rep(true, 'ok');
}
const rep = (accepted, reason) => ({ accepted, reason, phase: st.phase });
const voice = (cmd, age) => () => { if (!sim.earDead && !st.ear.muted) intent(cmd, 'voice', age); };
const tap = cmd => () => intent(cmd, 'tap', 0);
const stalk = cmd => () => intent(cmd, 'stalk', 0);

// scripted demo, keyed by maneuver index
const ON_PROMPT = {
  0: [[1500, voice('yes', 300)]],     // first turn is only 39 m from the start (car holds 2.5 s)
  1: [[1600, voice('yes', 420)], [3200, voice('no', 250)]], // driver changes their mind
  2: [[2600, voice('yes', 2300)]],          // late → rejected, then expires
  3: [[1800, tap('yes')]],                  // ear lost: quiet mode, screen tap
  4: [[1300, voice('yes', 380)]],           // then the driver goes straight (deviation)
  5: []                                    // AI withdraws the prompt near the fork, then the driver overrules it
};
const AT_POS = [ // [maneuver, metres relative to it, action]
  [1, 120, () => { sim.aiDead = true; }],   // intent AI down: Winky asks on the route alone
  [2, -60, () => { sim.aiDead = false; }],
  [2, 60, () => { sim.earDead = true; sim.earDeadAt = now(); }],
  [3, 40, () => { sim.earDead = false; }],
  [3, 120, () => cmd('load_on')],
  [3, 140, () => cmd('deviate')],
  [6, -260, stalk('right')],                 // driver signals first → Winky stays quiet
  [6, 80, () => cmd('winky_off')],
  [7, -200, stalk('right')],                 // Winky off: the stalk still works
  [7, 60, () => cmd('winky_on')]
];

function cmd(a, q) {
  q = q || new URLSearchParams();
  switch (a) {
    case 'play': st.playing = true; break;
    case 'pause': st.playing = false; break;
    case 'reset': fresh(); break;
    case 'speed': st.speed_x = Math.max(1, Math.min(8, +q.get('x') || 1)); break;
    case 'seek': {
      sim.timers.forEach(clearTimeout); sim.timers = [];
      lampOff(null); st.phase = 'idle'; st.prompt = null; sim.dev = null;
      sim.s = Math.max(0, (+q.get('s') || 0) - 200); sim.prompted = nextIdx(sim.s) - 1;
      sim.done = {}; AT_POS.forEach((p, k) => { if (M()[p[0]].s_m + p[1] < sim.s) sim.done[k] = 1; });
      break;
    }
    case 'deviate': if (sim.deviateArmed) break; sim.deviateArmed = true; ev('deviate', 'driver will go straight at the next turn'); break;
    case 'load_on': if (!st.load) { st.load = true; ev('load_on', 'CPU hog started at priority 20'); } break;
    case 'load_off': if (st.load) { st.load = false; ev('load_off', 'CPU hog stopped'); } break;
    case 'ear_mute': st.ear.muted = true; break;
    case 'ear_unmute': st.ear.muted = false; break;
    case 'winky_off':
      if (st.winky_on) {
        st.winky_on = false; ev('winky_off', 'assistant off: no prompts, the stalk still works');
        if (st.lamp_by === 'winky') lampOff(null);
        if (st.phase === 'prompt') st.phase = 'idle';
      } break;
    case 'winky_on': if (!st.winky_on) { st.winky_on = true; ev('winky_on', 'assistant on'); } break;
  }
  return st;
}

function step() {
  const t = now(), dt = Math.min(0.2, (t - sim.lastT) / 1000); sim.lastT = t;
  if (st.playing && t >= sim.holdUntil) advance(dt, t); else if (t < sim.holdUntil) st.car.spd = 0;
  logic(t);
}

function advance(dt, t) {
  if (sim.dev) { // driving straight past the maneuver instead of turning
    const d = sim.dev;
    d.d += 11.1 * dt * Math.min(st.speed_x, 2);
    const p = offset(d.m.lat, d.m.lon, d.m.hdg_in, d.d);
    Object.assign(st.car, p, { hdg: d.m.hdg_in, spd: 11.1, off_route: true });
    if (!d.cancelled && d.d >= 10) {
      d.cancelled = true;
      lampOff('cancel_deviation', `went straight at ${d.m.name || 'the turn'}`);
      st.phase = 'rerouting'; st.prompt = null; d.until = t + 3000;
    }
    if (d.cancelled && t >= d.until) {
      ev('reroute', 'back on route');
      sim.s = d.m.s_m + 25; sim.dev = null; st.phase = 'idle'; st.car.off_route = false;
      later(4000, () => cmd('load_off'));
    }
    return;
  }
  const s0 = sim.s, L = R.length_m || R.points[R.points.length - 1][2];
  st.car.spd = spdAt(sim.s);
  sim.s = Math.min(L, sim.s + st.car.spd * dt * pace(sim.s));
  if (sim.deviateArmed) {
    const m = M().find(m => m.s_m > s0 && m.s_m <= sim.s);
    if (m) { sim.deviateArmed = false; sim.dev = { m, d: sim.s - m.s_m, cancelled: false }; }
  }
  if (sim.s >= L) { if (!sim.endAt) sim.endAt = t + 4000; else if (t >= sim.endAt) fresh(); }
}

function logic(t) {
  if (!sim.dev) Object.assign(st.car, at(sim.s), { s: r1(sim.s), off_route: false });
  else st.car.s = r1(sim.s);
  st.car.hdg = r1(st.car.hdg);
  st.car.lat = +st.car.lat.toFixed(6); st.car.lon = +st.car.lon.toFixed(6);

  AT_POS.forEach((p, k) => { if (!sim.done[k] && !sim.dev && sim.s >= M()[p[0]].s_m + p[1]) { sim.done[k] = 1; p[2](); } });

  // ear heartbeat and mode
  const alive = !sim.earDead;
  st.ear.alive = alive;
  st.ear.hb_age_ms = alive ? Math.round(rnd(10, 250)) : t - sim.earDeadAt;
  st.mode = alive && !st.ear.muted ? 'voice' : 'quiet';
  if (st.mode !== sim.lastMode) {
    ev(st.mode === 'quiet' ? 'ear_lost' : 'ear_back', st.mode === 'quiet' ? 'voice gone: Winky goes quiet, screen buttons still work' : 'voice back');
    sim.lastMode = st.mode;
  }

  const i = nextIdx(sim.s), m = M()[i];
  st.next = m ? { i, s: m.s_m, side: m.side, type: m.type, name: m.name, dist: r1(m.s_m - sim.s) } : null;

  // turn done: cancel (a stalk self-cancels after the turn too)
  if (st.lamp !== 'off' && sim.active && !sim.dev && sim.s > sim.active.s_m + 20)
    lampOff(st.lamp_by === 'stalk' ? 'stalk_off' : 'cancel_turn_done', st.lamp_by === 'stalk' ? 'stalk self-cancelled after the turn' : `turn done at ${sim.active.name || 'the turn'}`);

  // prompt
  if (m && sim.prompted < i && !sim.dev && st.phase !== 'rerouting' && st.next.dist <= Math.max(150, 8 * st.car.spd)) {
    sim.prompted = i;
    if (!st.winky_on) { /* assistant off: nothing */ }
    else if (st.lamp_by === 'stalk') {
      st.metrics.driver_signalled++;
      ev('driver_signalled', `driver already signalled ${sideWord(st.lamp)}: Winky stays quiet`);
    } else if (st.lamp === 'off') {
      const text = m.type === 'uturn' ? 'U-turn ahead. Signal left?' : `${m.side === 'L' ? 'Left' : 'Right'} turn ahead. Signal?`;
      st.prompt = { id: ++sim.promptId, i, text, side: m.side, issued_ms: t, window_ms: 8000 };
      st.phase = 'prompt';
      ev('prompt', text);
      (ON_PROMPT[i] || []).forEach(([ms, f]) => later(ms, f));
    }
  }
  if (st.phase === 'prompt' && (!st.next || st.next.i !== st.prompt.i || st.next.dist < 15)) {
    st.phase = 'expired'; sim.phaseUntil = t + 2500; ev('expired', 'no answer in time: no signal');
  }
  if ((st.phase === 'cancelled' || st.phase === 'expired') && t >= sim.phaseUntil) st.phase = 'idle';

  // blink: 667 ms period, 50 % lit
  if (st.lamp !== 'off') {
    const e = t - sim.lampT, n = Math.floor(e / 667);
    st.lit = e % 667 < 333.5;
    if (n > sim.blinkN) {
      sim.blinkN = n; const b = st.metrics.blink_period_ms, v = rnd(666.2, 667.8);
      b.min = r1(b.n ? Math.min(b.min, v) : v); b.max = r1(Math.max(b.max, v)); b.n++;
    }
  } else st.lit = false;
  // intent AI (fake): unsure far away, rising toward 1 near a turn; falls when the driver goes straight
  const d = st.next ? st.next.dist : 1e9, im = st.next && M()[st.next.i];
  let target = d > 200 ? 0.5 : 0.5 + 0.45 * (1 - d / 200);
  if (sim.dev || (sim.deviateArmed && d < 80) || (im && st.next.i === 5 && d < 120)) target = 0.1;
  sim.p += (target - sim.p) * 0.08;
  st.intent = sim.aiDead ? { p_turn: null, age_ms: 2400, alive: false }
    : { p_turn: Math.round(Math.max(0, Math.min(1, sim.p + rnd(-0.02, 0.02))) * 100) / 100, age_ms: Math.round(rnd(20, 90)), alive: true };
  if (st.phase === 'prompt' && st.intent.alive && st.intent.p_turn < 0.3 && d < 45) {
    st.phase = 'idle'; sim.withdrawn = st.prompt.i;
    ev('intent_quiet', `AI p_turn ${st.intent.p_turn.toFixed(2)}: prompt withdrawn`);
    if (st.next.i === 5) later(700, voice('yes', 250));   // scripted override
  }
  st.t_ms = t;
}

const json = o => new Response(JSON.stringify(o), { headers: { 'Content-Type': 'application/json' } });
const realFetch = window.fetch.bind(window);
window.fetch = function (input, init) {
  const raw = String(input);
  if (/^[a-z]+:|^\.\.?\/|^\//i.test(raw)) return realFetch(input, init);
  const u = new URL(raw, 'http://mock/'), q = u.searchParams, p = u.pathname.slice(1);
  const wait = v => new Promise(r => setTimeout(() => r(json(v)), rnd(3, 12)));
  if (p === 'route') return wait(R);
  if (p === 'state') { step(); return wait(st); }
  if (p === 'cmd') return wait(cmd(q.get('a'), q));
  if (p === 'intent') return wait(intent(q.get('cmd'), q.get('src') || 'tap', +q.get('age_ms') || 0));
  return realFetch(input, init);
};

window.WINKY_MOCK = { get state() { return st; }, cmd, intent, seek: s => cmd('seek', new URLSearchParams('s=' + s)) };
window.WINKY_MOCK_READY = (location.protocol === 'file:' ? Promise.reject() : realFetch('../data/route.json').then(r => (r.ok ? r.json() : Promise.reject())))
  .then(j => { R = j; }, () => {})
  .then(() => { fresh(); setInterval(step, 20); });
})();
