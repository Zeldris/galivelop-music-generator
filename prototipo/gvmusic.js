"use strict";
// Todo texto que venga de un archivo o de la persona se pone con textContent: nunca como HTML.

const main = document.getElementById("main");
const backButton = document.getElementById("back");
const langButton = document.getElementById("lang");
let texts = null;
let lang = localStorage.getItem("gvmusic-lang") === "en" ? "en" : "es";
let player = null;   // { videos, active, toggle, jump, show }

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

function makePlayer(one) {
  const state = { active: 0 };
  const warning = el("p", { className: "error", role: "alert" });
  const videos = one.versiones.map((version, index) => {
    const video = el("video", { preload: "auto", playsInline: true, className: index ? "off" : "",
      src: `/media?id=${encodeURIComponent(one.id)}&v=${encodeURIComponent(version.id)}` });
    video.volume = version.volumen;
    video.addEventListener("error", () => { warning.textContent = t("no_suena"); });
    return video;
  });
  const now = () => videos[state.active];
  const soundOnly = el("div", { className: "audio-only", textContent: t("solo_sonido"), hidden: one.versiones[0].video });
  const playButton = button(t("sonar"), () => state.toggle(), { className: "primary" });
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
  const seek = (seconds) => {
    const video = now();
    const end = Number.isFinite(video.duration) ? video.duration : seconds;
    video.currentTime = Math.max(0, Math.min(seconds, end));
    refresh();
  };
  timeline.addEventListener("input", () => seek(Number(timeline.value)));
  state.toggle = () => { if (now().paused) now().play().catch(() => {}); else now().pause(); };
  state.jump = (delta) => seek(now().currentTime + delta);
  state.show = (index) => {
    if (index === state.active || !videos[index]) return;
    const before = now();
    const playing = !before.paused;
    const at = before.currentTime;
    before.pause();
    state.active = index;
    videos.forEach((video, i) => video.classList.toggle("off", i !== index));
    tabs.forEach((tab, i) => tab.setAttribute("aria-pressed", String(i === index)));
    soundOnly.hidden = one.versiones[index].video;
    seek(at);
    if (playing) now().play().catch(() => {});
    refresh();
  };
  state.time = () => now().currentTime;
  state.stop = () => videos.forEach((video) => video.pause());
  const level = one.versiones.length < 2 ? null
    : el("p", { className: one.igualadas ? "note" : "note warn", textContent: t(one.igualadas ? "igualadas" : "sin_medida") });
  state.node = el("section", {},
    el("div", { className: "screen" }, soundOnly, ...videos),
    el("div", { className: "row" }, playButton, button(t("atras"), () => state.jump(-5)), button(t("inicio"), () => seek(0)), timeline, time),
    el("div", { className: "versions" }, ...tabs),
    level,
    el("p", { className: "note", textContent: t("teclas") }),
    warning);
  return state;
}

