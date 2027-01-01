"use strict";
// Todo texto que venga de un archivo o de la persona se pone con textContent: nunca como HTML.

const main = document.getElementById("main");
const backButton = document.getElementById("back");
const langButton = document.getElementById("lang");
let texts = null;
let lang = localStorage.getItem("gvmusic-lang") === "en" ? "en" : "es";
let player = null;   // { videos, active, toggle, jump, show }
let notice = null;   // {id, key}: lo que hay que decir en esa Escucha al rehacer la decisión, deshecho o por qué no
const drafts = new Map();   // por Escucha, lo que la persona lleva escrito y marcado: sobrevive a rehacer la pantalla

// Al cambiar de versión: a qué segundo se va en la otra, si suena y qué se recuerda para volver (cuando la otra dura menos).
function switchPlan(current, playing, kept, end) {
  const from = kept ?? { at: current, playing };
  return { at: Math.min(from.at, end), play: from.playing && from.at < end - 0.05, kept: from.at > end + 0.05 ? from : null };
}

// Tras deshacer, el formulario vuelve a tener lo que se había puesto. Manda lo que la persona haya escrito o puesto a mano y no
// esté guardado (`hand`: el segundo o la versión de un cambio); lo que restauró la propia página (`restored`), no.
// Lo que falta por oír de las versiones nuevas no se perdona.
function draftAfterUndo(draft, undone, revision) {
  if (draft && !draft.restored && (draft.words.trim() || draft.hand)) return draft;
  return { revision, words: undone.palabras ?? "", kind: undone.decision, version: undone.version,
    second: undone.segundo === null || undone.segundo === undefined ? "" : String(undone.segundo),
    restored: true, hand: false, changed: draft?.changed ?? false, unheard: draft?.unheard ?? new Set() };
}

// --- mando (sin DOM) ---
// Mapeo `standard`: 0 A, 1 B, 2 X, 4 LB, 5 RB, 12 a 15 cruceta arriba, abajo, izquierda y derecha. Ninguno guarda por sí solo.
const PAD_BUTTONS = { 0: "pulsar", 1: "volver", 2: "sonar", 4: "version1", 5: "version2", 12: "anterior", 13: "siguiente", 14: "atras", 15: "adelante" };
const writing = (target) => target.tagName === "TEXTAREA" || (target.tagName === "INPUT" && target.type !== "range");

// De qué acción del mando es copia una tecla y si la página hace algo con ella: {action, acts}, o null.
function keyStands(key, target, playing) {
  const onButton = target.tagName === "BUTTON";
  const moves = playing && !writing(target);
  const stands = { Enter: ["pulsar", onButton], " ": onButton ? ["pulsar", true] : ["sonar", moves], Escape: ["volver", false],
    ArrowUp: ["anterior", false], ArrowDown: ["siguiente", false], ArrowLeft: ["atras", moves], ArrowRight: ["adelante", moves] }[key];
  return stands ? { action: stands[0], acts: stands[1] } : null;
}

const padsOf = (pads) => Array.from(pads || []).filter((pad) => pad && pad.connected !== false && pad.mapping === "standard");

// Lo nuevo desde la vez anterior: {state, actions}. Todos los mandos cuentan como uno (Steam puede enseñar el mismo dos veces).
// Lo que ya estaba pulsado al cambiar de pantalla, al volver a la página o al conectarse un mando no hace nada hasta soltarlo.
function padStep(before, pads, screen, active) {
  const found = padsOf(pads);
  const down = (pad) => Object.keys(PAD_BUTTONS).filter((i) => pad.buttons[i] && (pad.buttons[i].pressed || pad.buttons[i].value > 0.5));
  const held = new Set(found.flatMap(down));
  const seen = found.map((pad) => pad.index);
  const deaf = !before || !active || !before.active || before.screen !== screen;
  const old = new Set(deaf ? held : [...before.held, ...found.filter((pad) => !before.seen.includes(pad.index)).flatMap(down)]);
  return { state: { screen, active, seen, held: [...held] }, actions: [...held].filter((i) => !old.has(i)).map((i) => PAD_BUTTONS[i]) };
}

// Steam Input puede mandar además la tecla de cada botón: la misma acción llegada por la otra vía enseguida no cuenta.
// Solo cuenta como hecha (`acts`) si ha hecho algo: una tecla que la página no usa no le quita la acción al mando.
function firstSource(last, action, source, at, acts = true) {
  const previous = last[action];
  if (previous && previous.source !== source && at - previous.at < 200) return false;
  if (acts) last[action] = { source, at };
  return true;
}

