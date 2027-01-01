// Shared by the studio page, the instrument links and the offline WebCLAP export.
(() => {
  const root = document.getElementById("live-keys");
  const offline = window.retakeOffline;
  const choices = retakeInstruments;
  const soundKey = (choice) => choice.id.split(".").at(-1).replaceAll("-", "_");
  const listen = document.getElementById("listen-link");
  const expand = document.getElementById("play-link");
  root.innerHTML = `
  <div class="key-panel">
    <div class="key-monitor">
      <div>
        <div id="instrument-status" role="status"></div>
        <h2 id="instrument-name"></h2>
      </div>
      <canvas width="640" height="180" aria-label="Output waveform"></canvas>
    </div>
    <div id="families" role="group" aria-label="Families"></div>
    <div id="models" role="group" aria-label="Instruments"></div>
    <div class="key-controls">
      <div id="octave-controls">
        <button id="minus" aria-label="Octave down">−</button>
        <span>Octave</span><span id="octave">4</span>
        <button id="plus" aria-label="Octave up">+</button>
      </div>
      <label>Level <input id="level" type="range" min="0" max="100" value="60"><output id="vol">60%</output></label>
      <div>
        <button id="hold" aria-pressed="false">Sustain</button>
        <button id="panic">Stop</button>
      </div>
    </div>
    <div id="keyboard" role="group" aria-label="Piano keyboard"></div>
  </div>`;
  const get = (s) => root.querySelector(s),
    families = new Map(),
    keys = [],
    held = new Map();
  const letters = "awsedftgyhujkolp",
    pitches = ["C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B", "C"];
  let data,
    animation,
    visible = !expand,
    ctx,
    setup,
    node,
    meter,
    current = 0,
    octave = 4,
    serial = 0,
    pending,
    loading,
    pedal = false;
  const canvas = get("canvas"),
    pen = canvas.getContext("2d"),
    samples = new Float32Array(2048);

  function draw() {
    if (meter && ctx.state === "running") meter.getFloatTimeDomainData(samples);
    else samples.fill(0);
    pen.clearRect(0, 0, 640, 180);
    pen.fillStyle = "#384150";
    for (let x = 0; x < 640; x += 32) for (let y = 10; y <= 170; y += 20) pen.fillRect(x, y, 2, 2);
    pen.strokeStyle = "#ff9f43";
    pen.lineWidth = 3;
    pen.beginPath();
    for (let i = 0; i < 640; i++) pen.lineTo(i, 90 - 85 * Math.tanh(5 * samples[i * 2]));
    pen.stroke();
    if (meter && visible) animation = requestAnimationFrame(draw);
  }
  draw();
  function status(text, cls = "") {
    const box = get("#instrument-status");
    box.className = "mono " + cls;
    const dot = document.createElement("span");
    dot.className = "led";
    box.replaceChildren(dot, text);
  }
  function send(events) {
    node?.port.postMessage({ type: "events", events });
  }
  const midi = (s, k, v) => ({ type: "midi", time: 0, data: [s, k, v] });
  function volume() {
    const v = +get("#level").value;
    get("#vol").textContent = v + "%";
    send([{ type: "param", time: 0, id: 1, value: v }]);
  }
  function sustain(v) {
    pedal = v;
    get("#hold").setAttribute("aria-pressed", String(v));
    send([midi(176, 64, v ? 127 : 0)]);
  }
  function stop() {
    held.clear();
    keys.forEach((k) => k.classList.remove("down"));
    sustain(false);
    send([midi(176, 120, 0)]);
  }
  function fail(err) {
    stop();
    node?.disconnect();
    if (node) node.port.onmessage = null;
    node = meter = setup = null;
    pending = 0;
    cancelAnimationFrame(animation);
    ctx?.close().catch(() => {});
    ctx = null;
    status(
      window.isSecureContext && window.AudioWorkletNode
        ? "Audio unavailable. Play again to retry."
        : "Open in a browser with Web Audio over HTTPS.",
      "error",
    );
    console.error(err);
  }
  function load() {
    // Skip intermediate selections while the worklet prepares another instrument.
    // Suspend the AudioContext during synchronous Wasm activation so Chromium
    // does not burst-render underrun catch-up frames over the first attack.
    if (pending) return;
    status("Loading instrument…");
    loading = current;
    const id = (pending = ++serial);
    ctx
      .suspend()
      .catch(() => {})
      .then(() => {
        if (pending !== id || !node) return;
        loading = current;
        node.port.postMessage({ type: "load", id, module: data, pluginId: choices[current].id });
      });
  }
  // Only load the engine on a gesture. A quick tap during the download is
  // queued in held and played once the worklet acknowledges the instrument.
  async function bytes() {
    if (offline) return offline.data;
    const response = await fetch("webclap/Retake.wclap.wasm");
    if (!response.ok) throw new Error("Could not load the WebCLAP module");
    return new Uint8Array(await response.arrayBuffer());
  }
  async function prepare() {
    if (!ctx) {
      ctx = new AudioContext({ latencyHint: "interactive" });
      status("Loading instrument…");
      const context = ctx;
      setup = Promise.all([
        bytes(),
        ctx.audioWorklet.addModule(offline?.code ?? "webclap/worklet.js"),
      ]).then(([module]) => {
        if (context !== ctx) return;
        data = module;
        node = new AudioWorkletNode(ctx, "webclap-host", {
          numberOfInputs: 0,
          numberOfOutputs: 1,
          outputChannelCount: [2],
        });
        meter = ctx.createAnalyser();
        meter.fftSize = samples.length;
        node.connect(meter).connect(ctx.destination);
        draw();
        node.onprocessorerror = () => fail("Worklet failed. Reload the page.");
        node.port.onmessage = ({ data: m }) => {
          if (m.type === "loaded" && m.id === pending) {
            const id = pending;
            if (loading !== current) {
              pending = 0;
              return load();
            }
            volume();
            sustain(pedal);
            const ready = () => {
              if (pending !== id || !ctx) return;
              pending = 0;
              if (loading !== current) return load();
              status("Live · " + ctx.sampleRate / 1000 + " kHz · Stereo", "live");
              for (const item of held.values()) if (!item.sent) sound(item);
            };
            if (visible) ctx.resume().then(ready, fail);
            else ready();
          }
          if (
            ["failed", "stopped", "refused"].includes(m.type) &&
            (m.id == null || m.id === serial)
          )
            fail(m.error || "Audio stopped");
        };
        load();
      });
    }
    await Promise.all([setup, pending || ctx.state === "running" ? null : ctx.resume()]);
  }
  function choose(i, updateLink = true) {
    const choice = choices[i];
    const { family, pads } = choice;
    stop();
    current = i;
    const hash = "#" + soundKey(choice);
    if (listen) listen.hash = choice.clip || "";
    if (expand) expand.hash = hash;
    if (updateLink && root.hasAttribute("data-permalink")) history.replaceState(null, "", hash);
    octave = choice.octave;
    root.classList.toggle("drums", !!pads);
    get("#keyboard").classList.toggle("wide", pads?.length === 16);
    get("#keyboard").setAttribute("aria-label", pads ? "Drum pads" : "Piano keyboard");
    if (!ctx) status(pads ? "Play a pad to start" : "Play a key to start");
    labelKeys();
    get("#instrument-name").textContent = choice.name;
    for (const [name, button] of families) {
      button.setAttribute("aria-pressed", String(name === family));
    }
    const models = get("#models");
    if (models.dataset.family !== family) {
      models.dataset.family = family;
      models.replaceChildren(...choices.filter((c) => c.family === family).map((c) => c.button));
    }
    for (const c of choices) c.button.setAttribute("aria-pressed", String(c === choice));
    if (node) load();
  }
  function sound(item) {
    if (item.sent || !node || pending) return;
    item.sent = true;
    item.started = performance.now();
    send([midi(144, item.note, 100)]);
    if (item.up) setTimeout(() => release(item), 120);
  }
  function release(item) {
    if (held.get(item.i) !== item) return;
    held.delete(item.i);
    keys[item.i].classList.remove("down");
    if (item.sent) send([midi(128, item.note, 0)]);
  }
  function on(i) {
    root.dispatchEvent(new Event("instrumentplay"));
    if (held.has(i)) release(held.get(i));
    const note = choices[current].pads?.[i].note ?? 12 * (octave + 1) + i;
    const item = { i, note, sent: false };
    held.set(i, item);
    keys[i].classList.add("down");
    prepare()
      .then(() => {
        if (held.get(i) === item) sound(item);
      })
      .catch(fail);
  }
  function off(i) {
    const item = held.get(i);
    if (!item) return;
    if (!item.sent) {
      item.up = true;
      return;
    }
    const wait = 75 - (performance.now() - item.started);
    if (wait > 0) setTimeout(() => release(item), wait);
    else release(item);
  }
  function labelKeys() {
    const pads = choices[current].pads;
    get("#octave").textContent = octave;
    get("#minus").disabled = octave === 1;
    get("#plus").disabled = octave === 7;
    keys.forEach((key, i) => {
      key.hidden = i >= (pads || pitches).length;
      if (key.hidden) return;
      key.className = pads ? "pad" : pitches[i].includes("♯") ? "black" : "white";
      const note = pads ? pads[i].name : pitches[i] + (octave + (i === 12 ? 1 : 0));
      key.setAttribute("aria-label", note);
      key.querySelector("small").textContent = note;
    });
  }
  choices.forEach((choice, i) => {
    if (!families.has(choice.family)) {
      const button = document.createElement("button");
      button.textContent = choice.family;
      button.onclick = () => {
        if (choice.family !== choices[current].family) choose(i);
      };
      get("#families").append(button);
      families.set(choice.family, button);
    }
    choice.button = document.createElement("button");
    choice.button.textContent = choice.name;
    choice.button.onclick = () => {
      if (current !== i) choose(i);
    };
  });
  let white = 0;
  [...letters].forEach((letter, i) => {
    const key = document.createElement("button");
    const accidental = pitches[i]?.includes("♯");
    key.setAttribute("aria-keyshortcuts", letter);
    key.innerHTML = "<span>" + letter.toUpperCase() + "</span><small></small>";
    if (accidental) key.style.left = white * 12.5 + "%";
    else white++;
    key.onpointerdown = (e) => {
      e.preventDefault();
      key.focus({ preventScroll: true });
      key.setPointerCapture(e.pointerId);
      on(i);
    };
    key.onlostpointercapture = () => off(i);
    key.onpointercancel = () => off(i);
    key.onclick = (e) => {
      if (e.detail === 0) {
        on(i);
        setTimeout(() => off(i), 420);
      }
    };
    get("#keyboard").append(key);
    keys.push(key);
  });
  get("#level").oninput = volume;
  get("#minus").onclick = () => {
    stop();
    octave = Math.max(1, octave - 1);
    labelKeys();
  };
  get("#plus").onclick = () => {
    stop();
    octave = Math.min(7, octave + 1);
    labelKeys();
  };
  get("#hold").onclick = () => sustain(!pedal);
  get("#panic").onclick = stop;
  document.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.altKey || e.metaKey || e.repeat || !visible) return;
    if (e.target.isContentEditable || e.target.matches("textarea, select, input:not([type=range])"))
      return;
    if (e.key === "Escape") {
      stop();
      return;
    }
    const i = letters.indexOf(e.key.toLowerCase());
    if (i >= 0 && !keys[i].hidden) {
      e.preventDefault();
      on(i);
    }
  });
  document.addEventListener("keyup", (e) => {
    const i = letters.indexOf(e.key.toLowerCase());
    if (i >= 0) off(i);
  });
  window.addEventListener("blur", stop);
  window.addEventListener("pagehide", stop);
  root.addEventListener("instrumentstop", stop);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    if (!visible) {
      stop();
      ctx?.suspend();
    }
    cancelAnimationFrame(animation);
    if (visible) draw();
  }).observe(root);

  function fromLink() {
    const index = choices.findIndex((c) => soundKey(c) === location.hash.slice(1));
    choose(index < 0 ? 0 : index, false);
  }
  if (root.hasAttribute("data-permalink")) window.addEventListener("hashchange", fromLink);
  fromLink();
})();
