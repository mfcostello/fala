/* The tutor's screens. Playbook rules: UI-02, UI-03, UI-09, UI-12, UI-13, UI-14, UI-04, UI-06, UI-07, UI-08, L-04, L-05, T-03, T-05, T-06, M-03
   Home + tabs (UI-02), hold to talk (UI-03), corrections under your message (UI-04),
   pt-PT with Spanish hints while A0-A2 (UI-06), her text hidden until tapped (UI-07),
   progress (UI-08), and the daily session: drills -> scene -> summary (L-05). */
"use strict";

const $ = (sel, el = document) => el.querySelector(sel);
const view = () => $("#view");
const state = { home: null, spanish: true, sessionId: null };

// ------------------------------------------------------------------ helpers
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const es = (s) => (s ? `<small class="es">${esc(s)}</small>` : "");
const h = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };

// Line icons drawn for FALA! (UI-09: no emojis anywhere in the page).
const ICONS = {
  mic: '<rect x="9" y="2.5" width="6" height="11.5" rx="3"/><path d="M5 10.5a7 7 0 0 0 14 0M12 17.5V21M8.5 21h7"/>',
  play: '<path class="solid" d="M7.5 4.6v14.8a1 1 0 0 0 1.5.86l11.6-7.4a1 1 0 0 0 0-1.72L9 3.74a1 1 0 0 0-1.5.86z"/>',
  sound: '<path class="solid" d="M11 5 6.5 9H3.5v6h3l4.5 4z"/><path d="M15.5 8.8a4.5 4.5 0 0 1 0 6.4M18.4 6a8.5 8.5 0 0 1 0 12"/>',
  slow: '<path d="M3.5 18a8.5 8.5 0 1 1 17 0"/><path d="M12 18 7.4 13.6"/><circle class="solid" cx="12" cy="18" r="1.6"/>',
  flame: '<path class="solid" d="M12 22c4.1 0 7-2.9 7-7 0-3.4-2.1-5.6-3.8-7.8-.4 1.9-1.3 3.1-2.5 3.6C12.9 7.4 11.4 4.4 8.7 2c.3 3.2-1.4 5.3-2.7 7.2C4.9 10.8 5 12.9 5 15c0 4.1 2.9 7 7 7z"/>',
  chat: '<path d="M20.5 11.5a8.5 8.5 0 0 1-12.4 7.6L3.5 20.5l1.4-4.4a8.5 8.5 0 1 1 15.6-4.6z"/>',
  listen: '<path d="M3.5 17v-5a8.5 8.5 0 0 1 17 0v5"/><path d="M20.5 18.5a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3zM3.5 18.5a2 2 0 0 0 2 2h1a2 2 0 0 0 2-2v-3a2 2 0 0 0-2-2h-3z"/>',
  repeat: '<path d="M17 2.5 20.5 6 17 9.5"/><path d="M3.5 11.5V10a4 4 0 0 1 4-4h13"/><path d="M7 21.5 3.5 18 7 14.5"/><path d="M20.5 12.5V14a4 4 0 0 1-4 4h-13"/>',
  chart: '<path d="M3.5 3.5v17h17"/><path d="m7.5 15 4-4.5 3 3 5.5-6.5"/>',
  lock: '<rect x="5" y="11" width="14" height="10" rx="2.5"/><path d="M8 11V7.5a4 4 0 0 1 8 0V11"/>',
  check: '<path d="M20 6.5 9.5 17 4 11.5"/>',
  cross: '<path d="M18 6 6 18M6 6l12 12"/>',
  tip: '<path d="M9.5 18h5M10.5 21.5h3"/><path d="M12 2.5a6.5 6.5 0 0 0-3.8 11.8c.5.4.8 1.1.8 1.7v.5h6V16c0-.6.3-1.3.8-1.7A6.5 6.5 0 0 0 12 2.5z"/>',
  warn: '<path d="M10.3 3.9 2.4 18a2 2 0 0 0 1.7 3h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9.5v4.5M12 17.4v.1"/>',
  fix: '<path d="M16.5 3.5a2.5 2.5 0 0 1 3.5 3.5L7.5 19.5 3 21l1.5-4.5z"/>',
  question: '<circle cx="12" cy="12" r="9.5"/><path d="M9.3 9.2a2.8 2.8 0 0 1 5.4 1c0 1.9-2.7 2.6-2.7 2.6M12 16.8v.1"/>',
  clock: '<circle cx="12" cy="12" r="9.5"/><path d="M12 7v5l3.2 2"/>',
  home: '<path d="M3.5 11 12 3.5l8.5 7.5"/><path d="M5.5 9.5v11h13v-11"/><path d="M10 20.5v-6h4v6"/>',
  flower: '<g class="solid"><ellipse cx="12" cy="6.2" rx="2.9" ry="4"/><ellipse cx="12" cy="17.8" rx="2.9" ry="4"/><ellipse cx="6.2" cy="12" rx="4" ry="2.9"/><ellipse cx="17.8" cy="12" rx="4" ry="2.9"/></g><circle cx="12" cy="12" r="2.2" fill="var(--champ)" stroke="none"/>',
};
const ic = (name, cls = "") => `<svg class="ic ic-${name} ${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[name]}</svg>`;
const lang = `<span class="lang">ES</span>`;
const dots = () => `<span class="dots" aria-label="a carregar"><i></i><i></i><i></i></span>`;
// the "them" bubble shown while the tutor works (about 4 s per reply)
const thinking = (label, who = "") => `<div class="msg them pending">${who ? `<div class="who">${esc(who)}</div>` : ""}
  <div class="bubble">${dots()} <span class="small muted">${esc(label)}</span></div></div>`;
// Tab icons, shown when the tabs become a bottom bar on a phone-sized window.
const TAB_ICONS = { inicio: "home", falar: "chat", ouvir: "listen", rever: "repeat", progresso: "chart" };
document.querySelectorAll(".tabs a").forEach((a) => a.insertAdjacentHTML("afterbegin", ic(TAB_ICONS[a.dataset.tab], "tab-ic")));

