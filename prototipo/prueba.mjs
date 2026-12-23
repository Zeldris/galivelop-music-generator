// Escena de prueba del vídeo de apertura (guion de P-nqezbg, escenas 8 a 10): dos propuestas, A y B, cada una también sin golpes (GVMG-5).
// Uso: node prueba.mjs <carpeta de salida> ['{"moneda": 18.6}']   El segundo argumento cambia marcas de MARCAS sin tocar el código.
// A: el grupo lo-fi de la C3, a 74 BPM, con batería. B: sin batería, un vals de arpegios con caja de música y colchón.
// Las dos versiones de cada propuesta llevan la misma ganancia: solo se diferencian en los golpes. Sin samples ni dependencias.
// Los instrumentos de la B, la mezcla y la salida los usa también prueba2.mjs: aquí solo se genera algo si se llama a este archivo.
import { execFileSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { R, TAU, hz, studio } from './instrumentos.mjs';

// La única tabla de tiempos, en segundos desde el principio de la escena 8. Son estimados hasta tener la locución: cada parte se coloca
// contando pulsos desde su marca, así que basta con cambiar el número.
const MARCAS = {
  corte: 10.3, // «Fuera»: golpe, y la música se para
  escena9: 11, // vuelve, casi vacía
  pausa: 18.2, // silencio antes de «una moneda»
  moneda: 19, // golpe del descubrimiento
  escena10: 23, // el motivo entero, por primera vez
  fin: 32,
};
const GOLPES = ['corte', 'moneda'];
const SEEDS = { A: 7401, B: 9203 };

const MAIN = process.argv[1] !== undefined && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url);

// Carpeta y marcas de la línea de órdenes; las marcas que no valen se rechazan antes de generar nada.
export function readArgs(file, defaults) {
  const [out, moved] = process.argv.slice(2);
  const stop = (text) => { console.error(text); process.exit(2); };
  if (!out) stop(`uso: node ${file} <carpeta de salida> [marcas en JSON]`);
  const change = JSON.parse(moved ?? '{}');
  const unknown = Object.keys(change).filter((k) => !(k in defaults));
  const marks = { ...defaults, ...change }, times = [0, ...Object.values(marks)];
  if (unknown.length) stop(`marcas que no existen: ${unknown.join(', ')}`);
  if (!times.every(Number.isFinite) || times.some((t, i) => i && t <= times[i - 1])) stop(`las marcas no van en orden: ${JSON.stringify(marks)}`);
  return { out, marks, stop };
}
const { out, marks: M, stop } = MAIN ? readArgs('prueba.mjs', MARCAS) : { marks: MARCAS };
// Lo que dura el motivo con su final (8 pulsos a 74 BPM) y la cola del último acorde.
if (MAIN && M.fin - M.escena10 < 8 * 60 / 74 + 1.8) stop('entre escena10 y fin no cabe el motivo con su final');

// Un estudio que sabe dónde calla la música. Una nota no pasa de su parte: ni suena en el silencio ni reaparece al volver.
export const stage = (end, seed, silences) => ({ ...studio(end, seed), silences, parts: [0, ...silences.flat(), end] });
const SILENCES = [[M.corte, M.escena9], [M.pausa, M.moneda]];
export const fit = (s, t, l) => Math.min(l, (s.parts.find((p) => p > t + 1e-6) ?? s.parts.at(-1)) - t);