// Qué control toca al subir o bajar (`current` es -1 si el foco no está en ninguno).
function nextFocus(current, count, delta) {
  if (!count) return -1;
  if (current < 0) return delta > 0 ? 0 : count - 1;
  return (current + delta + count) % count;
}
// --- fin del mando ---

function t(key, values = {}) {
  const text = texts[lang][key] ?? key;
  return text.replace(/\{(\w+)\}/g, (all, name) => (name in values ? values[name] : all));
}

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(props)) {
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else if (name in node) node[name] = value;
    else node.setAttribute(name, value);
  }
  node.append(...children.filter((child) => child !== null && child !== undefined));
  return node;
}

const button = (label, onclick, props = {}) => el("button", { type: "button", textContent: label, onclick, ...props });
const clock = (seconds) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;
const errorText = (code) => (texts[lang][`e_${code}`] ? t(`e_${code}`) : t("e_otro"));

async function api(url, options) {
  let response;
  try {
    response = await fetch(url, options);
  } catch {
    throw Object.assign(new Error("red"), { code: "red" });
  }
  const data = await response.json();
  if (!response.ok) throw Object.assign(new Error(data.error), { code: data.codigo });
  return data;
}

const show = (...nodes) => main.replaceChildren(...nodes.filter(Boolean));   // replaceChildren escribiría «null»

function describe(decision, versions) {
  const name = versions.find((v) => v.id === decision.version)?.nombre ?? decision.version;
  return t(`d_${decision.decision}`, { nombre: name, segundo: decision.segundo?.toLocaleString(lang) });
}

function showList(data) {
  const card = (one) => {
    const node = button("", () => { location.hash = `#/${encodeURIComponent(one.id)}`; }, { className: "item" });
    node.append(el("b", { textContent: one.titulo }), el("span", { textContent: one.pregunta }));
    if (one.cambiada) node.append(el("br"), el("span", { className: "state", textContent: t("cambiada") }));
    else if (one.decision) node.append(el("br"), el("span", { className: "done", textContent: `✓ ${describe(one.decision, one.versiones)}` }));
    return node;
  };
  const pending = data.escuchas.filter((one) => one.estado === "pendiente");
  const decided = data.escuchas.filter((one) => one.estado === "decidida");
  const broken = data.escuchas.filter((one) => one.estado === "error");
  if (!data.escuchas.length) {
    main.replaceChildren(el("p", { textContent: t("vacio", { carpeta: data.carpeta }) }));
    return;
  }
  show(
    el("h1", { textContent: t("pendientes") }),
    pending.length ? el("div", { className: "list" }, ...pending.map(card)) : el("p", { textContent: t("nada_pendiente") }),
    decided.length ? el("h2", { textContent: t("decididas") }) : null,
    decided.length ? el("div", { className: "list" }, ...decided.map(card)) : null,
    broken.length ? el("h2", { textContent: t("con_error") }) : null,
    ...broken.map((one) => el("p", { className: "error", textContent: `${one.id}: ${errorText(one.codigo)}` })),
  );
}

function draftOf(one) {
  let draft = drafts.get(one.id);
  if (!draft) drafts.set(one.id, draft = { revision: one.revision, words: "", kind: null, version: null, second: "", changed: false, unheard: new Set() });
  if (draft.revision !== one.revision) {   // lo escrito era sobre otras versiones: antes de guardar hay que oír las nuevas
    draft.changed = Boolean(draft.kind || draft.words);
    draft.unheard = new Set(draft.changed ? one.versiones.map((v) => v.id) : []);
    draft.revision = one.revision;
  }
  return draft;
}

