#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cs3decrypter.py - unpack CloudStream .cs3 plugins and decrypt their payloads.

A `.cs3` file is a ZIP archive that contains `manifest.json`, `classes.dex`
and resources.  It is NOT encrypted as a container.  What *is* encrypted is
the data some providers download (playlists, JSON channel/event lists).

This tool:

  * inspects and extracts .cs3 archives
  * optionally decompiles classes.dex to Java with jadx
  * extracts the embedded crypto constants from the DEX
  * decrypts PlayZTV / CNCVerse payloads in pure Python
    (native / primary / fallback AES-CBC + XOR and per-category XOR keys)
  * can resolve the current PlayZTV base URL from Firebase and walk the
    categories to download a decrypted playlist

Examples
--------
    python3 cs3decrypter.py info PlayZTVProvider.cs3
    python3 cs3decrypter.py extract PlayZTVProvider.cs3 -o PlayZTV --decompile
    python3 cs3decrypter.py keys PlayZTVProvider.cs3
    python3 cs3decrypter.py fetch https://playztv.space/categories.txt -o categories.json
    python3 cs3decrypter.py fetch https://m3u-tvb2.pages.dev/boomtbb.txt --xor-key Nx123OTT0923J129 -o boom.m3u
    python3 cs3decrypter.py categories
    python3 cs3decrypter.py category --index 12 -o channels.m3u
    python3 cs3decrypter.py selftest
    python3 cs3decrypter.py doctor

Requires: Python 3.9+, `cryptography`.  jadx is only needed for --decompile.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

try:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
except ImportError:  # pragma: no cover - handled at runtime
    Cipher = None  # type: ignore[assignment]

__version__ = "1.0.0"
USER_AGENT = "Dalvik/2.1.0 (Linux; U; Android 10; SM-A505F)"

# ---------------------------------------------------------------------------
# PlayZTV / CNCVerse constants (PlayZTVProvider.cs3, build 2026-11-25)
# ---------------------------------------------------------------------------

NATIVE_KEY = b"cz14RStkN01PVE5w"
NATIVE_IV = b"WTlEvckd2UR41sdk"
PRIMARY_KEY = b"b/1jml5nk4x5k7pN"
PRIMARY_IV = b"14nMk8mN5Kl5KL7l"
FALLBACK_KEY = b"m5Kl5nk4xK1kN7pN"
FALLBACK_IV = b"k5K4nM8mKlNL7l15"

XOR_KEY = b"7hshXvxE74K7mP2xQ9vL"
CATEGORY_XOR_SUFFIX = "K7mP2xQ9vL"

SUB_FROM = "aAbBcCdDeEfFgGhHiIjJkKlLmMnNoOpPqQrRsStTuUvVwWxXyYzZ"
SUB_TO = "fFgGjJkKaApPbBmMoOzZeEnNcCdDrRqQtTvVuUxXhHiIwWyYlLsS"

# Base URLs known to be used by the current plugin.  The live one is resolved
# from Firebase when possible.
KNOWN_BASE_URLS = [
    "https://playztv.space",
    "https://tourniquest.site",
    "https://playztv2828.store",
    "https://adsflw.xyz",
]

FIREBASE_REMOTE_CONFIG_URL = (
    "https://firebaseremoteconfig.googleapis.com/v1/projects/516859456626/"
    "namespaces/firebase:fetch"
)
FIREBASE_API_KEY = "AIzaSyDKRqLlbaZBIpHzLBiQTUrJqr3gN-nDWWc"
FIREBASE_BODY = {
    "appInstanceIdToken": "",
    "appId": "1:516859456626:android:12a75869902c4f8a6826eb",
    "countryCode": "US",
    "languageCode": "en-US",
    "platformVersion": "30",
    "timeZone": "UTC",
    "appVersion": "2.1",
    "appBuild": "4",
    "packageName": "com.playz.tv",
    "sdkVersion": "22.1.0",
    "analyticsUserProperties": {},
}

CONTENT_MARKERS = ("#EXTM3U", "#EXTINF", "#KODIPROP", "{", "[", "<", '"')

JADX_VERSION = "1.5.7"
JADX_URL = (
    f"https://github.com/skylot/jadx/releases/download/v{JADX_VERSION}/"
    f"jadx-{JADX_VERSION}.zip"
)


class DecryptError(RuntimeError):
    pass


def eprint(*args: object, **kwargs: object) -> None:
    print(*args, file=sys.stderr, **kwargs)


def human_size(n: int) -> str:
    for unit in ("B", "KiB", "MiB", "GiB"):
        if n < 1024 or unit == "GiB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024.0
    return f"{n:.1f} GiB"


# ---------------------------------------------------------------------------
# Base64 / AES / XOR primitives
# ---------------------------------------------------------------------------


def b64decode_loose(value: str) -> bytes:
    """Mimic Base64.decode(normalizeBase64(value), DEFAULT)."""
    s = re.sub(r"\s+", "", value)
    s = s.replace("-", "+").replace("_", "/")
    s += "=" * (-len(s) % 4)
    return base64.b64decode(s)


