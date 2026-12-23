// Música sin voz de las escenas 5 a 7 (P-ghffwg, GVMG-5), desde el plan encargos/P-ghffwg.plan.json: el vals de la B de prueba.mjs.
// Uso: node ghffwg.mjs <carpeta de salida> [plan.json]
//      node ghffwg.mjs --revisar <plan.json> <audio.wav> <medidas en JSON>   (los fallos del resultado, en JSON)
// Las marcas, los tiempos, el motivo y la semilla salen del plan: aquí solo está qué suena en cada marca.
import { execFileSync } from 'node:child_process';
import { existsSync, realpathSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { R } from './instrumentos.mjs';
import { bassNote, finishBase, fit, musicBox, pad, render, stage } from './prueba.mjs';
import { beats, planProblems, readPlan } from './plan.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const PLAN = join(HERE, '..', 'encargos', 'P-ghffwg.plan.json');
const NEEDED = ['idea', 'balanza1', 'balanza2', 'balanza3', 'juntas', 'reescribe', 'moneda', 'detras', 'pregunta', 'pausa', 'cita', 'resolucion', 'cierre'];
// Lo más que puede durar la cola apagada: antes de esos segundos del final tiene que seguir sonando.
const TAIL_S = 2;
const NOTES = { do: 84, mi: 76, sol: 79, la: 81 };

function compose(plan) {
  const M = Object.fromEntries(plan.marcas.map((m) => [m.id, m.segundo]));
  const { motivo, tramos, compas, semilla } = plan.plan, total = plan.duracion_s;
  const motif = motivo.notas.map((n) => NOTES[n]);
  const tramoAt = (t) => tramos.find((x) => t >= x.desde_s - 1e-6 && t < x.hasta_s) ?? tramos.at(-1);
  // El pulso del tramo en el que cae un segundo.
  const pulse = (t) => { const g = beats(tramoAt(t), compas); return g[1] - g[0]; };
  // Sin silencios en el estudio: en ellos no empieza ninguna nota, pero la que suena se apaga sola.
  const s = stage(total, semilla, []);
  const b = { chords: s.bus(), lead: s.bus(), box: s.bus(), pad: s.bus(), bass: s.bus() };
  const notas = { caja: [], piano: [], piano_melodia: [] };
  const arp = (t, m, l, v, k = 0) => { notas.piano.push([Number(t.toFixed(3)), m]); s.rhodes(b.chords, t, m, fit(s, t, l), v, (k % 4) * 0.3 - 0.45); };
  const box = (t, m, v = 1) => { notas.caja.push([Number(t.toFixed(3)), m]); musicBox(s, b.box, t, m, 0.14 * v); };
  // La melodía: caja de música, y el piano una octava por debajo.
  const sing = (t, m, l, v = 1) => { box(t, m, v); notas.piano_melodia.push([Number(t.toFixed(3)), m - 12]); s.rhodes(b.lead, t, m - 12, fit(s, t, l), 0.17 * v, -0.1); };
  // Un compás de vals desde `from`, sin pasar de `to`.
  const bar = (from, to, B, [root, notes], v = 1) => {
    [0, 1, 2, 1, 2, 1].forEach((n, i) => { const t = from + i * B / 2; if (t < to - 0.2) arp(t, notes[n], Math.min(B * 1.1, to - t), (i ? 0.12 : 0.15) * v, n); });
    const l = Math.min(3 * B, to - from);
    bassNote(s, b.bass, from, root, l * 0.9, 0.3 * v); pad(s, b.pad, from, notes, l + 0.1, 0.024 * v, 0.3);
  };
  const vals = (from, to, B, chords) => { for (let k = 0; from + k * 3 * B < to - B; k++) bar(from + k * 3 * B, to, B, chords[k % chords.length]); };
  const C = [48, [55, 60, 64]], Am = [45, [55, 60, 64]], F = [41, [57, 60, 64]], G = [43, [55, 59, 62]];

  // 0: el motivo y su espejo, sobre el vals recto.
  let B = pulse(M.idea);
  vals(M.idea, M.balanza1, B, [C, Am, F, G, C]);
  motif.forEach((m, k) => sing(M.idea + k * B, m, (k === 4 ? 2.5 : 1.2) * B));
  [...motif].reverse().forEach((m, k) => sing(M.idea + (7 + k) * B, m, (k === 4 ? 2.5 : 1.2) * B));

  // Las tres balanzas: el vals sigue, y en cada marca una sola nota cae un semitono fuera de su sitio.
  B = pulse(M.balanza1);
  vals(M.balanza1, M.juntas, B, [C, Am, F, G, C, G]);
  const tune = [
    ...motif.map((m, k) => [k, m]), ...[...motif].reverse().map((m, k) => [7 + k, m]), ...motif.map((m, k) => [13 + k, m]),
  ].map(([q, m]) => [M.balanza1 + q * B, m, q]);
  const wrong = { 0: M.balanza1, 9: M.balanza2, 14: M.balanza3 };
  for (const [t, m, q] of tune) sing(q in wrong ? wrong[q] : t, q in wrong ? m - 1 : m, 1.2 * B, 0.9);

  // Las tres juntas: se recoge sobre una dominante suspendida y la melodía se queda en la segunda nota.
  B = pulse(M.juntas);
  const held = M.reescribe - M.juntas;
  pad(s, b.pad, M.juntas, [50, 55, 60, 62, 65], held + 0.15, 0.034, 0.5);
  bassNote(s, b.bass, M.juntas, 43, held, 0.2);
  [[0, 67], [1, 72], [2.5, 74], [4.5, 72], [6.5, 69], [8, 74]].forEach(([q, m], i) => M.juntas + q * B < M.reescribe - 0.6 && arp(M.juntas + q * B, m, 2 * B, 0.12 - 0.008 * i, i));
  [[3, 79], [7, 74]].forEach(([q, m]) => box(M.juntas + q * B, m, 0.7));

  // El pedido nuevo: el motivo limpio, y otra vez en espejo.
  B = pulse(M.reescribe);
  vals(M.reescribe, M.moneda, B, [C, F, Am, G, C]);
  motif.forEach((m, k) => sing(M.reescribe + k * B, m, (k === 4 ? 2 : 1.2) * B));
  [...motif].reverse().forEach((m, k) => M.reescribe + (7 + k) * B < M.moneda - 0.4 && sing(M.reescribe + (7 + k) * B, m, 1.2 * B, 0.85));

  // La moneda: solo el arpegio, cada vez más suave. La última nota queda sonando y se apaga dentro del silencio.
  B = pulse(M.moneda);
  const thinning = [[0, 55], [0.5, 60], [1, 64], [1.5, 60], [2, 64], [2.5, 60], [3, 57], [4, 60], [5, 64]];
  thinning.forEach(([q, m], i) => M.moneda + q * B < M.detras - 0.3 && arp(M.moneda + q * B, m, B * 1.2, 0.15 - 0.007 * i, i));
  arp(M.detras - 0.55, 57, 1.5, 0.12, 1);

  // La pregunta: notas sueltas, una cada dos pulsos.
  const loose = [57, 64, 60, 65, 57, 60, 55, 62, 59, 64];
  for (let k = 0, t = M.pregunta; t < M.pausa - 0.9; k++, t += 2 * B) arp(t, loose[k % loose.length], Math.min(1.6 * B, M.pausa + 0.1 - t), 0.11, k);

  // La cita: la caja de música sola.
  B = pulse(M.cita);
  [[0, 79], [1, 76], [2, 77], [3.5, 81], [4.5, 74]].forEach(([q, m]) => M.cita + q * B < M.resolucion - 0.3 && box(M.cita + q * B, m, 0.7));

  // El motivo entero sobre la dominante, y su do ya en la tónica.
  const home = M.resolucion + 4 * B;
  bar(M.resolucion, home, B, G);
  motif.slice(0, 4).forEach((m, k) => sing(M.resolucion + k * B, m, 1.2 * B));
  sing(home, motif[4], M.cierre - home, 1);
  bassNote(s, b.bass, home, 36, M.cierre - home, 0.34); pad(s, b.pad, home, [48, 55, 60, 64], M.cierre - home + 0.2, 0.03, 0.1);
  [48, 55, 60, 64].forEach((m, k) => arp(home + k * 0.09, m, M.cierre - home - k * 0.09, 0.13, k));

  // El cierre: el acorde de do arpegiado, que se apaga antes del final.
  [48, 55, 60, 64, 67].forEach((m, k) => arp(M.cierre + k * 0.18, m, 1.5, 0.1, k));
  box(M.cierre + 0.9, motif[4], 0.6);
  pad(s, b.pad, M.cierre, [48, 55, 64], 2, 0.022, 0.2);

  s.eq(b.bass, 'lp', 600); s.eq(b.pad, 'lp', 1500); s.eq(b.box, 'lp', 7000);
  return { audio: finishBase(s, b, { chords: 0.5, lead: 0.5, box: 0.7, pad: 0.4 }), notas };
}

// Nivel en dB de un tramo del audio (la media de los dos canales en potencia).
function level([l, r], from, to) {
  const a = Math.max(0, Math.round(from * R)), b = Math.min(l.length, Math.round(to * R));
  let sum = 0;
  for (let i = a; i < b; i++) sum += l[i] * l[i] + r[i] * r[i];
  return 10 * Math.log10(sum / (2 * Math.max(1, b - a)) + 1e-12);
}

// Lista de fallos del audio terminado frente al plan; vacía si pasa.
export function audioProblems(audio, measured, plan) {
  const bad = [], { duracion_s: total, medidas: want, silencios } = plan;
  const seconds = audio[0].length / R, floor = want.cola_db;
  if (measured.hz !== want.hz || measured.canales !== want.canales) bad.push(`formato ${measured.hz} Hz, ${measured.canales} canales`);
  if (!(Math.abs(seconds - total) <= 0.05)) bad.push(`dura ${seconds.toFixed(2)} s y se pidieron ${total}`);
  if (!(Math.abs(measured.lufs - want.lufs) <= want.tolerancia_lufs)) bad.push(`volumen ${measured.lufs} LUFS`);
  if (!(measured.pico <= want.pico_dbtp)) bad.push(`pico ${measured.pico} dBTP`);
  for (const { desde_s: from, hasta_s: to } of silencios) {
    // Un ataque es una subida sobre lo más bajo oído desde justo antes del silencio; por debajo de -60 dB no cuenta.
    let low = level(audio, from - 0.1, from);
    for (let t = from; t + 0.1 <= to + 1e-6; t += 0.05) {
      const now = level(audio, t, t + 0.1);
      if (now > -60 && now > low + 4) { bad.push(`ataque nuevo en el silencio, en ${t.toFixed(2)} s`); break; }
      low = Math.min(low, now);
    }
    if (level(audio, from, from + 0.1) < level(audio, from - 0.1, from) - 10) bad.push(`la música se corta en seco en ${from} s`);
    if (level(audio, to - 0.1, to) > floor) bad.push(`el silencio de ${from} s no llega a apagarse`);
  }
  // Huecos: un segundo o más por debajo del suelo solo se admite en un silencio declarado y en la cola, cerca del final.
  const step = 0.02;
  let start = null;
  for (let k = 0; k * step < seconds; k++) {
    const t = k * step, quiet = level(audio, t, t + step) < floor;
    if (quiet) start ??= t;
    const end = quiet ? t + step : t;
    if (start !== null && (!quiet || end >= seconds - 1e-6)) {
      const declared = silencios.some((q) => start >= q.desde_s - 0.05 && end <= q.hasta_s + 0.3);
      const tail = end >= seconds - 1e-6 && start >= total - TAIL_S;
      if (end - start >= 1 && !declared && !tail) bad.push(`hueco de ${start.toFixed(2)} a ${end.toFixed(2)} s`);
      start = null;
    }
  }
  if (level(audio, total - 0.1, total) > floor) bad.push('la cola no se apaga antes del final');
  return bad;
}

function decode(path) {
  const raw = execFileSync('ffmpeg', ['-v', 'error', '-i', path, '-ac', '2', '-ar', String(R), '-f', 'f32le', '-'], { maxBuffer: 1 << 28 });
  const all = new Float32Array(raw.buffer, raw.byteOffset, raw.length / 4);
  return [0, 1].map((ch) => Float32Array.from({ length: all.length / 2 }, (_, i) => all[2 * i + ch]));
}

function load(path) {
  const plan = readPlan(path), ids = (plan.marcas ?? []).map((m) => m.id);
  const bad = [...planProblems(plan), ...NEEDED.filter((id) => !ids.includes(id)).map((id) => `falta la marca ${id}`)];
  if (bad.length) { console.error(`el plan no vale:\n${bad.join('\n')}`); process.exit(2); }
  return plan;
}

if (process.argv[1] !== undefined && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [first, ...rest] = process.argv.slice(2);
  if (first === '--revisar') {
    const [path, wav, measured] = rest;
    console.log(JSON.stringify(audioProblems(decode(wav), JSON.parse(measured), readPlan(path))));
  } else {
    if (!first) { console.error('uso: node ghffwg.mjs <carpeta de salida> [plan.json]'); process.exit(2); }
    const path = resolve(rest[0] ?? PLAN), plan = load(path), direction = join(HERE, 'direccion.py');
    // La puerta, antes de escribir audio: sin Dirección elegida por la persona solo se generan muestras.
    try {
      execFileSync('python3', [direction, 'puerta', path, '--id', plan.id, '--segundos', String(plan.duracion_s), ...(plan.tipo ? ['--tipo', plan.tipo] : [])], { stdio: 'inherit' });
    } catch (error) {
      if (error.status == null) throw error;
      process.exit(error.status);
    }
    render(first, {
      prueba: plan.id, peticion: plan.id, escenas: '5 a 7, sin voz', golpes: [],
      marcas: Object.fromEntries(plan.marcas.map((m) => [m.id, m.segundo])),
      ficha: { duracion_s: plan.duracion_s, version_marcas: plan.version_marcas, silencios: plan.silencios },
      // Un plan de fuera del repo no lleva huella de git.
      files: ['ghffwg.mjs', 'plan.mjs', 'prueba.mjs', 'direccion.py', ...(relative(join(HERE, '..'), path).startsWith('..') ? [] : [relative(HERE, path)])],
      revisar: [process.execPath, fileURLToPath(import.meta.url), '--revisar', path],
      propuestas: { [plan.id]: { texto: 'vals sin batería, arpegio y caja de música, sin golpes', semilla: plan.plan.semilla, base: () => compose(plan) } },
    });
    // Los avisos sobre las notas salen con la Ficha; informan y no bloquean.
    const card = join(first, `${plan.id}.ficha.json`);
    if (existsSync(card)) {
      try { execFileSync('python3', [direction, 'avisos', card, '--plan', path], { stdio: 'inherit' }); } catch (error) { console.error(`no se han podido mirar los avisos: ${error.message}`); }
    }
  }
}
