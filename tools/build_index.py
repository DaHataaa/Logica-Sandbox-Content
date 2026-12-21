#!/usr/bin/env python3
"""Validate Logica-Sandbox community content and rebuild index.json."""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import quote

SPRITES = ["arrow", "getter", "bridge", "peg", "power", "not", "or", "and", "xor", "text"]
REQUIRED_COLORS = ["background", "grid", "signal_on", "arrow", "getter", "bridge", "peg",
                   "power", "not", "or", "and", "xor", "text"]
HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def fail(msg):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(1)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_meta(path: Path, kind: str):
    if not path.exists():
        return {}
    try:
        meta = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        fail(f"{path}: invalid JSON: {e}")
    if not isinstance(meta, dict):
        fail(f"{path}: metadata must be a JSON object")
    for key in ["title", "description", "author", "updated"]:
        if key in meta and not isinstance(meta[key], str):
            fail(f"{path}: '{key}' must be a string")
    if "tags" in meta:
        tags = meta["tags"]
        if not isinstance(tags, list) or any(not isinstance(t, str) for t in tags):
            fail(f"{path}: 'tags' must be a list of strings")
    if "version" in meta and not isinstance(meta["version"], int):
        fail(f"{path}: 'version' must be an integer")
    return {k: meta[k] for k in ["title", "description", "author", "tags", "version", "updated"] if k in meta}


def preview_path(root: Path, kind_dir: str, stem: str) -> str:
    p = root / "previews" / kind_dir / (stem + ".png")
    if not p.exists():
        return ""
    data = p.read_bytes()
    if len(data) < 100 or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        fail(f"{p}: preview must be a valid PNG")
    return "previews/" + kind_dir + "/" + quote(p.name)


def sanitize_filename(name: str) -> str:
    s = (name or "").strip()
    s = re.sub(r'[<>:"/\\|?*]', "_", s)
    s = re.sub(r"[. ]+$", "", s)
    return s or "circuit"


def parse_map_stats(path: Path, text: str):
    lines = text.splitlines()
    if not lines or not lines[0].strip().startswith("#LOGICMAP"):
        fail(f"{path}: map must start with #LOGICMAP")
    size = -1
    layers = -1
    for line in lines[:10]:
        s = line.strip()
        if s.startswith("size="):
            try:
                size = int(s[5:])
            except ValueError:
                fail(f"{path}: bad size=")
        elif s.startswith("layers="):
            try:
                layers = int(s[7:])
            except ValueError:
                fail(f"{path}: bad layers=")
    if size <= 0 or layers <= 0:
        fail(f"{path}: size/layers missing or invalid")
    not_c = and_c = or_c = xor_c = arrows = pegs = powers = texts = total = 0
    reading = False
    rows = 0
    for line in lines[1:]:
        s = line.strip()
        if not s:
            continue
        if s.startswith("#layer"):
            reading = True
            continue
        if s == "---":
            reading = not reading
            continue
        if not reading:
            continue
        rows += 1
        for block in s.split(" "):
            if not block or block == "0":
                continue
            total += 1
            if block.startswith("text_"):
                texts += 1
                continue
            if block == "power":
                powers += 1
                continue
            us = block.find("_")
            if us <= 0:
                continue
            name = block[:us]
            if name == "not":
                not_c += 1
            elif name == "and":
                and_c += 1
            elif name == "or":
                or_c += 1
            elif name == "xor":
                xor_c += 1
            elif name in ("arrow", "bridge", "getter"):
                arrows += 1
            elif name == "peg":
                pegs += 1
    if rows == 0:
        fail(f"{path}: no map data rows")
    logic_gates = not_c + and_c + or_c + xor_c
    transistors = not_c * 2 + and_c * 6 + or_c * 6 + xor_c * 12
    return {
        "width": size,
        "height": size,
        "layers": layers,
        "logicGates": logic_gates,
        "approxTransistors": transistors,
        "arrows": arrows,
        "pegs": pegs,
        "powers": powers,
        "texts": texts,
        "totalBlocks": total,
    }