def b64encode(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")


def pkcs7_unpad(data: bytes) -> Optional[bytes]:
    if not data or len(data) % 16:
        return None
    pad = data[-1]
    if pad < 1 or pad > 16 or data[-pad:] != bytes([pad]) * pad:
        return None
    return data[:-pad]


def pkcs7_pad(data: bytes) -> bytes:
    pad = 16 - (len(data) % 16)
    return data + bytes([pad]) * pad


def _aes_cbc(data: bytes, key: bytes, iv: bytes, encrypt: bool) -> bytes:
    if Cipher is None:
        raise DecryptError(
            "The 'cryptography' package is required. Install it with: "
            "pip install cryptography"
        )
    if len(key) != 16 or len(iv) != 16 or len(data) % 16:
        raise DecryptError("Invalid AES key/IV/ciphertext size")
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    ctx = cipher.encryptor() if encrypt else cipher.decryptor()
    return ctx.update(data) + ctx.finalize()


def aes_cbc_decrypt(data: bytes, key: bytes, iv: bytes) -> bytes:
    return _aes_cbc(data, key, iv, encrypt=False)


def aes_cbc_encrypt(data: bytes, key: bytes, iv: bytes) -> bytes:
    return _aes_cbc(pkcs7_pad(data), key, iv, encrypt=True)


def xor_bytes(data: bytes, key: bytes) -> bytes:
    if not key:
        raise DecryptError("Empty XOR key")
    return bytes(b ^ key[i % len(key)] for i, b in enumerate(data))


def swap_adjacent_pairs(data: bytes) -> bytes:
    out = bytearray(data)
    for i in range(0, len(out) - 1, 2):
        out[i], out[i + 1] = out[i + 1], out[i]
    return bytes(out)


def substitute(text: str, source: str, target: str) -> str:
    return text.translate(str.maketrans(source, target))


# ---------------------------------------------------------------------------
# Payload decryption
# ---------------------------------------------------------------------------


@dataclass
class KeyPair:
    key: bytes
    iv: bytes
    label: str = ""


@dataclass
class CryptoProfile:
    pairs: list[KeyPair] = field(default_factory=list)
    xor_key: bytes = XOR_KEY
    category_suffix: str = CATEGORY_XOR_SUFFIX
    sub_from: str = SUB_FROM
    sub_to: str = SUB_TO
    dex_candidates: list[tuple[int, str]] = field(default_factory=list)
    source: str = "built-in"


def default_profile() -> CryptoProfile:
    return CryptoProfile(
        pairs=[
            KeyPair(NATIVE_KEY, NATIVE_IV, "native"),
            KeyPair(PRIMARY_KEY, PRIMARY_IV, "primary"),
            KeyPair(FALLBACK_KEY, FALLBACK_IV, "fallback"),
        ]
    )


def _valid_payload(text: str) -> bool:
    t = text.strip()
    if not t:
        return False
    if t.startswith(("{", "[")):
        try:
            json.loads(t)
            return True
        except Exception:
            return False
    if t.startswith(("#EXTM3U", "#EXTINF", "#KODIPROP", "<")):
        return True
    if t.startswith('"') and t.endswith('"') and len(t) > 1:
        return True
    return False


def _decode_aes_text(data: bytes, pair: KeyPair) -> Optional[str]:
    try:
        plain = pkcs7_unpad(aes_cbc_decrypt(data, pair.key, pair.iv))
    except Exception:
        return None
    if plain is None:
        return None
    try:
        text = plain.decode("utf-8")
    except UnicodeDecodeError:
        return None
    return text if _valid_payload(text) else None


def strategy_native(payload: str, pair: KeyPair) -> Optional[str]:
    try:
        raw = b64decode_loose(payload)
        transformed = swap_adjacent_pairs(raw[::-1])
        inner = transformed.decode("ascii")
        data = b64decode_loose(inner)
    except Exception:
        return None
    return _decode_aes_text(data, pair)


def strategy_primary(
    payload: str, pair: KeyPair, profile: CryptoProfile, reverse: bool = False
) -> Optional[str]:
    try:
        if reverse:
            text = substitute(payload, profile.sub_from, profile.sub_to)
        else:
            text = substitute(payload, profile.sub_to, profile.sub_from)
        data = b64decode_loose(text)
        inner = data.decode("ascii")
        data = b64decode_loose(inner)
    except Exception:
        return None
    return _decode_aes_text(data, pair)


def strategy_fallback(payload: str, pair: KeyPair) -> Optional[str]:
    try:
        data = b64decode_loose(payload)
    except Exception:
        return None
    return _decode_aes_text(data, pair)


def strategy_xor(payload: str, key: bytes) -> Optional[str]:
    try:
        data = b64decode_loose(payload)
        text = xor_bytes(data, key).decode("utf-8")
    except Exception:
        return None
    return text if _valid_payload(text) else None


STRATEGIES = ("native", "primary", "fallback", "xor", "category")


def _attempts(
    profile: CryptoProfile,
    extra_pairs: Iterable[tuple[bytes, bytes]] = (),
    deep: bool = False,
) -> list[KeyPair]:
    pairs = list(profile.pairs)
    seen = {(p.key, p.iv) for p in pairs}
    for key, iv in extra_pairs:
        if len(key) == 16 and len(iv) == 16 and (key, iv) not in seen:
            pairs.append(KeyPair(key, iv, "cli"))
            seen.add((key, iv))
    if deep and profile.dex_candidates:
        cands = [s.encode("utf-8", "ignore") for _, s in profile.dex_candidates]
        cands = [c for c in cands if len(c) == 16]
        for i, key in enumerate(cands):
            for j, iv in enumerate(cands):
                if i != j and (key, iv) not in seen:
                    pairs.append(KeyPair(key, iv, f"dex[{i}/{j}]"))
                    seen.add((key, iv))
    return pairs


def decrypt_payload(
    payload: str,
    profile: Optional[CryptoProfile] = None,
    strategy: str = "auto",
    xor_key: Optional[str] = None,
    extra_pairs: Iterable[tuple[bytes, bytes]] = (),
    deep: bool = False,
    quiet: bool = False,
) -> tuple[str, str]:
    """Decrypt one payload.  Returns (plaintext, description)."""
    profile = profile or default_profile()
    payload = payload.strip()
    if not payload:
        raise DecryptError("Empty payload")

    # Already plaintext?
    if payload.startswith(("#EXTM3U", "#EXTINF", "#KODIPROP", "{", "[")):
        return payload, "plaintext (no decryption needed)"

    pairs = _attempts(profile, extra_pairs, deep=deep)
    category_keys: list[tuple[bytes, str]] = []
    if xor_key:
        raw_key = xor_key.encode("utf-8")
        category_keys.append((raw_key + profile.category_suffix.encode(), f"category xor ({xor_key})"))
        category_keys.append((raw_key, f"xor ({xor_key})"))

    def try_category() -> Optional[tuple[str, str]]:
        for key, desc in category_keys:
            text = strategy_xor(payload, key)
            if text is not None:
                return text, desc
        return None

    if strategy in ("auto", "category"):
        if category_keys:
            got = try_category()
            if got:
                return got
        if strategy == "category":
            raise DecryptError(
                "Category decryption needs --xor-key (the category 'xorKey')."
            )

    if strategy in ("auto", "native"):
        for pair in pairs:
            text = strategy_native(payload, pair)
            if text is not None:
                return text, f"native AES-CBC ({pair.label})"

    if strategy in ("auto", "primary"):
        for pair in pairs:
            for reverse in (False, True):
                text = strategy_primary(payload, pair, profile, reverse=reverse)
                if text is not None:
                    suffix = " reversed" if reverse else ""
                    return text, f"primary AES-CBC{suffix} ({pair.label})"

    if strategy in ("auto", "fallback"):
        for pair in pairs:
            text = strategy_fallback(payload, pair)
            if text is not None:
                return text, f"fallback AES-CBC ({pair.label})"

    if strategy in ("auto", "xor"):
        keys: list[tuple[bytes, str]] = [(profile.xor_key, "xor (built-in key)")]
        keys += category_keys
        for key, desc in keys:
            text = strategy_xor(payload, key)
            if text is not None:
                return text, desc

    raise DecryptError("All decryption strategies failed.")


# ---------------------------------------------------------------------------
# .cs3 archive / DEX inspection
# ---------------------------------------------------------------------------


def open_cs3(path: Path) -> zipfile.ZipFile:
    try:
        zf = zipfile.ZipFile(path)
    except zipfile.BadZipFile as exc:
        raise DecryptError(f"{path} is not a valid .cs3 (ZIP) file") from exc
    return zf


def read_manifest(zf: zipfile.ZipFile) -> dict:
    try:
        return json.loads(zf.read("manifest.json").decode("utf-8"))
    except (KeyError, json.JSONDecodeError):
        return {}


def read_dex(zf: zipfile.ZipFile) -> Optional[bytes]:
    names = sorted(n for n in zf.namelist() if re.fullmatch(r"classes\d*\.dex", n))
    if not names:
        return None
    return zf.read(names[0])


def safe_extract(zf: zipfile.ZipFile, dest: Path) -> list[str]:
    dest = dest.resolve()
    written: list[str] = []
    for info in zf.infolist():
        target = (dest / info.filename).resolve()
        if not str(target).startswith(str(dest) + os.sep) and target != dest:
            raise DecryptError(f"Unsafe path in archive: {info.filename}")
        if info.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        with zf.open(info) as src, open(target, "wb") as out:
            shutil.copyfileobj(src, out)
        written.append(info.filename)
    return written


def _u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def _uleb128(data: bytes, offset: int) -> tuple[int, int]:
    result = 0
    shift = 0
    while True:
        if offset >= len(data):
            raise ValueError("truncated uleb128")
        b = data[offset]
        offset += 1
        result |= (b & 0x7F) << shift
        if not b & 0x80:
            return result, offset
        shift += 7
        if shift > 35:
            raise ValueError("invalid uleb128")


def _mutf8_decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raw = raw.replace(b"\xc0\x80", b"\x00")
        try:
            return raw.decode("utf-8", "surrogatepass")
        except UnicodeDecodeError:
            return raw.decode("utf-8", "replace")


def dex_strings(data: bytes) -> list[tuple[int, str]]:
    """Return (string_data_offset, text) for every string in a DEX file."""
    if not data.startswith(b"dex\n"):
        raise DecryptError("Not a DEX file")
    count = _u32(data, 0x38)
    table = _u32(data, 0x3C)
    if table + count * 4 > len(data):
        raise DecryptError("Corrupt DEX string table")
    items: list[tuple[int, str]] = []
    for i in range(count):
        str_off = _u32(data, table + i * 4)
        try:
            _, pos = _uleb128(data, str_off)
            end = data.index(b"\x00", pos)
        except (ValueError, IndexError):
            continue
        items.append((str_off, _mutf8_decode(data[pos:end])))
    items.sort(key=lambda item: item[0])
    return items


def _printable(data: bytes) -> bool:
    return bool(data) and all(32 <= b < 127 for b in data)


# Header of a DEX fill-array-data-payload holding exactly 16 one-byte elements.
# PlayZTVCryptoUtils stores its AES keys and IVs this way.
FILL_ARRAY_16 = b"\x00\x03\x01\x00\x10\x00\x00\x00"


def dex_fill_array_keys(dex: bytes) -> list[tuple[int, str]]:
    """Extract 16-byte byte-array literals stored in DEX fill-array-data."""
    found: list[tuple[int, str]] = []
    for match in re.finditer(re.escape(FILL_ARRAY_16), dex):
        start = match.end()
        raw = dex[start:start + 16]
        if len(raw) == 16 and _printable(raw):
            found.append((start, raw.decode("ascii")))
    return found


def crypto_candidates(strings: Iterable[tuple[int, str]]) -> list[tuple[int, str]]:
    """16-byte printable strings are AES key/IV candidates."""
    result = []
    for offset, text in strings:
        try:
            raw = text.encode("utf-8")
        except UnicodeEncodeError:
            continue
        if len(raw) == 16 and _printable(raw):
            result.append((offset, text))
    return result


def profile_from_dex(dex: bytes) -> CryptoProfile:
    strings = dex_strings(dex)
    values = {text for _, text in strings}
    fill_keys = dex_fill_array_keys(dex)
    candidates = sorted(fill_keys + crypto_candidates(strings), key=lambda item: item[0])

    # The static initializer stores the pairs in this order:
    # NATIVE_KEY, NATIVE_IV, PRIMARY_KEY, PRIMARY_IV, FALLBACK_KEY, FALLBACK_IV
    pairs: list[KeyPair] = []
    if len(fill_keys) >= 6:
        for index, label in enumerate(("native", "primary", "fallback")):
            key = fill_keys[index * 2][1].encode("ascii")
            iv = fill_keys[index * 2 + 1][1].encode("ascii")
            pairs.append(KeyPair(key, iv, label))
        source = "DEX fill-array"
    else:
        pairs = [
            KeyPair(NATIVE_KEY, NATIVE_IV, "native"),
            KeyPair(PRIMARY_KEY, PRIMARY_IV, "primary"),
            KeyPair(FALLBACK_KEY, FALLBACK_IV, "fallback"),
        ]
        source = "built-in"

    profile = CryptoProfile(
        pairs=pairs,
        dex_candidates=candidates,
        sub_from=SUB_FROM if SUB_FROM in values else SUB_FROM,
        sub_to=SUB_TO if SUB_TO in values else SUB_TO,
        source=source,
    )
    if XOR_KEY.decode() in values:
        profile.xor_key = XOR_KEY
    if CATEGORY_XOR_SUFFIX in values:
        profile.category_suffix = CATEGORY_XOR_SUFFIX
    return profile


def load_profile(cs3: Optional[Path]) -> CryptoProfile:
    if cs3 is None:
        return default_profile()
    with open_cs3(cs3) as zf:
        dex = read_dex(zf)
    if dex is None:
        return default_profile()
    return profile_from_dex(dex)


# ---------------------------------------------------------------------------
# Network helpers
# ---------------------------------------------------------------------------


def http_request(
    url: str,
    data: Optional[bytes] = None,
    headers: Optional[dict[str, str]] = None,
    timeout: int = 30,
) -> bytes:
    hdrs = {
        "User-Agent": USER_AGENT,
        "Accept": "*/*",
        "Accept-Encoding": "identity",
    }
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_text(url: str, timeout: int = 30) -> str:
    return http_request(url, timeout=timeout).decode("utf-8", "replace")


def resolve_base_url(timeout: int = 20) -> str:
    """Ask Firebase Remote Config for the current PlayZTV api_url."""
    body = dict(FIREBASE_BODY)
    body["appInstanceId"] = uuid.uuid4().hex
    try:
        raw = http_request(
            FIREBASE_REMOTE_CONFIG_URL,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "X-Android-Package": "com.playz.tv",
                "X-Goog-Api-Key": FIREBASE_API_KEY,
                "X-Google-GFE-Can-Retry": "yes",
                "User-Agent": "okhttp/4.12.0",
            },
            timeout=timeout,
        )
        payload = json.loads(raw.decode("utf-8"))
        url = (payload.get("entries") or {}).get("api_url")
        if url:
            return url.rstrip("/")
    except Exception as exc:  # noqa: BLE001 - best effort
        eprint(f"[!] Firebase lookup failed ({exc}); using known base URLs")
    for candidate in KNOWN_BASE_URLS:
        try:
            if http_request(candidate + "/categories.txt", timeout=10):
                return candidate
        except Exception:
            continue
    return KNOWN_BASE_URLS[0]