function makePlayer(one) {
  const state = { active: 0, revision: one.revision };
  let kept = null;   // el sitio en la otra versión, cuando esta dura menos
  const ended = el("p", { className: "note warn", role: "status", textContent: t("ya_acabada"), hidden: true });
  const forget = () => { kept = null; ended.hidden = true; };
  const warning = el("p", { className: "error", role: "alert" });
  const videos = one.versiones.map((version, index) => {
    const video = el("video", { preload: "auto", playsInline: true, className: index ? "off" : "",
      src: `/media?id=${encodeURIComponent(one.id)}&v=${encodeURIComponent(version.id)}` });
    video.volume = version.volumen;
    video.addEventListener("error", () => { warning.textContent = t("no_suena"); });
    video.addEventListener("playing", () => { drafts.get(one.id)?.unheard.delete(version.id); });
    return video;
  });
  const now = () => videos[state.active];
  const soundOnly = el("div", { className: "audio-only", textContent: t("solo_sonido"), hidden: one.versiones[0].video });
  const playButton = button(t("sonar"), () => state.toggle(), { className: "primary" });
  // Un mando no siempre basta para que el navegador deje sonar: se dice en vez de no hacer nada.
  // Al sonar solo se quita el aviso de que hacía falta tocar: el de un archivo roto sigue siendo verdad.
  const play = () => now().play().then(() => { if (warning.textContent === t("toca_primero")) warning.textContent = ""; }).catch((error) => {
    if (error.name === "NotAllowedError") warning.textContent = t("toca_primero");
  });
  const timeline = el("input", { type: "range", className: "timeline", min: 0, max: 0, step: 0.1, value: 0, "aria-label": t("linea") });
  const time = el("span", { textContent: "0:00 / 0:00" });
  const tabs = one.versiones.map((version, index) =>
    button(t("version", { n: index + 1, nombre: version.nombre }), () => state.show(index), { "aria-pressed": String(index === 0) }));
  const refresh = () => {
    const video = now();
    const length = Number.isFinite(video.duration) ? video.duration : 0;
    timeline.max = length;
    timeline.value = video.currentTime;
    time.textContent = `${clock(video.currentTime)} / ${clock(length)}`;
    playButton.textContent = t(video.paused ? "sonar" : "pausar");
  };
  for (const video of videos) {
    for (const name of ["timeupdate", "play", "pause", "loadedmetadata", "seeked"]) {
      video.addEventListener(name, () => { if (video === now()) refresh(); });
    }
    video.addEventListener("click", () => state.toggle());
  }
  const lengthOf = (video) => (Number.isFinite(video.duration) ? video.duration : Infinity);
  const seek = (seconds) => {
    const video = now();
    const end = Number.isFinite(video.duration) ? video.duration : seconds;
    forget();
    video.currentTime = Math.max(0, Math.min(seconds, end));
    refresh();
  };
  timeline.addEventListener("input", () => seek(Number(timeline.value)));
  state.toggle = () => { forget(); if (now().paused) play(); else now().pause(); };
  state.jump = (delta) => seek(now().currentTime + delta);
  state.show = (index) => {
    if (index === state.active || !videos[index]) return;
    const before = now();
    const plan = switchPlan(before.currentTime, !before.paused, kept, lengthOf(videos[index]));
    before.pause();
    state.active = index;
    videos.forEach((video, i) => video.classList.toggle("off", i !== index));
    tabs.forEach((tab, i) => tab.setAttribute("aria-pressed", String(i === index)));
    soundOnly.hidden = one.versiones[index].video;
    seek(plan.at);
    kept = plan.kept;
    ended.hidden = !kept;
    if (plan.play) play();
    refresh();
  };
  state.time = () => now().currentTime;
  state.stop = () => videos.forEach((video) => {   // sin soltar el archivo, el vídeo retiene su conexión y la lista tarda
    video.pause();
    video.removeAttribute("src");
    video.load();
  });
  const level = one.versiones.length < 2 ? null
    : el("p", { className: one.igualadas ? "note" : "note warn", textContent: t(one.igualadas ? "igualadas" : "sin_medida") });
  state.node = el("section", {},
    el("div", { className: "screen" }, soundOnly, ...videos),
    el("div", { className: "row" }, playButton, button(t("atras"), () => state.jump(-5)), button(t("inicio"), () => seek(0)), timeline, time),
    el("div", { className: "versions" }, ...tabs),
    ended,
    level,
    el("p", { className: "note", textContent: t("teclas") }),
    warning);
  return state;
}