async function api(path, body) {
  const opts = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const r = await fetch(path, opts);
  const data = await r.json().catch(() => ({ error: `Erro ${r.status}` }));
  if (!r.ok) throw new Error(data.error || `Erro ${r.status}`);
  return data;
}

function toast(msg, ms = 3500) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => t.classList.remove("show"), ms);
}

// iPhone/Safari only plays audio that started from a touch: the first touch anywhere unlocks the
// player with a silent clip, so the tutor's later replies can play on their own (UI-14).
const SILENT_WAV = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEARKwAAIhYAQACABAAZGF0YQAAAAA=";
document.addEventListener("pointerdown", () => {
  if (Player.el.src) return;
  Player.el.src = SILENT_WAV;
  Player.el.play().catch(() => {});
}, { once: true, capture: true });

const Player = {
  el: new Audio(),
  play(url) {
    return new Promise((done) => {
      const a = this.el;
      a.pause();
      a.onended = a.onerror = () => done();
      a.src = url;
      a.play().catch(() => done());
    });
  },
  stop() { this.el.pause(); },
};

// ------------------------------------------------------------------ the mic: hold to talk (UI-03)
// Records 16 kHz mono 16-bit PCM, the same input Whisper gets in the terminal.
const Mic = {
  ctx: null, stream: null, src: null, node: null, sink: null, meter: null, chunks: [], starting: null,
  async start() {
    // iPhone (Safari and Chrome are both WebKit there): an AudioContext made *before* the mic opens
    // records silence, so the mic opens first and the context is made (or remade) after it (UI-14).
    let resumed = this.ctx ? this.ctx.resume() : null;   // inside the touch itself, while we still can
    if (!this.stream || this.stream.getAudioTracks().every((t) => t.readyState === "ended")) {
      this.stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true } });
      if (this.ctx) { this.ctx.close().catch(() => {}); this.ctx = null; this.worklet = false; }
    }
    if (!this.ctx) { this.ctx = new AudioContext(); resumed = this.ctx.resume(); }
    if (!this.worklet) {
      const code = "class R extends AudioWorkletProcessor{process(i){const c=i[0]&&i[0][0];if(c)this.port.postMessage(c.slice(0));return true}}registerProcessor('rec',R)";
      await this.ctx.audioWorklet.addModule(URL.createObjectURL(new Blob([code], { type: "application/javascript" })));
      this.worklet = true;
    }
    await resumed;
    if (this.ctx.state !== "running") await this.ctx.resume();   // iPhone can leave it "interrupted"
    this.chunks = [];
    this.src = this.ctx.createMediaStreamSource(this.stream);
    this.node = new AudioWorkletNode(this.ctx, "rec");
    this.node.port.onmessage = (e) => this.chunks.push(e.data);
    this.sink = this.ctx.createGain();
    this.sink.gain.value = 0;
    this.src.connect(this.node).connect(this.sink).connect(this.ctx.destination);
    this.meter = this.ctx.createAnalyser();
    this.meter.fftSize = 512;
    this.src.connect(this.meter);
  },
  // 0..1, how loud the mic is right now: drives the ring around the mic button
  level() {
    if (!this.meter) return 0;
    const buf = new Float32Array(this.meter.fftSize);
    this.meter.getFloatTimeDomainData(buf);
    let sum = 0;
    for (const v of buf) sum += v * v;
    return Math.min(1, Math.sqrt(sum / buf.length) * 6);
  },
  stop() {
    if (!this.node) return new Int16Array(0);
    this.src.disconnect(); this.node.disconnect(); this.sink.disconnect();
    if (this.meter) { this.meter.disconnect(); this.meter = null; }
    this.node.port.onmessage = null; this.node = null;
    const n = this.chunks.reduce((a, c) => a + c.length, 0);
    const all = new Float32Array(n);
    let o = 0;
    for (const c of this.chunks) { all.set(c, o); o += c.length; }
    const ratio = this.ctx.sampleRate / 16000;
    const out = new Int16Array(Math.floor(n / ratio));
    for (let i = 0; i < out.length; i++) {
      const s = Math.floor(i * ratio), e = Math.min(n, Math.floor((i + 1) * ratio));
      let sum = 0;
      for (let j = s; j < e; j++) sum += all[j];
      out[i] = Math.max(-1, Math.min(1, sum / Math.max(1, e - s))) * 32767;
    }
    return out;
  },
  release() {
    if (this.stream) { this.stream.getTracks().forEach((t) => t.stop()); this.stream = null; }
  },
};

/* Wires a mic button (and the space bar) for hold-to-talk. onText(text, pending) gets the transcript.
   hooks.state(s) hears "rec" | "transcribing" | "idle"; hooks.pending() may put a placeholder on
   screen the moment you let go, so you see your turn straight away (it gets the text, or .cancel()).
   Returns {setBusy(bool)} so the screen can lock it while the tutor answers. */