def categories_url(base_or_url: Optional[str]) -> tuple[str, str]:
    if not base_or_url:
        base = resolve_base_url()
    elif base_or_url.rstrip("/").endswith("categories.txt"):
        base = base_or_url.rsplit("/", 1)[0]
        return base_or_url, base
    else:
        base = base_or_url.rstrip("/")
    return base + "/categories.txt", base


def absolutize(base: str, path: str) -> str:
    if path.startswith(("http://", "https://")):
        return path
    return urllib.parse.urljoin(base.rstrip("/") + "/", path)


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def cmd_info(args: argparse.Namespace) -> int:
    path = Path(args.file)
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    with open_cs3(path) as zf:
        manifest = read_manifest(zf)
        infos = zf.infolist()
        dex = read_dex(zf)

    print(f"File      : {path}")
    print(f"Size      : {len(data)} bytes ({human_size(len(data))})")
    print(f"SHA-256   : {digest}")
    print(f"Manifest  : {json.dumps(manifest, indent=2)}")
    print("Contents  :")
    for info in infos:
        print(f"  {human_size(info.file_size):>10}  {info.filename}")
    if dex is not None:
        strings = dex_strings(dex)
        candidates = crypto_candidates(strings)
        print(f"DEX       : {len(dex)} bytes, {len(strings)} strings, "
              f"{len(candidates)} 16-byte candidates")
        profile = profile_from_dex(dex)
        known = sum(1 for p in profile.pairs if p.key in dex and p.iv in dex)
        if known:
            print(f"Crypto    : PlayZTV profile detected ({known}/3 AES key pairs)")
    return 0


