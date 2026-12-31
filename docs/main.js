const $ = (q, el = document) => el.querySelector(q);
const all = (q, el = document) => [...el.querySelectorAll(q)];

// ---- copy ----
for (const button of all(".copy")) {
  button.addEventListener("click", async () => {
    const code = $("code", button.parentElement);
    try {
      await navigator.clipboard.writeText(code.textContent);
      button.textContent = "Copied";
    } catch {
      getSelection().selectAllChildren(code);
      button.textContent = navigator.platform.includes("Mac") ? "Press ⌘C" : "Press Ctrl+C";
    }
    setTimeout(() => (button.textContent = "Copy"), 1800);
  });
}
// Keep the selected feature visible, including in browsers without exclusive details.
const tour = all(".tour details");
for (const item of tour) {
  $("summary", item).addEventListener("click", event => {
    event.preventDefault();
    for (const other of tour) other.open = other === item;
    if (matchMedia("(max-width: 860px)").matches) {
      item.scrollIntoView({ block: "start", behavior: "instant" });
    }
  });
}

// ---- the hero mark goes through the states of a real one: waits, in work, done ----
const hero = $("#heromark");
if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
  const sign = $(".badge", hero);
  sign.textContent = "1";
  setTimeout(() => { sign.textContent = "…"; hero.classList.add("working"); }, 1500);
  setTimeout(() => { sign.textContent = "✓"; hero.classList.remove("working"); }, 5100);
}

// Only load the movie on demand. Pick the cut that fits the screen.
const film = $("#film");
const pauseFilm = () => $("video", film)?.pause();
const keyboard = $("#live-keys");
const stopInstrument = () => keyboard.dispatchEvent(new Event("instrumentstop"));
keyboard.addEventListener("instrumentplay", () => {
  pauseFilm();
  if (sounding || $("[data-hear].on")) stopVoice();
  if (pending || player.classList.contains("playing")) pauseMix();
});
$("a", film).addEventListener("click", event => {
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  const square = matchMedia("(max-width: 860px)").matches;
  const video = Object.assign(document.createElement("video"), {
    src: square ? "video/launch-square.mp4" : "video/launch.mp4",
    controls: true, playsInline: true,
  });
  video.setAttribute("aria-label", "Retake launch video");
  video.addEventListener("play", () => {
    stopInstrument();
    stopVoice();
    pauseMix();
  });
  film.replaceChildren(video);
  video.focus({ preventScroll: true });
  video.play().catch(() => { /* Native controls allow manual playback. */ });
});

const LOOP = 6.857142857; // four bars at 140 BPM
const LEAD = 0.5;         // the files start this much before the first bar

// ---- the story of one mark ----
const LEFT = 23.5, RIGHT = 51; // the zoomed timeline shows this part of the loop, in percent
const daw = $("#daw"), ask = $("#ask"), card = $("#card"), said = $("#said"), doing = $("#doing");
const pointer = $("#pointer"), head = $("#head"), clock = $("#clock"), status = $("#status");
const steps = all(".steps li"), notes = all(".daw .notes i"), lines = all(".daw .diff > *");
const badges = [$("#boxbadge"), $("#cardbadge")];
const WORDS = $("strong", card).textContent;
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
let run = 0; // a new number stops the story that plays

const sign = (text) => badges.forEach((badge) => (badge.textContent = text));

function step(n) { // 1 to 4; 0 is before the story and 5 after it
  steps.forEach((li, i) => {
    li.classList.toggle("now", i + 1 === n);
    li.classList.toggle("later", i + 1 > n);
  });
}
function shape(old) {
  daw.classList.toggle("was", old);
  $("#take").textContent = old ? "Take 9" : "Take 10";
}
function hidePointer() {
  pointer.setAttribute("class", "pointer");
  pointer.style.cssText = "";
}
function start() {
  step(0);
  shape(true);
  daw.classList.add("unmarked");
  daw.classList.remove("drag", "busy", "zoom");
  hidePointer();
  ask.classList.remove("open");
  card.classList.add("none");
  for (const line of lines) line.classList.add("soon");
}
function end() {
  step(5);
  shape(false);
  daw.classList.remove("unmarked", "drag", "busy");
  hidePointer();
  ask.classList.remove("open");
  card.classList.remove("none");
  sign("✓");
  doing.textContent = "Take 10 is ready";
  for (const line of lines) line.classList.remove("soon");
}