function holdToTalk(button, onText, hooks = {}) {
  let recording = false, busy = false, startedAt = 0, raf = 0;
  const state = (s) => hooks.state && hooks.state(s);
  const meter = () => {
    button.style.setProperty("--lvl", Mic.level().toFixed(3));
    raf = requestAnimationFrame(meter);
  };
  const stopMeter = () => { cancelAnimationFrame(raf); button.style.setProperty("--lvl", 0); };
  const begin = async () => {
    if (busy || recording) return;
    recording = true; startedAt = Date.now();
    Player.stop();
    button.classList.add("rec");
    state("rec");
    try { Mic.starting = Mic.start(); await Mic.starting; if (recording) meter(); }
    catch (e) {
      recording = false; button.classList.remove("rec"); state("idle");
      toast("Não consigo usar o microfone. Permite o acesso no browser. / Permite el micrófono en el navegador.", 6000);
    }
  };
  const end = async () => {
    if (!recording) return;
    recording = false;
    button.classList.remove("rec");
    stopMeter();
    try { await Mic.starting; } catch { return; }
    const pcm = Mic.stop();
    if (Date.now() - startedAt < 400) { state("idle"); toast("Mantém o botão carregado enquanto falas. / Mantén pulsado mientras hablas."); return; }
    set(true);
    state("transcribing");
    const pending = hooks.pending ? hooks.pending() : null;
    try {
      const r = await fetch("/api/transcribe", { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: pcm.buffer });
      const { text, error } = await r.json();
      if (error) throw new Error(error);
      state("idle");
      if (!text) { pending?.cancel(); toast("Não ouvi nada. Tenta outra vez. / No te he oído."); set(false); return; }
      set(false);
      await onText(text, pending);
    } catch (e) { pending?.cancel(); state("idle"); toast(e.message); set(false); }
  };
  const set = (b) => { busy = b; button.disabled = b; };
  button.addEventListener("pointerdown", (e) => { e.preventDefault(); begin(); });
  button.addEventListener("pointerup", end);
  button.addEventListener("pointerleave", end);
  button.addEventListener("pointercancel", end);
  button.addEventListener("contextmenu", (e) => e.preventDefault());   // iPhone long-press menu
  const isTyping = () => ["INPUT", "TEXTAREA"].includes(document.activeElement?.tagName);
  const down = (e) => { if (e.code === "Space" && !e.repeat && !isTyping() && button.isConnected) { e.preventDefault(); begin(); } };
  const up = (e) => { if (e.code === "Space" && !isTyping()) { e.preventDefault(); end(); } };
  document.addEventListener("keydown", down);
  document.addEventListener("keyup", up);
  cleanups.push(() => { stopMeter(); document.removeEventListener("keydown", down); document.removeEventListener("keyup", up); });
  return { setBusy: set };
}

function talkbar(placeholder, onText, hooks = {}) {
  const bar = h(`
    <div class="talkbar"><div class="inner">
      <button class="mic" title="Mantém carregado para falar (ou a barra de espaço)">${ic("mic")}</button>
      <input type="text" placeholder="${esc(placeholder)}" autocomplete="off">
      <button class="btn send">Enviar</button>
    </div>
    <div class="hint">Mantém o microfone ou a <b>barra de espaço</b> carregada enquanto falas · ou escreve
      ${es("Mantén pulsado el micrófono o la barra espaciadora mientras hablas · o escribe")}</div></div>`);
  const input = $("input", bar), send = $(".send", bar), mic = $(".mic", bar);
  const say = { rec: "A ouvir… solta para enviar", transcribing: "A transcrever…", idle: placeholder };
  const ctl = holdToTalk(mic, (t, pending) => onText(t, "voice", pending), {
    pending: hooks.pending,
    state: (s) => { input.placeholder = say[s]; bar.classList.toggle("listening", s === "rec"); },
  });
  const submit = async () => {
    const text = input.value.trim();
    if (!text) return;
    input.value = "";
    await onText(text, "text");
  };
  send.onclick = submit;
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") submit(); });
  return {
    el: bar, input,
    busy(b) { ctl.setBusy(b); send.disabled = b; input.disabled = b; if (!b) input.blur(); },
  };
}

// ------------------------------------------------------------------ routing
let cleanups = [];
function cleanup() {
  cleanups.forEach((f) => f());
  cleanups = [];
  Player.stop();
  Mic.release();
  $("#toast").classList.remove("show");
  document.body.classList.remove("focus");
  document.querySelectorAll(".talkbar").forEach((e) => e.remove());
}

const routes = {
  "": homeView, falar: falarView, ouvir: ouvirView, rever: reverView, progresso: progressView,
  conversa: (arg) => talkView(arg), cena: (arg) => listenView(arg), hoje: dailyView,
};