def build_maps(root: Path):
    items = []
    folder = root / "maps"
    if not folder.is_dir():
        return items
    for p in sorted(folder.glob("*.logicmap"), key=lambda x: x.name.lower()):
        if not p.is_file():
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except Exception as e:
            fail(f"{p}: cannot read UTF-8: {e}")
        stats = parse_map_stats(p, text)
        meta = load_meta(p.with_suffix(".meta.json"), "map")
        stem = p.stem
        item = {
            "id": stem,
            "name": stem,
            "title": meta.get("title") or stem,
            "description": meta.get("description", ""),
            "author": meta.get("author") or "Community",
            "tags": meta.get("tags", []),
            "file": "maps/" + quote(p.name),
            "size": p.stat().st_size,
            "sha256": sha256_file(p),
            "version": meta.get("version", 1),
            "updated": meta.get("updated", ""),
            "preview": preview_path(root, "maps", stem),
            "stats": stats,
        }
        items.append(item)
    return items


def build_circuits(root: Path):
    items = []
    folder = root / "circuits"
    if not folder.is_dir():
        return items
    for p in sorted(folder.glob("*.logiccircuit"), key=lambda x: x.name.lower()):
        if not p.is_file():
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:
            fail(f"{p}: invalid circuit JSON: {e}")
        if not isinstance(d, dict):
            fail(f"{p}: circuit JSON must be an object")
        name = (d.get("name") or "").strip()
        if not name:
            fail(f"{p}: circuit has empty name")
        expected = sanitize_filename(name) + ".logiccircuit"
        if p.name != expected:
            fail(f"{p}: file must be named '{expected}' (circuit name is '{name}')")
        if not isinstance(d.get("blocks"), list) or not d.get("blocks"):
            fail(f"{p}: circuit has no blocks")
        width = d.get("width", 0)
        height = d.get("height", 0)
        if not isinstance(width, int) or not isinstance(height, int) or width <= 0 or height <= 0:
            fail(f"{p}: circuit has invalid width/height")
        for row in d["blocks"]:
            if not isinstance(row, list) or len(row) != width:
                fail(f"{p}: circuit block row has wrong width")
        ports = d.get("ports") or []
        if not isinstance(ports, list):
            fail(f"{p}: invalid ports list")
        inputs = sum(1 for x in ports if isinstance(x, dict) and x.get("kind") == "IN")
        outputs = sum(1 for x in ports if isinstance(x, dict) and x.get("kind") == "OUT")
        extra = d.get("extraLayers") or []
        layers = 1 + (len(extra) if isinstance(extra, list) else 0)
        meta = load_meta(p.with_suffix(".meta.json"), "circuit")
        cid = (d.get("id") or "").strip() or p.stem
        item = {
            "id": cid,
            "name": name,
            "title": meta.get("title") or name,
            "description": meta.get("description") or (d.get("description") or "").strip(),
            "author": meta.get("author") or "Community",
            "tags": meta.get("tags", []),
            "file": "circuits/" + quote(p.name),
            "size": p.stat().st_size,
            "sha256": sha256_file(p),
            "version": meta.get("version", 1),
            "updated": meta.get("updated", ""),
            "preview": preview_path(root, "circuits", p.stem),
            "stats": {
                "width": width,
                "height": height,
                "layers": layers,
                "ports": len(ports),
                "inputs": inputs,
                "outputs": outputs,
                "label": (d.get("label") or "").strip(),
            },
        }
        items.append(item)
    return items


