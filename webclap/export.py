"""Package public instrument sources, catalogs, and generated WebCLAP bundles."""

import json
import re
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from sounds_lock import sounds_lock

output = Path("build/webclap")
source = output / "Retake-source.zip"

LOCAL_RE = re.compile(r"^rt_(hy_)?(nf_|th_|sc_)")
MODEL_RE = re.compile(
    r'^MODEL\(("(?:[^"\\]|\\.)*"),\s*("(?:[^"\\]|\\.)*"),\s*("(?:[^"\\]|\\.)*")\)\s*$',
    re.M,
)

# Clean display tokens for fallback title-casing of rt_* sound IDs.
TOKENS = {
    "sh101": "SH-101",
    "tb303": "TB-303",
    "ms20": "MS-20",
    "obxa": "OB-Xa",
    "jupiter8": "Jupiter-8",
    "bl1": "BL-1",
    "wt": "WT-1",
    "cr78": "CR-78",
    "dr110": "DR-110",
    "kr55": "KR-55",
    "sdsv": "SDS-V",
    "dmx": "DMX",
    "linn": "LinnDrum",
    "drumtraks": "DrumTraks",
    "moog": "MOOGX",
    "juno": "JUNO-X",
    "prophet": "PROPHET-X",
    "strata": "STRATA",
    "epiano": "E-Piano",
    "fm": "FM",
    "ep": "EP",
    "pwm": "PWM",
    "lfo": "LFO",
    "hpf": "HPF",
    "ota": "OTA",
    "dnb": "DnB",
    "bd": "BD",
    "sd": "SD",
    "cp": "CP",
    "cb": "CB",
    "ch": "CH",
    "oh": "OH",
    "cy": "CY",
    "hc": "HC",
    "rs": "RS",
    "cr": "CR",
    "rd": "RD",
    "wl": "WL",
    "mk1": "Mk1",
    "mk3": "Mk3",
    "lofi": "Lo-Fi",
    "korg35": "KORG35",
    "rev2": "Rev2",
    "2pole": "2-Pole",
    "4pole": "4-Pole",
    "12bit": "12-Bit",
    "xmod": "X-Mod",
    "808": "TR-808",
    "606": "TR-606",
    "909": "TR-909",
}


def add(archive, name, data):
    # Stable timestamps and executable linker scripts, independent of umask.
    entry = ZipInfo(name)
    entry.create_system = 3
    entry.external_attr = (0o100755 if name.endswith(".sh") else 0o100644) << 16
    archive.writestr(entry, data, compress_type=ZIP_DEFLATED)


def parse_models_inc(path: Path):
    entries = []
    for raw_slug, raw_name, raw_sound in MODEL_RE.findall(path.read_text()):
        entries.append((json.loads(raw_slug), json.loads(raw_name), json.loads(raw_sound)))
    if not entries:
        raise ValueError(f"No MODEL(...) entries found in {path}")
    return entries


def read_registry(path: Path):
    sounds = [line.strip() for line in path.read_text().splitlines() if line.strip()]
    if not sounds:
        raise ValueError(f"Empty sound registry in {path}")
    seen = set()
    dups = []
    for s in sounds:
        if not s.startswith("rt_"):
            raise ValueError(f"Unexpected non-rt_ sound ID in registry: {s}")
        if s in seen:
            dups.append(s)
        seen.add(s)
    if dups:
        raise ValueError(f"Duplicate sound IDs in registry: {dups}")
    return sounds


def load_design_names(designs_path: Path):
    if not designs_path.is_file():
        return {}
    return {
        m.group(1): m.group(2)
        for m in re.finditer(
            r'Design\s*\{\s*id:\s*"([^"]+)",\s*name:\s*"([^"]+)"',
            designs_path.read_text(),
        )
    }


def format_preset_name(sound: str) -> str:
    parts = sound[3:].split("_")
    out = []
    for i, tok in enumerate(parts):
        if tok in ("808", "606", "909") and i > 0:
            out.append(tok)
        elif tok in TOKENS:
            out.append(TOKENS[tok])
        else:
            out.append(tok.capitalize())
    return " ".join(out)


def presets_catalog(registry_path: Path, inc_out: Path, json_out: Path):
    registry = read_registry(registry_path)
    local = [s for s in registry if LOCAL_RE.match(s)]
    public = [s for s in registry if not LOCAL_RE.match(s)]
    if not set(public).isdisjoint(local) or len(public) + len(local) != len(registry):
        raise AssertionError("Public/local partition does not cover registry cleanly")
    if (set(public) | set(local)) != set(registry):
        raise AssertionError("Public/local union does not match registry")

    named = parse_models_inc(Path("webclap/models.inc"))
    named_slugs = {slug for slug, _, _ in named}
    named_by_sound = {sound: name for _, name, sound in named}
    designs = load_design_names(Path("engine/designs.blood"))

    inc_lines = ["// Generated from Blood's builtin_sounds() registry.\n"]
    manifest = []
    seen_slugs = set()
    for sound in public:
        slug = "preset." + sound[3:].replace("_", "-")
        if slug in named_slugs:
            raise AssertionError(f"Preset slug collides with named model: {slug}")
        if slug in seen_slugs:
            raise AssertionError(f"Duplicate preset slug: {slug}")
        seen_slugs.add(slug)

        if sound.startswith("rt_sy_") and sound[6:] in designs:
            label = f"{designs[sound[6:]]} (Synth)"
        elif sound.startswith("rt_hy_") and sound[6:] in designs:
            label = f"{designs[sound[6:]]} (Hybrid)"
        elif sound[3:] in designs:
            label = f"{designs[sound[3:]]} (Sample)"
        elif sound in named_by_sound:
            label = named_by_sound[sound]
        else:
            label = format_preset_name(sound)

        inc_lines.append(f'MODEL({json.dumps(slug)}, {json.dumps(label)}, {json.dumps(sound)})\n')
        manifest.append(
            {
                "id": f"ai.nodetool.retake.{slug}",
                "name": f"Retake {label}",
                "sound": sound,
            }
        )

    inc_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.parent.mkdir(parents=True, exist_ok=True)
    inc_out.write_text("".join(inc_lines))
    json_out.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Generated {len(public)} public presets ({len(local)} local excluded)")