function decisionPanel(one, saved) {
  const draft = draftOf(one);
  const form = el("div", { className: "form", hidden: true });
  const message = el("p", { className: "error", role: "alert" });
  const choices = new Map();   // "clase versión" → botón
  const ids = one.versiones.map((v) => v.id);
  const moment = () => (Math.floor(player.time() * 10) / 10).toString();
  const press = (opener) => choices.forEach((choice) => choice.setAttribute("aria-pressed", String(choice === opener)));
  const open = (kind, opener, restoring = false) => {
    press(opener);
    message.textContent = "";
    draft.kind = kind;
    const words = el("textarea", { id: "words", maxLength: 2000, value: draft.words, oninput: () => { draft.words = words.value; draft.restored = false; } });
    const second = el("input", { id: "second", type: "number", min: 0, step: 0.1 });
    const noted = el("p", { className: "note noted", role: "status" });
    const which = one.versiones.map((v, index) => button(`${index + 1}: ${v.nombre}`, () => { pick(index); byHand(); player.show(index); }));
    // Lo que se va a guardar, siempre a la vista: cambiar de versión arriba no lo mueve; lo mueven estos botones.
    const tell = () => {
      const index = ids.indexOf(draft.version);
      which.forEach((node, i) => node.setAttribute("aria-pressed", String(i === index)));
      noted.textContent = t("se_apunta", { n: index + 1, nombre: one.versiones[index].nombre,
        segundo: draft.second === "" ? "—" : Number(draft.second).toLocaleString(lang) });
    };
    const byHand = (hand = true) => { draft.restored = false; draft.hand = hand; };
    const pick = (index) => { draft.version = ids[index]; tell(); };
    const capture = () => {
      draft.second = moment();
      second.value = draft.second;
      pick(player.active);
    };
    second.addEventListener("input", () => { draft.second = second.value; byHand(second.value !== ""); tell(); });
    const save = button(t("guardar"), async () => {
      message.textContent = "";
      if (draft.unheard.size) {
        const missing = one.versiones.filter((v) => draft.unheard.has(v.id)).map((v) => v.nombre).join(", ");
        message.textContent = t("escucha_antes", { faltan: missing });
        return;
      }
      save.disabled = true;
      const body = { id: one.id, revision: one.revision, decision: kind, version: kind === "ninguna" ? null : draft.version,
        palabras: words.value, segundo: kind === "cambio" && second.value !== "" ? Number(second.value) : null };
      try {
        await api("/api/decidir", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
        drafts.delete(one.id);
        await route(true);
      } catch (error) {
        if (error.code === "cambiada") {   // se traen las versiones nuevas; lo escrito se queda en el borrador
          await route();
          return;
        }
        message.textContent = errorText(error.code);
        save.disabled = false;
      }
    }, { className: "primary" });
    const parts = [];
    if (kind === "cambio") {
      if (one.versiones.length > 1) parts.push(el("p", { textContent: t("de_version") }), el("div", { className: "pair" }, ...which));
      parts.push(el("label", { htmlFor: "second", textContent: t("segundo") }),
        el("div", { className: "row moment" }, second, button(t("este_momento"), () => { capture(); byHand(); })), noted);
    }
    parts.push(el("label", { htmlFor: "words", textContent: t(kind === "cambio" ? "palabras_cambio" : "palabras") }), words,
      el("div", { className: "row" }, save, button(t("cancelar"), () => {
        form.hidden = true;
        draft.kind = null;
        press(null);
        opener.focus();
      })), message);
    form.replaceChildren(...parts);
    form.hidden = false;
    if (kind === "cambio") {
      if (restoring && ids.includes(draft.version)) {
        second.value = draft.second;
        tell();
        player.show(ids.indexOf(draft.version));
      } else {
        capture();
        draft.hand = false;   // el momento que se apunta solo al abrir no es algo que haya puesto la persona
      }
    }
    if (restoring) return;
    words.focus({ preventScroll: true });
    form.scrollIntoView({ block: "nearest" });
  };
  const choice = (label, kind, version) => {
    const node = button(label, () => {
      if (kind !== "cambio") draft.version = version;
      open(kind, node);
    }, { "aria-pressed": "false" });
    choices.set(`${kind} ${version}`, node);
    return node;
  };
  const list = el("div", { className: "choices" },
    ...one.versiones.map((v, index) => choice(
      t(one.versiones.length > 1 ? "elegir" : "elegir_una", { n: index + 1, nombre: v.nombre }), "elegida", v.id)),
    choice(t("ninguna"), "ninguna", null),
    choice(t("cambio"), "cambio", null));
  // Con la pantalla ya puesta: vuelve el formulario que estaba abierto (otro idioma, versiones nuevas, ida a la lista).
  const restore = () => {
    const opener = draft.kind && choices.get(`${draft.kind} ${draft.kind === "elegida" ? draft.version : null}`);
    if (opener) open(draft.kind, opener, true);
  };

  const undoButton = () => {
    const failure = el("p", { className: "error", role: "alert" });
    const node = button(t("deshacer"), async (event) => {
      const byKeys = !event.detail;   // teclado o mando
      const here = location.hash;
      // Si mientras tanto se ha ido a la lista, se trae al día; si está en otra Escucha, no se le toca la pantalla.
      const reload = async (keep) => {
        if (location.hash === here) await route(keep, false);
        else if (!location.hash.startsWith("#/")) await route();
        return location.hash === here;
      };
      node.disabled = true;
      failure.textContent = "";
      const body = { id: one.id, revision: one.revision, numero: one.deshacible };
      try {
        await api("/api/deshacer", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      } catch (error) {
        if (["cambiada", "ya_no_es", "nada_que_deshacer"].includes(error.code)) {   // otra ventana o versiones nuevas: se enseña cómo está
          notice = { id: one.id, key: `e_${error.code}` };
          await reload(false);
          return;
        }
        failure.textContent = errorText(error.code);
        node.disabled = false;
        return;
      }
      drafts.set(one.id, draftAfterUndo(drafts.get(one.id), one.decision, one.revision));
      notice = { id: one.id, key: "deshecho" };
      if (!await reload(true)) return;
      // Nunca a otro botón que deshaga o guarde. Con ratón o dedo, a la página: la barra espaciadora vuelve a hacer sonar.
      const marked = byKeys ? main.querySelector('.choices [aria-pressed="true"]') : null;
      (marked ?? main).focus({ preventScroll: true });
    }, { className: "undo" });
    return el("div", {}, node, failure);
  };
  const told = notice?.id === one.id ? el("p", { className: "warn told", role: "status", textContent: t(notice.key) }) : null;
  if (told) notice = null;

  const words = (decision) => (decision.palabras ? el("p", { className: "quote", textContent: `«${decision.palabras}»` }) : null);
  let current = null;
  if (one.cambiada) current = el("p", { className: "warn", textContent: t("cambiada") });
  else if (one.decision) {
    current = el("div", { className: "saved", role: "status" },
      el("p", {}, el("b", { textContent: `✓ ${saved ? t("guardado") : t("tu_decision")}` })),
      el("p", { textContent: describe(one.decision, one.versiones) }), words(one.decision),
      one.deshacible === null ? null : undoButton(),
      el("p", { className: "note", textContent: t("corregir") }));
  }
  const history = one.historial.length < 2 && one.historial.every((d) => d.quien === "persona") ? null : el("div", {},
    el("h2", { textContent: t("historial") }),
    el("ul", { className: "history" }, ...one.historial.map((d) => el("li", {},
      el("span", { textContent: `${new Date(d.fecha).toLocaleString(lang)} · ${
        d.decision === "deshecha" && d.quien === "agente" ? t("d_deshecha_agente") : describe(d, one.versiones)}` }),
      d.quien === "agente" && d.decision !== "deshecha" ? el("div", { textContent: t("agente") }) : null, words(d)))));
  const changed = draft.changed ? el("p", { className: "error changed", role: "alert", textContent: t("e_cambiada") }) : null;
  const node = el("aside", { className: "panel" }, changed, told, current, el("h2", { textContent: t("decide") }), list, form, history);
  return { node, restore };
}

function drop() {
  if (player) player.stop();
  player = null;
}

function showOne(one, keep, saved) {
  if (one.estado === "error") {
    drop();
    main.replaceChildren(el("p", { className: "error", textContent: errorText(one.codigo) }));
    return;
  }
  const head = [el("h1", { textContent: one.titulo }), el("p", { className: "question", textContent: one.pregunta })];
  // Tras guardar o deshacer no se recarga el vídeo: se queda donde estaba.
  if (keep && player && player.id === one.id && player.revision === one.revision) {
    const panel = decisionPanel(one, saved);
    main.querySelector("aside").replaceWith(panel.node);
    panel.restore();   // tras deshacer, el formulario vuelve; tras guardar no hay borrador
    panel.node.scrollIntoView({ block: "nearest" });
    return;
  }
  drop();
  player = makePlayer(one);
  player.id = one.id;
  const panel = decisionPanel(one, false);
  main.replaceChildren(...head, el("div", { className: "listen" }, player.node, panel.node));
  panel.restore();
}

// `keep`: el vídeo se queda como está; `saved`: lo que se enseña se acaba de guardar (tras deshacer, no).
async function route(keep = false, saved = keep) {
  const id = location.hash.startsWith("#/") ? decodeURIComponent(location.hash.slice(2)) : "";
  if (!keep) drop();
  document.documentElement.lang = lang;
  langButton.textContent = t("idioma");
  backButton.textContent = t("volver");
  backButton.hidden = !id;
  try {
    if (id) showOne(await api(`/api/escucha?id=${encodeURIComponent(id)}`), keep, saved);
    else showList(await api("/api/escuchas"));
  } catch (error) {
    main.replaceChildren(el("p", { className: "error", textContent: errorText(error.code) }));
  }
  if (!keep) main.focus({ preventScroll: true });
}

backButton.addEventListener("click", () => { location.hash = ""; });
langButton.addEventListener("click", () => {
  lang = lang === "es" ? "en" : "es";
  localStorage.setItem("gvmusic-lang", lang);
  route();
});
window.addEventListener("hashchange", () => route());
// Tras pulsar un botón con el ratón o el dedo, el foco no se queda en él: la barra espaciadora sigue parando la música.
// Con teclado (`detail` 0) se queda donde está.
main.addEventListener("click", (event) => {
  if (event.detail && player && document.activeElement?.tagName === "BUTTON") main.focus({ preventScroll: true });
});
const lastAction = {};
// Antes que nadie: una tecla mantenida no repite lo de un botón, y si el mando ya ha hecho esto hace un instante, la tecla que
// lo repite se descarta.
window.addEventListener("keydown", (event) => {
  const drop = () => { event.preventDefault(); event.stopImmediatePropagation(); };
  if (event.repeat && (event.key === "Enter" || event.key === " ") && !writing(event.target)) return drop();
  const stands = keyStands(event.key, event.target, Boolean(player));
  if (!stands || !padState?.seen.length) return;
  if (event.repeat) {   // Steam mantiene la tecla mientras el botón siga pulsado
    if (padState.held.some((i) => PAD_BUTTONS[i] === stands.action)) drop();
    return;
  }
  if (!firstSource(lastAction, stands.action, "tecla", performance.now(), stands.acts)) return drop();
  // Arriba y abajo mueven el foco con el mando: la copia en tecla no debe cambiar además el segundo escrito.
  if (event.target.type === "number" && (event.key === "ArrowUp" || event.key === "ArrowDown")) event.preventDefault();
}, true);

const padHint = document.getElementById("pad");
let padState = null;

function moveFocus(delta) {
  const controls = [...document.querySelectorAll("header button, main button, main input, main textarea")]
    .filter((node) => !node.disabled && node.getClientRects().length);
  const next = controls[nextFocus(controls.indexOf(document.activeElement), controls.length, delta)];
  if (!next) return;
  next.focus({ preventScroll: true });
  next.scrollIntoView({ block: "nearest" });
}

const padActions = {
  pulsar: () => { if (document.activeElement?.tagName === "BUTTON") document.activeElement.click(); },
  volver: () => { if (location.hash.startsWith("#/")) location.hash = ""; },
  sonar: () => player?.toggle(),
  version1: () => player?.show(0),
  version2: () => player?.show(1),
  atras: () => player?.jump(-5),
  adelante: () => player?.jump(5),
  anterior: () => moveFocus(-1),
  siguiente: () => moveFocus(1),
};

function pollPads() {
  const pads = navigator.getGamepads();
  const connected = padsOf(pads).length > 0;
  padHint.hidden = !connected || !texts;
  if (!padHint.hidden) padHint.textContent = t("mando");
  const step = padStep(padState, pads, location.hash, document.visibilityState === "visible" && document.hasFocus());
  padState = step.state;
  for (const action of step.actions) {
    if (!firstSource(lastAction, action, "mando", performance.now())) continue;
    document.body.classList.add("pad");   // el foco se ve aunque antes se usara el ratón
    padActions[action]();
  }
}

if (navigator.getGamepads) setInterval(pollPads, 50);
document.addEventListener("pointerdown", () => document.body.classList.remove("pad"));

document.addEventListener("keydown", (event) => {
  if (!player || event.ctrlKey || event.altKey || event.metaKey) return;
  const tag = event.target.tagName;
  if (tag === "TEXTAREA" || (tag === "INPUT" && event.target.type !== "range")) return;
  if (event.key === "1" || event.key === "2") player.show(Number(event.key) - 1);
  else if (event.key === " " && tag !== "BUTTON") player.toggle();
  else if (event.key === "ArrowLeft") player.jump(-5);
  else if (event.key === "ArrowRight") player.jump(5);
  else return;
  event.preventDefault();
});

fetch("/textos.json").then((response) => response.json()).then((data) => { texts = data; route(); });