export function bassNote(s, b, t, midi, l, vol) {
  const w = TAU * hz(midi), d = fit(s, t, l);
  s.put(b, t, d, 0, (x) => vol * Math.exp(-x * 0.9) * Math.tanh(1.4 * Math.sin(w * x) + 0.35 * Math.sin(2 * w * x)), 0.012, 0.09);
}
const kick = (s, b, t, vol) => s.put(b, t, 0.42, 0, (x) => vol * (0.85 * Math.exp(-x * 9) * Math.sin(TAU * (49 * x + 2.6 * (1 - Math.exp(-x * 32)))) + 0.05 * Math.exp(-x * 260) * s.noise()));
const snare = (s, b, t, vol) => s.put(b, t, 0.32, -0.04, (x) => vol * (0.44 * Math.exp(-x * 17) * s.noise() + 0.26 * Math.exp(-x * 26) * Math.sin(TAU * 186 * x)));
const hat = (s, b, t, vol, pan = 0.25) => s.put(b, t, 0.1, pan, (x) => vol * Math.exp(-x * 60) * s.noise());
// Caja de música: una lámina, casi un seno, con un parcial agudo que se apaga enseguida.
export function musicBox(s, b, t, midi, vol, pan = 0.1) {
  const w = TAU * hz(midi), d = fit(s, t, 2.6);
  s.put(b, t, d, pan, (x) => vol * (Math.exp(-x * 2.6) * Math.sin(w * x) + 0.16 * Math.exp(-x * 14) * Math.sin(5.4 * w * x)), 0.004, 0.06);
}
// Colchón: tres senos desafinados por nota, que entran y salen despacio.
export function pad(s, b, t, notes, l, vol, rise = 0.8) {
  const d = fit(s, t, l);
  notes.forEach((m, j) => [-0.06, 0, 0.07].forEach((cents, k) => {
    const w = TAU * hz(m + cents), ph = s.rnd() * TAU;
    s.put(b, t, d, (k - 1) * 0.6, (x) => vol * (Math.sin(w * x + ph) + 0.18 * Math.sin(2 * w * x + ph)), Math.min(rise, d * 0.6), Math.min(0.5, d * 0.3));
  }));
}
// Metal: parciales que no son armónicos, como una moneda.
const coin = (s, b, t, f, vol, decay, pan = 0) => s.put(b, t, 1.6, pan, (x) => vol * [[1, 1, 1], [1.51, 0.6, 1.4], [2.38, 0.3, 2.4]]
  .reduce((v, [r, a, d]) => v + a * Math.exp(-x * decay * d) * Math.sin(TAU * f * r * x), 0), 0.001, 0.05);
const chord = (s, b, t, notes, l, vol, strum = 0.014) => notes.forEach((m, j) => s.rhodes(b, t + j * strum, m, fit(s, t, l), vol, j * 0.3 - 0.45));

export function finishBase(s, buses, sends) {
  const { chords, lead } = buses, { eq } = s;
  // Sin el realce de agudos de la C3 en los acordes: ahí va la voz.
  eq(chords, 'hp', 130); eq(chords, 'pk', 320, 0.9, -3); eq(chords, 'lp', 7000); s.tape(chords);
  eq(lead, 'hp', 200); eq(lead, 'pk', 2400, 0.6, 1.5); eq(lead, 'lp', 8000); s.tape(lead);
  const dry = s.bus(), send = s.bus();
  for (const ch of [0, 1]) for (const [name, b] of Object.entries(buses)) for (let i = 0; i < s.N; i++) {
    dry[ch][i] += b[ch][i]; send[ch][i] += (sends[name] ?? 0) * b[ch][i];
  }
  // Los silencios callan los instrumentos y lo que suelta la cinta; la cola de la sala se queda, muy por debajo, y se apaga sola.
  for (const [from, to] of s.silences) for (const ch of [0, 1]) for (let i = 0; i < s.N; i++) {
    const t = i / R, g = t < from || t >= to ? 1 : Math.max(0, 1 - (t - from) / 0.03);
    dry[ch][i] *= g; send[ch][i] *= g;
  }
  const wet = s.room(send); eq(wet, 'hp', 260);
  for (const ch of [0, 1]) for (let i = 0; i < s.N; i++) dry[ch][i] = Math.tanh(0.9 * (dry[ch][i] + 0.55 * wet[ch][i]));
  eq(dry, 'hp', 32);
  return dry;
}
// Los golpes van por su propio camino, con su sala: así la versión sin ellos es la misma música.
export function finishHits(s, b, amount) {
  const send = s.bus();
  for (const ch of [0, 1]) for (let i = 0; i < s.N; i++) send[ch][i] = amount * b[ch][i];
  const wet = s.room(send, 1.2); s.eq(wet, 'hp', 200);
  for (const ch of [0, 1]) for (let i = 0; i < s.N; i++) b[ch][i] = Math.tanh(b[ch][i] + 0.5 * wet[ch][i]);
  return b;
}