// The line passes over the tracks, and each note lights up in its turn.
let sweep = 0;
function pass(from, to, ms) {
  const me = ++sweep, begin = performance.now(), old = daw.classList.contains("was") ? 0 : 1;
  const spans = notes.map((note) => {
    const get = (name, own) => parseFloat(note.style.getPropertyValue(own) || note.style.getPropertyValue(name));
    const left = get("left", `--l${old}`);
    return [left, left + get("width", `--w${old}`)];
  });
  head.style.opacity = 1;
  return new Promise((done) => {
    const frame = () => {
      if (me !== sweep) { done(); return; }
      const at = from + (performance.now() - begin) / ms * (to - from);
      if (at >= to) { dark(); done(); return; }
      head.style.left = `${at}%`;
      clock.textContent = `${5 + Math.floor(at / 25)}.${1 + Math.floor(at / 6.25) % 4}`;
      notes.forEach((note, i) => note.classList.toggle("on", at >= spans[i][0] && at < spans[i][1]));
      requestAnimationFrame(frame);
    };
    requestAnimationFrame(frame);
  });
}
function dark() {
  sweep++;
  head.style.opacity = 0;
  for (const note of notes) note.classList.remove("on");
}

async function story() {
  const me = ++run;
  const wait = (ms) => new Promise((go, stop) => setTimeout(() => (me === run ? go() : stop(story)), ms));
  // The place of the voice track inside the tracks, in points.
  const voiceTop = () => $(".lane.voice").offsetTop, voiceEnd = () => voiceTop() + $(".lane.voice").offsetHeight;
  try {
    stopVoice();
    start();
    await wait(600);
    pass(0, 54, 2900);
    await wait(3000);

    step(1);
    void pointer.getBoundingClientRect();
    pointer.classList.add("move");
    pointer.style.cssText = `left: 24.5%; top: ${voiceTop() + 8}px`;
    await wait(950);
    pointer.classList.replace("move", "pull");
    pointer.style.cssText = `left: 50%; top: ${voiceEnd() - 6}px`;
    sign("1");
    daw.classList.add("drag");
    void daw.offsetWidth;
    daw.classList.remove("unmarked");
    await wait(1000);
    daw.classList.remove("drag");
    await wait(450);
    pointer.style.opacity = 0;
    daw.classList.add("zoom");
    await wait(1100);

    step(2);
    said.textContent = "";
    ask.style.top = `${voiceEnd() - 18}px`;
    ask.classList.add("open");
    await wait(500);
    for (const letter of WORDS) { said.textContent += letter; await wait(letter === " " ? 90 : 55); }
    await wait(450);
    $("#enter").classList.add("hit");
    await wait(260);
    $("#enter").classList.remove("hit");
    ask.classList.remove("open");

    step(3);
    sign("…");
    doing.textContent = "Checks the timing";
    daw.classList.add("busy");
    card.classList.remove("none");
    (async () => { while (me === run && daw.classList.contains("busy")) await pass(LEFT, RIGHT, LOOP * 10 * (RIGHT - LEFT)); })();
    await wait(1400);
    doing.textContent = "Adjusts the vocal phrasing";
    for (const line of lines) { line.classList.remove("soon"); await wait(420); }
    doing.textContent = "Checks the new take";
    await wait(1300);

    step(4);
    doing.textContent = "Take 10 is ready";
    daw.classList.remove("busy");
    dark();
    sign("✓");
    shape(false);
    await wait(1300);
    await pass(LEFT, RIGHT, LOOP * 10 * (RIGHT - LEFT));
    await wait(700);
    daw.classList.remove("zoom");
    await wait(1100);
    end();
  } catch (stopped) {
    if (stopped !== story) throw stopped;
    $("#enter").classList.remove("hit");
  }
}

if (!calm) {
  start();
  const seen = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) return;
    seen.disconnect();
    story();
  }, { threshold: 0.6 });
  seen.observe($("#lanes"));
} else {
  $("#again").hidden = true;
}
$("#again").addEventListener("click", () => {
  daw.scrollIntoView({ block: "center" });
  story();
});

