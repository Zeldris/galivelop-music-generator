// Muestras de música propia para los vídeos de Galivelop (SM-127). Uso: node muestras.mjs <carpeta de salida>
// Sin samples ni dependencias: todo sale de synth.mjs y de los tres instrumentos de aquí.
import { execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import { track, wav, hz, RATE } from './synth.mjs';

// El motivo común: mi, sol, la, sol, do. [pulso, nota, duración en pulsos]
export const MOTIF = [[0, 76, 0.7], [0.75, 79, 0.7], [1.5, 81, 0.9], [2.5, 79, 0.5], [3, 84, 1.6]];
const CHORDS = {
  suave: [[41, 57, 60, 64, 67], [40, 55, 59, 62, 67], [38, 53, 57, 60, 64], [43, 53, 57, 59, 64]],
  luz: [[45, 55, 60, 64, 71], [41, 57, 60, 64, 67], [48, 55, 59, 64, 67], [43, 57, 59, 62, 67]],
  noche: [[38, 53, 57, 60, 64], [43, 53, 57, 59, 64], [48, 55, 59, 62, 64], [45, 55, 60, 64, 67]],
};

function voice(s, at, len, pan, fn) {
  const from = Math.max(0, Math.round(at * RATE));
  const to = Math.min(s.left.length, from + Math.round(len * RATE));
  const l = Math.cos(((pan + 1) * Math.PI) / 4), r = Math.sin(((pan + 1) * Math.PI) / 4);
  for (let i = from; i < to; i++) {
    const t = (i - from) / RATE;
    const v = fn(t) * Math.min(1, t / 0.004, (len - t) / 0.03);
    s.left[i] += v * l; s.right[i] += v * r;
  }
}
// Piano eléctrico por FM; wow: desafinación lenta de cinta.
function keys(s, at, midi, len, vol, pan = 0, wow = 0) {
  const w = 2 * Math.PI * hz(midi);
  voice(s, at, len + 0.25, pan, (t) => {
    const p = w * (t + wow * Math.sin(2 * Math.PI * 0.7 * (at + t)));
    return vol * Math.exp(-t * 1.5) * Math.sin(p + 1.1 * Math.exp(-t * 4) * Math.sin(p) + 0.25 * Math.exp(-t * 18) * Math.sin(7 * p));
  });
}
// Sierra filtrada (suma de armónicos que se apagan): el color electrónico.
function saw(s, at, midi, len, vol, pan = 0) {
  const w = 2 * Math.PI * hz(midi);
  voice(s, at, len, pan, (t) => {
    let v = 0;
    for (let h = 1; h <= 9; h++) v += (Math.sin(w * h * t) + Math.sin(w * h * 1.005 * t)) / h * Math.exp(-h * (0.18 + t * 2.2));
    return vol * Math.exp(-t * 2.5) * v;
  });
}
function lowpass(s, cut) {
  const a = 1 - Math.exp(-2 * Math.PI * cut / RATE);
  for (const ch of [s.left, s.right]) {
    let x = 0, y = 0;
    for (let i = 0; i < ch.length; i++) { x += a * (ch[i] - x); y += a * (x - y); ch[i] = y; }
  }
}
function crackle(s, vol) {
  let seed = 99;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let t = 0; t < s.left.length / RATE; t += 0.03 + rnd() * 0.16) {
    const f = 1800 + rnd() * 3500, v = vol * (0.3 + rnd());
    voice(s, t, 0.035, rnd() * 1.6 - 0.8, (x) => v * Math.exp(-x * 500) * Math.sin(2 * Math.PI * f * x));
  }
}