// A. Un latido que se aprieta hasta el corte; en la moneda, un golpe grave con un acorde ancho; alegría con la batería entera.
function baseA() {
  const s = stage(M.fin, SEEDS.A, SILENCES), B = 60 / 74, SW = 0.11 * B;
  const b = { chords: s.bus(), lead: s.bus(), bass: s.bus(), kick: s.bus(), snare: s.bus(), hats: s.bus() };
  const lead = (t, m, l, v) => s.rhodes(b.lead, t, m, fit(s, t, l), v, 0.08);
  // Escena 8: 12 pulsos contados hacia atrás desde el corte; lo que falta por delante es una entrada con el mismo acorde.
  const TENSION = [[0, 4, 45, [55, 60, 64]], [4, 4, 47, [55, 59, 62, 65]], [8, 2, 48, [57, 60, 64, 67]], [10, 2, 50, [57, 60, 64, 66]]];
  const beats = 12, start = M.corte - beats * B;
  if (start > 0.25) { chord(s, b.chords, 0, TENSION[0][3], start, 0.09); bassNote(s, b.bass, 0, 45, start, 0.12); }
  for (const [q, l, root, notes] of TENSION) for (let k = 0; k < l; k += 2) {
    const t = start + (q + k) * B, up = 0.65 + 0.35 * (q + k) / beats;
    if (t < 0) continue;
    chord(s, b.chords, t, notes, 1.8 * B, 0.15 * up); bassNote(s, b.bass, t, root, 1.7 * B, 0.42 * up);
  }
  for (let q = 0; q < beats; q += 0.25) {
    const t = start + q * B, up = q / beats, half = q % 0.5 === 0, whole = q % 1 === 0;
    if (t < 0) continue;
    if (q < 4 ? q % 2 === 0 : q < 10 ? whole : half) kick(s, b.kick, t, 0.5 + 0.4 * up);
    if (q >= 4 && (half || q >= 8)) hat(s, b.hats, t, half ? 0.12 + 0.1 * up : 0.07 + 0.05 * up);
    if (q >= 11) snare(s, b.snare, t, 0.2 + 0.5 * (q - 11));
  }
  // Solo pares de notas que suben: el motivo no se oye todavía.
  [[1, 64], [2, 67], [5, 65], [6, 69], [9, 67], [10, 71]].forEach(([q, m]) => start + q * B >= 0 && lead(start + q * B, m, 1.2 * B, 0.17));

  // Escena 9: acordes sueltos y tres notas que preguntan.
  chord(s, b.chords, M.escena9, [57, 60, 65], 1.4, 0.09, 0.03);
  [[-8, 38, [53, 57, 60, 64]], [-4, 40, [55, 59, 62, 67]]].forEach(([q, root, notes]) => {
    const t = M.moneda + q * B;
    if (t < M.escena9 + 0.4 || t >= M.pausa) return;
    chord(s, b.chords, t, notes, 3.6 * B, 0.12, 0.03); bassNote(s, b.bass, t, root, 3 * B, 0.24);
  });
  [[-6.5, 64], [-5.5, 65], [-3, 67], [-2, 71]].forEach(([q, m]) => { const t = M.moneda + q * B; if (t > M.escena9 && t < M.pausa) lead(t, m, 1.2 * B, 0.15); });
  chord(s, b.chords, M.moneda, [57, 60, 64, 67], M.escena10 - M.moneda, 0.12, 0.05); bassNote(s, b.bass, M.moneda, 41, 2.2, 0.3);
  // Entrada a la alegría, contada hacia atrás desde la escena 10.
  const pick = M.escena10 - 2 * B;
  if (pick > M.moneda + 0.8) { chord(s, b.chords, pick, [53, 57, 59, 64], 1.8 * B, 0.13); bassNote(s, b.bass, pick, 43, 1.8 * B, 0.34); }
  [1, 1.5, 1.75].forEach((q, k) => snare(s, b.snare, pick + q * B, 0.35 + 0.15 * k));

  // Escena 10: el motivo, su respuesta y el acorde final.
  const J = M.escena10, at = (q) => J + q * B + (q % 1 === 0.5 ? SW : 0), end = J + 8 * B;
  [[0, 48, [55, 59, 62, 64]], [2, 45, [55, 60, 64, 67]], [4, 38, [53, 57, 60, 64]], [6, 43, [53, 57, 59, 64]]].forEach(([q, root, notes]) => {
    chord(s, b.chords, at(q), notes, 1.7 * B, 0.16); chord(s, b.chords, at(q + 1.5), notes, 0.5 * B, 0.09);
    bassNote(s, b.bass, at(q), root, 1.3 * B, 0.44); bassNote(s, b.bass, at(q + 1.5), root, 0.5 * B, 0.36);
  });
  [[0, 64, 0.7], [0.75, 67, 0.7], [1.5, 69, 0.9], [2.5, 67, 0.5], [3, 72, 1.8], [5.5, 69, 0.8], [6.5, 71, 1.2]].forEach(([q, m, l]) => {
    lead(at(q), m, l * B + 0.4, 0.27); lead(at(q), m + 12, l * B, 0.07);
  });
  for (let q = 0; q < 8; q += 0.5) hat(s, b.hats, at(q), q % 1 ? 0.26 : 0.16);
  [0, 2.25, 4, 6.25].forEach((q) => kick(s, b.kick, at(q), 1));
  [1, 3, 5, 7].forEach((q) => snare(s, b.snare, at(q) + 0.012, 0.9));
  chord(s, b.chords, end, [55, 59, 62, 64], M.fin - end, 0.16, 0.035); bassNote(s, b.bass, end, 36, M.fin - end, 0.42);
  lead(end, 72, M.fin - end, 0.25); kick(s, b.kick, end, 0.8);
  s.eq(b.bass, 'lp', 700); s.eq(b.kick, 'lp', 3800); s.eq(b.snare, 'hp', 150); s.eq(b.snare, 'lp', 7000); s.eq(b.hats, 'hp', 5200); s.eq(b.hats, 'lp', 13000);
  return finishBase(s, b, { chords: 0.5, lead: 0.6, snare: 0.28, hats: 0.12 });
}
function hitsA() {
  const s = stage(M.fin, SEEDS.A + 1, []), b = s.bus();
  const boom = (t, vol, f, decay) => s.put(b, t, 1.8, 0, (x) => vol * Math.exp(-x * decay) * Math.sin(TAU * (f * x + 2.2 * (1 - Math.exp(-x * 26)))), 0.002, 0.2);
  const stab = (t, notes, vol, l) => notes.forEach((m, j) => s.put(b, t, l, j * 0.35 - 0.6, (x) => vol * Math.exp(-x * 2.2) * Math.sin(TAU * hz(m) * x + (0.3 + 1.2 * Math.exp(-x * 6)) * Math.sin(TAU * hz(m) * x)), 0.003, 0.12));
  boom(M.corte, 0.8, 46, 7); snare(s, b, M.corte, 0.8); stab(M.corte, [40, 52, 56, 62], 0.16, 0.22);
  boom(M.moneda, 0.95, 43.65, 2.6); stab(M.moneda, [53, 60, 64, 67, 72], 0.17, 1.7); coin(s, b, M.moneda, 1568, 0.07, 3.5);
  return finishHits(s, b, 0.35);
}