// ---- the same words, before and after ----
let voice, voices, sounding;
function stopVoice() {
  sounding?.stop();
  sounding = undefined;
  dark();
  for (const b of all("[data-hear]")) b.classList.remove("on");
}
for (const b of all("[data-hear]")) b.addEventListener("click", async () => {
  const again = b.classList.contains("on");
  stopVoice();
  if (again) return;
  stopInstrument();
  pauseFilm();
  const me = ++run, near = daw.classList.contains("zoom");
  end();
  daw.classList.add("zoom");
  shape(b.dataset.hear === "before");
  b.classList.add("on");
  status.textContent = "";
  try {
    await pauseMix();
    voice ??= new AudioContext();
    await voice.resume();
    voices ??= Object.fromEntries(await Promise.all([["before", "009"], ["after", "010"]].map(async ([name, take]) => {
      const file = await fetch(`audio/${take}-voice.m4a`);
      if (!file.ok) throw new Error(name);
      return [name, await voice.decodeAudioData(await file.arrayBuffer())];
    })));
    // The words come into view first, then they sound.
    if (!near && !calm) await new Promise((go) => setTimeout(go, 800));
    if (me !== run || !b.classList.contains("on")) return;
    const long = LOOP * (RIGHT - LEFT) / 100;
    const source = new AudioBufferSourceNode(voice, { buffer: voices[b.dataset.hear] });
    source.connect(voice.destination);
    source.start(0, LEAD + LOOP * LEFT / 100, long);
    sounding = source;
    await pass(LEFT, RIGHT, long * 1000);
    if (sounding === source) stopVoice();
  } catch {
    voices = undefined;
    b.classList.remove("on");
    status.textContent = "The sound did not load. Press the button to try again.";
  }
});

// The three tracks start on the same downbeat and loop together.
const stems = all("[data-part]");
const player = $("#player"), mixStatus = $("#mixstatus"), play = $("#mixplay");
let mixAudio, mixGains, mixStarted, pending = false;
function updateLevels() {
  if (!mixGains) return;
  for (const button of stems) {
    const gain = button.getAttribute("aria-pressed") === "true" ? 0.6 : 0;
    mixGains[button.dataset.part].gain.setTargetAtTime(gain, mixAudio.currentTime, 0.012);
  }
}

async function loadMix() {
  mixAudio = new AudioContext();
  const buffers = await Promise.all(stems.map(async (button) => {
    const name = button.dataset.part;
    const file = await fetch(`audio/010-${name}.m4a`);
    if (!file.ok) throw new Error(name);
    return [name, await mixAudio.decodeAudioData(await file.arrayBuffer())];
  }));
  mixGains = {};
  mixStarted = mixAudio.currentTime + 0.05;
  for (const [name, buffer] of buffers) {
    const source = new AudioBufferSourceNode(mixAudio, { buffer, loop: true, loopStart: LEAD, loopEnd: LEAD + LOOP });
    mixGains[name] = new GainNode(mixAudio, { gain: 0 });
    source.connect(mixGains[name]).connect(mixAudio.destination);
    source.start(mixStarted, LEAD);
  }
  updateLevels();
}

function follow() {
  if (!player.classList.contains("playing") || calm) return;
  const fraction = Math.max(0, mixAudio.currentTime - mixStarted) % LOOP / LOOP;
  $(".needle", player).style.transform = "translateX(" + fraction * 100 + "%)";
  requestAnimationFrame(follow);
}

function showPlayback(playing) {
  player.classList.toggle("playing", playing);
  play.setAttribute("aria-label", playing ? "Pause How Low" : "Play How Low");
  $("#mixlabel").textContent = playing ? "Pause loop" : "Play loop";
}

async function pauseMix() {
  pending = false;
  showPlayback(false);
  if (mixAudio) await mixAudio.suspend();
}

play.addEventListener("click", async () => {
  if (play.disabled) return;
  if (player.classList.contains("playing")) return pauseMix();
  stopInstrument();
  pauseFilm();
  pending = true;
  play.disabled = true;
  mixStatus.textContent = "";
  $("#mixlabel").textContent = "Loading…";
  stopVoice();
  try {
    if (!mixGains) await loadMix();
    if (!pending) return;
    await mixAudio.resume();
    if (!pending) return;
    showPlayback(true);
    follow();
  } catch {
    mixAudio?.close();
    mixAudio = mixGains = undefined;
    showPlayback(false);
    mixStatus.textContent = "The loop didn’t load. Press play to try again.";
  } finally {
    play.disabled = false;
  }
});
for (const button of stems) button.addEventListener("click", () => {
  button.setAttribute("aria-pressed", button.getAttribute("aria-pressed") !== "true");
  updateLevels();
});