async function route() {
  cleanup();
  const [, name = "", arg] = location.hash.replace(/^#\/?/, "/").split("/");
  document.querySelectorAll(".tabs a").forEach((a) => a.classList.toggle("on",
    a.dataset.tab === ({ "": "inicio", conversa: "falar", cena: "ouvir", hoje: "inicio" }[name] ?? name)));
  view().innerHTML = "";
  try { await (routes[name] || homeView)(arg && decodeURIComponent(arg)); }
  catch (e) { view().append(h(`<div class="card"><h2>Ups…</h2><p>${esc(e.message)}</p></div>`)); }
}

async function refreshHome() {
  state.home = await api("/api/home");
  state.spanish = state.home.spanish;
  document.body.classList.toggle("no-es", !state.spanish);
  $("#streak").innerHTML = `${ic("flame")} ${state.home.streak}`;
  $("#level").textContent = state.home.level;
  return state.home;
}

// ------------------------------------------------------------------ mobile mode (UI-14)
// Only the Mac's own page gets the pairing codes; on the phone /api/mobile says {active: false}.
async function setupMobile() {
  const m = await api("/api/mobile").catch(() => ({ active: false }));
  $("#movil").hidden = !m.active;
}

$("#movil").onclick = async () => {
  const m = h(`<div class="modal"><div class="card phone-card"><h2>FALA! no iPhone ${es("FALA! en el iPhone")}</h2>
      <div class="phone-steps"></div><button class="btn ghost close">Fechar</button></div></div>`);
  const fill = async () => {
    const i = await api("/api/mobile");
    $(".phone-steps", m).innerHTML = `
      <section><h3>Só da primeira vez: o certificado ${es("Solo la primera vez: el certificado")}</h3>
        <div class="qr">${i.qr_ca}</div>
        <ol class="small">
          <li>Lê este código com a câmara do iPhone e toca em <b>Permitir</b>. ${es("Escanéalo con la cámara y toca Permitir.")}</li>
          <li>Ajustes → <b>Perfil descarregado</b> → Instalar. ${es("Ajustes → Perfil descargado → Instalar.")}</li>
          <li>Ajustes → Geral → Informações → <b>Definições de confiança de certificados</b> → ativa «FALA local CA».
            ${es("Ajustes → General → Información → Ajustes de confianza de certificados → activa «FALA local CA».")}</li>
        </ol></section>
      <section><h3>Entrar ${es("Entrar")}</h3>
        <div class="qr">${i.qr_pair}</div>
        <p class="small">Lê com a câmara. Ou abre <b>${esc(i.url)}</b> e escreve:
          ${es("Escanéalo, o abre la dirección y escribe:")}</p>
        <p class="digits">${esc(i.digits)}</p>
        <p class="small muted">Cada código serve uma vez. ${i.paired ? `Telemóveis ligados: ${i.paired}.` : ""}
          ${es("Cada código sirve una vez.")}</p></section>`;
  };
  await fill();
  const poll = setInterval(() => (m.isConnected ? fill().catch(() => {}) : clearInterval(poll)), 4000);
  m.onclick = (e) => { if (e.target === m || e.target.classList.contains("close")) { clearInterval(poll); m.remove(); } };
  document.body.append(m);
};

$("#level").onclick = async () => {
  const home = state.home || (await refreshHome());
  const m = h(`<div class="modal"><div class="card">
      <h2>O teu nível ${es("Tu nivel")}</h2>
      <p class="muted small">Muda o tamanho e a velocidade das frases. As dicas em espanhol desaparecem a partir de B1.
        ${es("Cambia el largo y la velocidad de las frases. Las ayudas en español desaparecen desde B1.")}</p>
      <div class="levels">${home.levels.map((l) => `<button class="btn ${l === home.level ? "on" : ""}" data-l="${l}">${l}</button>`).join("")}</div>
      <button class="btn ghost close">Fechar</button></div></div>`);
  m.onclick = async (e) => {
    if (e.target === m || e.target.classList.contains("close")) return m.remove();
    const l = e.target.dataset?.l;
    if (l) { await api("/api/level", { level: l }); m.remove(); await refreshHome(); route(); toast(`Nível ${l}`); }
  };
  document.body.append(m);
};

// ------------------------------------------------------------------ home (UI-02)
// Home is about today: a ring filling towards the daily minutes (L-05), the session's steps
// ticking off, and one button. The tabs already lead everywhere else.
function greeting() {
  const hr = new Date().getHours();
  return hr >= 5 && hr < 13 ? ["Bom dia!", "¡Buenos días!"] : hr >= 13 && hr < 20 ? ["Boa tarde!", "¡Buenas tardes!"] : ["Boa noite!", "¡Buenas noches!"];
}

function ring(value, goal) {
  const r = 52, c = 2 * Math.PI * r, done = Math.min(1, value / goal);
  return `<div class="ring ${done >= 1 ? "full" : ""}" role="img" aria-label="${value} de ${goal} minutos hoje">
    <svg viewBox="0 0 120 120"><circle class="track" cx="60" cy="60" r="${r}"/>
      <circle class="fill" cx="60" cy="60" r="${r}" stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${(c * (1 - done)).toFixed(1)}"/></svg>
    <div class="ring-text">${done >= 1 ? ic("check") : `<b>${value}</b>`}<span>${done >= 1 ? `${value} min` : `de ${goal} min`}</span></div></div>`;
}

async function homeView() {
  const home = await refreshHome();
  const nxt = home.next_scene;
  const [hi, hiEs] = greeting();
  const reviewed = home.due === 0, sceneDone = home.scenes_today > 0;
  const minutesDone = home.today_minutes >= home.daily_goal;
  const allDone = reviewed && sceneDone && minutesDone;
  const step = (n, done, title, titleEs, detail) => `<li class="${done ? "done" : ""}">
      <span class="dot">${done ? ic("check") : n}</span>
      <div><b>${title}</b> ${es(titleEs)}<span class="detail">${detail}</span></div></li>`;
  const lead = allDone ? ["Feito por hoje. Até amanhã!", "Hecho por hoy. ¡Hasta mañana!"]
    : home.today_minutes > 0 || sceneDone ? ["Já começaste. Continua!", "Ya has empezado. ¡Sigue!"]
    : ["A sessão de hoje: uns 10–15 minutos.", "La sesión de hoy: unos 10–15 minutos."];
  const cta = allDone ? ["Mais uma cena", "Una escena más"] : home.today_minutes > 0 || sceneDone ? ["Continuar", "Seguir"] : ["Começar", "Empezar"];
  view().append(h(`<div>
    <div class="card today">
      <div class="today-head"><div><h1>${hi}</h1>${es(hiEs)}</div>
        <p class="lead">${lead[0]} ${es(lead[1])}</p></div>
      <div class="today-body">
        ${ring(home.today_minutes, home.daily_goal)}
        <ol class="steps-today">
          ${step(1, reviewed, "Revisão", "Repaso", reviewed ? "Em dia, nada para rever" : `${home.due} ${home.due === 1 ? "erro" : "erros"} para rever`)}
          ${step(2, sceneDone, "Cena", "Escena", sceneDone ? "Feita hoje" : nxt ? esc(nxt.title) : "Escolhe uma em Falar")}
          ${step(3, sceneDone, "Resumo", "Resumen", sceneDone ? "Visto" : "Os erros de hoje, no fim")}
        </ol>
      </div>
      <a class="btn big warm" href="#/hoje">${ic("play")} ${cta[0]} ${es(cta[1])}</a>
    </div>
    <p class="home-meta">${home.streak
        ? `Estás há <b>${home.streak} ${home.streak === 1 ? "dia" : "dias"}</b> seguidos a praticar`
        : "Ainda não tens uma sequência de dias"}${home.week_minutes ? `, <b>${home.week_minutes} min</b> esta semana.` : "."}
      ${es(home.streak ? `Llevas ${home.streak} ${home.streak === 1 ? "día" : "días"} seguidos practicando.` : "Todavía no tienes una racha de días.")}</p>
    <p class="home-meta">Pouco tempo hoje? Faz só uma <a href="#/conversa/livre">conversa livre com a Joana</a>
      ou <a href="#/ouvir">ouve a família à mesa</a>.
      ${es("¿Poco tiempo hoy? Haz solo una conversación libre o escucha a la familia en la mesa.")}</p></div>`));
}

// ------------------------------------------------------------------ scene lists
function sceneRow(s, href) {
  const status = !s.open ? `${ic("lock")} a partir do nível ${s.level}` : s.done ? `${ic("check")} já fizeste` : "ainda não fizeste";
  return `<a class="scene-row ${s.open ? "" : "locked"}" href="${s.open ? href : "javascript:void(0)"}">
      <div class="scene-main"><h3>${esc(s.title)}</h3><p>${esc(s.situacao)}</p>${es(s.situacion)}</div>
      <div class="scene-meta"><span class="level" title="Nível">${s.level}</span><span class="status ${s.done ? "done" : ""}">${status}</span></div></a>`;
}

async function falarView() {
  await refreshHome();
  const { scenes } = await api("/api/scenes");
  const rp = scenes.filter((s) => s.kind === "roleplay");
  const group = (mode) => rp.filter((s) => s.mode === mode).sort((a, b) => b.open - a.open).map((s) => sceneRow(s, `#/conversa/${s.name}`)).join("");
  view().append(h(`<div>
    <h1>Falar ${es("Hablar")}</h1>
    <a class="free-talk" href="#/conversa/livre">
      <div><h2>Conversa livre com a Joana</h2><p>Uma amiga do Porto. Falam do que quiseres, sem cena.</p>
        ${es("Una amiga de Oporto. Habláis de lo que quieras, sin escena.")}</div>
      <span class="btn warm">Falar</span></a>
    <h2 class="group">Com a tua namorada ${es("Con tu novia")}</h2>
    <div class="scene-list">${group("girlfriend")}</div>
    <h2 class="group">Com a família dela ${es("Con su familia")}</h2>
    <div class="scene-list">${group("family")}</div></div>`));
}

async function ouvirView() {
  await refreshHome();
  const { scenes } = await api("/api/scenes");
  view().append(h(`<div>
    <h1>Ouvir ${es("Escuchar")}</h1>
    <p class="muted">Cada cena toca primeiro devagar, depois à velocidade normal, e no fim há perguntas.
      ${es("Cada escena suena primero despacio, luego a velocidad normal, y al final hay preguntas.")}</p>
    <div class="scene-list">${scenes.filter((s) => s.kind === "listening").map((s) => sceneRow(s, `#/cena/${s.name}`)).join("")}</div></div>`));
}

// ------------------------------------------------------------------ conversation (T-04, UI-04, UI-07)
async function talkView(name, opts = {}) {
  await refreshHome();
  const sessionId = opts.sessionId || (await api("/api/session/start", {})).session_id;
  document.body.classList.add("focus");
  const root = h(`<div>
      <div class="row"><a class="btn ghost small back" href="#/falar">Sair</a><span class="spacer"></span>
        <span class="timer muted small"></span><button class="btn small warm end">Terminar</button></div>
      <div class="intro-slot"></div><div class="chat"></div></div>`);
  view().append(root);
  const chat = $(".chat", root), timer = $(".timer", root);
  const waiting = h(thinking("A preparar a cena"));
  chat.append(waiting);

  let talk;
  try { talk = await api("/api/talk/start", { scene: name === "livre" ? null : name, session_id: sessionId }); }
  catch (e) { waiting.remove(); throw e; }
  waiting.remove();
  if (talk.intro) {
    $(".intro-slot", root).append(h(`<div class="card intro">
      <h2>${esc(talk.intro.title)}</h2><p>${esc(talk.intro.situacao)}</p>${es(talk.intro.situacion)}
      <div class="words">${talk.intro.palavras.split(",").map((w) => `<span>${esc(w.trim())}</span>`).join("")}</div></div>`));
  }

  const started = Date.now();
  const tick = setInterval(() => {
    const s = Math.floor((Date.now() - started) / 1000);
    timer.textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
    if (opts.budget && s >= opts.budget && !tick.warned) {
      tick.warned = true;
      toast("Vamos ficar por aqui hoje. Carrega em Terminar. / Terminamos por hoy.", 8000);
    }
  }, 1000);
  cleanups.push(() => clearInterval(tick));

  let ended = false;
  const finish = async () => {
    if (ended) return;
    ended = true;
    clearInterval(tick);
    await api("/api/talk/end", { talk_id: talk.talk_id }).catch(() => {});
    if (opts.onDone) opts.onDone(); else summaryView(sessionId);
  };
  $(".end", root).onclick = finish;
  cleanups.push(() => { if (!ended) api("/api/talk/end", { talk_id: talk.talk_id }).catch(() => {}); });

  const addThem = (turn) => {
    const msg = h(`<div class="msg them"><div class="who">${esc(talk.who)}</div>
        <div class="bubble"><div class="hidden-text" title="Toca para ver o texto"><span class="wave">▂▅▇▅▂▅▇▂</span>
          <span class="small">toca para ver ${es("toca para ver el texto")}</span></div>
          <div class="reveal" hidden>${esc(turn.reply)}</div></div>
        <div class="tools">
          <button class="tool play">${ic("sound")} Ouvir</button>
          <button class="tool slow">${ic("slow")} Mais devagar</button>
          <button class="tool tr">${lang} Tradução</button>
        </div></div>`);
    const hidden = $(".hidden-text", msg), shown = $(".reveal", msg);
    const toggle = () => { hidden.hidden = !hidden.hidden; shown.hidden = !shown.hidden; };
    hidden.onclick = toggle; shown.onclick = toggle;
    $(".play", msg).onclick = () => Player.play(turn.audio);
    $(".slow", msg).onclick = async () => { const r = await api("/api/talk/slower", { talk_id: talk.talk_id }); Player.play(r.audio); };
    $(".tr", msg).onclick = (e) => {
      e.target.disabled = true;
      msg.append(h(`<div class="translation">${lang} ${esc(turn.reply_es)}</div>`));
    };
    if (turn.flagged) msg.append(h(`<div class="north">${ic("warn")} Pode ter formas não europeias.</div>`));
    for (const p of turn.porto_words) {
      msg.append(h(`<div class="north"><span class="lang norte">Norte</span> palavra do Norte: <b>${esc(p.word)}</b> = ${esc(p.meaning)}</div>`));
    }
    // after the last tutor turn, the slow button replays *this* reply
    msg.dataset.last = "1";
    chat.querySelectorAll(".msg.them .slow").forEach((b) => (b.hidden = b !== $(".slow", msg)));
    chat.append(msg);
    msg.scrollIntoView({ behavior: "smooth", block: "end" });
    Player.play(turn.audio);
  };

  const addMe = (text) => {
    const msg = h(`<div class="msg me"><div class="who" style="text-align:right">Tu</div>
      <div class="bubble">${text == null ? dots() : esc(text)}</div></div>`);
    chat.append(msg);
    msg.scrollIntoView({ behavior: "smooth", block: "end" });
    return msg;
  };
  // while Whisper works: your bubble is already there, with dots
  const pendingMe = () => {
    const msg = addMe(null);
    return { msg, cancel: () => msg.remove() };
  };

  addThem(talk.turn);
  const bar = talkbar("Escreve em português…", async (text, mode, pending) => {
    if (ended) { pending?.cancel(); return; }
    let me;
    if (pending) { me = pending.msg; $(".bubble", me).textContent = text; } else me = addMe(text);
    const wait = h(thinking(`${talk.who} está a pensar`, talk.who));
    chat.append(wait);
    wait.scrollIntoView({ behavior: "smooth", block: "end" });
    bar.busy(true);
    try {
      const r = await api("/api/talk/turn", { talk_id: talk.talk_id, text, mode });
      for (const c of r.corrections) { // UI-04: under my message
        me.append(h(`<div class="fix"><div class="pair">${ic("fix")} <s>${esc(c.you_said)}</s> → <ins>${esc(c.correct)}</ins></div>
          <div>${esc(c.explanation)}</div>${c.explanation_es ? `<small class="es">${esc(c.explanation_es)}</small>` : ""}</div>`));
      }
      if (r.more > 0) me.append(h(`<div class="fix small">+${r.more} no resumo final ${es("en el resumen")}</div>`));
      wait.remove();
      addThem(r.turn);
    } catch (e) { wait.remove(); toast(e.message, 6000); }
    bar.busy(false);
  }, { pending: pendingMe });
  document.body.append(bar.el);
}

// ------------------------------------------------------------------ listening (T-06)
async function listenView(name, opts = {}) {
  await refreshHome();
  const sessionId = opts.sessionId || (await api("/api/session/start", {})).session_id;
  document.body.classList.add("focus");
  const loading = h(`<div class="card"><p>${dots()} <span class="muted">A preparar as vozes</span></p></div>`);
  view().append(loading);
  const sc = await api(`/api/listen/start?scene=${encodeURIComponent(name)}`);
  loading.remove();
  const initial = (who) => who.slice(0, 1);
  const avClass = (who) => (["Mãe", "Pai", "Namorada"].includes(who) ? `av-${who}` : "av-other");
  const root = h(`<div>
    <div class="row"><a class="btn ghost small" href="#/ouvir">Sair</a></div>
    <div class="card intro"><h2>${ic("listen")} ${esc(sc.title)}</h2><p>${esc(sc.situacao)}</p>${es(sc.situacion)}</div>
    <div class="steps"><span data-s="1">1 · Devagar</span><span data-s="2">2 · Normal</span><span data-s="3">3 · Perguntas</span><span data-s="4">4 · Texto</span></div>
    <div class="card stage"></div></div>`);
  view().append(root);
  const stage = $(".stage", root);
  const step = (n) => root.querySelectorAll(".steps span").forEach((s) => {
    s.classList.toggle("on", +s.dataset.s === n); s.classList.toggle("ok", +s.dataset.s < n);
  });

  const playAll = async (key) => {
    const list = h(`<div>${sc.lines.map((l, i) => `<div class="line" data-i="${i}"><span class="avatar ${avClass(l.who)}">${esc(initial(l.who))}</span>
      <span>${esc(l.who)}</span><span class="muted small">▂▅▇▅▂</span></div>`).join("")}</div>`);
    const box = $(".lines", stage);
    box.innerHTML = ""; box.append(list);
    for (let i = 0; i < sc.lines.length; i++) {
      if (!root.isConnected) return;
      const row = list.querySelector(`[data-i="${i}"]`);
      row.classList.add("now");
      await Player.play(sc.lines[i][key]);
      row.classList.remove("now");
    }
  };

  // 1 + 2: slow, then natural (T-05)
  for (const [n, key, label, labelEs] of [[1, "slow", "Primeiro devagar", "Primero despacio"], [2, "natural", "Agora à velocidade normal", "Ahora a velocidad normal"]]) {
    step(n);
    stage.innerHTML = `<h3>${label} ${es(labelEs)}</h3><div class="lines"></div>
      <div class="row" style="margin-top:12px"><button class="btn go">${ic("play")} Ouvir</button><button class="btn ghost next" hidden>Continuar</button></div>`;
    await new Promise((next) => {
      $(".go", stage).onclick = async (e) => {
        e.target.disabled = true;
        await playAll(key);
        e.target.disabled = false; e.target.innerHTML = `${ic("repeat")} Outra vez`;
        $(".next", stage).hidden = false;
      };
      $(".next", stage).onclick = next;
    });
  }

  // 3: questions
  step(3);
  let right = 0;
  for (let i = 0; i < sc.questions.length; i++) {
    const q = sc.questions[i];
    stage.innerHTML = `<h3>Pergunta ${i + 1}/${sc.questions.length}</h3>
      <p style="font-size:1.15rem">${ic("question")} ${esc(q.q)} <button class="tool again" title="Ouvir">${ic("sound")}</button></p>
      <div class="result"></div>
      <div class="row" style="margin-top:10px"><button class="tool replay">${ic("repeat")} Ouvir a cena outra vez (devagar)</button></div>
      <div class="lines"></div>`;
    Player.play(q.audio);
    $(".again", stage).onclick = () => Player.play(q.audio);
    $(".replay", stage).onclick = () => playAll("slow");
    await new Promise((next) => {
      const bar = talkbar("A tua resposta…", async (answer) => {
        bar.busy(true);
        const r = await api("/api/listen/check", { scene: sc.name, i, answer });
        if (r.right) right++;
        $(".result", stage).innerHTML = r.right
          ? `<p class="result right">${ic("check")} Certo! (${esc(r.answer)})</p>`
          : `<p class="result wrong">${ic("cross")} Disseste «${esc(answer)}». Resposta: ${esc(r.answer)}</p>`;
        bar.el.remove();
        const go = h(`<button class="btn" style="margin-top:10px">Continuar</button>`);
        go.onclick = next;
        stage.append(go);
      });
      document.body.append(bar.el);
      cleanups.push(() => bar.el.remove());
    });
  }

  // 4: the text, line by line
  step(4);
  const score = sc.questions.length ? right / sc.questions.length : 0;
  await api("/api/listen/finish", { scene: sc.name, score, session_id: sessionId });
  stage.innerHTML = `<h3>${right}/${sc.questions.length} certas</h3><p class="muted small">Toca numa frase para a ouvir.
    ${es("Toca una frase para oírla.")}</p>
    ${sc.lines.map((l, i) => `<div class="line" data-i="${i}" style="cursor:pointer"><span class="avatar ${avClass(l.who)}">${esc(initial(l.who))}</span>
      <span><b>${esc(l.who)}:</b> ${esc(l.text)}</span></div>`).join("")}
    <div class="row" style="margin-top:14px"><button class="btn done">${opts.onDone ? "Continuar" : "Terminar"}</button></div>`;
  stage.querySelectorAll(".line").forEach((row) => (row.onclick = () => Player.play(sc.lines[+row.dataset.i].natural)));
  $(".done", stage).onclick = () => (opts.onDone ? opts.onDone() : summaryView(sessionId));
}

// ------------------------------------------------------------------ drills (M-02, M-03)
async function reverView(_arg, opts = {}) {
  await refreshHome();
  const { items, grades } = await api("/api/drill/queue");
  if (!items.length) {
    if (opts.onDone) return opts.onDone();
    view().append(h(`<div class="card empty"><div class="icon">${ic("flower")}</div><h2>Nada para rever hoje</h2>
      <p>Os erros das tuas conversas aparecem aqui quando for altura de os rever.
      ${es("Los errores de tus conversaciones aparecen aquí cuando toca repasarlos.")}</p>
      <a class="btn" href="#/falar">${ic("chat")} Ir falar</a></div>`));
    return;
  }
  const sessionId = opts.sessionId || (await api("/api/session/start", {})).session_id;
  document.body.classList.add("focus");
  const queue = [...items], tries = {};
  const started = Date.now();
  const root = h(`<div><div class="row"><a class="btn ghost small" href="#/">Sair</a><span class="spacer"></span>
      <span class="muted small left"></span></div><div class="card tile stage"></div></div>`);
  view().append(root);
  const stage = $(".stage", root);
  let done = 0;
  while (queue.length && root.isConnected && !(opts.budget && (Date.now() - started) / 1000 > opts.budget)) {
    const it = queue.shift();
    $(".left", root).textContent = `${queue.length + 1} para rever`;
    stage.innerHTML = `<p class="muted small">Disseste: ${es("Dijiste:")}</p>
      <p style="font-size:1.2rem">«${esc(it.said)}»</p>
      <p>${ic("tip")} ${esc(it.explanation)}</p>${it.explanation_es ? `<small class="es">${esc(it.explanation_es)}</small>` : ""}
      <p style="margin-top:14px"><b>Diz a frase correta</b> ${es("Di la frase correcta")}</p><div class="answer"></div>`;
    const check = await new Promise((resolve) => {
      const bar = talkbar("A frase correta…", async (answer) => {
        bar.busy(true);
        try {
          const r = await api("/api/drill/check", { id: it.id, answer, session_id: sessionId });
          bar.el.remove();
          resolve({ ...r, answer });
        } catch (e) { toast(e.message); bar.busy(false); }
      });
      document.body.append(bar.el);
      cleanups.push(() => bar.el.remove());
    });
    $(".answer", stage).innerHTML = `<p class="muted small">Tu: «${esc(check.answer)}»</p>
      <p class="target">${ic("check")} ${esc(check.target)} <button class="tool again" title="Ouvir">${ic("sound")}</button></p>
      <p class="muted small">Como correu? ${es("¿Qué tal te ha salido?")}</p>
      <div class="grades">${Object.entries(grades).map(([g, label]) =>
        `<button class="btn ${+g === check.suggested ? "suggested" : "ghost"}" data-g="${g}">${g} · ${esc(label.split(" / ")[0])}${label.includes(" / ") ? `<small class="es">${esc(label.split(" / ")[1])}</small>` : ""}</button>`).join("")}</div>`;
    Player.play(check.audio);
    $(".again", stage).onclick = () => Player.play(check.audio);
    const g = await new Promise((resolve) => stage.querySelectorAll("[data-g]").forEach((b) => (b.onclick = () => resolve(+b.dataset.g))));
    const r = await api("/api/drill/grade", { id: it.id, grade: g, session_id: sessionId });
    done++;
    tries[it.id] = (tries[it.id] || 0) + 1;
    if (r.again && tries[it.id] < 3) queue.push(it); // SM-2: below "Good" comes back this session
    else toast(`Volta daqui a ${r.days} dia(s)`);
  }
  if (!root.isConnected) return;
  if (opts.onDone) return opts.onDone();
  summaryView(sessionId);
}

// ------------------------------------------------------------------ daily session (L-05)
async function dailyView() {
  const { session_id: sessionId, drill_budget, scene_budget } = await api("/api/session/start", {});
  const steps = (n) => `<div class="steps"><span class="${n === 1 ? "on" : "ok"}">1 · Rever</span>
     <span class="${n === 2 ? "on" : n > 2 ? "ok" : ""}">2 · Cena</span><span class="${n === 3 ? "on" : ""}">3 · Resumo</span></div>`;
  const stage = async (n, run) => { cleanup(); view().innerHTML = steps(n); await run(); };
  await stage(1, () => reverView(null, { sessionId, budget: drill_budget, onDone: scene }));
  async function scene() {
    const { scene: s } = await api("/api/daily/scene");
    await stage(2, () => {
      if (!s) return talkView("livre", { sessionId, budget: scene_budget, onDone: end });
      return s.kind === "listening"
        ? listenView(s.name, { sessionId, onDone: end })
        : talkView(s.name, { sessionId, budget: scene_budget, onDone: end });
    });
  }
  async function end() { await stage(3, () => summaryView(sessionId, true)); }
}

// ------------------------------------------------------------------ summary (T-03)
async function summaryView(sessionId, keepSteps = false) {
  cleanup();
  if (!keepSteps) view().innerHTML = "";
  const s = await api(`/api/summary?session_id=${sessionId}`);
  let html = `<div class="card tile"><h1>Resumo da sessão ${es("Resumen de la sesión")}</h1>`;
  if (!s.mistakes.length) html += `<p>Sem erros registados. Muito bem! ${es("Sin errores. ¡Muy bien!")}</p>`;
  let current = null;
  for (const m of s.mistakes) {
    if (m.type !== current) { current = m.type; html += `<h3 style="margin-top:14px">${esc(m.label)}</h3>`; }
    html += `<div class="fix"><div class="pair"><s>${esc(m.you_said)}</s> → <ins>${esc(m.correct)}</ins>${m.n_session > 1 ? ` ×${m.n_session}` : ""}</div>
      <div>${esc(m.explanation)}</div>${s.spanish ? `<small class="es">${esc(m.explanation_es)}</small>` : ""}</div>`;
  }
  html += `<p style="margin-top:16px">Para rever: <b>${s.due}</b>. Até amanhã!</p>
    <a class="btn" href="#/">Voltar ao início</a></div>`;
  view().append(h(`<div>${html}</div>`));
  history.replaceState(null, "", "#/");
  refreshHome();
}

// ------------------------------------------------------------------ progress (UI-08)
const GOAL_LINKS = {  // where to start a goal you haven't touched yet
  "G-1": ["#/conversa/namorada-ola", "Primeira conversa"], "G-2": ["#/ouvir", "Ouvir uma cena"],
  "G-3": ["#/falar", "Escolher uma cena"], "G-4": ["#/conversa/livre", "Conversa livre"],
};

async function progressView() {
  await refreshHome();
  const p = await api("/api/progress");
  const max = Math.max(10, ...p.days.map(([, m]) => m));
  const wd = ["dom", "seg", "ter", "qua", "qui", "sex", "sáb"];
  const bars = p.days.map(([d, m], i) => `<div class="bar ${i === p.days.length - 1 ? "today" : ""}" title="${Math.round(m)} min">
      <small>${Math.round(m)}</small><i style="height:${(100 * m) / max}%"></i><small>${wd[new Date(d + "T12:00").getDay()]}</small></div>`).join("");
  const types = p.by_type.length
    ? p.by_type.map((t) => `<div class="type-row"><div class="head"><b>${esc(t.label)}</b>${es(t.label_es)}</div>
        <div class="meter"><i style="width:${(100 * (t.mastered || 0)) / t.n}%"></i></div>
        <span class="small muted">${t.mastered || 0} de ${t.n} dominados</span></div>`).join("")
    : `<p class="empty-note">Ainda sem erros. Quando falares, os erros aparecem aqui, agrupados por tipo.
        ${es("Todavía no hay errores. Cuando hables, aparecerán aquí, agrupados por tipo.")}</p>
        <a class="btn small" href="#/falar">Ir falar</a>`;
  const week = p.days.reduce((a, [, m]) => a + m, 0);
  const chart = week >= 1 ? `<div class="bars">${bars}</div>`
    : `<p class="empty-note">Ainda sem minutos esta semana. Depois da primeira sessão, os minutos de cada dia aparecem aqui.
        ${es("Todavía no hay minutos esta semana. Después de la primera sesión, aquí salen los minutos de cada día.")}</p>
        <a class="btn small warm" href="#/hoje">Começar a sessão</a>`;
  view().append(h(`<div>
    <h1>Progresso ${es("Progreso")}</h1>
    <div class="grid">
      <div class="card"><h3>${ic("flame")} ${p.streak ? `${p.streak} ${p.streak === 1 ? "dia seguido" : "dias seguidos"}` : "Começa hoje a tua sequência"}
        ${es(p.streak ? "días seguidos" : "Empieza hoy tu racha")}</h3>
        <p class="muted small">Minutos por dia, últimos 7 dias ${es("Minutos por día, últimos 7 días")}</p>
        ${chart}</div>
      <div class="card"><h3>Os teus erros ${es("Tus errores")}</h3>
        <p class="muted small">Dominado = revisto bem duas vezes. ${es("Dominado = repasado bien dos veces.")}</p>${types}</div>
    </div>
    <h2 class="group">Os teus objetivos ${es("Tus objetivos")}</h2>
    <div class="card goal-list">${p.goals.map((g) => `<div class="goal-row">
      <div class="goal-name"><h3>${esc(g.title)}</h3>${es(g.es)}</div>
      <div class="goal-state">${g.empty
        ? `<p class="muted small">${esc(g.empty)}</p>${GOAL_LINKS[g.id] ? `<a href="${GOAL_LINKS[g.id][0]}">${GOAL_LINKS[g.id][1]}</a>` : ""}`
        : `<p class="${g.trend ? `trend-${g.trend}` : ""}">${esc(g.stat)}${g.trend === "down" ? " ↓" : g.trend === "up" ? " ↑" : ""}</p>`}</div></div>`).join("")}</div></div>`));
}

window.addEventListener("hashchange", route);
route();
setupMobile();