// B. Sin batería: el arpegio se dobla y su nota alta sube de semitono en semitono; la moneda tintinea y rebota; alegría en vals.
function baseB() {
  const s = stage(M.fin, SEEDS.B, SILENCES), B = 60 / 92, BAR = 3 * B;
  const b = { chords: s.bus(), lead: s.bus(), box: s.bus(), pad: s.bus(), bass: s.bus() };
  const TOP = [64, 65, 66, 67, 68];
  const bars = TOP.length, start = M.corte - bars * BAR;
  if (start > 0.25) pad(s, b.pad, 0, [45, 57], start + 0.5, 0.03, 0.3);
  TOP.forEach((top, k) => {
    const t0 = start + k * BAR, step = k < 1 ? B : k < 3 ? B / 2 : B / 4, up = 0.55 + 0.45 * k / (bars - 1);
    const shape = [57, 60, top, 60];
    for (let i = 0; i * step < BAR - 1e-6; i++) {
      const t = t0 + i * step;
      if (t >= 0) s.rhodes(b.chords, t, shape[i % 4], fit(s, t, step * 1.6), 0.2 * up * (step < B / 3 ? 0.8 : 1), (i % 4) * 0.3 - 0.45);
    }
    if (t0 >= 0) { bassNote(s, b.bass, t0, 45, BAR * 0.95, 0.3 * up); pad(s, b.pad, t0, [57, 60, top], BAR + 0.2, 0.022 * up * up, 0.7); }
  });
  // Ola tonal que crece hasta el corte.
  const swell = Math.min(3, M.corte);
  pad(s, b.pad, M.corte - swell, [52, 64, 68], swell, 0.045, swell * 0.95);

  // Escena 9: colchón y gotas de caja de música, cada vez más juntas.
  pad(s, b.pad, M.escena9, [50, 57, 60, 65], M.pausa - M.escena9, 0.035, 1.2);
  [[-10, 69], [-7, 72], [-5, 77], [-3.5, 76], [-2.5, 79]].forEach(([q, m]) => { const t = M.moneda + q * B; if (t > M.escena9 && t < M.pausa) musicBox(s, b.box, t, m, 0.13); });
  // Tras la moneda, el acorde se abre nota a nota y el arpegio lleva a la escena 10.
  pad(s, b.pad, M.moneda, [53, 60, 64], M.escena10 - M.moneda, 0.03, 0.6); bassNote(s, b.bass, M.moneda, 41, 2, 0.2);
  [53, 57, 60, 64, 67].forEach((m, k) => s.rhodes(b.chords, M.moneda + k * 0.11, m, 1.6, 0.13, k * 0.25 - 0.5));
  [55, 59, 62, 65, 67, 71].forEach((m, k) => { const t = M.escena10 - BAR + k * B / 2; if (t > M.moneda + 0.7) s.rhodes(b.chords, t, m, B, 0.12 + 0.012 * k, k * 0.2 - 0.5); });

  // Escena 10: el motivo a tres por cuatro, en la caja de música y en el piano, una octava por debajo.
  const J = M.escena10, end = J + 3 * BAR;
  [[48, [55, 60, 64]], [45, [55, 60, 64]], [43, [53, 59, 62]]].forEach(([root, notes], k) => {
    const t = J + k * BAR;
    bassNote(s, b.bass, t, root, BAR * 0.9, 0.36); pad(s, b.pad, t, notes, BAR + 0.1, 0.028, 0.25);
    [0, 1, 2, 1, 2, 1].forEach((n, i) => s.rhodes(b.chords, t + i * B / 2, notes[n], B * 1.2, i ? 0.13 : 0.17, n * 0.35 - 0.4));
  });
  [[0, 76, 1], [1, 79, 0.5], [1.5, 81, 1.5], [3, 79, 1], [4, 84, 2.2], [7, 83, 1], [8, 79, 1], [9, 84, 5]].forEach(([q, m, l]) => {
    const t = J + q * B;
    musicBox(s, b.box, t, m, 0.16); s.rhodes(b.lead, t, m - 12, fit(s, t, l * B), 0.21, -0.1);
  });
  pad(s, b.pad, end, [48, 55, 60, 64], M.fin - end, 0.03, 0.2); bassNote(s, b.bass, end, 36, M.fin - end, 0.36);
  [48, 55, 60, 64, 67].forEach((m, k) => s.rhodes(b.chords, end + k * 0.09, m, M.fin - end - k * 0.09, 0.14, k * 0.25 - 0.5));
  s.eq(b.bass, 'lp', 600); s.eq(b.pad, 'lp', 1500); s.eq(b.box, 'lp', 7000);
  return finishBase(s, b, { chords: 0.5, lead: 0.5, box: 0.7, pad: 0.4 });
}
function hitsB() {
  const s = stage(M.fin, SEEDS.B + 1, []), b = s.bus();
  // En el corte, un toque de madera seco; en la moneda, el tintineo y sus rebotes, cada vez más juntos.
  s.put(b, M.corte, 0.3, 0, (x) => 0.75 * Math.exp(-x * 28) * Math.sin(TAU * 172 * x) + 0.4 * Math.exp(-x * 45) * Math.sin(TAU * 431 * x) + 0.5 * Math.exp(-x * 16) * Math.sin(TAU * 82.4 * x), 0.001, 0.05);
  coin(s, b, M.moneda, 1760, 0.3, 4.5); coin(s, b, M.moneda + 0.09, 2349, 0.2, 5.5, 0.15);
  s.put(b, M.moneda, 1.2, 0, (x) => 0.45 * Math.exp(-x * 4) * Math.sin(TAU * hz(53) * x), 0.003, 0.2);
  for (let k = 0, t = 0.5, gap = 0.24; k < 6; k++, t += gap, gap *= 0.72) coin(s, b, M.moneda + t, 1760, 0.1 * 0.75 ** k, 14, k % 2 ? 0.3 : -0.3);
  return finishHits(s, b, 0.45);
}

