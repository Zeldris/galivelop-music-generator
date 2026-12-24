// Sin soplo ni crujido añadidos: la persona los oía como ruido.
// Lo-fi a 74 BPM, la muestra C elegida por la persona, con mejor sonido (SM-127). Uso: node lofi.mjs <carpeta de salida> [compases]
// Mismas notas que en muestras.mjs; cambian los instrumentos, la sala, la mezcla y la salida (48 kHz, 24 bits). Sin samples ni dependencias.
import { execFileSync } from 'node:child_process';
import { mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { R, TAU, hz, studio } from './instrumentos.mjs';

const B = 60 / 74, SWING = 0.11;
const MOTIF = [[0, 76, 0.7], [0.75, 79, 0.7], [1.5, 81, 0.9], [2.5, 79, 0.5], [3, 84, 1.6]];
const CHORDS = [[38, 53, 57, 60, 64], [43, 53, 57, 59, 64], [48, 55, 59, 62, 64], [45, 55, 60, 64, 67]];

const out = process.argv[2], bars = Number(process.argv[3] ?? 6);
if (!out || !Number.isInteger(bars) || bars < 2) { console.error('uso: node lofi.mjs <carpeta de salida> [compases, 2 o más]'); process.exit(2); }
const { N, rnd, noise, bus, put, eq, rhodes, tape, room } = studio(bars * 4 * B + 4, 4242);
const at = (bar, beat) => (bar * 4 + beat + ((beat * 2) % 1 ? SWING : 0)) * B;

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