def cmd_extract(args: argparse.Namespace) -> int:
    src = Path(args.file)
    dest = Path(args.out) if args.out else Path(src.stem + "_unpacked")
    if dest.exists() and any(dest.iterdir()) and not args.force:
        raise DecryptError(f"{dest} already exists (use --force to overwrite)")
    dest.mkdir(parents=True, exist_ok=True)

    with open_cs3(src) as zf:
        written = safe_extract(zf, dest)
        manifest = read_manifest(zf)

    print(f"[+] Extracted {len(written)} files to {dest}")
    print(f"    plugin class: {manifest.get('pluginClassName', '?')}")
    print(f"    name        : {manifest.get('name', '?')}")
    print(f"    version     : {manifest.get('version', '?')}")

    if args.decompile:
        dex = dest / "classes.dex"
        if not dex.exists():
            raise DecryptError("classes.dex not found in archive")
        jadx = ensure_jadx(args.jadx, allow_download=not args.no_download)
        out_dir = dest / "sources"
        print(f"[+] Decompiling with {jadx} ...")
        proc = subprocess.run(
            [jadx, "-d", str(out_dir), "-f", "--no-res", str(dex)],
            text=True,
            capture_output=True,
        )
        if proc.returncode != 0:
            eprint(proc.stdout)
            eprint(proc.stderr)
            raise DecryptError(f"jadx failed with exit code {proc.returncode}")
        java_files = list(out_dir.rglob("*.java"))
        print(f"[+] Decompiled {len(java_files)} Java files to {out_dir}")
    return 0