def build_scripts(root: Path):
    items = []
    folder = root / "scripts"
    if not folder.is_dir():
        return items
    for p in sorted(folder.glob("*.logicscript"), key=lambda x: x.name.lower()):
        if not p.is_file():
            continue
        try:
            data = p.read_bytes()
            text = data.decode("utf-8")
        except Exception as e:
            fail(f"{p}: cannot read UTF-8: {e}")
        if b"\x00" in data or not text.strip():
            fail(f"{p}: script must be a non-empty text file")
        meta = load_meta(p.with_suffix(".meta.json"), "script")
        stem = p.stem
        item = {
            "id": stem,
            "name": stem,
            "title": meta.get("title") or stem,
            "description": meta.get("description", ""),
            "author": meta.get("author") or "Community",
            "tags": meta.get("tags", []),
            "file": "scripts/" + quote(p.name),
            "size": p.stat().st_size,
            "sha256": sha256_file(p),
            "version": meta.get("version", 1),
            "updated": meta.get("updated", ""),
            "preview": preview_path(root, "scripts", stem),
            "stats": {"lines": len(text.splitlines())},
        }
        items.append(item)
    return items


def build_texturepacks(root: Path):
    items = []
    folder = root / "texturepacks"
    if not folder.is_dir():
        return items
    for d in sorted([x for x in folder.iterdir() if x.is_dir() and not x.name.startswith(".")],
                    key=lambda x: x.name.lower()):
        colors_path = d / "colors.json"
        if not colors_path.exists():
            fail(f"{d}: colors.json is required")
        try:
            colors = json.loads(colors_path.read_text(encoding="utf-8"))
        except Exception as e:
            fail(f"{colors_path}: invalid JSON: {e}")
        if not isinstance(colors, dict):
            fail(f"{colors_path}: must be a JSON object")
        for key in REQUIRED_COLORS:
            val = colors.get(key)
            if not isinstance(val, str) or not HEX_RE.match(val):
                fail(f"{colors_path}: color '{key}' must be #RRGGBB")
        for s in SPRITES:
            sp = d / (s + ".png")
            if not sp.exists():
                fail(f"{d}: missing sprite {s}.png")
            if sp.stat().st_size == 0:
                fail(f"{d}: sprite {s}.png is empty")
        files = []
        total = 0
        digest_src = []
        for f in sorted([x for x in d.rglob("*") if x.is_file()], key=lambda x: x.relative_to(d).as_posix()):
            rel = f.relative_to(d).as_posix()
            fsha = sha256_file(f)
            size = f.stat().st_size
            total += size
            files.append({"path": rel, "size": size, "sha256": fsha})
            digest_src.append(rel + ":" + fsha)
        pack_sha = sha256_bytes(("\n".join(digest_src) + "\n").encode("utf-8"))
        meta = load_meta(folder / (d.name + ".meta.json"), "texturepack")
        author = meta.get("author") or colors.get("author") or "Community"
        if author == "Unknown":
            author = "Community"
        item = {
            "id": d.name,
            "name": d.name,
            "title": meta.get("title") or d.name,
            "description": meta.get("description", ""),
            "author": author,
            "tags": meta.get("tags", []),
            "dir": "texturepacks/" + quote(d.name),
            "size": total,
            "sha256": pack_sha,
            "version": meta.get("version", 1),
            "updated": meta.get("updated", ""),
            "preview": preview_path(root, "texturepacks", d.name),
            "colors": {k: colors[k] for k in REQUIRED_COLORS},
            "sprites": list(SPRITES),
            "files": files,
        }
        items.append(item)
    return items


def build_index(root: Path):
    return {
        "schema": 1,
        "maps": build_maps(root),
        "circuits": build_circuits(root),
        "scripts": build_scripts(root),
        "texturepacks": build_texturepacks(root),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    root = Path(args.root).resolve()
    index = build_index(root)
    text = json.dumps(index, ensure_ascii=False, indent=2) + "\n"
    out = root / "index.json"
    if args.check:
        old = out.read_text(encoding="utf-8") if out.exists() else ""
        if old != text:
            print("index.json is out of date. Run: python tools/build_index.py", file=sys.stderr)
            sys.exit(1)
        print("index.json is up to date")
        return
    out.write_text(text, encoding="utf-8", newline="\n")
    print(f"index.json: {len(index['maps'])} maps, {len(index['circuits'])} circuits, "
          f"{len(index['scripts'])} scripts, {len(index['texturepacks'])} texture packs")


if __name__ == "__main__":
    main()