function build({ bpm, bars, chords, swing, kicks, lead, wow = 0, cut, noise = 0, arp = false, duck = 0.45 }) {
  const B = 60 / bpm, dur = bars * 4 * B + 2.2;
  const music = track(dur), drums = track(dur);
  const at = (bar, beat) => (bar * 4 + beat + ((beat * 2) % 1 ? swing : 0)) * B; // solo se retrasa la semicorchea débil
  const hits = [];
  for (let b = 0; b < bars; b++) {
    const [root, ...c] = chords[b % 4];
    [[0, 1.5, 0.075], [1.75, 2, 0.05]].forEach(([q, l, v]) => c.forEach((m, j) => keys(music, at(b, q) + j * 0.012, m, l * B, v, j * 0.4 - 0.6, wow)));
    if (arp) for (let k = 0; k < 16; k++) saw(music, at(b, k / 4), c[(k * 3) % 4] + 12, 0.3, k % 4 ? 0.022 : 0.036, k % 2 ? 0.5 : -0.5);
    if (b % 2 === 1) MOTIF.forEach(([q, m, l]) => (lead === 'saw' ? saw : keys)(music, at(b, q), m - (lead === 'low' ? 12 : 0), l * B + 0.3, lead === 'saw' ? 0.075 : 0.13, 0.1, wow));
    if (b === 0) continue; // entrada sin batería
    [[0, 1.2], [1.75, 0.5], [2.5, 1.1]].forEach(([q, l]) => music.bass(at(b, q), root, l * B, 0.2));
    kicks.forEach((q) => { drums.kick(at(b, q), 0.42); hits.push(at(b, q)); });
    [1, 3].forEach((q) => { drums.snap(at(b, q) + 0.008, 0.3); drums.tick(at(b, q) + 0.008, 55, 0.09); });
    for (let k = 0; k < 8; k++) drums.hat(at(b, k / 2), k % 2 ? 0.07 : 0.04, 0.25);
    [0.75, 2.75].forEach((q) => drums.hat(at(b, q), 0.03, -0.3));
  }
  const end = bars * 4 * B; // acorde final, con el que caería la cartela
  chords[2].slice(1).forEach((m, j) => keys(music, end, m, 1.9, 0.08, j * 0.4 - 0.6, wow));
  music.room(B * 0.75, 0.2);
  lowpass(music, cut);
  if (noise) crackle(music, noise);
  hits.sort((x, y) => x - y);
  let h = -1;
  for (let i = 0; i < music.left.length; i++) {
    const t = i / RATE;
    while (h + 1 < hits.length && hits[h + 1] <= t) h++;
    const g = h < 0 ? 1 : 1 - duck * Math.exp(-(t - hits[h]) * 9) * Math.min(1, (t - hits[h]) / 0.005);
    music.left[i] = Math.tanh(1.3 * (music.left[i] * g + drums.left[i]));
    music.right[i] = Math.tanh(1.3 * (music.right[i] * g + drums.right[i]));
  }
  music.fade(1.6);
  return music;
}

const SAMPLES = {
  'A-chill-hop-84': { bpm: 84, bars: 7, chords: CHORDS.suave, swing: 0.08, kicks: [0, 1.75, 2.5], lead: 'keys', cut: 5200 },
  'B-electronica-100': { bpm: 100, bars: 8, chords: CHORDS.luz, swing: 0.03, kicks: [0, 1.5, 2, 3.5], lead: 'saw', cut: 9000, arp: true, duck: 0.6 },
  'C-lo-fi-74': { bpm: 74, bars: 6, chords: CHORDS.noche, swing: 0.11, kicks: [0, 2.25], lead: 'low', wow: 0.0006, cut: 2600, noise: 0.05 },
};

const out = process.argv[2];
if (!out) { console.error('uso: node muestras.mjs <carpeta de salida>'); process.exit(2); }
mkdirSync(out, { recursive: true });
for (const [name, opts] of Object.entries(SAMPLES)) {
  const tmp = join(out, `${name}.wav`);
  writeFileSync(tmp, wav(build(opts)));
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', tmp, '-af', 'loudnorm=I=-14:TP=-1:LRA=11', '-ar', '48000', '-b:a', '256k', join(out, `${name}.mp3`)]);
  rmSync(tmp);
  console.log(join(out, `${name}.mp3`));
}