def find_jadx(explicit: Optional[str] = None) -> Optional[str]:
    if explicit:
        return explicit if Path(explicit).exists() else None
    found = shutil.which("jadx")
    if found:
        return found
    cache = Path.home() / ".cache" / "cs3decrypter" / "jadx" / "bin" / "jadx"
    if cache.exists():
        return str(cache)
    return None


def ensure_jadx(explicit: Optional[str], allow_download: bool = True) -> str:
    found = find_jadx(explicit)
    if found:
        return found
    if not allow_download:
        raise DecryptError(
            "jadx not found. Install it from https://github.com/skylot/jadx "
            "or pass --jadx /path/to/jadx."
        )
    cache_dir = Path.home() / ".cache" / "cs3decrypter"
    cache_dir.mkdir(parents=True, exist_ok=True)
    eprint(f"[+] jadx not found; downloading {JADX_VERSION} ...")
    archive = http_request(JADX_URL, timeout=120)
    with zipfile.ZipFile(io.BytesIO(archive)) as zf:
        zf.extractall(cache_dir)
    jadx = cache_dir / "bin" / "jadx"
    if not jadx.exists():
        raise DecryptError("Unexpected jadx archive layout")
    jadx.chmod(jadx.stat().st_mode | 0o111)
    return str(jadx)


def _dex_from_args(path: Path) -> bytes:
    if path.suffix.lower() == ".dex":
        return path.read_bytes()
    with open_cs3(path) as zf:
        dex = read_dex(zf)
    if dex is None:
        raise DecryptError("No classes.dex found")
    return dex


