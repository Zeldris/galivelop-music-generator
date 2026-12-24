// Instrumentos y sala de la muestra lo-fi, comunes a lofi.mjs y prueba.mjs. Sin samples ni dependencias.
export const R = 48000, TAU = 2 * Math.PI;
export const hz = (m) => 440 * 2 ** ((m - 69) / 12);

// Un estudio por pista: la duración fija el tamaño de los buses, y la semilla, el azar de quien toca.
export function studio(seconds, seed) {
  const N = Math.ceil(seconds * R);
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const noise = () => rnd() * 2 - 1;
  const bus = () => [new Float32Array(N), new Float32Array(N)];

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

  return { N, rnd, noise, bus, put, eq, rhodes, tape, room };
}
