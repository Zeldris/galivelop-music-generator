// Sin soplo ni crujido añadidos: la persona los oía como ruido.
// Lo-fi a 74 BPM, la muestra C elegida por la persona, con mejor sonido (SM-127). Uso: node lofi.mjs <carpeta de salida> [compases]
// Mismas notas que en muestras.mjs; cambian los instrumentos, la sala, la mezcla y la salida (48 kHz, 24 bits). Sin samples ni dependencias.
import { execFileSync } from 'node:child_process';
import { mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const R = 48000, TAU = 2 * Math.PI, B = 60 / 74, SWING = 0.11;
const MOTIF = [[0, 76, 0.7], [0.75, 79, 0.7], [1.5, 81, 0.9], [2.5, 79, 0.5], [3, 84, 1.6]];
const CHORDS = [[38, 53, 57, 60, 64], [43, 53, 57, 59, 64], [48, 55, 59, 62, 64], [45, 55, 60, 64, 67]];
const hz = (m) => 440 * 2 ** ((m - 69) / 12);
let seed = 4242;
const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const noise = () => rnd() * 2 - 1;

const out = process.argv[2], bars = Number(process.argv[3] ?? 6);
if (!out || !Number.isInteger(bars) || bars < 2) { console.error('uso: node lofi.mjs <carpeta de salida> [compases, 2 o más]'); process.exit(2); }
const N = Math.ceil((bars * 4 * B + 4) * R);
const bus = () => [new Float32Array(N), new Float32Array(N)];
const at = (bar, beat) => (bar * 4 + beat + ((beat * 2) % 1 ? SWING : 0)) * B;

function put(b, start, len, pan, fn, rise = 0.003, fall = 0.02) {
  const from = Math.max(0, Math.round(start * R)), to = Math.min(N, from + Math.round(len * R));
  const l = Math.cos(((pan + 1) * Math.PI) / 4), r = Math.sin(((pan + 1) * Math.PI) / 4);
  for (let i = from; i < to; i++) {
    const t = (i - from) / R, v = fn(t) * Math.min(1, t / rise, (len - t) / fall);
    b[0][i] += v * l; b[1][i] += v * r;
  }
}
// Biquads RBJ: 'lp', 'hp' o 'pk' (con ganancia en dB).
function eq(b, type, f, q = 0.707, db = 0) {
  const w = TAU * f / R, c = Math.cos(w), al = Math.sin(w) / (2 * q), A = 10 ** (db / 40);
  const [b0, b1, b2, a0, a1, a2] = type === 'lp' ? [(1 - c) / 2, 1 - c, (1 - c) / 2, 1 + al, -2 * c, 1 - al]
    : type === 'hp' ? [(1 + c) / 2, -1 - c, (1 + c) / 2, 1 + al, -2 * c, 1 - al]
      : [1 + al * A, -2 * c, 1 - al * A, 1 + al / A, -2 * c, 1 - al / A];
  for (const ch of b) {
    let x1 = 0, x2 = 0, y1 = 0, y2 = 0;
    for (let i = 0; i < N; i++) {
      const x = ch[i], y = (b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2) / a0;
      x2 = x1; x1 = x; y2 = y1; y1 = y; ch[i] = y;
    }
  }
}
// Piano eléctrico: cuerpo FM, campanilla corta y los graves duran más que los agudos.
function rhodes(b, start, midi, len, vol, pan) {
  const w = TAU * hz(midi), v = vol * (0.88 + rnd() * 0.24), decay = 0.7 + (midi - 50) * 0.022, s = start + rnd() * 0.012;
  const held = Math.min(len, 5), ph = rnd() * TAU;
  put(b, s, held + 0.5, pan, (t) => {
    const rel = t > held ? Math.exp(-(t - held) * 9) : 1;
    return v * rel * Math.exp(-t * decay) * (Math.sin(w * t + ph + (0.35 + 0.9 * Math.exp(-t * 3)) * Math.sin(w * t + ph))
      + 0.12 * Math.exp(-t * 9) * Math.sin(w * 6.99 * t));
  }, 0.009, 0.08);
}
// Coro y cinta: una línea de retardo que se mueve, distinta en cada canal.
function tape(b) {
  b.forEach((ch, k) => {
    const src = ch.slice();
    for (let i = 0; i < N; i++) {
      const t = i / R;
      const read = (ms) => { const p = i - ms * R / 1000; if (p < 1) return 0; const j = Math.floor(p); return src[j] + (src[j + 1] - src[j]) * (p - j); };
      const wow = 1.1 * Math.sin(TAU * 0.55 * t) + 0.09 * Math.sin(TAU * 5.3 * t);
      ch[i] = 0.74 * read(4 + wow) + 0.36 * read(13 + 2.4 * Math.sin(TAU * 0.31 * t + k * 2.1));
    }
  });
}
// Sala: red de ocho retardos con matriz de Hadamard y agudos amortiguados.
function room(send, time = 1.7) {
  const D = [1423, 1777, 2131, 2399, 2837, 3203, 3671, 4111], lines = D.map((d) => new Float32Array(d));
  const low = new Float64Array(8), g = D.map((d) => 10 ** (-3 * d / R / time)), wet = bus(), pre = Math.round(0.018 * R);
  for (let i = pre; i < N; i++) {
    const v = D.map((d, k) => (low[k] += 0.32 * (lines[k][i % d] - low[k])) * g[k]);
    for (let h = 1; h < 8; h *= 2) for (let k = 0; k < 8; k++) if (!(k & h)) { const a = v[k], c = v[k + h]; v[k] = (a + c) * Math.SQRT1_2; v[k + h] = (a - c) * Math.SQRT1_2; }
    D.forEach((d, k) => { lines[k][i % d] = v[k] + send[k % 2][i - pre] * 0.4; });
    wet[0][i] = v[0] + v[2] - v[4] + v[6]; wet[1][i] = v[1] - v[3] + v[5] + v[7];
  }
  return wet;
}

const chordsBus = bus(), lead = bus(), bass = bus(), kick = bus(), snare = bus(), hats = bus();
const hits = [];
for (let b = 0; b < bars; b++) {
  const [root, ...c] = CHORDS[b % 4];
  [[0, 1.6, 0.15], [1.75, 2.1, 0.1]].forEach(([q, l, v]) => c.forEach((m, j) => rhodes(chordsBus, at(b, q) + j * 0.014, m, l * B, v, j * 0.3 - 0.45)));
  if (b % 2 === 1) MOTIF.forEach(([q, m, l]) => rhodes(lead, at(b, q), m - 12, l * B + 0.5, 0.24, 0.08));
  if (b === 0) continue;
  [[0, 1.4], [1.75, 0.55], [2.5, 1.2]].forEach(([q, l]) => {
    const w = TAU * hz(root);
    put(bass, at(b, q), l * B, 0, (t) => 0.42 * Math.min(1, t / 0.012) * Math.exp(-t * 0.9) * Math.tanh(1.4 * Math.sin(w * t) + 0.35 * Math.sin(2 * w * t)), 0.012, 0.09);
  });
  [0, 2.25].forEach((q) => {
    const s = at(b, q); hits.push(s);
    put(kick, s, 0.42, 0, (t) => 0.85 * Math.exp(-t * 9) * Math.sin(TAU * (49 * t + 2.6 * (1 - Math.exp(-t * 32)))) + 0.05 * Math.exp(-t * 260) * noise());
  });
  [1, 3].forEach((q) => put(snare, at(b, q) + 0.012, 0.32, -0.04, (t) => 0.44 * Math.exp(-t * 17) * noise() + 0.26 * Math.exp(-t * 26) * Math.sin(TAU * 186 * t)));
  for (let k = 0; k < 8; k++) put(hats, at(b, k / 2) + rnd() * 0.006, 0.12, 0.25, (t) => (k % 2 ? 0.3 : 0.18) * Math.exp(-t * (k % 2 ? 42 : 75)) * noise());
  [0.75, 2.75].forEach((q) => put(hats, at(b, q), 0.08, -0.3, (t) => 0.11 * Math.exp(-t * 80) * noise()));
}
const end = bars * 4 * B;
CHORDS[2].forEach((m, j) => rhodes(chordsBus, end + j * 0.03, m, 3.2, 0.14, j * 0.25 - 0.5));

eq(chordsBus, 'hp', 130); eq(chordsBus, 'pk', 320, 0.9, -3); eq(chordsBus, 'pk', 2600, 0.6, 4); eq(chordsBus, 'lp', 8000); tape(chordsBus);
eq(lead, 'hp', 200); eq(lead, 'pk', 2400, 0.6, 4); eq(lead, 'lp', 9500); tape(lead);
eq(bass, 'lp', 700); eq(kick, 'lp', 3800);
eq(snare, 'hp', 150); eq(snare, 'lp', 9000); eq(hats, 'hp', 5200); eq(hats, 'lp', 14000); 
const mix = bus(), send = bus();
for (const ch of [0, 1]) for (let i = 0; i < N; i++) send[ch][i] = 0.5 * chordsBus[ch][i] + 0.6 * lead[ch][i] + 0.28 * snare[ch][i] + 0.12 * hats[ch][i];
const wet = room(send); eq(wet, 'hp', 260);
for (let i = 0, h = -1; i < N; i++) {
  const t = i / R; while (h + 1 < hits.length && hits[h + 1] <= t) h++;
  const x = t - (hits[h] ?? t), duck = h < 0 ? 1 : 1 - 0.3 * Math.exp(-x * 7) * Math.min(1, x / 0.008);
  for (const ch of [0, 1]) {
    const v = (chordsBus[ch][i] + lead[ch][i] + bass[ch][i] + 0.55 * wet[ch][i]) * duck + kick[ch][i] + snare[ch][i] + hats[ch][i];
    mix[ch][i] = Math.tanh(0.9 * v) * Math.min(1, (N - i) / (1.8 * R));
  }
}
eq(mix, 'hp', 32);

mkdirSync(out, { recursive: true });
const raw = join(out, '.lofi.f32'), pcm = new Float32Array(N * 2);
for (let i = 0; i < N; i++) { pcm[2 * i] = mix[0][i]; pcm[2 * i + 1] = mix[1][i]; }
if (!pcm.every(Number.isFinite)) throw new Error('la mezcla tiene valores que no son números');
writeFileSync(raw, Buffer.from(pcm.buffer));
const input = ['-f', 'f32le', '-ar', String(R), '-ac', '2', '-i', raw];
// Volumen con una ganancia fija y un limitador, sin el ajuste variable de loudnorm, que mueve la mezcla.
const log = execFileSync('sh', ['-c', 'ffmpeg -hide_banner -nostats "$@" -af loudnorm=print_format=json -f null - 2>&1', 'sh', ...input], { encoding: 'utf8' });
const gain = -14 - Number(log.match(/"input_i" : "([-\d.]+)"/)[1]);
const af = `volume=${gain.toFixed(2)}dB,aresample=192000,alimiter=limit=0.84:attack=4:release=80:level=false,aresample=48000`;
const base = join(out, 'C3-lo-fi-74-limpia');
execFileSync('ffmpeg', ['-v', 'error', '-y', ...input, '-af', af, '-c:a', 'pcm_s24le', `${base}.wav`]);
execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', `${base}.wav`, '-b:a', '320k', `${base}.mp3`]);
rmSync(raw);
console.log(`${base}.wav (${gain.toFixed(1)} dB)`);