const PROPUESTAS = {
  A: { texto: 'grupo lo-fi con batería, 74 BPM; golpes graves', semilla: SEEDS.A, base: () => ({ audio: baseA() }), golpes: hitsA },
  B: { texto: 'vals sin batería, 92 BPM, arpegio y caja de música; golpes de madera y metal', semilla: SEEDS.B, base: () => ({ audio: baseB() }), golpes: hitsB },
};

// WAV de 32 bits en coma flotante: lo que entra al masterizado.
function rawWav(path, [l, r]) {
  const pcm = new Float32Array(l.length * 2), fade = 1.2 * R;
  for (let i = 0; i < l.length; i++) { const g = 0.5 * Math.min(1, (l.length - 1 - i) / fade); pcm[2 * i] = l[i] * g; pcm[2 * i + 1] = r[i] * g; }
  if (!pcm.every(Number.isFinite)) throw new Error('la mezcla tiene valores que no son números');
  const h = Buffer.alloc(44), data = Buffer.from(pcm.buffer);
  h.write('RIFF', 0); h.writeUInt32LE(36 + data.length, 4); h.write('WAVEfmt ', 8); h.writeUInt32LE(16, 16); h.writeUInt16LE(3, 20); h.writeUInt16LE(2, 22);
  h.writeUInt32LE(R, 24); h.writeUInt32LE(R * 8, 28); h.writeUInt16LE(8, 32); h.writeUInt16LE(32, 34); h.write('data', 36); h.writeUInt32LE(data.length, 40);
  writeFileSync(path, Buffer.concat([h, data]));
}

