"""Render factory presets into an offline, level-matched A/B listening page."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import subprocess
import tempfile

import numpy as np
from scipy.io import wavfile
from scipy import signal

RATE = 48000
ROOT = Path(__file__).resolve().parents[1]
# Record indices in main.blood, spacing and total duration in seconds.
TESTS = {
    'Bass line': ([10, 10, 11, 12, 13, 11, 10, 12], .25, 3),
    'Lead line': ([14, 16, 15, 17, 15, 16], .32, 3),
    'Hold': ([19], 0, 4.5),
    'Five octaves': (range(6), .75, 5.5),
    'Velocity': (range(6, 10), .32, 2),
    'Retrigger': ([20] * 8, .125, 1.8),
    'Tone steps': (range(21, 29), .25, 3),
    'Chord stress': ([18], 0, 3),
}


def records(path):
    raw = path.read_bytes()
    offset = 0
    notes = []
    for _ in range(29):
        frames, = struct.unpack_from('<I', raw, offset)
        offset += 4
        x = np.frombuffer(raw, '<f4', frames * 2, offset).reshape(-1, 2)
        if not len(x) or not np.isfinite(x).all():
            raise ValueError(f'{path.stem} invalid note {len(notes)}')
        notes.append(x)
        offset += frames * 8
    if offset != len(raw):
        raise ValueError('Unexpected render length')
    return notes


def phrase(notes, indices, spacing, length):
    audio = np.zeros((int(length * RATE), 2))
    for j, i in enumerate(indices):
        start = round(j * spacing * RATE)
        dest = audio[start:start + len(notes[i])]
        dest += notes[i][:len(dest)]
    audio[-960:] *= np.linspace(1, 0, 960)[:, None]
    return audio


def neighbors(features):
    """Standardize each Ear descriptor across this bank before comparing holds."""
    names = list(features)
    if len(names) < 2:
        return {}
    x = np.array(list(features.values()), dtype=float)
    if x.shape != (len(names), 62) or not np.isfinite(x).all():
        raise ValueError('Invalid native Ear descriptors')
    z = (x - x.mean(axis=0)) / np.maximum(x.std(axis=0), 1e-6)
    result = {}
    for i, name in enumerate(names):
        distances = np.linalg.norm(z - z[i], axis=1)
        distances[i] = np.inf
        result[name] = names[int(distances.argmin())]
    return result


def inspect_preset(path, out, binary):
    name = path.stem
    notes = records(path)
    params = dict(line.split() for line in path.with_suffix('.txt').read_text().splitlines())
    clips = {}
    # Analyze the same summed stereo performances the browser plays, before
    # preview scaling and PCM quantization. Bound scratch usage to one preset.
    with tempfile.TemporaryDirectory() as scratch:
        paths = []
        for index, spec in enumerate(TESTS.values()):
            wav = Path(scratch) / f'{name}-{index}.wav'
            wavfile.write(wav, RATE, phrase(notes, *spec).astype('<f4'))
            paths.append(wav)
        rows = subprocess.check_output([binary, 'analyze-bank', *paths], text=True).splitlines()
        if len(rows) != len(paths):
            raise ValueError(f'{name} incomplete native analysis')
        for index, (label, row) in enumerate(zip(TESTS, rows)):
            result = json.loads(row)
            qa = result['qa']
            if label == 'Hold':
                features = result['features']
            _, x = wavfile.read(paths[index])
            peak = float(np.abs(x).max())
            if peak < 1e-6 or not np.isfinite(qa['integrated_lufs']):
                raise ValueError(f'{name} silent {label}')
            clips[label] = dict(peak=round(20*np.log10(peak), 2),
                                lufs=qa['integrated_lufs'], qa=qa)
            save_clip(out, name, index, x, peak, clips[label])
    print(name, *(clips[k]['lufs'] for k in list(TESTS)[:3]),
          'dBTP', max(c['qa']['true_peak_dbtp'] for c in clips.values()), flush=True)
    return name, dict(params=params, clips=clips), features


def inspect_bank(families, out, binary):
    catalog, features, reports = {}, {}, {}
    # Render one family at a time to bound scratch disk space. Two QA workers
    # keep the native analysis responsive on the larger Studio Synths bank.
    for family in dict.fromkeys(families):
        with tempfile.TemporaryDirectory() as temp, ThreadPoolExecutor(2) as pool:
            subprocess.run([binary, f'rt_{family}_', temp], check=True)
            paths = sorted(Path(temp).glob('*.bin'))
            if not paths:
                raise ValueError(f'No presets for {family}')
            for name, patch, vector in pool.map(lambda path: inspect_preset(path, out, binary), paths):
                catalog[name] = patch
                features[name] = vector
                reports[name] = {k: c['qa'] for k, c in patch['clips'].items()}
    if not catalog:
        raise ValueError('No matching presets')
    similar = neighbors(features)
    for name, other in similar.items():
        catalog[name]['neighbor'] = other
    (out/'analysis.json').write_text(json.dumps(dict(reports=reports, features=features,
                                                     neighbors=similar), indent=2))
    return catalog


def save_clip(out, name, index, audio, peak, meta):
    # Store PCM as a local script so opening index.html needs no HTTP server.
    scale = .96 / peak
    pcm = np.rint(audio * (32767 * scale)).astype('<i2')
    meta['scale'] = scale
    key = f'{name}-{index}'
    encoded = base64.b64encode(pcm.tobytes()).decode()
    (out / f'{key}.js').write_text(f'clip("{key}","{encoded}")')
    _, _, z = signal.stft(audio.mean(axis=1), RATE, nperseg=2048, noverlap=1536)
    bins = np.unique(np.geomspace(1, 850, 120).astype(int))
    db = 20*np.log10(np.maximum(abs(z[bins]), 1e-8))
    pixels = np.clip((db - db.max() + 72) * 255 / 72, 0, 255).astype('u1')
    meta['image'] = base64.b64encode(pixels[::-1].tobytes()).decode()
    meta['width'] = pixels.shape[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('families', nargs='*', default=['moog', 'juno', 'tb303', 'bs'])
    parser.add_argument('--out', type=Path, default=ROOT/'build/audition')
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    binary = ROOT/'build/audition-render'
    subprocess.run(['blood', 'build', '--release', 'retake.audition.main', '-o', binary],
                   cwd=ROOT, check=True)
    bank = inspect_bank(args.families, args.out, binary)
    page = Path(__file__).with_name('index.html').read_text()
    (args.out/'index.html').write_text(page.replace('/*BANK*/', json.dumps(bank)))
    print(args.out/'index.html')


if __name__ == '__main__':
    main()