def cmd_keys(args: argparse.Namespace) -> int:
    path = Path(args.file)
    dex = _dex_from_args(path)
    strings = dex_strings(dex)
    profile = profile_from_dex(dex)
    candidates = profile.dex_candidates
    fill_keys = dex_fill_array_keys(dex)

    print(f"File        : {path}")
    print(f"DEX strings : {len(strings)}")
    print(f"Candidates  : {len(candidates)} printable 16-byte strings")
    print()
    print("PlayZTV / CNCVerse profile:")
    for pair in profile.pairs:
        print(f"  {pair.label:<8} key = {pair.key.decode('ascii')}  iv = {pair.iv.decode('ascii')}")
    print(f"  xor key  = {profile.xor_key.decode('ascii', 'replace')}")
    print(f"  cat suffix = {profile.category_suffix}")
    print(f"  sub_from = {profile.sub_from}")
    print(f"  sub_to   = {profile.sub_to}")
    print()
    if fill_keys:
        labels = {}
        for pair in profile.pairs:
            labels[pair.key] = f"{pair.label.upper()}_KEY"
            labels[pair.iv] = f"{pair.label.upper()}_IV"
        print("AES constants stored in DEX fill-array-data:")
        for offset, text in fill_keys:
            tag = labels.get(text.encode("ascii"), "")
            print(f"  0x{offset:06x}  {text!r}" + (f"  <{tag}>" if tag else ""))
        print()
    known = {p.key: f"{p.label}_KEY" for p in profile.pairs}
    known.update({p.iv: f"{p.label}_IV" for p in profile.pairs})
    shown = candidates if args.all else candidates[:20]
    print(f"16-byte string candidates (DEX data order, {len(shown)}/{len(candidates)}):")
    for offset, text in shown:
        tag = known.get(text.encode("utf-8"), "")
        print(f"  0x{offset:06x}  {text!r}" + (f"  <{tag}>" if tag else ""))
    if len(shown) < len(candidates):
        print("  ... use --all to show the rest")
    if profile.xor_key.decode("ascii", "replace") in {t for _, t in strings}:
        print("\nXOR key constant found in DEX.")
    if profile.category_suffix in {t for _, t in strings}:
        print("Category XOR suffix found in DEX.")
    return 0


def _guess_extra_pairs(args: argparse.Namespace) -> list[tuple[bytes, bytes]]:
    pairs: list[tuple[bytes, bytes]] = []
    if args.key:
        key = args.key.encode()
        if args.iv:
            pairs.append((key, args.iv.encode()))
        elif len(key) in (16, 24, 32):
            pairs.append((key, key[:16]))
    return pairs


def _output(text: str, out: Optional[str], pretty: bool) -> None:
    if pretty:
        try:
            text = json.dumps(json.loads(text), indent=2, ensure_ascii=False)
        except Exception:
            pass
    if out:
        Path(out).write_text(text, encoding="utf-8")
        print(f"[+] Wrote {len(text)} chars to {out}", file=sys.stderr)
    else:
        print(text)


def cmd_decrypt(args: argparse.Namespace) -> int:
    if args.file:
        payload = Path(args.file).read_text(encoding="utf-8", errors="replace")
    elif args.payload and args.payload != "-":
        payload = args.payload
    elif not sys.stdin.isatty():
        payload = sys.stdin.read()
    else:
        raise DecryptError("Provide a payload argument, --file or pipe it on stdin")

    profile = load_profile(Path(args.cs3) if args.cs3 else None)
    text, method = decrypt_payload(
        payload,
        profile=profile,
        strategy=args.strategy,
        xor_key=args.xor_key,
        extra_pairs=_guess_extra_pairs(args),
        deep=args.deep,
    )
    if not args.quiet:
        eprint(f"[+] {method}")
    _output(text, args.out, args.pretty)
    return 0


def cmd_fetch(args: argparse.Namespace) -> int:
    url = args.url
    if not url.startswith(("http://", "https://")):
        url = absolutize(resolve_base_url(), url)
    raw = http_request(url, timeout=args.timeout)
    payload = raw.decode("utf-8", "replace")

    profile = load_profile(Path(args.cs3) if args.cs3 else None)
    if payload.lstrip().startswith(("#EXTM3U", "#EXTINF", "{", "[")):
        text, method = payload, "plaintext response"
    else:
        text, method = decrypt_payload(
            payload,
            profile=profile,
            strategy=args.strategy,
            xor_key=args.xor_key,
            extra_pairs=_guess_extra_pairs(args),
            deep=args.deep,
        )
    if not args.quiet:
        eprint(f"[+] {url}")
        eprint(f"[+] {method}")
    _output(text, args.out, args.pretty)
    return 0


def decrypt_categories(base_or_url: Optional[str], profile: CryptoProfile) -> tuple[list[dict], str]:
    url, base = categories_url(base_or_url)
    payload = fetch_text(url)
    if payload.lstrip().startswith(("#EXTM3U", "[", "{")):
        text, method = payload, "plaintext response"
    else:
        text, method = decrypt_payload(payload, profile=profile)
    data = json.loads(text)
    cats: list[dict] = []
    for item in data:
        inner = item.get("cat") if isinstance(item, dict) else None
        if isinstance(inner, str):
            try:
                entry = json.loads(inner)
            except json.JSONDecodeError:
                continue
        elif isinstance(inner, dict):
            entry = inner
        else:
            entry = item if isinstance(item, dict) else {}
        entry["_api"] = entry.get("api")
        entry["_url"] = absolutize(base, entry.get("api") or "") if entry.get("api") else ""
        cats.append(entry)
    return cats, method


def cmd_categories(args: argparse.Namespace) -> int:
    profile = load_profile(Path(args.cs3) if args.cs3 else None)
    cats, method = decrypt_categories(args.url, profile)
    if not args.quiet:
        eprint(f"[+] {len(cats)} categories ({method})")
    if args.json:
        print(json.dumps(cats, indent=2, ensure_ascii=False))
        return 0
    print(f"{'#':>3}  {'Name':<28} {'Type':<7} {'xorKey':<18} API")
    for i, c in enumerate(cats):
        name = (c.get("name") or "")[:28]
        typ = (c.get("type") or "")[:7]
        xor = (c.get("xorKey") or "")[:18]
        print(f"{i:>3}  {name:<28} {typ:<7} {xor:<18} {c.get('_url') or c.get('_api') or ''}")
    return 0