// Masterizado, medidas, huellas y Ficha, con las funciones de tomas.py: las mismas reglas que las Tomas del Motor.
const FINISH = `
import json, shutil, subprocess, sys, time
from pathlib import Path
code, work, out = map(Path, sys.argv[1:4])
card, files = json.loads(sys.argv[4]), json.loads(sys.argv[5])
# Comprobador propio (opcional): orden que recibe el WAV y sus medidas y escribe la lista de fallos. Sustituye a tomas.problems.
checker = json.loads(sys.argv[6])
sys.dont_write_bytecode = True
sys.path.insert(0, str(code))
import tomas
rejected = out / "descartadas"
target = out / f"{card['prueba']}.ficha.json"
card["fecha"] = time.strftime("%Y-%m-%d")
card["codigo"] = {"commit": tomas.output("git", "-C", str(code), "rev-parse", "HEAD"),
                  "cambios_sin_commit": tomas.output("git", "-C", str(code), "status", "--porcelain", "--", *files).splitlines(),
                  "huellas": {name: tomas.sha256(code / name) for name in files}}
card["ffmpeg"] = tomas.output("ffmpeg", "-version").splitlines()[0]
card["audios"] = {}
seconds = card.get("duracion_s") or card["marcas"]["fin"]
bad, ready = {}, []
for name in card["propuestas"]:
    hits = "golpes" in card["propuestas"][name]["semillas"]
    for version in (name, f"{name}-sin-golpes") if hits else (name,):
        source, wav, mp3 = work / f"{version}.wav", work / f"{version}.final.wav", work / f"{version}.final.mp3"
        if version == name:
            chain = tomas.master(source, wav)
        else:
            tomas.ffmpeg("-i", source, "-af", chain, "-c:a", "pcm_s24le", wav)
        tomas.ffmpeg("-i", wav, "-b:a", tomas.MP3_RATE, mp3)
        final = tomas.measure(wav, seconds)
        if checker:
            run = subprocess.run([*checker, str(wav), json.dumps(final)], capture_output=True, text=True, check=True)
            bad[version] = json.loads(run.stdout)
        else:
            bad[version] = tomas.problems(tomas.measure(source, seconds), final, seconds)
        card["audios"][version] = {"masterizado": {"filtro": chain, "codec": "pcm_s24le", "mp3": tomas.MP3_RATE},
                                   "huellas": {"wav": tomas.sha256(wav), "mp3": tomas.sha256(mp3)},
                                   "medidas": final, "medidas_mp3": tomas.loudness(mp3), "descartada_por": bad[version]}
        ready.append((version, wav, mp3))
        print(version, final, "; ".join(bad[version]) or "pasa las medidas")
# Lo anterior no se toca hasta tenerlo todo masterizado y medido: si ffmpeg falla, la carpeta queda como estaba.
target.unlink(missing_ok=True)
for version, wav, mp3 in ready:
    # Lo que no pasa las Medidas no se ofrece: va aparte, y no queda copia de una pasada anterior en el otro sitio.
    place, other = (rejected, out) if bad[version] else (out, rejected)
    place.mkdir(exist_ok=True)
    for made, name_ in ((wav, f"{version}.wav"), (mp3, f"{version}.mp3")):
        (other / name_).unlink(missing_ok=True)
        shutil.move(made, place / name_)
tomas.write_atomic(target, json.dumps(card, ensure_ascii=False, indent=2) + "\\n")
sys.exit(1 if any(bad.values()) else 0)
`;

