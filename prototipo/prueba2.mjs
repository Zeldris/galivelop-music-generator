// Prueba de las escenas 5 a 7 del guion «Soy fan de la simetría» (P-nqezbg), en el estilo de la propuesta B de prueba.mjs (GVMG-5).
// Uso: node prueba2.mjs <carpeta de salida> ['{"cita": 28.9}']   El segundo argumento cambia marcas de MARCAS sin tocar el código.
// El motivo (mi sol la sol do) no suena entero: se queda siempre antes de su última nota, que es de la escena 10.
import { TAU, hz } from './instrumentos.mjs';
import { bassNote, finishBase, finishHits, fit, musicBox, pad, readArgs, render, stage } from './prueba.mjs';

// La única tabla de tiempos, en segundos desde el principio de la escena 5, medidos sobre la voz definitiva (43,7 s).
const MARCAS = {
  balanza1: 8.4, // «Esta es la primera que nos salió»: la melodía empieza a cojear
  balanza2: 10.9, // «Esta es otra»
  balanza3: 12, // «Y otra»
  mancha: 13, // «Y las tres, con una mancha de oro»: se derrama y se queda en el aire
  escena6: 17.3, // el pedido nuevo: todo recto, y sube
  corte: 25.7, // se ve la moneda: la música se para
  escena7: 27.6, // «¿Y de dónde había sacado la moneda?»
  pausa: 37.2, // silencio antes de la cita
  cita: 38.1, // «como grabada en una moneda»: el golpe
  fin: 46.5, // la voz acaba en 43,7 y la música respira después
};
const SEED = 5607, B = 60 / 92, BAR = 3 * B;

const { out, marks: M, stop } = readArgs('prueba2.mjs', MARCAS);
if (M.fin - M.cita < 2 * BAR + 1.8) stop('entre cita y fin no cabe el final');

// Si la escena 7 tarda en llegar, un colchón vuelve antes: más de un segundo en silencio parecería un fallo.
const back = Math.min(M.escena7, M.corte + 0.9);