def cmd_category(args: argparse.Namespace) -> int:
    profile = load_profile(Path(args.cs3) if args.cs3 else None)
    cats, _ = decrypt_categories(args.url, profile)
    if not 0 <= args.index < len(cats):
        raise DecryptError(f"Index {args.index} out of range (0..{len(cats) - 1})")
    cat = cats[args.index]
    api = cat.get("_url") or cat.get("_api")
    if not api:
        raise DecryptError(f"Category {args.index} has no API URL")
    xor_key = cat.get("xorKey") or ""
    if not args.quiet:
        eprint(f"[+] Category: {cat.get('name')}  ({api})")
        eprint(f"[+] xorKey  : {xor_key or '(none)'}")
    raw = http_request(api, timeout=args.timeout)
    payload = raw.decode("utf-8", "replace")
    if payload.lstrip().startswith(("#EXTM3U", "#EXTINF", "{", "[")):
        text, method = payload, "plaintext response"
    else:
        text, method = decrypt_payload(
            payload,
            profile=profile,
            xor_key=xor_key or None,
            strategy="auto",
        )
    if not args.quiet:
        eprint(f"[+] {method}")
    _output(text, args.out, args.pretty)
    return 0


# ---------------------------------------------------------------------------
# Dependency check
# ---------------------------------------------------------------------------


def _java_info() -> tuple[Optional[str], str]:
    java = shutil.which("java")
    if not java:
        return None, "not installed"
    try:
        proc = subprocess.run(
            [java, "-version"], capture_output=True, text=True, timeout=10
        )
        text = (proc.stderr or proc.stdout).splitlines()
        return java, text[0] if text else "installed"
    except Exception:
        return java, "installed (version check failed)"