// Genera cada propuesta con y sin golpes en `out`, con su Ficha. `files`: el código del que salen, para sus huellas.
export function render(out, { prueba, escenas, marcas, golpes, propuestas, files, peticion = 'P-nqezbg', revisar = null, ficha = {} }) {
  mkdirSync(out, { recursive: true });
  const work = mkdtempSync(join(tmpdir(), 'prueba-'));
  try {
    const cards = {};
    for (const [name, { texto, semilla, base, golpes: hitsOf }] of Object.entries(propuestas)) {
      // Sin golpes declarados, la propuesta sale en una sola versión.
      const { audio, ...extra } = base(), hits = hitsOf?.();
      if (hits) rawWav(join(work, `${name}-sin-golpes.wav`), audio);
      rawWav(join(work, `${name}.wav`), hits ? audio.map((ch, k) => ch.map((v, i) => v + hits[k][i])) : audio);
      cards[name] = { texto, semillas: { base: semilla, ...(hits && { golpes: semilla + 1 }) }, ...extra };
    }
    const card = {
      prueba, peticion, escenas, metodo: 'composición propia por código, sin modelo de IA de audio', node: process.version, marcas, golpes, propuestas: cards, ...ficha,
      licencia: 'Composición propia por código (repositorio con licencia MIT); sin samples ni material de terceros',
    };
    execFileSync('python3', ['-c', FINISH, dirname(fileURLToPath(import.meta.url)), work, out, JSON.stringify(card), JSON.stringify([...files, 'instrumentos.mjs', 'tomas.py']), JSON.stringify(revisar)], { stdio: 'inherit' });
  } catch (error) {
    if (error.status == null) throw error;
    process.exitCode = 1;
  } finally {
    rmSync(work, { recursive: true, force: true });
  }
}

if (MAIN) render(out, { prueba: 'prueba-8-10', escenas: '8 a 10', marcas: M, golpes: GOLPES, propuestas: PROPUESTAS, files: ['prueba.mjs'] });