def local_catalog(registry_path: Path, json_out: Path, bank_dirs):
    registry = read_registry(registry_path)
    expected_local = [s for s in registry if LOCAL_RE.match(s)]
    expected_set = set(expected_local)
    named_slugs = {slug for slug, _, _ in parse_models_inc(Path("webclap/models.inc"))}

    manifest = []
    seen_ids = set()
    seen_sounds = set()
    for raw_dir in bank_dirs:
        bank_dir = Path(raw_dir)
        bank_file = f"Retake-{bank_dir.name}.wclap"
        for slug, name, sound in parse_models_inc(bank_dir / "models.inc"):
            if slug in named_slugs:
                raise AssertionError(f"Local slug collides with named model: {slug}")
            full_id = f"ai.nodetool.retake.{slug}"
            if full_id in seen_ids:
                raise AssertionError(f"Duplicate local plugin ID: {full_id}")
            if sound in seen_sounds:
                raise AssertionError(f"Duplicate local sound across banks: {sound}")
            seen_ids.add(full_id)
            seen_sounds.add(sound)
            manifest.append(
                {
                    "id": full_id,
                    "name": f"Retake {name}",
                    "sound": sound,
                    "file": bank_file,
                }
            )

    missing = sorted(expected_set - seen_sounds)
    extras = sorted(seen_sounds - expected_set)
    if missing or extras:
        raise AssertionError(
            f"Local bank coverage mismatch: missing={missing[:10]} ({len(missing)}), "
            f"extras={extras[:10]} ({len(extras)})"
        )
    if len(manifest) != len(expected_local):
        raise AssertionError(
            f"Local preset count mismatch: {len(manifest)} != {len(expected_local)}"
        )

    json_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Generated {len(manifest)} local presets across {len(bank_dirs)} banks")


def plugin_workspace():
    # Minimal standalone Blood workspace. Do not copy songs, native app
    # dependencies, private study recordings, generated local sources, or npm packages.
    workspace = (
        b'Workspace { members: ["song", "engine", "physical", "instruments", "webclap"], '
        b'toolchain: "0.0.29" }\n'
    )
    lock = Path("package.lock").read_text(encoding="utf-8")
    return workspace, sounds_lock(lock).encode()


def sources():
    workspace, lock = plugin_workspace()
    patterns = [
        "Makefile",
        "tools/sounds_lock.py",
        "LICENSE",
        "licenses/*",
        "song/*.blood",
        "engine/*.blood",
        "physical/*.blood",
        "physical/README.md",
        "instruments/*.blood",
        "webclap/*.blood",
        "webclap/*.sh",
        "webclap/*.c",
        "webclap/*.h",
        "webclap/models.inc",
        "webclap/export.py",
        "webclap/README.md",
        "webclap/package.json",
        "webclap/package-lock.json",
        "webclap/demo/*.mjs",
        "webclap/demo/*.html",
        "webclap/test/*.cjs",
        "webclap/test/*.mjs",
        "webclap/vendor/**/*",
        "docs/webclap/keyboard.css",
        "docs/webclap/keyboard.js",
    ]
    output.mkdir(parents=True, exist_ok=True)
    added = set()
    with ZipFile(source, "w") as archive:
        add(archive, "Retake-source/workspace.blood", workspace)
        add(archive, "Retake-source/package.lock", lock)
        for pattern in patterns:
            for path in sorted(Path().glob(pattern)):
                if not path.is_file():
                    continue
                posix = path.as_posix()
                if posix in added:
                    continue
                parts = path.parts
                if "node_modules" in parts or parts[:2] == ("webclap", "local"):
                    continue
                if parts[0] in ("assets", "studies"):
                    continue
                if path.name.startswith("local_"):
                    continue
                if path.name.endswith("_tests.blood") and path.parent.name != "webclap":
                    continue
                if path.suffix.lower() == ".wav":
                    raise AssertionError(f"Refusing to package private audio file: {posix}")
                added.add(posix)
                add(archive, "Retake-source/" + posix, path.read_bytes())
    print(f"Built {source} ({len(added)} files)")


def bundle():
    destination = output.parent / "Retake-WebCLAP.zip"
    ids = [slug for slug, _, _ in parse_models_inc(Path("webclap/models.inc"))]
    (output / "README.md").write_bytes(Path("webclap/README.md").read_bytes())
    files = [
        "Retake.wclap",
        "Retake-Presets.wclap",
        "presets.json",
        "README.md",
        "LICENSES.txt",
        source.name,
        "Audition.html",
    ]
    files.extend(f"individual/Retake-{slug}.wclap" for slug in ids)
    with ZipFile(destination, "w") as archive:
        for name in files:
            add(archive, "Retake-WebCLAP/" + name, (output / name).read_bytes())
    print(f"Built {destination}")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "workspace":
        workspace, lock = plugin_workspace()
        target = Path(sys.argv[2])
        (target / "workspace.blood").write_bytes(workspace)
        (target / "package.lock").write_bytes(lock)
    elif cmd == "source":
        sources()
    elif cmd == "bundle":
        bundle()
    elif cmd == "presets-catalog":
        presets_catalog(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    elif cmd == "local-catalog":
        local_catalog(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4:])
    else:
        raise SystemExit(f"Unknown command: {cmd}")