def cmd_doctor(args: argparse.Namespace) -> int:
    ok = True
    py_version = ".".join(str(x) for x in sys.version_info[:3])
    py_ok = sys.version_info >= (3, 9)
    ok &= py_ok
    print(f"Python       : {py_version}  [{'OK' if py_ok else 'TOO OLD, need 3.9+'}]")

    try:
        from importlib.metadata import version

        crypto_version = version("cryptography")
        crypto_ok = Cipher is not None
        print(f"cryptography : {crypto_version}  [{'OK' if crypto_ok else 'BROKEN'}]")
        ok &= crypto_ok
    except Exception:
        print("cryptography : MISSING  [pip install cryptography]")
        ok = False

    try:
        pip = subprocess.run(
            [sys.executable, "-m", "pip", "--version"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        pip_text = pip.stdout.strip().splitlines()[0] if pip.stdout.strip() else "?"
        print(f"pip          : {pip_text}  [{'OK' if pip.returncode == 0 else 'BROKEN'}]")
    except Exception:
        print("pip          : MISSING  [python3 -m ensurepip --upgrade]")

    java, java_text = _java_info()
    print(f"Java         : {java or 'MISSING'}  ({java_text})")
    print("               needed only for: extract --decompile")

    jadx = find_jadx()
    print(f"jadx         : {jadx or 'not installed'}")
    if not jadx:
        print("               auto-downloaded on first --decompile "
              f"(or place it in ~/.cache/cs3decrypter)")

    if not args.offline:
        try:
            base = resolve_base_url(timeout=10)
            reachable = bool(http_request(base + "/categories.txt", timeout=10))
            print(f"Network      : {base}  [{'OK' if reachable else 'EMPTY'}]")
            ok &= reachable
        except Exception as exc:  # noqa: BLE001
            print(f"Network      : FAILED ({exc})")
            ok = False

    print()
    if ok:
        print("[+] Ready. Run: python3 decryptor.py")
        return 0
    print("[-] Missing requirements.")
    print("    Termux : pkg install python openjdk-17 && pip install -r requirements.txt")
    print("    Other  : install Python 3.9+, Java 17+ and: pip install -r requirements.txt")
    return 1


# ---------------------------------------------------------------------------
# Self-test (encrypt round trip for every scheme)
# ---------------------------------------------------------------------------


def cmd_selftest(args: argparse.Namespace) -> int:
    samples = [
        '{"name":"PlayZ TV","items":[1,2,3],"nested":{"ok":true}}',
        '#EXTM3U\n#EXTINF:-1 tvg-id="1",Test Channel\nhttps://example.com/live.m3u8\n',
    ]
    profile = default_profile()
    failures = 0
    for sample in samples:
        plain = sample.encode("utf-8")
        printed = 0
        for pair in profile.pairs:
            if pair.label == "native":
                inner = b64encode(aes_cbc_encrypt(plain, pair.key, pair.iv)).encode()
                payload = b64encode(swap_adjacent_pairs(inner)[::-1])
            elif pair.label == "primary":
                inner = b64encode(aes_cbc_encrypt(plain, pair.key, pair.iv)).encode()
                outer = b64encode(inner).encode()
                payload = substitute(outer.decode(), SUB_FROM, SUB_TO)
            else:
                payload = b64encode(aes_cbc_encrypt(plain, pair.key, pair.iv))
            got, method = decrypt_payload(payload, profile=profile)
            ok = got.strip() == sample.strip()
            print(f"[{'OK' if ok else 'FAIL'}] {pair.label:<8} -> {method}")
            failures += 0 if ok else 1
            printed += 1
        for key, label in ((XOR_KEY, "xor"), (b"TESTCATKEY" + CATEGORY_XOR_SUFFIX.encode(), "category")):
            payload = b64encode(xor_bytes(plain, key))
            got, method = decrypt_payload(payload, profile=profile, xor_key="TESTCATKEY")
            ok = got.strip() == sample.strip()
            print(f"[{'OK' if ok else 'FAIL'}] {label:<8} -> {method}")
            failures += 0 if ok else 1
    if failures:
        eprint(f"[-] {failures} self-test failure(s)")
        return 1
    print("[+] All self-tests passed")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cs3decrypter.py",
        description="Inspect/extract CloudStream .cs3 plugins and decrypt "
        "PlayZTV/CNCVerse payloads.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("info", help="show manifest, files and crypto info")
    p.add_argument("file")
    p.set_defaults(func=cmd_info)

    p = sub.add_parser("extract", help="unpack the .cs3 archive")
    p.add_argument("file")
    p.add_argument("-o", "--out", help="output directory")
    p.add_argument("--decompile", action="store_true", help="decompile classes.dex with jadx")
    p.add_argument("--jadx", help="path to jadx")
    p.add_argument("--no-download", action="store_true", help="never auto-download jadx")
    p.add_argument("-f", "--force", action="store_true", help="overwrite existing output")
    p.set_defaults(func=cmd_extract)
    p = sub.add_parser("unpack", help="alias for extract")
    p.add_argument("file")
    p.add_argument("-o", "--out")
    p.add_argument("--decompile", action="store_true")
    p.add_argument("--jadx")
    p.add_argument("--no-download", action="store_true")
    p.add_argument("-f", "--force", action="store_true")
    p.set_defaults(func=cmd_extract)

    p = sub.add_parser("keys", help="list crypto constants found in the DEX")
    p.add_argument("file", help=".cs3 or classes.dex")
    p.add_argument("--all", action="store_true", help="show every 16-byte candidate")
    p.set_defaults(func=cmd_keys)

    def decrypt_args(p: argparse.ArgumentParser) -> None:
        p.add_argument("payload", nargs="?", help="encrypted payload (or - for stdin)")
        p.add_argument("-f", "--file", help="read payload from file")
        p.add_argument("-o", "--out", help="write plaintext to file")
        p.add_argument("--cs3", help="read keys from this .cs3/DEX")
        p.add_argument("--strategy", choices=("auto", "native", "primary", "fallback", "xor", "category"),
                       default="auto")
        p.add_argument("--key", help="extra 16-byte AES key")
        p.add_argument("--iv", help="extra 16-byte AES IV")
        p.add_argument("--xor-key", help="category xorKey (suffix is added automatically)")
        p.add_argument("--deep", action="store_true", help="brute-force all DEX key/IV pairs")
        p.add_argument("--pretty", action="store_true", help="pretty-print JSON output")
        p.add_argument("-q", "--quiet", action="store_true")

    p = sub.add_parser("decrypt", help="decrypt a payload")
    decrypt_args(p)
    p.set_defaults(func=cmd_decrypt)

    p = sub.add_parser("fetch", help="download a URL and decrypt it")
    p.add_argument("url")
    p.add_argument("-o", "--out")
    p.add_argument("--cs3")
    p.add_argument("--strategy", choices=("auto", "native", "primary", "fallback", "xor", "category"),
                   default="auto")
    p.add_argument("--key")
    p.add_argument("--iv")
    p.add_argument("--xor-key")
    p.add_argument("--deep", action="store_true")
    p.add_argument("--pretty", action="store_true")
    p.add_argument("--timeout", type=int, default=30)
    p.add_argument("-q", "--quiet", action="store_true")
    p.set_defaults(func=cmd_fetch)

    p = sub.add_parser("categories", help="download and list decrypted category index")
    p.add_argument("--url", help="base URL or full categories.txt URL (default: auto)")
    p.add_argument("--cs3")
    p.add_argument("--json", action="store_true")
    p.add_argument("-q", "--quiet", action="store_true")
    p.set_defaults(func=cmd_categories)

    p = sub.add_parser("category", help="download and decrypt one category by index")
    p.add_argument("--index", type=int, required=True)
    p.add_argument("--url")
    p.add_argument("--cs3")
    p.add_argument("-o", "--out")
    p.add_argument("--pretty", action="store_true")
    p.add_argument("--timeout", type=int, default=30)
    p.add_argument("-q", "--quiet", action="store_true")
    p.set_defaults(func=cmd_category)

    p = sub.add_parser("selftest", help="verify the decryption implementation")
    p.set_defaults(func=cmd_selftest)

    p = sub.add_parser("doctor", help="check Python, pip packages, Java, jadx and network")
    p.add_argument("--offline", action="store_true", help="skip the network check")
    p.set_defaults(func=cmd_doctor)

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except DecryptError as exc:
        eprint(f"[-] {exc}")
        return 2
    except KeyboardInterrupt:
        eprint("[-] Interrupted")
        return 130
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        eprint(f"[-] Network error: {exc}")
        return 3


if __name__ == "__main__":
    sys.exit(main())