function decisionPanel(one, saved) {
  const form = el("div", { className: "form", hidden: true });
  const message = el("p", { className: "error", role: "alert" });
  const choices = [];
  const open = (kind, version, opener) => {
    choices.forEach((choice) => choice.setAttribute("aria-pressed", String(choice === opener)));
    message.textContent = "";
    const words = el("textarea", { id: "words", maxLength: 2000 });
    const second = el("input", { id: "second", type: "number", min: 0, step: 0.1 });
    const which = one.versiones.map((v, index) => button(`${index + 1}: ${v.nombre}`, () => pick(index), {}));
    let chosen = version;
    const pick = (index) => {
      chosen = one.versiones[index].id;
      which.forEach((node, i) => node.setAttribute("aria-pressed", String(i === index)));
      player.show(index);
    };
    const save = button(t("guardar"), async () => {
      save.disabled = true;
      message.textContent = "";
      const body = { id: one.id, revision: one.revision, decision: kind, version: chosen, palabras: words.value,
        segundo: kind === "cambio" && second.value !== "" ? Number(second.value) : null };
      try {
        await api("/api/decidir", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
        await route(true);
      } catch (error) {
        message.textContent = errorText(error.code);
        save.disabled = false;
      }
    }, { className: "primary" });
    const parts = [];
    if (kind === "cambio") {
      if (one.versiones.length > 1) parts.push(el("p", { textContent: t("de_version") }), el("div", { className: "pair" }, ...which));
      second.value = (Math.floor(player.time() * 10) / 10).toString();
      parts.push(el("label", { htmlFor: "second", textContent: t("segundo") }),
        el("div", { className: "row moment" }, second, button(t("este_momento"), () => { second.value = (Math.floor(player.time() * 10) / 10).toString(); })));
    }
    parts.push(el("label", { htmlFor: "words", textContent: t(kind === "cambio" ? "palabras_cambio" : "palabras") }), words,
      el("div", { className: "row" }, save, button(t("cancelar"), () => {
        form.hidden = true;
        choices.forEach((choice) => choice.setAttribute("aria-pressed", "false"));
        opener.focus();
      })), message);
    form.replaceChildren(...parts);
    form.hidden = false;
    if (kind === "cambio" && one.versiones.length > 1) pick(player.active);
    words.focus({ preventScroll: true });
    form.scrollIntoView({ block: "nearest" });
  };
  const choice = (label, kind, version) => {
    const node = button(label, () => open(kind, typeof version === "function" ? version() : version, node), { "aria-pressed": "false" });
    choices.push(node);
    return node;
  };
  const list = el("div", { className: "choices" },
    ...one.versiones.map((v, index) => choice(
      t(one.versiones.length > 1 ? "elegir" : "elegir_una", { n: index + 1, nombre: v.nombre }), "elegida", v.id)),
    choice(t("ninguna"), "ninguna", null),
    choice(t("cambio"), "cambio", () => one.versiones[player.active].id));

  const words = (decision) => (decision.palabras ? el("p", { className: "quote", textContent: `«${decision.palabras}»` }) : null);
  let current = null;
  if (one.cambiada) current = el("p", { className: "warn", textContent: t("cambiada") });
  else if (one.decision) {
    current = el("div", { className: "saved", role: "status" },
      el("p", {}, el("b", { textContent: `✓ ${saved ? t("guardado") : t("tu_decision")}` })),
      el("p", { textContent: describe(one.decision, one.versiones) }), words(one.decision),
      el("p", { className: "note", textContent: t("corregir") }));
  }
  const history = one.historial.length < 2 && one.historial.every((d) => d.quien === "persona") ? null : el("div", {},
    el("h2", { textContent: t("historial") }),
    el("ul", { className: "history" }, ...one.historial.map((d) => el("li", {},
      el("span", { textContent: `${new Date(d.fecha).toLocaleString(lang)} · ${describe(d, one.versiones)}` }),
      d.quien === "agente" ? el("div", { textContent: t("agente") }) : null, words(d)))));
  return el("aside", { className: "panel" }, current, el("h2", { textContent: t("decide") }), list, form, history);
}

function showOne(one, saved) {
  if (one.estado === "error") {
    main.replaceChildren(el("p", { className: "error", textContent: errorText(one.codigo) }));
    return;
  }
  const head = [el("h1", { textContent: one.titulo }), el("p", { className: "question", textContent: one.pregunta })];
  if (saved && player && player.id === one.id) {   // tras guardar no se recarga el vídeo: se queda donde estaba
    main.querySelector("aside").replaceWith(decisionPanel(one, true));
    main.querySelector("aside").scrollIntoView({ block: "nearest" });
    return;
  }
  player = makePlayer(one);
  player.id = one.id;
  main.replaceChildren(...head, el("div", { className: "listen" }, player.node, decisionPanel(one, false)));
}

async function route(saved = false) {
  const id = location.hash.startsWith("#/") ? decodeURIComponent(location.hash.slice(2)) : "";
  if (!saved && player) { player.stop(); player = null; }
  document.documentElement.lang = lang;
  langButton.textContent = t("idioma");
  backButton.textContent = t("volver");
  backButton.hidden = !id;
  try {
    if (id) showOne(await api(`/api/escucha?id=${encodeURIComponent(id)}`), saved);
    else showList(await api("/api/escuchas"));
  } catch (error) {
    main.replaceChildren(el("p", { className: "error", textContent: errorText(error.code) }));
  }
  if (!saved) main.focus({ preventScroll: true });
}

backButton.addEventListener("click", () => { location.hash = ""; });
langButton.addEventListener("click", () => {
  lang = lang === "es" ? "en" : "es";
  localStorage.setItem("gvmusic-lang", lang);
  route();
});
window.addEventListener("hashchange", () => route());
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
