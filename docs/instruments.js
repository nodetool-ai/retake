const $ = selector => document.querySelector(selector);
const audio = $('audio');
const clips = [...document.querySelectorAll('.clip')];
const seek = $('#seek');
const toggle = $('#toggle');
const wave = $('.wave canvas');
const peaks = new Map(clips.map(c => [c, Uint8Array.from(atob(c.dataset.wave), x => x.charCodeAt(0))]));
const time = seconds => '0:' + String(Math.floor(seconds)).padStart(2, '0');
let selected;
let frame;

function draw(canvas, clip, progress = 0) {
  const width = canvas.clientWidth, height = canvas.clientHeight;
  if (!width || !height) return;
  const scale = window.devicePixelRatio || 1;
  canvas.width = width * scale;
  canvas.height = height * scale;
  const ctx = canvas.getContext('2d');
  ctx.scale(scale, scale);
  const large = canvas === wave;
  const data = peaks.get(clip);
  const count = Math.min(data.length, Math.floor(width / (large ? 4 : 3)));
  const step = width / count;
  for (let i = 0; i < count; i++) {
    let peak = 0;
    for (let j = Math.floor(i * data.length/count); j < (i+1)*data.length/count; j++) peak = Math.max(peak, data[j]);
    const h = Math.max(2, peak * height / 270);
    ctx.fillStyle = large ? (i/count < progress ? '#080a0f' : '#98501d')
                          : (selected === clip ? '#ff9f43' : '#8593a9');
    ctx.fillRect(i*step, (height-h)/2, step*.7, h);
  }
  if (large) {
    ctx.fillStyle = '#080a0f';
    ctx.fillRect(progress*(width-2), 0, 2, height);
  }
}

function updateTime() {
  const duration = audio.duration;
  seek.disabled = !Number.isFinite(duration);
  seek.max = seek.disabled ? 1 : duration;
  seek.value = audio.currentTime;
  $('#elapsed').textContent = time(audio.currentTime);
  seek.setAttribute('aria-valuetext', time(audio.currentTime));
  draw(wave, selected, Number(seek.value)/Number(seek.max));
}

function sync() {
  const playing = !audio.paused && !audio.ended;
  toggle.setAttribute('aria-label', playing ? 'Pause' : 'Play');
  toggle.querySelector('path').setAttribute('d', playing ? 'M5 4h5v16H5zm9 0h5v16h-5z' : 'M6 3v18l15-9z');
  for (const clip of clips) {
    clip.setAttribute('aria-current', clip === selected);
    clip.setAttribute('aria-pressed', playing && clip === selected);
  }
  cancelAnimationFrame(frame);
  function paint() {
    updateTime();
    if (!audio.paused && !audio.ended) frame = requestAnimationFrame(paint);
  }
  paint();
}

function play() {
  audio.play().catch(error => {
    if (error.name !== 'AbortError') $('#track').textContent = 'Could not play this clip. Try again.';
    sync();
  });
}

function select(clip, start = false) {
  const old = selected;
  selected = clip;
  audio.src = clip.dataset.src;
  $('#track').textContent = clip.querySelector('strong').textContent;
  $('#description').textContent = clip.querySelector('span').textContent;
  const live = $('#play-instrument');
  live.hidden = typeof retakeInstruments === 'undefined' || !retakeInstruments.some(model =>
    model.id.endsWith('.' + clip.dataset.key.replaceAll('_', '-')));
  live.href = 'play.html#' + clip.dataset.key;
  $('#duration').textContent = clip.querySelector('small').textContent;
  if (old) draw(old.querySelector('canvas'), old);
  draw(clip.querySelector('canvas'), clip);
  sync();
  if (start) {
    history.replaceState(null, '', '#' + clip.dataset.key);
    play();
  }
}

const togglePlay = () => audio.paused ? play() : audio.pause();
for (const clip of clips) clip.onclick = () => clip === selected ? togglePlay() : select(clip, true);
toggle.onclick = togglePlay;
function step(direction) {
  const visible = clips.filter(c => !c.hidden);
  const current = visible.indexOf(selected);
  const index = current < 0 && direction < 0 ? 0 : current;
  select(visible[(index + direction + visible.length) % visible.length], true);
}
$('#previous').onclick = () => step(-1);
$('#next').onclick = () => step(1);
$('#loop').onclick = () => {
  audio.loop = !audio.loop;
  $('#loop').setAttribute('aria-pressed', audio.loop);
};
seek.oninput = () => { audio.currentTime = Number(seek.value); updateTime(); };
for (const event of ['play','pause','ended','loadedmetadata','seeked']) audio.addEventListener(event, sync);

for (const group of ['All', ...new Set(clips.map(c => c.dataset.group))]) {
  const button = document.createElement('button');
  button.textContent = group;
  button.setAttribute('aria-pressed', group === 'All');
  button.onclick = () => {
    for (const b of $('.filters').children) b.setAttribute('aria-pressed', b === button);
    for (const c of clips) c.hidden = group !== 'All' && c.dataset.group !== group;
    redraw();
  };
  $('.filters').append(button);
}
function redraw() {
  for (const c of clips) draw(c.querySelector('canvas'), c);
  updateTime();
}
function fromLink() {
  select(clips.find(c => c.dataset.key === location.hash.slice(1)) || clips[0]);
}
window.addEventListener('hashchange', fromLink);
window.addEventListener('resize', redraw);
fromLink();
redraw();