function base() {
  const s = stage(M.fin, SEED, [[M.corte, back], [M.pausa, M.cita]]);
  const b = { chords: s.bus(), lead: s.bus(), box: s.bus(), pad: s.bus(), bass: s.bus() };
  const melodia = [];
  // La melodía: caja de música, y el piano una octava por debajo.
  const sing = (t, m, l, v = 1) => {
    melodia.push([Number(t.toFixed(3)), m]);
    musicBox(s, b.box, t, m, 0.14 * v); s.rhodes(b.lead, t, m - 12, fit(s, t, l), 0.17 * v, -0.1);
  };
  const arp = (t, m, l, v, k) => s.rhodes(b.chords, t, m, fit(s, t, l), v, (k % 4) * 0.3 - 0.45);

  // Escena 5, la idea: vals recto y una melodía que se lee igual al derecho y al revés. Se cuenta hacia atrás desde la primera balanza.
  const STRAIGHT = [[48, [55, 60, 64]], [45, [55, 60, 64]], [41, [57, 60, 64]], [43, [55, 59, 62]]], first = M.balanza1 - STRAIGHT.length * BAR;
  pad(s, b.pad, 0, [48, 55, 64], Math.max(first, 0) + 0.6, 0.03, 0.5);
  [55, 60, 62, 64].forEach((m, k) => first > 0.5 && arp(k * 0.12, m, first, 0.12, k));
  STRAIGHT.forEach(([root, notes], k) => {
    const t0 = first + k * BAR;
    [0, 1, 2, 1, 2, 1].forEach((n, i) => { const t = t0 + i * B / 2; if (t >= 0) arp(t, notes[n], B * 1.1, i ? 0.12 : 0.15, n); });
    if (t0 >= 0) { bassNote(s, b.bass, t0, root, BAR * 0.9, 0.3); pad(s, b.pad, t0, notes, BAR + 0.1, 0.024, 0.3); }
  });
  [[0, 76], [1.5, 79], [3, 81], [4.5, 79], [6, 81], [7.5, 79], [9, 76]].forEach(([q, m]) => first + q * B >= 0 && sing(first + q * B, m, 1.4 * B));

  // Las balanzas torcidas: el acorde llega tarde, falta un pulso y la melodía pisa mal; con la mancha, se derrama.
  const LIMP = [
    [M.balanza1, M.balanza2, 41, [57, 60, 64], [[0, 76], [0.65, 79], [1.95, 80], [2.3, 79]]],
    [M.balanza2, M.balanza3, 40, [56, 62, 64], [[0, 76], [0.35, 75], [1.15, 78]]],
    [M.balanza3, M.mancha, 39, [55, 61, 63], [[0, 77], [0.3, 80], [0.95, 79]]],
    [M.mancha, M.escena6, 38, [53, 56, 60], [[0, 79], [0.2, 78], [0.42, 77], [0.68, 75], [2, 74]]],
  ];
  for (const [from, to, root, notes, tune] of LIMP) {
    const room = to - from;
    bassNote(s, b.bass, from, root, Math.min(1.1 * B, room), 0.32);
    [1.25, 2.6].forEach((q, i) => q * B < room - 0.15 && notes.forEach((m, j) => arp(from + q * B + j * 0.03, m, Math.min(0.55 * B, room - q * B), i ? 0.08 : 0.12, j)));
    tune.forEach(([q, m], i) => q * B < room - 0.15 && sing(from + q * B, m, Math.min(0.9 * B, room - q * B), i % 2 ? 0.75 : 1));
  }

  // Después del derrame la música se recoge y se queda en el aire, sin resolver: colchón, un grave y notas sueltas hasta la escena 6.
  const held = M.escena6 - M.mancha;
  pad(s, b.pad, M.mancha, [50, 53, 56, 60], held + 0.15, 0.032, 0.5);
  if (held > 1.1 * B) bassNote(s, b.bass, M.mancha + 1.1 * B, 38, held - 1.1 * B, 0.16);
  [[3.4, 68], [4.6, 65], [5.7, 72]].forEach(([q, m], i) => q * B < held - 0.3 && arp(M.mancha + q * B, m, held - q * B, 0.1 - 0.012 * i, i));

  // Escena 6: otra vez recto, cada compás un escalón más arriba, hasta un acorde que pide resolver y se queda sin hacerlo.
  const CLIMB = [[50, [57, 60, 65]], [50, [57, 62, 65]], [52, [59, 62, 67]], [53, [60, 65, 69]], [55, [62, 65, 71]]];
  const bars = Math.ceil((M.corte - M.escena6) / BAR - 0.05), start = M.corte - bars * BAR;
  for (let k = 0; k < bars; k++) for (let i = 0; i < 12; i++) {
    const last = k === bars - 1, t = start + k * BAR + i * B / 4, up = 0.65 + 0.35 * (k + i / 12) / bars;
    // El último compás lleva dos escalones y el doble de notas.
    const step = Math.max(0, CLIMB.length - 1 - bars + k + (last && i >= 6 ? 1 : 0)), [root, notes] = CLIMB[step];
    if (t < M.escena6 - 1e-6 || (!last && i % 2)) continue;
    arp(t, [notes[0], notes[1], notes[2], notes[1]][(last ? i : i / 2) % 4], B * (last ? 0.45 : 0.9), 0.17 * up, i);
    if (i === 0 || (last && i === 6)) { bassNote(s, b.bass, t, root - 12, (last ? 1.4 : 2.7) * B, 0.32 * up); pad(s, b.pad, t, notes, (last ? 1.5 : 3) * B + 0.1, 0.028 * up, 0.4); }
  }
  const lead = (start < M.escena6 ? start + BAR : start) - M.escena6;
  if (lead > 0.3) { pad(s, b.pad, M.escena6, [50, 57, 60, 65], lead + 0.2, 0.025, 0.3); bassNote(s, b.bass, M.escena6, 38, lead, 0.22); }
  const swell = Math.min(2.6, M.corte - M.escena6);
  pad(s, b.pad, M.corte - swell, [55, 65, 71], swell, 0.04, swell * 0.95);

  // Escena 7: se busca de dónde salió. Una gota por cada línea que sube el texto, cada vez más alta.
  const SEARCH = [[45, [55, 60, 64], 69], [46, [57, 62, 65], 74], [43, [57, 60, 62], 77], [40, [55, 59, 62], 79]], ask = M.pausa - SEARCH.length * BAR;
  // Ningún compás entra antes que la escena; el colchón aguanta hasta el primero que suena.
  const heard = SEARCH.map((_, k) => ask + k * BAR).find((t) => t >= M.escena7) ?? M.pausa;
  pad(s, b.pad, back, [50, 57, 60, 64], Math.max(heard, back + 1) - back + 0.3, 0.032, 0.7);
  if (ask - M.escena7 > 0.5) arp(M.escena7, 62, 1.4, 0.12, 1);
  SEARCH.forEach(([root, notes, drop], k) => {
    const t0 = ask + k * BAR;
    if (t0 < M.escena7) return;
    bassNote(s, b.bass, t0, root, BAR * 0.9, 0.22); pad(s, b.pad, t0, notes, BAR + 0.1, 0.028, 0.5);
    notes.forEach((m, i) => arp(t0 + i * B, m, B * 1.3, 0.11, i));
    sing(t0 + 1.5 * B, drop, 1.2 * B, 0.8);
  });
  // La cita: el acorde se abre despacio, y la melodía llega hasta la cuarta nota del motivo.
  pad(s, b.pad, M.cita, [53, 60, 64], BAR + 0.2, 0.03, 0.5); bassNote(s, b.bass, M.cita, 41, BAR * 0.95, 0.22);
  [53, 57, 60, 64, 67].forEach((m, k) => arp(M.cita + k * 0.12, m, 1.7, 0.12, k));
  const turn = M.cita + BAR, end = turn + BAR;
  pad(s, b.pad, turn, [55, 59, 62], BAR + 0.1, 0.028, 0.3); bassNote(s, b.bass, turn, 43, BAR * 0.9, 0.3);
  [0, 1, 2, 1, 2, 1].forEach((n, i) => arp(turn + i * B / 2, [55, 59, 62][n], B * 1.1, 0.12, n));
  [[0, 76], [1, 79], [1.5, 81], [3, 79]].forEach(([q, m]) => sing(turn + q * B, m, q === 3 ? 2.5 : 1.2 * B, 0.95));
  pad(s, b.pad, end, [48, 55, 62, 64], M.fin - end, 0.03, 0.2); bassNote(s, b.bass, end, 36, M.fin - end, 0.32);
  [48, 55, 60, 62, 64].forEach((m, k) => arp(end + k * 0.09, m, M.fin - end - k * 0.09, 0.13, k));

  s.eq(b.bass, 'lp', 600); s.eq(b.pad, 'lp', 1500); s.eq(b.box, 'lp', 7000);
  return { audio: finishBase(s, b, { chords: 0.5, lead: 0.5, box: 0.7, pad: 0.4 }), melodia };
}
// Un solo golpe, redondo: un grave que florece y un brillo de moneda, con el ataque suavizado.
function golpe() {
  const s = stage(M.fin, SEED + 1, []), b = s.bus();
  s.put(b, M.cita, 1.8, 0, (x) => 0.34 * Math.exp(-x * 2.8) * Math.sin(TAU * hz(41) * x) + 0.14 * Math.exp(-x * 4) * Math.sin(TAU * hz(53) * x), 0.012, 0.3);
  [[89, 0.09, 3.2, -0.15], [96, 0.045, 4.2, 0.15]].forEach(([m, v, d, side]) => s.put(b, M.cita, 1.8, side, (x) => v * Math.exp(-x * d) * Math.sin(TAU * hz(m) * x), 0.006, 0.3));
  return finishHits(s, b, 0.45);
}

render(out, {
  prueba: 'prueba-5-7', escenas: '5 a 7', marcas: M, golpes: ['cita'], files: ['prueba2.mjs', 'prueba.mjs'],
  propuestas: { 'B-5-7': { texto: 'vals sin batería, 92 BPM, arpegio y caja de música; un golpe suave en la cita', semilla: SEED, base, golpes: golpe } },
});
