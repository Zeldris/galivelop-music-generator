// Comprueba un plan musical en JSON antes de generar audio (GVMG-5). Uso: node plan.mjs <plan.json>
// Las reglas salen de docs/research/compositor-productor.md, «Qué comprueba un script».
import { readFileSync, realpathSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const EPS = 1e-6, EXACT = 0.05, BPM_RANGE = 0.06, BPM_ROUNDING = 0.1;
const MEASURES = ['lufs', 'tolerancia_lufs', 'pico_dbtp', 'hz', 'canales', 'cola_db'];

// Los pulsos de un tramo, en segundos, con su final.
export function beats(tramo, compas) {
  const n = Math.round(tramo.compases * Number(compas.split('/')[0]));
  return Array.from({ length: n + 1 }, (_, k) => tramo.desde_s + k * (tramo.hasta_s - tramo.desde_s) / n);
}

// Lista de fallos del plan; vacía si pasa.
export function planProblems(plan) {
  const bad = [];
  const { duracion_s: total, margen_s: margin, marcas, silencios, plan: music } = plan;
  if (!(total > 0 && margin >= 0 && Array.isArray(marcas) && marcas.length && Array.isArray(silencios)
    && Array.isArray(music?.tramos) && music.tramos.length && /^\d+\/\d+$/.test(music.compas) && music.bpm_base > 0)) {
    return ['faltan campos: duracion_s, margen_s, marcas, silencios o plan (compas, bpm_base, tramos)'];
  }
  // Sin estos números las comparaciones del resultado salen falsas y los controles se apagan.
  for (const key of MEASURES) if (!Number.isFinite(plan.medidas?.[key])) bad.push(`medidas.${key} falta o no es un número`);
  marcas.forEach((m, i) => {
    if (!(m.segundo >= 0 && m.segundo < total)) bad.push(`marca ${m.id} fuera de la duración`);
    if (i && !(m.segundo > marcas[i - 1].segundo)) bad.push(`marca ${m.id} fuera de orden`);
  });
  if (new Set(marcas.map((m) => m.id)).size !== marcas.length) bad.push('hay marcas con el mismo id');
  [...silencios].sort((a, b) => a.desde_s - b.desde_s).forEach((q, i, all) => {
    if (!(q.desde_s >= 0 && q.hasta_s > q.desde_s && q.hasta_s <= total)) bad.push(`silencio ${q.desde_s}-${q.hasta_s} fuera de la duración`);
    if (i && q.desde_s < all[i - 1].hasta_s - EPS) bad.push(`silencio ${q.desde_s}-${q.hasta_s} se solapa con el anterior`);
  });
  const tramos = music.tramos;
  tramos.forEach((t, i) => {
    const from = i ? tramos[i - 1].hasta_s : 0;
    if (Math.abs(t.desde_s - from) > EPS) bad.push(`los tramos dejan un hueco o se pisan en ${from}`);
  });
  if (Math.abs(tramos.at(-1).hasta_s - total) > EPS) bad.push(`los tramos no llegan hasta ${total}`);
  for (const t of tramos) {
    const real = 60 * t.compases * Number(music.compas.split('/')[0]) / (t.hasta_s - t.desde_s);
    if (!(Math.abs(real - t.bpm) <= BPM_ROUNDING)) bad.push(`tramo ${t.desde_s}: ${t.compases} compases son ${real.toFixed(1)} BPM, no ${t.bpm}`);
    if (!(Math.abs(t.bpm / music.bpm_base - 1) <= BPM_RANGE)) bad.push(`tramo ${t.desde_s}: ${t.bpm} BPM se aleja más del 6 % de ${music.bpm_base}`);
  }
  if (bad.length) return bad;
  const grid = tramos.flatMap((t) => beats(t, music.compas));
  for (const m of marcas) {
    const room = m.exacta ? EXACT : margin;
    if (!grid.some((t) => Math.abs(t - m.segundo) <= room + EPS)) bad.push(`marca ${m.id} sin pulso a menos de ${room} s`);
  }
  return bad;
}

export const readPlan = (path) => JSON.parse(readFileSync(path, 'utf8'));

if (process.argv[1] !== undefined && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [path] = process.argv.slice(2);
  if (!path) { console.error('uso: node plan.mjs <plan.json>'); process.exit(2); }
  const bad = planProblems(readPlan(path));
  console.log(bad.length ? bad.join('\n') : 'el plan pasa');
  process.exit(bad.length ? 1 : 0);
}
