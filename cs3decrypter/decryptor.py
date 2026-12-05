#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
decryptor.py - universal standalone CNCVerse / CloudStream `.cs3` decrypter.

Pure Python. Pip packages: cryptography (and requests, optional but recommended).
No Java, no jadx, no Android SDK.

Supported encrypted providers (auto-detected):

    PlayZTV, SKTech, JioTV Plus, LivXow, Cricify, PlayFy,
    MegaPlay (AniKoto/AnimeSuge), CastleTV, Sportzx

Universal tools:

    python3 decryptor.py --list                    # list schemes + keys
    python3 decryptor.py --cs3 Provider.cs3        # inspect ONE plugin
    python3 decryptor.py --scan ./plugins          # inspect EVERY .cs3 in a dir
    python3 decryptor.py --url URL                 # auto-decrypt one payload
    python3 decryptor.py --file payload.txt        # auto-decrypt one file
    python3 decryptor.py --file payload --scheme sportzx
    python3 decryptor.py --file payload --cs3 Plugin.cs3   # discover keys from DEX
    python3 decryptor.py --list-repo                 # preview repo plugins
    python3 decryptor.py --fetch-all                 # download + decrypt ALL .cs3
    python3 decryptor.py --fetch-all --jobs 8 --only playztv,sktech
    python3 decryptor.py --fetch-all --reuse --m3u-out output/all.m3u
    python3 decryptor.py --scan ./plugins --decrypt  # local batch, no downloads

Provider reports:

    python3 decryptor.py                           # PlayZTV (default)
    python3 decryptor.py --provider sktech
    python3 decryptor.py --provider jiotvplus
    python3 decryptor.py --provider livxow
    python3 decryptor.py --provider cricify

Options:

    --limit 0           print everything (default 30)
    --category 12       also decrypt one category playlist
    --group News        JioTV Plus group filter
    --base-url URL      skip the Firebase lookup
    --out DIR           output directory (default: output)
    --save FILE         save single-payload output
    --key / --iv        override key/IV (text, or hex with 0x / 32+ hex chars)
    --xor-key KEY       category XOR key
    --lora / --sig      PlayFy derivation seeds
    --json              machine-readable output for --cs3/--scan/--list

Install:

    pip install cryptography requests
    # or: pip install -r requirements.txt
"""

from __future__ import annotations

import argparse
import base64
import concurrent.futures
import hashlib
import hmac
import json
import re
import struct
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
import zipfile
from pathlib import Path

try:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
except ImportError:
    print("[-] Missing dependency: cryptography")
    print("    pip install cryptography")
    print("    or: pip install -r requirements.txt")
    raise SystemExit(1)

try:  # optional, only used to make HTTP nicer
    import requests
except Exception:  # pragma: no cover - fallback is fine
    requests = None


# ===========================================================================
# Provider definitions
# ===========================================================================

PLAYZTV_UA = "Dalvik/2.1.0 (Linux; U; Android 10; SM-A505F)"
SKTECH_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
JIOTV_UA = "OTT Navigator/1.7.1.4 (Linux;Android 13; en; 1fin92n)"
LIVXOW_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
CRICIFY_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
PLAYFY_UA = "PLAYFy/1.7 (Android)"
SPORTZX_UA = "Mozilla/5.0 (Windows NT 10.0; rv:78.0) Gecko/20100101 Firefox/78.0"

PLAYZTV = {
    "key": "playztv",
    "name": "PlayZTV",
    "ua": PLAYZTV_UA,
    "scheme": "playztv",
    "default_base": "https://playztv.space",
    "known_bases": [
        "https://playztv.space",
        "https://tourniquest.site",
        "https://playztv2828.store",
        "https://adsflw.xyz",
    ],
    "firebase": {
        "project": "516859456626",
        "api_key": "AIzaSyDKRqLlbaZBIpHzLBiQTUrJqr3gN-nDWWc",
        "app_id": "1:516859456626:android:12a75869902c4f8a6826eb",
        "package": "com.playz.tv",
        "app_version": "2.1",
        "app_build": "4",
    },
    "categories": "categories.txt",
    "events": "events.txt",
    "cat_field": "cat",
    "event_field": "event",
}

SKTECH = {
    "key": "sktech",
    "name": "SKTech",
    "ua": SKTECH_UA,
    "scheme": "sktech",
    "default_base": "https://knskap.pages.dev",
    "known_bases": [
        "https://knskap.pages.dev",
        "https://matkeritnagurorxbxb.store",
    ],
    "firebase": {
        "project": "330162934410",
        "api_key": "AIzaSyClGjK1EBL-ZLbCoep1z5QSmwMyHshimSk",
        "app_id": "1:330162934410:android:0d81c4732e3d206d6cd373",
        "package": "com.live.sktechtv",
        "app_version": "5.0",
        "app_build": "50",
    },
    "categories": "categories.txt",
    "events": "events.txt",
    "cat_field": "cat",
    "event_field": "event",
}

JIOTVPLUS = {
    "key": "jiotvplus",
    "name": "JioTV Plus",
    "ua": JIOTV_UA,
    "scheme": "jiotvplus",
    "default_base": "https://sxcce.dpdns.org",
    "playlist": "https://sxcce.dpdns.org/jtv.m3u",
    "known_bases": ["https://sxcce.dpdns.org"],
}

LIVXOW = {
    "key": "livxow",
    "name": "LivXow",
    "ua": LIVXOW_UA,
    "scheme": "livxow",
    "default_base": "https://hsueuekaiwhhe.shop",
    "known_bases": [
        "https://hsueuekaiwhhe.shop",
        "https://sohaidoegeve2.shop",
    ],
    "firebase": {
        "project": "459539398637",
        "api_key": "AIzaSyBIfjXqlm2QLLctnTUQUNK9j9Kf2ybS7yw",
        "app_id": "1:459539398637:android:96270124df48971af131e4",
        "package": "com.livxow.tv",
        "app_version": "2.3",
        "app_build": "5",
        "platform": "33",
        "sdk": "23.1.0",
        "country": "IN",
        "language": "en-IN",
        "tz": "Asia/Calcutta",
    },
    "categories": "categories.txt",
    "events": "events.txt",
    "cat_field": "cat",
    "event_field": "event",
}

CRICIFY = {
    "key": "cricify",
    "name": "Cricify",
    "ua": CRICIFY_UA,
    "scheme": "cricify",
    "default_base": "https://cfyksbdkh144.top",
    "known_bases": [
        "https://cfyksbdkh144.top",
        "https://cfymarkscanjiostar80.top",
    ],
    "firebase": {
        "project": "963020218535",
        "api_key": "AIzaSyAh9jkEU0E_UYxH0m_BKAt-uUSTiTPqhb8",
        "app_id": "1:963020218535:android:47ec53252c64fb3c9c7b82",
        "package": "com.cricfy.tv",
        "app_version": "5.0",
        "app_build": "50",
    },
    "api_entries": ["cric_api1", "cric_api2", "r2_config_urls", "api_url"],
    "categories": "cats.txt",
    "events": "categories/live-events.txt",
}

PLAYFY = {
    "key": "playfy",
    "name": "PlayFy",
    "ua": PLAYFY_UA,
    "scheme": "playfy",
    "default_base": "https://fotmoin.online",
    "known_bases": ["https://fotmoin.online", "https://reliablewebcenter.online"],
    "firebase": {
        "project": "239487160038",
        "api_key": "AIzaSyDdHIwVAD3XgP5bEwZOcR1QIz7gO5q5EoM",
        "app_id": "1:239487160038:android:308875071ce6f0fd48f527",
        "package": "com.playfy.tv",
        "app_version": "1.7",
        "app_build": "8",
        "platform": "33",
        "sdk": "22.1.2",
        "country": "IN",
        "language": "en-IN",
        "tz": "Asia/Calcutta",
    },
    "api_entries": ["baseUrl", "api_url"],
    "lora_entry": "lora",
    "categories": "cc.json",
}

SPORTZX = {
    "key": "sportzx",
    "name": "Sportzx",
    "ua": SPORTZX_UA,
    "scheme": "sportzx",
    "default_base": "",
    "known_bases": [],
    "firebase": {
        "project": "234785582029",
        "api_key": "AIzaSyCTIFo_vw_-XrjzDeE1yG4KuAqGLchzZ0M",
        "app_id": "1:234785582029:android:f5f9299eaa7a0d73c93284",
        "package": "com.sportzx.live",
        "app_version": "2.6",
        "app_build": "15",
        "platform": "33",
        "sdk": "23.1.0",
        "country": "IN",
        "language": "en-IN",
        "tz": "Asia/Calcutta",
    },
    "categories": "cats.json",
    "events": "events.json",
}

DEFAULT_CS3_REPO = (
    "https://raw.githubusercontent.com/NivinCNC/"
    "CNCVerse-Cloud-Stream-Extension/builds/plugins.json"
)

PROVIDERS = {
    "playztv": PLAYZTV,
    "sktech": SKTECH,
    "jiotvplus": JIOTVPLUS,
    "livxow": LIVXOW,
    "cricify": CRICIFY,
    "playfy": PLAYFY,
    "sportzx": SPORTZX,
}

# Providers supported for payload decryption but without a dedicated live
# report (used when processing a batch of .cs3 plugins).
PLUGIN_PROVIDERS = dict(PROVIDERS)
PLUGIN_PROVIDERS["megaplay"] = {
    "key": "megaplay",
    "name": "MegaPlay",
    "ua": SKTECH_UA,
    "scheme": "megaplay",
    "default_base": "",
    "known_bases": [],
}
PLUGIN_PROVIDERS["castle"] = {
    "key": "castle",
    "name": "CastleTV",
    "ua": SKTECH_UA,
    "scheme": "castle",
    "default_base": "",
    "known_bases": [],
}


# ===========================================================================
# Constants recovered from the .cs3 plugins
# ===========================================================================

# PlayZTV / com.cncverse.PlayZTVCryptoUtils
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

# SKTech / com.cncverse.SKLiveCryptoUtils
SK_V25_KEY1 = b"V9LQR42pNKc7smaX"
SK_V25_KEY2 = b"d2WT1lR4ckEvUsdk"
SK_V25_IV = b"I=4dkwPiOuROD+pD"
SK_V23_KEY = b"ST00ZGt3UGlPdVJP"
SK_V23_IV = SK_V25_KEY2
SK_LEGACY_KEY = bytes.fromhex("6c326c356b4237784335715031724b31")
SK_LEGACY_IV = bytes.fromhex("70314b356e50377542386848316c3139")
SK_FALLBACK_KEY = b"l2l5kB7xC5qP1rK1"
SK_FALLBACK_IV = b"p1K5nP7uB8hH1l19"
SK_PREPROCESS_SUFFIX = "BA@GBA@GBA@GBA@G"
_SK_TABLE = list("".join(chr(i) for i in range(128)))
_SK_TABLE[65:91] = "EGMNKABUVCDYHLIFPOZQSRWTXJ"
_SK_TABLE[97:123] = "egmnkabuvcdyhlifpozqsrwtxj"
SK_LOOKUP_TABLE = "".join(_SK_TABLE)

# LivXow / com.cncverse.LivXowCryptoUtils
LIVXOW_KEY = b"M8mkKlNL75K4nl15"
LIVXOW_IV = b"kN7m5Kl1pN5nk4xK"
LIVXOW_SHUFFLED = "fFgGjJkKaApPbBmMoOzZeEnNcCdDrRqQtTvVuUxXhHiIwWyYlLsS"
LIVXOW_STANDARD = "aAbBcCdDeEfFgGhHiIjJkKlLmMnNoOpPqQrRsStTuUvVwWxXyYzZ"

# Cricify / com.cncverse.CryptoUtils
CRICIFY_KEYS = [
    (bytes.fromhex("3368487a78594167534749382f68616d"),
     bytes.fromhex("557143766b766a656345497a38343256")),
    (bytes.fromhex("4d7165594743543441594b6f484b7254"),
     bytes.fromhex("6f484b725451755078387a6c386f4a2b")),
]

# PlayFy / com.cncverse.PlayFyCryptoUtils
PLAYFY_LORA = "zH7hY9@lO=8uXk#f%mI/VvJd2G10Z5eU+L6Pi&aEbwA4scBCStQ3KyWqRjDgnoMRP"
PLAYFY_SIG = "Mc1pOdG+rjLRsO8tlGCxcBFqGIU"
PLAYFY_FB_KEY = b"ouAzyvGQqd5yAi5G"
PLAYFY_FB_IV = b"QC4a1NX)XXEHq1bf"

# MegaPlay / com.anikoto.MegaPlayCipher (+ AnimeSuge copy)
MEGA_KEY_SEED = b"i?LMTAx0Q6,:}50U"
MEGA_IV_SEED = b"W0;27ToaUpl_P%'c"

# CastleTV / com.cncverse.CastleTvProvider
CASTLE_FIX = b"T!BgJB"

# Sportzx / com.cncverse.SportzxCryptoUtils
SPORTZX_CHARSET = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+!@#$%&="
SPORTZX_APP_PASSWORD = b"oAR80SGuX3EEjUGFRwLFKBTiris="
SPORTZX_PRK = bytes.fromhex("d1a7ebbaed93b2f68ac092ade2b0075d917634447a3519b41e817ad631020053")
SPORTZX_CTX = bytes.fromhex("1676ec7db4771b0d826d70369b579684b182d2c0133be041bdd55f5d6d79a98b")
SPORTZX_V3_PEPPER = bytes([
    0xB1, 0x65, 0x7D, 0xE3, 0x09, 0xD6, 0xE7, 0x90,
    0x60, 0x7A, 0x5C, 0x4E, 0xE7, 0xD1, 0xAF, 0x48,
    0x53, 0xF5, 0x71, 0x85, 0x7D, 0xC9, 0x65, 0xE6,
    0x5C, 0xB5, 0x67, 0x43, 0x92, 0x3A, 0x45, 0x79,
])
SPORTZX_MAGIC = b"\xde\xad\xbe\xef"
SPORTZX_SXR_CONSTS = [1398297139, -1640531527, 2101127200, -1028477379]
SPORTZX_V2_PRK_LABEL = b"sportzx/v2/prk"
SPORTZX_V2_MAC_LABEL = b"mac"
SPORTZX_V2_ENC_LABEL = b"enc"
SPORTZX_V3_SXR_LABEL = b"SXR3/kdf"


# ===========================================================================
# Generic helpers
# ===========================================================================

MASK32 = 0xFFFFFFFF


def normalize_b64(value: str) -> str:
    s = re.sub(r"\s+", "", value)
    s = s.replace("-", "+").replace("_", "/")
    return s + "=" * (-len(s) % 4)


def pad_b64(value: str) -> str:
    return value + "=" * (-len(value) % 4)


def pad_b64_bytes(value: bytes) -> bytes:
    return value + b"=" * (-len(value) % 4)


def unpad(data: bytes) -> bytes:
    if not data or len(data) % 16:
        raise ValueError("bad block size")
    n = data[-1]
    if n < 1 or n > 16 or data[-n:] != bytes([n]) * n:
        raise ValueError("bad PKCS7 padding")
    return data[:-n]


def aes_decrypt(data: bytes, key: bytes, iv: bytes, check_padding: bool = True) -> bytes:
    if len(data) % 16:
        raise ValueError("ciphertext is not block aligned")
    dec = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
    raw = dec.update(data) + dec.finalize()
    return unpad(raw) if check_padding else raw


def aes_encrypt(data: bytes, key: bytes, iv: bytes) -> bytes:
    enc = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    return enc.update(data) + enc.finalize()


def aes_decrypt_mode(data: bytes, key: bytes, mode_name: str,
                     iv: bytes | None = None) -> bytes:
    """Decrypt with CBC/ECB/CTR/CFB/OFB. CBC/ECB expect PKCS7 padding."""
    if mode_name == "ECB":
        if len(data) % 16:
            raise ValueError("ciphertext is not block aligned")
        mode = modes.ECB()
        padded = True
    elif mode_name == "CBC":
        if len(data) % 16 or iv is None or len(iv) != 16:
            raise ValueError("bad CBC input")
        mode = modes.CBC(iv)
        padded = True
    elif mode_name in ("CTR", "CFB", "OFB"):
        if iv is None or len(iv) != 16:
            raise ValueError("bad stream-mode IV")
        mode = getattr(modes, mode_name)(iv)
        padded = False
    else:
        raise ValueError(f"unknown AES mode: {mode_name}")
    dec = Cipher(algorithms.AES(key), mode).decryptor()
    raw = dec.update(data) + dec.finalize()
    return unpad(raw) if padded else raw


def try_hex_decode(value: str) -> bytes | None:
    """Decode a hex payload (with/without 0x or separators); None if not hex."""
    s = re.sub(r"(?i)^0x", "", re.sub(r"[\s:_-]", "", value.strip()))
    if len(s) < 32 or len(s) % 2 or not re.fullmatch(r"[0-9a-fA-F]+", s):
        return None
    try:
        return bytes.fromhex(s)
    except ValueError:
        return None


def payload_bytes_candidates(text: str) -> list[bytes]:
    """All plausible raw-ciphertext decodings of a payload string."""
    out: list[bytes] = []
    raw = try_hex_decode(text)
    if raw:
        out.append(raw)
    try:
        decoded = b64decode_any(re.sub(r"\s+", "", text.strip()))
    except Exception:
        decoded = b""
    if decoded and decoded not in out:
        out.append(decoded)
    return out


def swap_adjacent(data: bytes) -> bytes:
    out = bytearray(data)
    for i in range(0, len(out) - 1, 2):
        out[i], out[i + 1] = out[i + 1], out[i]
    return bytes(out)


def substitute(text: str, source: str, target: str) -> str:
    return text.translate(str.maketrans(source, target))


def b64decode_any(value: str) -> bytes:
    return base64.b64decode(normalize_b64(value))


def decode_text(data: bytes) -> str:
    return data.decode("utf-8", "replace")


def printable_ratio(text: str, sample: int = 4000) -> float:
    chunk = text[:sample]
    if not chunk:
        return 0.0
    good = sum(1 for c in chunk if 32 <= ord(c) < 127 or c in "\n\r\t")
    return good / len(chunk)


def looks_plain(text: str | None) -> bool:
    if not text:
        return False
    return text.lstrip().startswith(("#EXTM3U", "#EXTINF", "#KODIPROP", "{", "[", "<"))


def looks_json(text: str | None) -> bool:
    return bool(text) and text.lstrip().startswith(("{", "["))


def is_wrapped_payload(text: str | None) -> bool:
    """True for JSON envelopes like PlayFy's {"data": "<base64>"}."""
    if not text:
        return False
    obj = safe_json_load(text)
    return isinstance(obj, dict) and isinstance(obj.get("data"), str)


def unwrap_payload(text: str) -> str:
    obj = safe_json_load(text)
    if isinstance(obj, dict) and isinstance(obj.get("data"), str):
        return obj["data"]
    return text


def valid_plaintext(text: str | None) -> bool:
    """Strict-ish result validation so a wrong key is not accepted."""
    if not isinstance(text, str):
        return False
    t = text.strip()
    if not t:
        return False
    if t.startswith(("#EXTM3U", "#EXTINF", "#KODIPROP")):
        return True
    if t.startswith(("{", "[")):
        try:
            json.loads(t)
            return True
        except Exception:
            return printable_ratio(t) > 0.97 and len(t) > 20
    if t.startswith("<"):
        return printable_ratio(t) > 0.95
    if printable_ratio(t) < 0.92:
        return False
    low = t.lower()
    return "http" in low or t.count("\n") >= 3 or "\"data\"" in low


def parse_hex_or_text(value: str | None, size: int | None = None) -> bytes | None:
    if not value:
        return None
    v = value.strip()
    if v.lower().startswith("0x"):
        v = v[2:]
    if size and len(v) == size * 2 and re.fullmatch(r"[0-9a-fA-F]+", v):
        return bytes.fromhex(v)
    if len(v) >= 32 and len(v) % 2 == 0 and re.fullmatch(r"[0-9a-fA-F]+", v):
        return bytes.fromhex(v)
    return v.encode("utf-8")


def safe_json_load(text: str):
    try:
        return json.loads(text)
    except Exception:
        try:
            return json.loads(text[text.index("{"): text.rindex("}") + 1])
        except Exception:
            try:
                return json.loads(text[text.index("["): text.rindex("]") + 1])
            except Exception:
                return None


# ===========================================================================
# PlayZTV decryption
# ===========================================================================

def decrypt_native(payload: str, key: bytes = NATIVE_KEY, iv: bytes = NATIVE_IV) -> str:
    raw = base64.b64decode(normalize_b64(payload))
    inner = swap_adjacent(raw[::-1]).decode("ascii")
    data = base64.b64decode(normalize_b64(inner))
    return aes_decrypt(data, key, iv).decode("utf-8")


def decrypt_primary(payload: str, key: bytes = PRIMARY_KEY, iv: bytes = PRIMARY_IV) -> str:
    text = substitute(payload, SUB_TO, SUB_FROM)
    inner = base64.b64decode(normalize_b64(text)).decode("ascii")
    data = base64.b64decode(normalize_b64(inner))
    return aes_decrypt(data, key, iv).decode("utf-8")


def decrypt_fallback(payload: str, key: bytes = FALLBACK_KEY, iv: bytes = FALLBACK_IV) -> str:
    data = base64.b64decode(normalize_b64(payload))
    return aes_decrypt(data, key, iv).decode("utf-8")


def decrypt_xor(payload: str, xor_key: str) -> str:
    raw = base64.b64decode(normalize_b64(payload))
    full = (xor_key + CATEGORY_XOR_SUFFIX).encode("utf-8")
    plain = bytes(b ^ full[i % len(full)] for i, b in enumerate(raw))
    return plain.decode("utf-8")


def decrypt_playztv(payload: str, xor_key: str = "") -> str | None:
    payload = payload.strip()
    if xor_key:
        try:
            out = decrypt_xor(payload, xor_key)
            if valid_plaintext(out):
                return out
        except Exception:
            pass
    for func in (decrypt_native, decrypt_primary, decrypt_fallback):
        try:
            out = func(payload)
            if valid_plaintext(out):
                return out
        except Exception:
            pass
    return None


# ===========================================================================
# SKTech decryption
# ===========================================================================

def sk_custom_to_standard(value: str) -> str:
    return "".join(SK_LOOKUP_TABLE[ord(c)] if ord(c) < 128 else c for c in value)


def sk_aes_transform(data: bytes, key: bytes, iv: bytes) -> bytes | None:
    try:
        plain = aes_decrypt(data, key, iv)
    except Exception:
        return None
    return swap_adjacent(plain)[::-1]


def sk_prepare_ciphertext(value: str) -> bytes | None:
    if value.startswith("=="):
        value = value[::-1]
    try:
        raw = base64.b64decode(pad_b64(value))
    except Exception:
        return None
    if len(raw) > 12 and len(raw) % 16 == 12:
        return raw[12:]
    if len(raw) % 16 == 0:
        return raw
    return None


def sk_preprocess(value: str) -> str | None:
    try:
        chars = list(value)
        for i in range(0, len(chars) - 1, 2):
            chars[i], chars[i + 1] = chars[i + 1], chars[i]
        text = "".join(chars)[::-1]
        decoded = base64.b64decode(pad_b64(text)).decode("utf-8", "replace")
        if not decoded.endswith(SK_PREPROCESS_SUFFIX):
            return None
        return decoded[: -len(SK_PREPROCESS_SUFFIX)]
    except Exception:
        return None


def sk_v25(value: str, secret: bytes) -> str | None:
    ciphertext = sk_prepare_ciphertext(value)
    if not ciphertext:
        return None
    transformed = sk_aes_transform(ciphertext, SK_V23_KEY, secret)
    if not transformed:
        return None
    try:
        return base64.b64decode(pad_b64_bytes(transformed)).decode("utf-8", "replace")
    except Exception:
        return None


def sk_v23(value: str) -> str | None:
    try:
        data = list(base64.b64decode(pad_b64(value)))
        for i in range(0, len(data) - 1, 2):
            data[i], data[i + 1] = data[i + 1], data[i]
        inner = base64.b64decode(pad_b64_bytes(bytes(data[::-1])))
        return aes_decrypt(inner, SK_V23_KEY, SK_V23_IV).decode("utf-8", "replace")
    except Exception:
        return None


def sk_legacy(value: str) -> str | None:
    try:
        raw = base64.b64decode(pad_b64(sk_custom_to_standard(value)))
        return aes_decrypt(raw, SK_LEGACY_KEY, SK_LEGACY_IV).decode("utf-8", "replace")
    except Exception:
        return None


def sk_fallback_b(value: str) -> str | None:
    try:
        inner = base64.b64decode(pad_b64(sk_custom_to_standard(value)))
        text = inner.decode("utf-8", "replace")[::-1]
        raw = base64.b64decode(pad_b64(text))
        return aes_decrypt(raw, SK_FALLBACK_KEY, SK_FALLBACK_IV).decode("utf-8", "replace")
    except Exception:
        return None


def sk_fallback_c(value: str) -> str | None:
    try:
        raw = base64.b64decode(pad_b64(value))
        return aes_decrypt(raw, SK_FALLBACK_KEY, SK_FALLBACK_IV).decode("utf-8", "replace")
    except Exception:
        return None


def decrypt_sktech(payload: str) -> str | None:
    payload = payload.strip()
    if valid_plaintext(payload):
        return payload
    pre = sk_preprocess(payload)
    work = pre if pre is not None else payload

    for attempt in (
        lambda: sk_v25(work, SK_V25_KEY1),
        lambda: sk_v25(work, SK_V25_KEY2),
        lambda: sk_v23(payload),
        lambda: sk_legacy(work),
    ):
        try:
            out = attempt()
        except Exception:
            out = None
        if out and valid_plaintext(out):
            return out

    try:
        unwrapped = base64.b64decode(payload).decode("utf-8", "replace")
    except Exception:
        unwrapped = payload
    for candidate in (unwrapped, payload):
        try:
            out = sk_legacy(candidate)
        except Exception:
            out = None
        if out and valid_plaintext(out):
            return out

    for func in (sk_fallback_b, sk_fallback_c):
        try:
            out = func(payload)
        except Exception:
            out = None
        if out and valid_plaintext(out):
            return out
    return None


# ===========================================================================
# JioTV Plus decryption
# ===========================================================================

def decrypt_jiotvplus(payload: str) -> str | None:
    value = payload.strip()
    if valid_plaintext(value):
        return value
    if len(value) < 79:
        return None
    try:
        iv = base64.b64decode(pad_b64(value[10:34]))
        key = base64.b64decode(pad_b64(value[-54:-10]))
        ciphertext = base64.b64decode(pad_b64(value[:10] + value[34:-54] + value[-10:]))
        plain = aes_decrypt(ciphertext, key, iv).decode("utf-8", "replace")
    except Exception:
        return None
    return plain if valid_plaintext(plain) else None


# ===========================================================================
# LivXow decryption
# ===========================================================================

def decrypt_livxow(payload: str) -> str | None:
    value = payload.strip()
    if value.startswith(("{", "[")):
        return value if valid_plaintext(value) else None
    try:
        text = substitute(value, LIVXOW_SHUFFLED, LIVXOW_STANDARD)
        raw = base64.b64decode(pad_b64(text))
        out = aes_decrypt(raw, LIVXOW_KEY, LIVXOW_IV).decode("utf-8", "replace")
    except Exception:
        return None
    return out if valid_plaintext(out) else None


# ===========================================================================
# Cricify decryption
# ===========================================================================

def decrypt_cricify(payload: str) -> str | None:
    clean = re.sub(r"\s+", "", payload)
    try:
        ciphertext = base64.b64decode(normalize_b64(clean))
    except Exception:
        return None
    for key, iv in CRICIFY_KEYS:
        try:
            out = aes_decrypt(ciphertext, key, iv).decode("utf-8", "replace")
        except Exception:
            continue
        if valid_plaintext(out):
            return out
    return None


# ===========================================================================
# PlayFy decryption
# ===========================================================================

def _u32(value: int) -> int:
    return value & MASK32


def _s32(value: int) -> int:
    value &= MASK32
    return value - 0x100000000 if value >= 0x80000000 else value


def _fnv1a32(data: bytes, seed: int) -> int:
    h = seed & MASK32
    for b in data:
        h = (((b & 0xFF) ^ h) * 16777619) & MASK32
    return h


def playfy_derive_key_iv(lora: str, sig: str) -> tuple[bytes, bytes]:
    sig_bytes = sig.encode("iso-8859-1")
    sig_len = len(sig)
    lora_len = len(lora)

    h = _fnv1a32(sig_bytes, 2166136261)
    key = bytearray(16)
    offset = 0
    for i in range(16):
        char_val = _s32(ord(sig[i % sig_len]))
        mixed = _u32(_s32(char_val + offset) ^ _s32(_s32(h) * 31))
        h = mixed
        key[i] = ord(lora[h % lora_len]) & 0xFF
        offset = _u32(13 + offset)

    mixed = _fnv1a32(sig_bytes, 2166129450)
    iv = bytearray(16)
    iv_idx = 0
    offset = 0
    loop = 0
    while loop != 48:
        char_val = _s32(ord(sig[loop % sig_len]))
        mixed = _u32(_s32(char_val + offset) ^ _s32(_s32(mixed) * 29))
        iv[iv_idx] = ord(lora[mixed % lora_len]) & 0xFF
        loop += 3
        offset = _u32(7 + offset)
        iv_idx += 1
    return bytes(key), bytes(iv)


def playfy_extract_data(payload: str) -> str:
    obj = safe_json_load(payload)
    if isinstance(obj, dict):
        data = obj.get("data")
        if isinstance(data, str):
            return data
        if isinstance(data, (dict, list)):
            return json.dumps(data)
    return payload.strip()


def decrypt_playfy(payload: str, lora: str = PLAYFY_LORA, sig: str = PLAYFY_SIG) -> str | None:
    encoded = playfy_extract_data(payload)
    if looks_plain(encoded):
        return encoded
    try:
        ciphertext = base64.b64decode(pad_b64(encoded.replace("-", "+").replace("_", "/")))
    except Exception:
        return None
    key, iv = playfy_derive_key_iv(lora, sig)
    for k, v in ((key, iv), (PLAYFY_FB_KEY, PLAYFY_FB_IV)):
        try:
            raw = aes_decrypt(ciphertext, k, v, check_padding=False)
            n = raw[-1]
            if 1 <= n <= 16 and raw[-n:] == bytes([n]) * n:
                raw = raw[:-n]
            out = raw.decode("utf-8")
        except Exception:
            continue
        if valid_plaintext(out):
            return out
    return None

# ===========================================================================
# MegaPlay (AniKoto / AnimeSuge) decryption
# ===========================================================================

def decrypt_megaplay(payload: str, key_seed: str | bytes | None = None,
                     iv_seed: str | bytes | None = None) -> str | None:
    ks = key_seed.encode() if isinstance(key_seed, str) else (key_seed or MEGA_KEY_SEED)
    vs = iv_seed.encode() if isinstance(iv_seed, str) else (iv_seed or MEGA_IV_SEED)
    key = (ks + b"\x00" * 32)[:32]
    iv = (vs + b"\x00" * 16)[:16]
    try:
        ciphertext = b64decode_any(payload.strip())
        out = aes_decrypt(ciphertext, key, iv).decode("utf-8", "replace")
    except Exception:
        return None
    return out if valid_plaintext(out) else None


# ===========================================================================
# CastleTV decryption (needs the API-provided key)
# ===========================================================================

def castle_derive_key(api_key_b64: str) -> bytes:
    api = base64.b64decode(normalize_b64(api_key_b64))
    material = api + CASTLE_FIX
    if len(material) < 16:
        material += b"\x00" * (16 - len(material))
    return material[:16]


def decrypt_castle(payload: str, api_key_b64: str) -> str | None:
    try:
        key = castle_derive_key(api_key_b64)
        raw = base64.b64decode(normalize_b64(payload))
        out = aes_decrypt(raw, key, key).decode("utf-8", "replace")
    except Exception:
        return None
    return out if valid_plaintext(out) else None


# ===========================================================================
# Sportzx decryption (V3 sponge / V2 HMAC / primary / fallback)
# ===========================================================================

def _ld32le(buf: bytes, off: int) -> int:
    return (buf[off] & 0xFF) | ((buf[off + 1] & 0xFF) << 8) | \
           ((buf[off + 2] & 0xFF) << 16) | ((buf[off + 3] & 0xFF) << 24)


def _st32le(value: int) -> bytes:
    return struct.pack("<I", value & MASK32)


def _rotl32(value: int, n: int) -> int:
    value &= MASK32
    return ((value << n) | (value >> (32 - n))) & MASK32


def _rotr3(value: int) -> int:
    value &= 0xFF
    return ((value >> 3) | (value << 5)) & 0xFF


def _sxr_round(state: list[int], a: int, b: int, c: int, d: int) -> None:
    state[a] = (state[a] + state[b]) & MASK32
    state[d] = _rotl32(state[d] ^ state[a], 13)
    state[c] = (state[c] + state[d]) & MASK32
    state[b] = _rotl32(state[b] ^ state[c], 17)
    state[a] = (state[a] + state[b]) & MASK32
    state[d] = _rotl32(state[d] ^ state[a], 9)
    state[c] = (state[c] + state[d]) & MASK32
    state[b] = _rotl32(state[b] ^ state[c], 25)


def _sxr_permute(state: list[int]) -> list[int]:
    s = list(state)
    for _ in range(10):
        _sxr_round(s, 0, 4, 8, 12)
        _sxr_round(s, 1, 5, 9, 13)
        _sxr_round(s, 2, 6, 10, 14)
        _sxr_round(s, 3, 7, 11, 15)
        _sxr_round(s, 0, 5, 10, 15)
        _sxr_round(s, 1, 6, 11, 12)
        _sxr_round(s, 2, 7, 8, 13)
        _sxr_round(s, 3, 4, 9, 14)
    return s


class _SxrSponge:
    def __init__(self) -> None:
        self.state = [(-1640531527 * (i + 1)) & MASK32 for i in range(16)]
        self.buf = bytearray()

    def absorb(self, data: bytes) -> None:
        self.buf.extend(data)
        while len(self.buf) >= 32:
            block = self.buf[:32]
            del self.buf[:32]
            for j in range(8):
                self.state[j] ^= _ld32le(block, j * 4)
            self.state = _sxr_permute(self.state)

    def final(self) -> bytes:
        block = bytes(self.buf) + b"\x80"
        block += b"\x00" * (32 - len(block))
        for j in range(8):
            self.state[j] ^= _ld32le(block, j * 4)
        self.state = _sxr_permute(self.state)
        return b"".join(_st32le(self.state[j]) for j in range(8))


def _sxr_prf(data: bytes) -> bytes:
    sponge = _SxrSponge()
    sponge.absorb(data)
    return sponge.final()


def _sxr_derive(cert_hash: bytes, iv: bytes) -> tuple[list[int], bytes]:
    buf = SPORTZX_V3_SXR_LABEL + cert_hash + SPORTZX_V3_PEPPER + iv
    seed = _sxr_prf(buf)
    enc_key = _sxr_prf(seed + b"\x01")
    mac_key = _sxr_prf(seed + b"\x02")
    stream_state = [_ld32le(enc_key, i * 4) for i in range(8)]
    return stream_state, mac_key


def _sxr_block(stream_state: list[int], block_counter: int,
               counter_words: list[int]) -> bytes:
    state = [0] * 16
    state[0:4] = SPORTZX_SXR_CONSTS
    state[4:12] = stream_state
    state[12] = block_counter
    state[13:16] = counter_words
    working = _sxr_permute(state)
    working = [(working[i] + state[i]) & MASK32 for i in range(16)]
    return b"".join(_st32le(x) for x in working)


def _hmac_sha256(key: bytes, data: bytes) -> bytes:
    return hmac.new(key, data, hashlib.sha256).digest()


def _sportzx_derive_aes() -> tuple[bytes, bytes]:
    data = SPORTZX_APP_PASSWORD
    n = len(data)
    u = _u32(2166136261)
    for b in data:
        u = _u32(((b & 0xFF) ^ u) * 16777619)
    key = bytearray(16)
    for i in range(16):
        b = data[i % n] & 0xFF
        u = _u32(31 * u + (i ^ b))
        key[i] = SPORTZX_CHARSET[u % len(SPORTZX_CHARSET)]
    u2 = _u32(2166129450)
    for b in data:
        u2 = _u32(((b & 0xFF) ^ u2) * 16777619)
    iv = bytearray(16)
    idx = 0
    acc = 0
    while idx != 48:
        b = data[idx % n] & 0xFF
        u2 = _u32(29 * u2 + (acc ^ b))
        iv[idx // 3] = SPORTZX_CHARSET[u2 % len(SPORTZX_CHARSET)]
        idx += 3
        acc = _u32(7 + acc)
    return bytes(key), bytes(iv)


SPORTZX_AES_KEY, SPORTZX_AES_IV = _sportzx_derive_aes()


def _sportzx_post(data: bytes) -> bytes:
    return bytes(_rotr3(b) ^ SPORTZX_CTX[i % len(SPORTZX_CTX)] for i, b in enumerate(data))


def _sportzx_v3(payload: str) -> str | None:
    try:
        raw = b64decode_any(payload)
        if len(raw) < 45 or raw[0] != 3:
            return None
        iv = raw[1:17]
        counter_words = [_ld32le(raw, 17), _ld32le(raw, 21), _ld32le(raw, 25)]
        ct = raw[29:-16]
        tag = raw[-16:]
        stream_state, mac_key = _sxr_derive(SPORTZX_CTX, iv)
        sponge = _SxrSponge()
        sponge.absorb(mac_key)
        sponge.absorb(raw[:29])
        sponge.absorb(ct)
        sponge.absorb(mac_key)
        if sponge.final()[:16] != tag:
            return None
        out = bytearray()
        for i in range(0, len(ct), 64):
            block = _sxr_block(stream_state, i // 64, counter_words)
            chunk = ct[i:i + 64]
            out.extend(a ^ b for a, b in zip(chunk, block))
        return decode_text(bytes(out))
    except Exception:
        return None


def _sportzx_v2(payload: str) -> str | None:
    try:
        raw = b64decode_any(payload)
        if len(raw) < 49 or raw[0] != 2:
            return None
        iv = raw[1:17]
        tag = raw[-32:]
        ct = raw[17:-32]
        prk = _hmac_sha256(SPORTZX_V2_PRK_LABEL, SPORTZX_CTX)
        mac_key = _hmac_sha256(prk, SPORTZX_V2_MAC_LABEL)
        enc_key = _hmac_sha256(prk, SPORTZX_V2_ENC_LABEL)
        if not hmac.compare_digest(_hmac_sha256(mac_key, raw[:-32]), tag):
            return None
        dec = aes_decrypt(ct, enc_key, iv)
        return decode_text(_sportzx_post(dec))
    except Exception:
        return None


def _sportzx_primary(payload: str) -> str | None:
    try:
        blob = b64decode_any(payload)
        if len(blob) < 5 or blob[:4] != SPORTZX_MAGIC:
            return None
        n = blob[4]
        total = len(blob)
        if total < n + 5:
            return None
        data = blob[5:total - n] if n else blob[5:]
        tail = blob[total - n:] if n else b""
        if not data or len(data) % 16:
            return None
        hmac_key = tail + SPORTZX_CTX
        prev = b""
        kmat = b""
        counter = 1
        while len(kmat) < 48:
            h = _hmac_sha256(hmac_key, prev + hmac_key + bytes([counter]))
            kmat += h
            prev = h
            counter += 1
        key = kmat[:32]
        iv = kmat[32:48]
        dec = aes_decrypt(data, key, iv)
        return decode_text(_sportzx_post(dec))
    except Exception:
        return None


def _sportzx_fallback(payload: str) -> str | None:
    try:
        data = b64decode_any(payload)
        if len(data) < 6:
            return None
        salt_len = data[4]
        salt = data[len(data) - salt_len:]
        ct = data[5:len(data) - salt_len]
        info = salt + SPORTZX_CTX
        t1 = _hmac_sha256(SPORTZX_PRK, info + b"\x01")
        t2 = _hmac_sha256(SPORTZX_PRK, t1 + info + b"\x02")
        dec = aes_decrypt(ct, t1, t2[:16])
        plain = bytes(
            (((b << 5) & 0xFF) | (b >> 3)) ^ SPORTZX_CTX[i % 32]
            for i, b in enumerate(dec)
        )
        return decode_text(plain)
    except Exception:
        return None


def _sportzx_fallback2(payload: str) -> str | None:
    try:
        out = aes_decrypt(base64.b64decode(normalize_b64(payload)),
                          SPORTZX_AES_KEY, SPORTZX_AES_IV)
        return decode_text(out)
    except Exception:
        return None


def decrypt_sportzx(payload: str) -> str | None:
    for func in (_sportzx_v3, _sportzx_v2, _sportzx_primary,
                 _sportzx_fallback, _sportzx_fallback2):
        out = func(payload)
        if out and valid_plaintext(out):
            return out
    return None


# ===========================================================================
# Generic AES / XOR (user supplied keys)
# ===========================================================================

def decrypt_generic_aes(payload: str, key: bytes, iv: bytes | None = None) -> str | None:
    """Try CBC/ECB/CTR/CFB/OFB (iv defaults to key) on base64 or hex input."""
    iv = iv or key
    if len(key) not in (16, 24, 32) or len(iv) != 16:
        return None
    for raw in payload_bytes_candidates(payload):
        attempts = [("CBC", iv), ("ECB", None)]
        attempts += [(m, iv) for m in ("CTR", "CFB", "OFB")]
        if iv != key:
            attempts += [(m, key) for m in ("CTR", "CFB", "OFB")]
        for mode_name, mode_iv in attempts:
            try:
                out = aes_decrypt_mode(raw, key, mode_name, mode_iv).decode(
                    "utf-8", "replace")
            except Exception:
                continue
            if valid_plaintext(out):
                return out
    return None


def decrypt_generic_xor(payload: str, key: str | bytes) -> str | None:
    kb = key.encode() if isinstance(key, str) else key
    if not kb:
        return None
    for raw in payload_bytes_candidates(payload):
        out = bytes(b ^ kb[i % len(kb)] for i, b in enumerate(raw)).decode(
            "utf-8", "replace")
        if valid_plaintext(out):
            return out
    return None


# ===========================================================================
# Scheme registry
# ===========================================================================

SCHEME_INFO = {
    "playztv": "PlayZTV: native/primary/fallback AES + category XOR",
    "sktech": "SKTech: V25/V23/legacy/fallback AES",
    "jiotvplus": "JioTV Plus: segmented base64 with embedded key/IV",
    "livxow": "LivXow: shuffled alphabet + AES-CBC",
    "cricify": "Cricify: two AES-CBC key/IV pairs",
    "playfy": "PlayFy: FNV-1a key/IV derivation + AES-CBC",
    "megaplay": "MegaPlay (AniKoto/AnimeSuge): seeded AES-CBC",
    "castle": "CastleTV: API key derived AES (needs --key)",
    "sportzx": "Sportzx: SXR3 sponge, SXR2 HMAC, primary/fallback",
    "aes": "Generic AES-CBC (needs --key, optional --iv)",
    "xor": "Generic repeating XOR (needs --xor-key)",
    "auto": "Try every scheme above",
}

SCHEMES = tuple(SCHEME_INFO)


def decrypt_scheme(payload: str, scheme: str, ctx: dict | None = None) -> str | None:
    ctx = ctx or {}
    payload = payload.strip()
    if scheme in ("auto",):
        return decrypt_auto(payload, ctx=ctx)
    if scheme == "playztv":
        return decrypt_playztv(payload, ctx.get("xor_key", ""))
    if scheme == "sktech":
        return decrypt_sktech(payload)
    if scheme == "jiotvplus":
        return decrypt_jiotvplus(payload)
    if scheme == "livxow":
        return decrypt_livxow(payload)
    if scheme == "cricify":
        return decrypt_cricify(payload)
    if scheme == "playfy":
        return decrypt_playfy(payload, ctx.get("lora") or PLAYFY_LORA,
                              ctx.get("sig") or PLAYFY_SIG)
    if scheme == "megaplay":
        return decrypt_megaplay(payload, ctx.get("key_seed"), ctx.get("iv_seed"))
    if scheme == "castle":
        key = ctx.get("api_key")
        if key:
            return decrypt_castle(payload, key)
        for cand in ctx.get("candidates") or []:
            api_key = cand.decode("latin-1") if isinstance(cand, bytes) \
                else str(cand)
            out = decrypt_castle(payload, api_key)
            if out:
                return out
        return None
    if scheme == "sportzx":
        return decrypt_sportzx(payload)
    if scheme == "aes":
        key = ctx.get("key")
        if not key:
            return None
        return decrypt_generic_aes(payload, key, ctx.get("iv"))
    if scheme == "xor":
        key = ctx.get("xor_key")
        return decrypt_generic_xor(payload, key) if key else None
    return None


def _rank_candidates(candidates: list[bytes]) -> list[bytes]:
    seen: set[bytes] = set()
    out: list[bytes] = []
    for c in candidates:
        if c and c not in seen and len(c) in (16, 24, 32):
            seen.add(c)
            out.append(c)
    return out[:48]


def decrypt_with_candidates(payload: str, candidates: list[bytes],
                            ivs: list[bytes] | None = None) -> str | None:
    """Brute-force AES/XOR using key/IV literals discovered inside a DEX.

    Tries CBC, ECB, CTR, CFB and OFB over base64/hex payloads and common
    transforms (whitespace, alphabet substitution, reverse/swap).
    """
    keys = _rank_candidates(candidates)
    iv_pool = _rank_candidates((ivs or []) + candidates)
    iv_pool = [iv for iv in iv_pool if len(iv) == 16][:24]
    if not iv_pool:
        iv_pool = [b"\x00" * 16]

    raw = payload.strip()
    texts = [raw, re.sub(r"\s+", "", raw)]
    for src, dst in ((LIVXOW_SHUFFLED, LIVXOW_STANDARD), (SUB_TO, SUB_FROM)):
        mapped = substitute(raw, src, dst)
        texts.extend([mapped, re.sub(r"\s+", "", mapped)])

    blobs: list[bytes] = []
    for text in texts:
        blobs.extend(payload_bytes_candidates(text))

    variants: list[bytes] = []
    for data in blobs:
        for blob in (data, swap_adjacent(data[::-1]), data[::-1]):
            if blob and blob not in variants:
                variants.append(blob)

    # Repeating XOR with any printable candidate (cheap, runs first on
    # short keys); AES candidates are usually 16/24/32 bytes.
    xor_keys: list[bytes] = []
    for c in candidates:
        if 4 <= len(c) <= 64 and c not in xor_keys and \
                all(32 <= b < 127 for b in c):
            xor_keys.append(c)
    for blob in variants:
        for kb in xor_keys[:24]:
            out = bytes(b ^ kb[i % len(kb)] for i, b in enumerate(blob)).decode(
                "utf-8", "replace")
            if valid_plaintext(out):
                return out

    if not keys:
        return None
    for blob in variants:
        if not blob:
            continue
        aligned = len(blob) % 16 == 0
        for key in keys:
            attempts: list[tuple[str, bytes | None]] = []
            if aligned:
                attempts.append(("ECB", None))
                attempts.extend(("CBC", iv) for iv in [key] + iv_pool
                                if len(iv) == 16)
            attempts.extend((m, iv) for m in ("CTR", "CFB", "OFB")
                            for iv in ([key] + iv_pool[:4]) if len(iv) == 16)
            for mode_name, mode_iv in attempts:
                try:
                    out = aes_decrypt_mode(blob, key, mode_name, mode_iv).decode(
                        "utf-8", "replace")
                except Exception:
                    continue
                if valid_plaintext(out):
                    return out
    return None


def decrypt_auto(payload: str, xor_key: str = "", scheme: str = "auto",
                 ctx: dict | None = None) -> str:
    """Decrypt using one scheme, or try every known provider."""
    ctx = dict(ctx or {})
    if xor_key:
        ctx["xor_key"] = xor_key
    text = payload.strip()
    original = payload
    if valid_plaintext(text) and not is_wrapped_payload(text):
        return payload
    if is_wrapped_payload(text):
        text = unwrap_payload(text)

    if scheme != "auto":
        out = decrypt_scheme(text, scheme, ctx)
        return out if out else original

    # Fast, provider-specific passes first.
    for name in ("playztv", "sktech", "jiotvplus", "livxow", "cricify", "playfy"):
        out = decrypt_scheme(text, name, ctx)
        if out and valid_plaintext(out):
            return out

    # Schemes that need extra material or are slower.
    for name in ("megaplay", "sportzx"):
        out = decrypt_scheme(text, name, ctx)
        if out and valid_plaintext(out):
            return out

    if ctx.get("api_key"):
        out = decrypt_castle(text, ctx["api_key"])
        if out:
            return out
    # CastleTV with a DEX-discovered API key (candidate literals).
    for cand in ctx.get("candidates") or []:
        try:
            api_key = cand.decode("latin-1") if isinstance(cand, bytes) else str(cand)
        except Exception:
            continue
        out = decrypt_castle(text, api_key)
        if out:
            return out

    if ctx.get("key"):
        out = decrypt_generic_aes(text, ctx["key"], ctx.get("iv"))
        if out:
            return out

    # Unknown plugin: use key literals discovered in its DEX.
    out = decrypt_with_candidates(text, ctx.get("candidates") or [],
                                  ctx.get("ivs") or [])
    if out:
        return out

    # Last resort: PlayZTV XOR with the built-in key.
    try:
        raw = base64.b64decode(normalize_b64(text))
        out = bytes(b ^ XOR_KEY[i % len(XOR_KEY)] for i, b in enumerate(raw))
        decoded = out.decode("utf-8", "replace")
        if valid_plaintext(decoded):
            return decoded
    except Exception:
        pass
    return original
decrypt_any = decrypt_auto


# ===========================================================================
# HTTP / Firebase
# ===========================================================================

_SESSION_LOCAL = threading.local()


def _http_session():
    """Thread-local requests session (connection reuse under --jobs)."""
    if requests is None:
        return None
    session = getattr(_SESSION_LOCAL, "session", None)
    if session is None:
        session = requests.Session()
        session.headers.update({"Accept": "*/*",
                                "Accept-Encoding": "identity"})
        _SESSION_LOCAL.session = session
    return session


def _retryable_status(status: int) -> bool:
    return status == 429 or status >= 500


def _http_get_bytes(url: str, timeout: int, ua: str, verify: bool,
                    retries: int = 3) -> bytes:
    headers = {"User-Agent": ua}
    session = _http_session()
    if session is not None:
        last = None
        for attempt in range(retries):
            try:
                resp = session.get(url, headers=headers, timeout=timeout,
                                   verify=verify)
                if resp.status_code == 200:
                    return resp.content
                if not _retryable_status(resp.status_code):
                    raise RuntimeError(f"HTTP {resp.status_code} for {url}")
                last = RuntimeError(f"HTTP {resp.status_code} for {url}")
            except RuntimeError:
                raise
            except Exception as exc:
                last = exc
            if attempt + 1 < retries:
                time.sleep(min(0.5 * (2 ** attempt), 4.0))
        raise RuntimeError(str(last))
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            if not _retryable_status(exc.code):
                raise RuntimeError(f"HTTP {exc.code} for {url}") from exc
            last = exc
        except Exception as exc:
            last = exc
        if attempt + 1 < retries:
            time.sleep(min(0.5 * (2 ** attempt), 4.0))
    raise RuntimeError(str(last))


def fetch(url: str, timeout: int = 30, ua: str = PLAYZTV_UA,
          verify: bool = True) -> str:
    raw = _http_get_bytes(url, timeout, ua, verify)
    return raw.decode("utf-8", "replace")


def fetch_bytes(url: str, timeout: int = 30, ua: str = PLAYZTV_UA,
                verify: bool = True) -> bytes:
    """Download raw bytes (used for .cs3 plugins)."""
    return _http_get_bytes(url, timeout, ua, verify)


def firebase_body(provider: dict) -> tuple[str, str, dict]:
    cfg = provider["firebase"]
    url = ("https://firebaseremoteconfig.googleapis.com/v1/projects/"
           f"{cfg['project']}/namespaces/firebase:fetch")
    body = {
        "appInstanceId": uuid.uuid4().hex,
        "appInstanceIdToken": "",
        "appId": cfg["app_id"],
        "countryCode": cfg.get("country", "US"),
        "languageCode": cfg.get("language", "en-US"),
        "platformVersion": cfg.get("platform", "30"),
        "timeZone": cfg.get("tz", "UTC"),
        "appVersion": cfg["app_version"],
        "appBuild": cfg["app_build"],
        "packageName": cfg["package"],
        "sdkVersion": cfg.get("sdk", "22.1.0"),
        "analyticsUserProperties": {},
    }
    return url, cfg["api_key"], body


_FIREBASE_CACHE: dict[str, dict] = {}
_FIREBASE_LOCK = threading.Lock()


def firebase_entries(provider: dict, timeout: int = 20) -> dict:
    cfg0 = provider["firebase"]
    cache_key = cfg0["project"] + ":" + cfg0["app_id"]
    with _FIREBASE_LOCK:
        cached = _FIREBASE_CACHE.get(cache_key)
    if cached is not None:
        return dict(cached)
    url, api_key, body = firebase_body(provider)
    cfg = provider["firebase"]
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-Android-Package": cfg["package"],
        "X-Goog-Api-Key": api_key,
        "X-Google-GFE-Can-Retry": "yes",
        "User-Agent": "okhttp/4.12.0",
    }
    payload = json.dumps(body).encode()
    if requests is not None:
        resp = requests.post(url, data=payload, headers=headers, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
    else:
        req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode())
    entries = data.get("entries") or {}
    with _FIREBASE_LOCK:
        _FIREBASE_CACHE[cache_key] = dict(entries)
    return entries


def provider_base_candidates(provider: dict, timeout: int = 20) -> list[str]:
    """All plausible base URLs for a provider, best first."""
    out: list[str] = []

    def add(value) -> None:
        if isinstance(value, str) and value.startswith("http"):
            base = value.rstrip("/")
            if base not in out:
                out.append(base)

    if provider.get("firebase"):
        try:
            entries = firebase_entries(provider, timeout)
            for key in provider.get("api_entries", ["api_url"]):
                add(entries.get(key))
            for value in entries.values():
                add(value)
        except Exception as exc:
            print(f"[!] {provider['name']} Firebase lookup failed ({exc}); "
                  "trying known URLs", file=sys.stderr)
    for base in provider.get("known_bases", []):
        add(base)
    add(provider.get("default_base"))
    return out


def resolve_base_url(provider: dict, timeout: int = 20) -> str:
    candidates = provider_base_candidates(provider, timeout)
    if not candidates:
        return ""
    rel = provider.get("categories") or ""
    for base in candidates:
        if not rel:
            return base
        try:
            fetch(absolute(base, rel), timeout=min(timeout, 10),
                  ua=provider["ua"])
            return base
        except Exception:
            continue
    return candidates[0]


# ===========================================================================
# .cs3 / DEX inspection
# ===========================================================================

def _u32_at(data: bytes, offset: int) -> int:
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


def dex_strings(data: bytes) -> list[str]:
    if not data.startswith(b"dex\n"):
        raise ValueError("not a DEX file")
    count = _u32_at(data, 0x38)
    table = _u32_at(data, 0x3C)
    if table + count * 4 > len(data):
        raise ValueError("corrupt DEX string table")
    out: list[str] = []
    for i in range(count):
        str_off = _u32_at(data, table + i * 4)
        try:
            _, pos = _uleb128(data, str_off)
            end = data.index(b"\x00", pos)
        except (ValueError, IndexError):
            continue
        raw = data[pos:end]
        try:
            out.append(raw.decode("utf-8"))
        except UnicodeDecodeError:
            out.append(raw.decode("utf-8", "replace"))
    return out


FILL_ARRAY_16 = b"\x00\x03\x01\x00\x10\x00\x00\x00"


def dex_fill_arrays(dex: bytes) -> list[bytes]:
    found: list[bytes] = []
    for match in re.finditer(re.escape(FILL_ARRAY_16), dex):
        raw = dex[match.end():match.end() + 16]
        if len(raw) == 16 and all(32 <= b < 127 for b in raw):
            found.append(raw)
    return found


def _is_printable(raw: bytes) -> bool:
    return bool(raw) and all(32 <= b < 127 for b in raw)


def extract_key_candidates(values: set[str], fill: list[bytes]) -> list[bytes]:
    out: list[bytes] = list(fill)
    for text in values:
        if re.fullmatch(r"[A-Za-z0-9+/=_-]{16}", text):
            out.append(text.encode())
        elif re.fullmatch(r"[A-Za-z0-9+/=_-]{24}", text):
            out.append(text.encode())
        elif re.fullmatch(r"[A-Za-z0-9+/=_-]{32}", text):
            out.append(text.encode())
        elif re.fullmatch(r"[0-9a-fA-F]{32,64}", text) and len(text) % 2 == 0:
            out.append(bytes.fromhex(text))
        # Cricify-style "hexKey:hexIv"
        if ":" in text:
            parts = text.split(":")
            if len(parts) == 2 and all(len(p) in (32, 48, 64) and
                                       re.fullmatch(r"[0-9a-fA-F]+", p) for p in parts):
                out.extend(bytes.fromhex(p) for p in parts)
    return _rank_candidates(out)


def inspect_cs3(path: str | Path) -> dict:
    path = Path(path)
    with zipfile.ZipFile(path) as zf:
        manifest = {}
        try:
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        except Exception:
            pass
        dex_names = sorted(n for n in zf.namelist()
                           if re.fullmatch(r"classes\d*\.dex", n))
        dex_blobs = [zf.read(n) for n in dex_names]

    strings: list[str] = []
    fill: list[bytes] = []
    for dex in dex_blobs:  # merge every classes*.dex, not just the first
        strings.extend(dex_strings(dex))
        fill.extend(dex_fill_arrays(dex))
    values = set(strings)
    urls = sorted({s for s in values if s.startswith(("http://", "https://"))
                   and s not in ("http://", "https://")})
    uas = sorted({s for s in values
                  if re.search(r"(Dalvik|Mozilla|OTT Navigator|okhttp|PLAYFy)", s)})
    crypto = sorted({s for s in values
                     if re.search(r"(?i)crypto|aes|cipher|decrypt|sxr|megaplay", s)
                     and len(s) < 120})
    firebase = sorted({s for s in values
                       if s.startswith("AIza") or
                       re.fullmatch(r"1:\d+:android:[0-9a-f]+", s) or
                       re.fullmatch(r"\d{9,15}", s)})
    packages = sorted({s for s in values
                       if re.fullmatch(r"[a-z][a-z0-9_]+(\.[a-z0-9_]+){2,}", s)})
    endpoint_re = re.compile(
        r"(?i)^/?[\w./-]*(categories|cats?|events|channels|playlist|live|vod)[\w./-]*"
        r"\.(txt|json|m3u8?)$"
    )
    endpoints = sorted({s for s in values
                        if len(s) < 160 and endpoint_re.match(s)})
    bases = sorted({f"{u.split('://', 1)[0]}://{u.split('://', 1)[1].split('/', 1)[0]}"
                    for u in urls if "://" in u})
    candidates = extract_key_candidates(values, fill)
    return {
        "file": str(path),
        "size": path.stat().st_size,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "name": manifest.get("name"),
        "version": manifest.get("version"),
        "pluginClassName": manifest.get("pluginClassName"),
        "manifest": manifest,
        "dexFiles": dex_names,
        "dexStrings": len(strings),
        "urls": urls,
        "baseUrls": bases,
        "endpointPaths": endpoints,
        "userAgents": uas,
        "cryptoClasses": crypto,
        "firebase": firebase,
        "packages": packages[:12],
        "fillArrays": [c.decode("ascii", "replace") for c in fill],
        "keyCandidates": [c.decode("latin-1") for c in candidates],
        "keyCandidatesHex": [c.hex() for c in candidates if len(c) in (16, 24, 32)],
    }


def format_cs3(info: dict) -> list[str]:
    provider = plugin_matches_provider(info.get("name") or "", info)
    lines = [
        "=" * 78,
        f" {Path(info['file']).name}",
        "=" * 78,
        f" Path        : {info['file']}",
        f" Size        : {info['size']} bytes",
        f" SHA-256     : {info.get('sha256') or '-'}",
        f" Name        : {info.get('name') or '-'}",
        f" Version     : {info.get('version') or '-'}",
        f" Plugin class: {info.get('pluginClassName') or '-'}",
        f" DEX files   : {', '.join(info.get('dexFiles') or []) or '-'}",
        f" DEX strings : {info['dexStrings']}",
        f" Provider    : {provider['key'] if provider else '- (unknown, will probe)'}",
    ]
    lines.append("")
    lines.append(f" Base URLs ({len(info.get('baseUrls') or [])}):")
    for base in (info.get("baseUrls") or [])[:12]:
        lines.append(f"   {base}")
    if info.get("endpointPaths"):
        lines.append("")
        lines.append(f" Endpoint paths ({len(info['endpointPaths'])}):")
        for path in info["endpointPaths"][:20]:
            lines.append(f"   {path}")
    probe = plugin_probe_urls(info, 8)
    if probe:
        lines.append("")
        lines.append(" Probe URLs (first 8):")
        for url in probe:
            lines.append(f"   {url}")
    lines.append("")
    lines.append(f" URLs ({len(info['urls'])}):")
    for url in info["urls"][:40]:
        lines.append(f"   {url}")
    if len(info["urls"]) > 40:
        lines.append(f"   ... {len(info['urls']) - 40} more")

    if info["userAgents"]:
        lines.append("")
        lines.append(" User agents:")
        for ua in info["userAgents"][:8]:
            lines.append(f"   {ua}")

    if info["cryptoClasses"]:
        lines.append("")
        lines.append(" Crypto-related strings:")
        for name in info["cryptoClasses"][:20]:
            lines.append(f"   {name}")

    if info["firebase"]:
        lines.append("")
        lines.append(" Firebase / app identifiers:")
        for value in info["firebase"][:12]:
            lines.append(f"   {value}")

    if info["keyCandidates"]:
        lines.append("")
        lines.append(f" AES key/IV candidates ({len(info['keyCandidates'])}):")
        for value in info["keyCandidates"][:40]:
            lines.append(f"   {value!r}")
    return lines


def scan_dir(directory: str | Path) -> list[dict]:
    results = []
    for path in sorted(Path(directory).rglob("*.cs3")):
        try:
            info = inspect_cs3(path)
        except Exception as exc:
            results.append({"file": str(path), "error": str(exc)})
            continue
        results.append({
            "file": str(path),
            "name": info.get("name"),
            "version": info.get("version"),
            "pluginClassName": info.get("pluginClassName"),
            "urls": len(info["urls"]),
            "keyCandidates": len(info["keyCandidates"]),
            "crypto": bool(info["cryptoClasses"]),
        })
    return results


# ===========================================================================
# Fetch all .cs3 plugins, download them and decrypt their payloads
# ===========================================================================

PROVIDER_HINTS = {
    "playztv": ("playz", "cncverse.playz"),
    "sktech": ("sktech", "sklive", "knskap"),
    "jiotvplus": ("jiotvplus", "jtvplus", "jiotv+"),
    "livxow": ("livxow",),
    "cricify": ("cricify", "cricfy"),
    "playfy": ("playfy",),
    "megaplay": ("anikoto", "animesuge", "megaplay"),
    "castle": ("castle",),
    "sportzx": ("sportzx",),
}


def safe_plugin_name(name: str) -> str:
    base = Path(str(name).replace("\\", "/")).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned or "plugin"


def iter_plugin_entries(obj) -> list[dict]:
    """Find CloudStream plugin dicts in a repo JSON of any shape."""
    out: list[dict] = []
    seen: set[int] = set()

    def walk(value) -> None:
        if id(value) in seen:
            return
        seen.add(id(value))
        if isinstance(value, dict):
            url = value.get("url") or value.get("downloadUrl")
            if isinstance(url, str) and ".cs3" in url.lower():
                out.append(value)
            for key, child in value.items():
                if key in ("url", "downloadUrl"):
                    continue
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(obj)
    return out


def repo_list_urls(obj) -> list[str]:
    """Follow CloudStream pluginLists references."""
    urls: list[str] = []

    def walk(value) -> None:
        if isinstance(value, dict):
            for key in ("pluginLists", "pluginRepositories", "lists", "repositories"):
                child = value.get(key)
                if isinstance(child, str) and child.startswith("http"):
                    urls.append(child)
                elif isinstance(child, list):
                    for item in child:
                        if isinstance(item, str) and item.startswith("http"):
                            urls.append(item)
                        elif isinstance(item, dict):
                            u = item.get("url") or item.get("listUrl")
                            if isinstance(u, str) and u.startswith("http"):
                                urls.append(u)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(obj)
    return urls


def fetch_repo_plugins(repo_url: str, timeout: int = 30,
                       ua: str = PLAYZTV_UA, verify: bool = True) -> list[dict]:
    queue = [repo_url]
    seen: set[str] = set()
    plugins: list[dict] = []
    seen_urls: set[str] = set()
    while queue:
        url = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        try:
            obj = safe_json_load(fetch(url, timeout=timeout, ua=ua, verify=verify))
        except Exception as exc:
            print(f"[!] Could not fetch plugin list {url}: {exc}", file=sys.stderr)
            continue
        if obj is None:
            continue
        queue.extend(u for u in repo_list_urls(obj) if u not in seen)
        for entry in iter_plugin_entries(obj):
            plugin_url = entry.get("url") or entry.get("downloadUrl")
            if plugin_url and plugin_url not in seen_urls:
                seen_urls.add(plugin_url)
                plugins.append(entry)
    return plugins


def download_plugin(entry: dict, directory: str | Path, timeout: int = 30,
                    ua: str = PLAYZTV_UA, verify: bool = True,
                    verify_hash: bool = True, refresh: bool = False) -> Path:
    url = entry.get("url") or entry.get("downloadUrl")
    if not url:
        raise ValueError("plugin entry has no URL")
    name = (entry.get("name") or entry.get("internalName") or
            Path(url).stem)
    path = Path(directory) / (safe_plugin_name(name) + ".cs3")
    path.parent.mkdir(parents=True, exist_ok=True)
    expected = entry.get("fileSize")
    expected_hash = str(entry.get("fileHash") or "")
    if expected_hash.lower().startswith("sha256-"):
        expected_hash = expected_hash.split("-", 1)[1].lower()

    def matches_hash(raw: bytes) -> bool:
        return (not verify_hash or not expected_hash or
                hashlib.sha256(raw).hexdigest() == expected_hash)

    if not refresh and path.exists() and path.stat().st_size > 1000:
        if not expected or path.stat().st_size == int(expected):
            if matches_hash(path.read_bytes()):
                return path
    raw = fetch_bytes(url, timeout=timeout, ua=ua, verify=verify)
    if not raw.startswith(b"PK"):
        raise ValueError(f"not a ZIP/.cs3 file: {url}")
    if expected and len(raw) != int(expected):
        raise ValueError(f"size mismatch for {url}: {len(raw)} != {expected}")
    if not matches_hash(raw):
        raise ValueError(f"sha256 mismatch for {url}")
    path.write_bytes(raw)
    return path


def plugin_matches_provider(name: str, info: dict,
                            entry: dict | None = None) -> dict | None:
    parts = [name or "", info.get("name") or "", info.get("pluginClassName") or ""]
    if entry:
        parts.extend([entry.get("name") or "", entry.get("internalName") or ""])
    hay = " ".join(parts).lower()
    for key, hints in PROVIDER_HINTS.items():
        if any(hint in hay for hint in hints):
            return PLUGIN_PROVIDERS[key]
    return None


def normalize_provider_items(provider: dict, kind: str, text: str,
                             base: str) -> list[dict]:
    obj = safe_json_load(text)
    if not isinstance(obj, list):
        return []
    key = provider["key"]
    items: list[dict] = []
    for raw in obj:
        if not isinstance(raw, dict):
            continue
        if key == "cricify":
            if kind == "categories":
                items.append({
                    "name": raw.get("title") or raw.get("name") or "",
                    "api": raw.get("catLink") or "",
                    "raw": raw,
                })
            else:
                info = dict(raw.get("eventInfo") or {})
                info.setdefault("eventName", raw.get("title") or raw.get("name") or "")
                info.setdefault("category", raw.get("cat") or "")
                items.append(info)
        elif key == "playfy":
            ident = str(raw.get("id") or raw.get("slug") or "")
            items.append({
                "name": raw.get("title") or raw.get("name") or "",
                "api": absolute(base, ident) if ident else "",
                "raw": raw,
            })
        elif key == "sportzx":
            link = str(raw.get("catLink") or raw.get("id") or "")
            items.append({
                "name": raw.get("title") or raw.get("name") or "",
                "api": absolute(base, link) if link else "",
                "raw": raw,
            })
        else:
            field = provider.get("cat_field" if kind == "categories"
                                 else "event_field", "")
            inner = raw.get(field) if field else raw
            if isinstance(inner, str):
                try:
                    inner = json.loads(inner)
                except Exception:
                    continue
            if isinstance(inner, dict):
                items.append(inner)
            else:
                items.append(raw)
    return items


def collect_provider_data(provider: dict, timeout: int = 30,
                          verify: bool = True, base: str | None = None) -> dict:
    """Fetch and decrypt the payloads of one known provider.

    Tries every discovered/known base URL until one answers, and keeps
    partial results if only one of categories/events is reachable.
    """
    ua = provider["ua"]
    ctx: dict = {}
    if provider["key"] == "playfy":
        try:
            ctx["lora"] = (firebase_entries(provider, timeout).get("lora")
                           or PLAYFY_LORA)
        except Exception:
            ctx["lora"] = PLAYFY_LORA
        ctx["sig"] = PLAYFY_SIG

    result = {
        "provider": provider["key"],
        "name": provider["name"],
        "scheme": provider["scheme"],
        "base": "",
        "payloads": {},
        "categories": [],
        "events": [],
        "channels": [],
        "errors": [],
    }

    if provider.get("playlist"):
        result["base"] = provider["playlist"]
        raw = fetch(provider["playlist"], timeout=timeout, ua=ua, verify=verify)
        plain = decrypt_auto(raw, scheme=provider["scheme"], ctx=ctx)
        result["payloads"]["playlist"] = plain
        result["channels"] = parse_m3u(plain)
        return result

    bases = [base] if base else provider_base_candidates(provider, timeout)
    if not bases:
        bases = [""]
    for candidate in bases:
        base_url = candidate.rstrip("/")
        got_any = False
        kind_errors: list[str] = []
        for kind in ("categories", "events"):
            rel = provider.get(kind)
            if not rel:
                continue
            try:
                raw = fetch(absolute(base_url, rel), timeout=timeout,
                            ua=ua, verify=verify)
                plain = decrypt_auto(raw, scheme=provider["scheme"], ctx=ctx)
                if not plain:
                    raise ValueError("empty decrypted payload")
                result["payloads"][kind] = plain
                result[kind] = normalize_provider_items(provider, kind, plain,
                                                        base_url)
                got_any = True
            except Exception as exc:
                kind_errors.append(f"{kind}: {exc}")
        if got_any:
            result["base"] = base_url
            if kind_errors:
                result["errors"] = kind_errors
            return result
        if base_url:
            result["errors"].append(f"{base_url}: {'; '.join(kind_errors)}")

    if not result["errors"]:
        result["errors"].append("no base URL could be resolved")
    raise RuntimeError("; ".join(result["errors"][:4]))


DATA_URL_RE = re.compile(
    r"(?i)(\.txt|\.json|\.m3u8?|/cats?\.|/categories/|/events\.|/channels/)"
)

COMMON_DATA_PATHS = (
    "/cats.txt",
    "/categories.txt",
    "/category.txt",
    "/events.txt",
    "/event.txt",
    "/channels.txt",
    "/playlist.m3u",
    "/live.m3u",
)


def plugin_probe_urls(info: dict, limit: int = 8) -> list[str]:
    """Build candidate data endpoints from the plugin's own DEX strings."""
    relative: list[str] = []
    absolute: list[str] = []

    def add(bucket: list[str], value: str) -> None:
        value = value.strip()
        if value.startswith("http") and value not in bucket:
            bucket.append(value)

    # Endpoints relative to the plugin's own base URLs.
    bases = info.get("baseUrls") or []
    paths = list(info.get("endpointPaths") or [])
    if not paths:
        paths = list(COMMON_DATA_PATHS)
    for base in bases:
        for path in paths:
            add(relative, base.rstrip("/") + "/" + path.lstrip("/"))

    # Absolute data URLs found in the DEX.
    for url in info.get("urls", []):
        if DATA_URL_RE.search(url):
            add(absolute, url)

    # Keep room for absolute playlists even when many relative paths exist.
    if absolute:
        rel_limit = max(1, limit // 2)
        out = relative[:rel_limit]
        for url in absolute:
            if url not in out:
                out.append(url)
    else:
        out = relative
    return out[:limit]


def payload_has_data(text: str | None) -> bool:
    """Reject HTML/error noise so only real JSON/M3U payloads are saved."""
    if not text:
        return False
    stripped = text.lstrip()
    if stripped.startswith(("#EXTM3U", "#EXTINF", "#KODIPROP")):
        return True
    obj = safe_json_load(stripped)
    return isinstance(obj, (list, dict)) and bool(obj)


def castle_api_key_candidates(info: dict) -> list[str]:
    """Plausible CastleTV base64 API keys found in the plugin DEX."""
    out: list[str] = []
    pool = list(info.get("keyCandidates") or [])
    for value in info.get("fillArrays") or []:
        pool.append(str(value))
    for value in pool:
        value = str(value).strip()
        if len(value) < 12 or not re.fullmatch(r"[A-Za-z0-9+/=_-]+", value):
            continue
        try:
            raw = base64.b64decode(normalize_b64(value))
        except Exception:
            continue
        if 8 <= len(raw) <= 64 and value not in out:
            out.append(value)
    return out[:24]


def decrypt_unknown_payloads(info: dict, args: argparse.Namespace,
                             limit: int = 8,
                             scheme: str = "auto") -> dict[str, str]:
    """Probe DEX-discovered URLs (in parallel) and decrypt them."""
    candidates = [c.encode("latin-1") for c in info.get("keyCandidates", [])]
    ctx = {"candidates": candidates, "ivs": candidates}
    found: dict[str, str] = {}
    uas = info.get("userAgents") or []
    ua = uas[0] if uas else getattr(args, "repo_ua", PLAYZTV_UA)
    urls = plugin_probe_urls(info, limit)
    probe_timeout = min(getattr(args, "timeout", 30), 10)
    verify = not getattr(args, "no_verify", False)

    def attempt(url: str) -> tuple[str, str] | None:
        try:
            raw = fetch(url, timeout=probe_timeout, ua=ua, verify=verify)
        except Exception:
            return None
        # CastleTV: the API key itself lives in the DEX, not in ctx.
        plains: list[str] = []
        if scheme == "castle":
            for api_key in castle_api_key_candidates(info):
                out = decrypt_castle(raw, api_key)
                if out:
                    plains.append(out)
                    break
        plains.append(decrypt_auto(raw, scheme=scheme, ctx=ctx))
        if scheme != "auto":
            plains.append(decrypt_auto(raw, scheme="auto", ctx=ctx))
        for plain in plains:
            if plain and payload_has_data(plain):
                return url, plain
        return None

    jobs = max(1, min(int(getattr(args, "jobs", 4) or 4), 8))
    if jobs == 1 or len(urls) <= 1:
        results = [attempt(u) for u in urls]
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            results = list(pool.map(attempt, urls))
    for item in results:
        if item:
            found[item[0]] = item[1]
    return found


def load_cached_plugin_data(plugin_out: Path) -> dict | None:
    """Rebuild a decrypted summary from an earlier run's saved files."""
    data_file = plugin_out / "data.json"
    if data_file.exists():
        try:
            data = json.loads(data_file.read_text(encoding="utf-8"))
            if data.get("payloads"):
                return {
                    "base": data.get("base", ""),
                    "categories": len(data.get("categories") or []),
                    "events": len(data.get("events") or []),
                    "channels": len(data.get("channels") or []),
                    "payloads": sorted(data["payloads"]),
                }
        except Exception:
            pass
    mapping_file = plugin_out / "payloads.json"
    if mapping_file.exists():
        try:
            mapping = json.loads(mapping_file.read_text(encoding="utf-8"))
            urls = [m["url"] for m in mapping if isinstance(m, dict) and m.get("url")]
            if urls:
                return {"urls": urls}
        except Exception:
            pass
    return None


def _finish_record(record: dict, started: float) -> dict:
    record["seconds"] = round(time.monotonic() - started, 2)
    return record


def process_cs3_plugin(entry: dict, path: Path, args: argparse.Namespace,
                       out_dir: Path) -> dict:
    """Inspect one .cs3, then decrypt whatever provider data it exposes."""
    started = time.monotonic()
    info = inspect_cs3(path)
    name = (entry.get("name") or entry.get("internalName") or
            info.get("name") or path.stem)
    provider = plugin_matches_provider(name, info, entry)
    record = {
        "name": name,
        "file": str(path),
        "version": info.get("version"),
        "pluginClass": info.get("pluginClassName"),
        "scheme": provider["scheme"] if provider else "auto",
        "provider": provider["key"] if provider else None,
        "dexStrings": info["dexStrings"],
        "urls": len(info["urls"]),
        "endpoints": len(info.get("endpointPaths") or []),
        "keyCandidates": len(info["keyCandidates"]),
        "decrypted": {},
    }
    plugin_out = out_dir / safe_plugin_name(name)
    plugin_out.mkdir(parents=True, exist_ok=True)
    save(plugin_out, "inspect.json", info)

    if getattr(args, "reuse", False):
        cached = load_cached_plugin_data(plugin_out)
        if cached is not None:
            record["decrypted"] = cached
            record["reused"] = True
            record["seconds"] = round(time.monotonic() - started, 2)
            return record

    def save_found(found: dict[str, str]) -> list[str]:
        mapping = []
        for i, (url, text) in enumerate(found.items()):
            name = f"payload_{i}.txt"
            save_text(plugin_out, name, text)
            mapping.append({"url": url, "file": name, "bytes": len(text.encode("utf-8"))})
        if mapping:
            save(plugin_out, "payloads.json", mapping)
        return list(found)

    if provider is not None and not (provider.get("categories") or
                                     provider.get("events") or
                                     provider.get("playlist")):
        # Known provider without a hard-coded API path (MegaPlay/CastleTV):
        # probe endpoints found in the plugin's own DEX with its scheme.
        if not args.no_probe:
            found = decrypt_unknown_payloads(info, args, args.probe_limit,
                                             scheme=provider["scheme"])
            if found:
                record["decrypted"] = {"urls": save_found(found)}
            else:
                record["error"] = ("no API endpoints in plugin and no DEX "
                                   "payload could be decrypted")
        return _finish_record(record, started)

    if provider is not None:
        try:
            data = collect_provider_data(provider, args.timeout,
                                         not args.no_verify)
            save(plugin_out, "data.json", data)
            for kind, text in data["payloads"].items():
                save_text(plugin_out, f"{kind}.txt", text)
            record["decrypted"] = {
                "base": data["base"],
                "categories": len(data["categories"]),
                "events": len(data["events"]),
                "channels": len(data["channels"]),
                "payloads": sorted(data["payloads"]),
            }
            if data.get("errors"):
                record["warnings"] = data["errors"]
            if not data["payloads"] and not args.no_probe:
                found = decrypt_unknown_payloads(info, args, args.probe_limit,
                                                 scheme=provider["scheme"])
                if not found:
                    found = decrypt_unknown_payloads(info, args,
                                                     args.probe_limit)
                record["decrypted"]["urls"] = save_found(found)
        except Exception as exc:
            if not args.no_probe:
                found = decrypt_unknown_payloads(info, args, args.probe_limit,
                                                 scheme=provider["scheme"])
                if not found:
                    found = decrypt_unknown_payloads(info, args,
                                                     args.probe_limit)
                if found:
                    record["decrypted"] = {"urls": save_found(found)}
                    record["warning"] = (
                        f"known provider unreachable ({exc}); used DEX probe")
                    return _finish_record(record, started)
            record["error"] = f"provider fetch/decrypt failed: {exc}"
    elif not args.no_probe:
        record["decrypted"] = {
            "urls": save_found(decrypt_unknown_payloads(info, args,
                                                        args.probe_limit))
        }
    return _finish_record(record, started)


def _has_decrypted(record: dict) -> bool:
    dec = record.get("decrypted") or {}
    return bool(dec.get("categories") or dec.get("events") or
                dec.get("channels") or dec.get("urls"))


def report_totals(records: list[dict]) -> dict:
    totals = {"categories": 0, "events": 0, "channels": 0, "payloadUrls": 0}
    for rec in records:
        dec = rec.get("decrypted") or {}
        totals["categories"] += int(dec.get("categories") or 0)
        totals["events"] += int(dec.get("events") or 0)
        totals["channels"] += int(dec.get("channels") or 0)
        totals["payloadUrls"] += len(dec.get("urls") or [])
    return totals


def export_merged_m3u(records: list[dict], dec_dir: Path,
                      out_path: str | Path) -> Path:
    """Merge every decrypted channel/playlist under dec_dir into one M3U."""
    seen_urls: set[str] = set()
    entries: list[str] = []

    def add_channel(name: str, url: str, group: str = "", logo: str = "") -> None:
        url = (url or "").strip()
        if not url or url in seen_urls:
            return
        seen_urls.add(url)
        attrs = ""
        if group:
            attrs += f' group-title="{group}"'
        if logo:
            attrs += f' tvg-logo="{logo}"'
        entries.append(f"#EXTINF:-1{attrs},{name or url}\n{url}")

    for rec in records:
        plugin_dir = Path(dec_dir) / safe_plugin_name(rec.get("name") or "")
        data_file = plugin_dir / "data.json"
        if data_file.exists():
            try:
                data = json.loads(data_file.read_text(encoding="utf-8"))
            except Exception:
                data = {}
            for ch in data.get("channels") or []:
                if isinstance(ch, dict):
                    add_channel(str(ch.get("name") or ""), str(ch.get("url") or ""),
                                str(ch.get("group") or ""), str(ch.get("logo") or ""))
            for text in (data.get("payloads") or {}).values():
                if isinstance(text, str) and text.lstrip().startswith("#EXT"):
                    for ch in parse_m3u(text):
                        add_channel(ch["name"], ch["url"], ch.get("group", ""),
                                    ch.get("logo", ""))
        for payload in sorted(plugin_dir.glob("payload_*.txt"))[:50]:
            try:
                text = payload.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            if text.lstrip().startswith("#EXT"):
                for ch in parse_m3u(text):
                    add_channel(ch["name"], ch["url"], ch.get("group", ""),
                                ch.get("logo", ""))

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    body = "#EXTM3U\n" + "\n".join(entries) + ("\n" if entries else "")
    out_path.write_text(body, encoding="utf-8")
    return out_path


def write_cs3_report(records: list[dict], repo: str, out_dir: Path,
                     duration: float | None = None) -> Path:
    ok = [r for r in records if _has_decrypted(r)]
    failed = [r for r in records if r.get("error") and not _has_decrypted(r)]
    totals = report_totals(records)
    save(out_dir, "cs3_report.json", {
        "repo": repo,
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "durationSeconds": round(duration, 2) if duration is not None else None,
        "count": len(records),
        "decrypted": len(ok),
        "failed": len(failed),
        "totals": totals,
        "plugins": records,
    })
    lines = [
        "# CS3 fetch / decrypt report",
        "",
        f"- Source: `{repo}`",
        f"- Plugins: {len(records)}",
        f"- Decrypted: {len(ok)}",
        f"- Failed: {len(failed)}",
        f"- Categories: {totals['categories']}",
        f"- Events: {totals['events']}",
        f"- Channels: {totals['channels']}",
        f"- Payload URLs: {totals['payloadUrls']}",
    ]
    if duration is not None:
        lines.append(f"- Duration: {duration:.1f}s")
    lines.extend([
        "",
        "| Plugin | Provider | Scheme | Categories | Events | Channels | URLs | Status |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | --- |",
    ])
    for rec in records:
        dec = rec.get("decrypted") or {}
        if rec.get("error") and not _has_decrypted(rec):
            status = "error"
        elif _has_decrypted(rec):
            status = "ok"
        else:
            status = "no payload"
        lines.append(
            f"| {rec['name']} | {rec.get('provider') or '-'} | "
            f"{rec.get('scheme') or '-'} | {dec.get('categories', 0)} | "
            f"{dec.get('events', 0)} | {dec.get('channels', 0)} | "
            f"{len(dec.get('urls', []))} | {status} |"
        )
    if failed:
        lines.extend(["", "## Failures", ""])
        for rec in failed:
            lines.append(f"- **{rec['name']}**: {rec['error']}")
    path = save_text(out_dir, "cs3_report.md", "\n".join(lines) + "\n")
    return path


def record_status(record: dict) -> str:
    dec = record.get("decrypted") or {}
    if dec.get("channels"):
        return f"{dec['channels']} channels"
    if dec.get("categories") or dec.get("events"):
        return f"{dec.get('categories', 0)} cats / {dec.get('events', 0)} events"
    if dec.get("urls"):
        return f"{len(dec['urls'])} payload URL(s)"
    if record.get("error"):
        return "error"
    return "no payload"


def plugin_provider_key(entry: dict, name: str = "") -> str | None:
    hay = " ".join([
        name,
        str(entry.get("name") or ""),
        str(entry.get("internalName") or ""),
        str(entry.get("pluginClassName") or ""),
    ]).lower()
    for key, hints in PROVIDER_HINTS.items():
        if any(hint in hay for hint in hints):
            return key
    return None


def split_filter(value: str | None) -> set[str]:
    return {part.strip().lower() for part in (value or "").split(",")
            if part.strip()}


def filter_plugins(entries: list[dict], only: str | None,
                   skip: str | None) -> list[dict]:
    only_set = split_filter(only)
    skip_set = split_filter(skip)
    if not only_set and not skip_set:
        return entries
    kept = []
    for entry in entries:
        name = str(entry.get("name") or entry.get("internalName") or "")
        key = plugin_provider_key(entry, name)
        hay = f"{name} {key or ''}".lower()
        if only_set and not (key in only_set or
                             any(token in hay for token in only_set)):
            continue
        if skip_set and (key in skip_set or
                         any(token in hay for token in skip_set)):
            continue
        kept.append(entry)
    return kept


def batch_process(entries: list[dict], args: argparse.Namespace,
                  cs3_dir: Path, dec_dir: Path) -> list[dict]:
    """Download and process entries concurrently; keep input order."""
    total = len(entries)
    records: list[dict | None] = [None] * total
    jobs = max(1, int(getattr(args, "jobs", 1) or 1))

    def work(entry: dict) -> dict:
        url = entry.get("url") or entry.get("downloadUrl") or ""
        name = (entry.get("name") or entry.get("internalName") or
                Path(url).stem)
        try:
            path = download_plugin(entry, cs3_dir, args.timeout,
                                   PLAYZTV_UA, not args.no_verify,
                                   verify_hash=not getattr(
                                       args, "no_verify_hash", False),
                                   refresh=getattr(args, "refresh", False))
        except Exception as exc:
            return {"name": name, "error": f"download failed: {exc}"}
        try:
            return process_cs3_plugin(entry, path, args, dec_dir)
        except Exception as exc:
            return {"name": name, "file": str(path),
                    "error": f"inspect failed: {exc}"}

    def report(done: int, rec: dict) -> None:
        if getattr(args, "quiet", False):
            return
        print(f"[{done}/{total}] {rec.get('name')} -> {record_status(rec)}",
              file=sys.stderr)

    if jobs == 1:
        for i, entry in enumerate(entries, 1):
            records[i - 1] = work(entry)
            report(i, records[i - 1])
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            futures = {pool.submit(work, entry): i
                       for i, entry in enumerate(entries)}
            done = 0
            for future in concurrent.futures.as_completed(futures):
                i = futures[future]
                try:
                    records[i] = future.result()
                except Exception as exc:
                    entry = entries[i]
                    records[i] = {
                        "name": entry.get("name") or entry.get("internalName")
                        or "plugin",
                        "error": f"worker failed: {exc}",
                    }
                done += 1
                report(done, records[i])
    return [rec for rec in records if rec is not None]


def finish_batch(records: list[dict], source: str, out_dir: Path,
                 cs3_dir: Path | None, dec_dir: Path,
                 args: argparse.Namespace | None = None) -> int:
    duration = getattr(args, "_batch_started", None)
    elapsed = (time.monotonic() - duration) if duration else None
    report = write_cs3_report(records, source, out_dir, duration=elapsed)
    ok = sum(1 for r in records if _has_decrypted(r))
    failed = sum(1 for r in records if not _has_decrypted(r))
    totals = report_totals(records)
    print(f"\n[+] Decrypted payloads for {ok}/{len(records)} plugins "
          f"({failed} without payload)", file=sys.stderr)
    print(f"[+] Totals: {totals['categories']} categories, "
          f"{totals['events']} events, {totals['channels']} channels, "
          f"{totals['payloadUrls']} payload URLs", file=sys.stderr)
    print(f"[+] Saved {report}", file=sys.stderr)
    print(f"[+] Saved {out_dir / 'cs3_report.json'}", file=sys.stderr)
    if cs3_dir is not None:
        print(f"[+] Plugins: {cs3_dir}", file=sys.stderr)
    print(f"[+] Decrypted data: {dec_dir}", file=sys.stderr)
    m3u_out = getattr(args, "m3u_out", None) if args else None
    if m3u_out:
        merged = export_merged_m3u(records, dec_dir, m3u_out)
        print(f"[+] Merged playlist: {merged}", file=sys.stderr)
    if args is not None and getattr(args, "strict", False):
        return 1 if (failed or ok == 0) else 0
    return 1 if ok == 0 and records else 0


def list_repo_plugins(args: argparse.Namespace) -> int:
    """Print a repo's plugin table without downloading/decrypting."""
    repo = args.repo or DEFAULT_CS3_REPO
    plugins = fetch_repo_plugins(repo, args.timeout, PLAYZTV_UA,
                                 not args.no_verify)
    plugins = filter_plugins(plugins, getattr(args, "only", None),
                             getattr(args, "skip", None))
    if args.max_plugins:
        plugins = plugins[: args.max_plugins]
    rows = []
    for entry in plugins:
        name = entry.get("name") or entry.get("internalName") or \
            Path(entry.get("url") or "").stem
        key = plugin_provider_key(entry, str(name))
        rows.append({
            "name": name,
            "provider": key,
            "scheme": PLUGIN_PROVIDERS[key]["scheme"] if key else "auto",
            "version": entry.get("version"),
            "fileSize": entry.get("fileSize"),
            "url": entry.get("url") or entry.get("downloadUrl"),
        })
    if getattr(args, "json", False):
        print(json.dumps({"repo": repo, "count": len(rows), "plugins": rows},
                         indent=2, ensure_ascii=False))
    else:
        print(f"Repo: {repo}")
        print(f"Plugins: {len(rows)}")
        for row in rows:
            print(f"  {row['name']:<32} {row['provider'] or '-':<10} "
                  f"v{row['version'] or '-'}  {row['fileSize'] or '-'} B")
    return 0 if rows else 2


def fetch_all_cs3(args: argparse.Namespace) -> int:
    """Download every .cs3 from a CloudStream repo and decrypt its payloads."""
    args._batch_started = time.monotonic()
    if getattr(args, "list_repo", False) or getattr(args, "dry_run", False):
        return list_repo_plugins(args)
    args.repo_ua = PLAYZTV_UA
    verify = not args.no_verify
    out_dir = Path(args.out)
    cs3_dir = Path(args.cs3_dir) if args.cs3_dir else out_dir / "cs3"
    dec_dir = out_dir / "cs3_decrypted"
    dec_dir.mkdir(parents=True, exist_ok=True)

    repo = args.repo or DEFAULT_CS3_REPO
    print(f"[*] Fetching plugin list: {repo}", file=sys.stderr)
    plugins = fetch_repo_plugins(repo, args.timeout, PLAYZTV_UA, verify)
    plugins = filter_plugins(plugins, args.only, args.skip)
    if args.max_plugins:
        plugins = plugins[: args.max_plugins]
    if not plugins:
        print("[-] No .cs3 plugins matched", file=sys.stderr)
        return 2
    print(f"[+] {len(plugins)} plugins found; jobs={args.jobs}",
          file=sys.stderr)

    records = batch_process(plugins, args, cs3_dir, dec_dir)
    return finish_batch(records, repo, out_dir, cs3_dir, dec_dir, args)


def decrypt_local_cs3(args: argparse.Namespace) -> int:
    """Decrypt payloads of every local .cs3 under --scan (no downloading)."""
    args._batch_started = time.monotonic()
    args.repo_ua = PLAYZTV_UA
    root = Path(args.scan)
    files = sorted(root.rglob("*.cs3"))
    if not files:
        print(f"[-] No .cs3 files under {root}", file=sys.stderr)
        return 2
    # apply --only/--skip on file names
    entries = []
    for path in files:
        name = path.stem
        entry = {"name": name, "url": str(path), "_path": str(path)}
        entries.append(entry)
    entries = filter_plugins(entries, getattr(args, "only", None),
                             getattr(args, "skip", None))
    if not entries:
        print("[-] No .cs3 files matched filters", file=sys.stderr)
        return 2

    out_dir = Path(args.out)
    dec_dir = out_dir / "cs3_decrypted"
    dec_dir.mkdir(parents=True, exist_ok=True)

    total = len(entries)
    records: list[dict | None] = [None] * total
    jobs = max(1, int(getattr(args, "jobs", 1) or 1))

    def work(entry: dict) -> dict:
        path = Path(entry["_path"])
        try:
            return process_cs3_plugin({"name": entry["name"]}, path, args, dec_dir)
        except Exception as exc:
            return {"name": path.stem, "error": f"inspect failed: {exc}"}

    def report(done: int, rec: dict) -> None:
        if getattr(args, "quiet", False):
            return
        print(f"[{done}/{total}] {rec.get('name')} -> {record_status(rec)}",
              file=sys.stderr)

    if jobs == 1:
        for i, entry in enumerate(entries, 1):
            records[i - 1] = work(entry)
            report(i, records[i - 1])
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            futures = {pool.submit(work, entry): i for i, entry in enumerate(entries)}
            done = 0
            for future in concurrent.futures.as_completed(futures):
                i = futures[future]
                try:
                    records[i] = future.result()
                except Exception as exc:
                    records[i] = {"name": entries[i]["name"], "error": f"worker failed: {exc}"}
                done += 1
                report(done, records[i])
    return finish_batch([r for r in records if r is not None], str(root),
                        out_dir, None, dec_dir, args)


# ===========================================================================
# Parsing / tables
# ===========================================================================

def parse_list(raw: str, field: str, scheme: str) -> list[dict]:
    decrypted = decrypt_auto(raw, scheme=scheme)
    items = safe_json_load(decrypted)
    if not isinstance(items, list):
        return []
    result = []
    for item in items:
        inner = item.get(field) if isinstance(item, dict) else None
        if isinstance(inner, str):
            try:
                entry = json.loads(inner)
            except json.JSONDecodeError:
                continue
        elif isinstance(inner, dict):
            entry = inner
        else:
            entry = item if isinstance(item, dict) else {}
        result.append(entry)
    return result


def parse_m3u(text: str) -> list[dict]:
    lines = text.splitlines()
    channels: list[dict] = []
    for i, line in enumerate(lines):
        if not line.startswith("#EXTINF"):
            continue
        name = line.rsplit(",", 1)[-1].strip()
        attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', line))
        url = ""
        for nxt in lines[i + 1:]:
            if nxt.startswith("#"):
                continue
            if nxt.strip():
                url = nxt.strip()
            break
        channels.append({
            "name": name,
            "group": attrs.get("group-title", ""),
            "tvg_id": attrs.get("tvg-id", ""),
            "logo": attrs.get("tvg-logo", ""),
            "language": attrs.get("tvg-language", ""),
            "url": url,
        })
    return channels


def absolute(base: str, path: str) -> str:
    if not path:
        return ""
    if path.startswith(("http://", "https://")):
        return path
    return base.rstrip("/") + "/" + path.lstrip("/")


def cut(value: object, width: int) -> str:
    text = "" if value is None else str(value)
    return text if len(text) <= width else text[: width - 1] + "…"


def categories_table(cats: list[dict], base: str) -> list[str]:
    lines = [
        "=" * 78,
        f" PROVIDERS / CATEGORIES ({len(cats)})",
        "=" * 78,
        f"{'#':>3}  {'Name':<30} {'Type':<7} {'xorKey':<18} URL",
    ]
    for i, cat in enumerate(cats):
        lines.append(
            f"{i:>3}  {cut(cat.get('name', ''), 30):<30} "
            f"{cut(cat.get('type', ''), 7):<7} "
            f"{cut(cat.get('xorKey', ''), 18):<18} "
            f"{absolute(base, cat.get('api', ''))}"
        )
    return lines


def events_table(events: list[dict], limit: int | None) -> list[str]:
    lines = [
        "=" * 78,
        f" LIVE EVENTS ({len(events)})",
        "=" * 78,
        f"{'#':>3}  {'Category':<12} {'Event':<30} {'Match':<42} {'Date':<10} Time",
    ]
    shown = events if limit is None else events[:limit]
    for i, ev in enumerate(shown):
        match = f"{ev.get('teamAName', '')} vs {ev.get('teamBName', '')}".strip()
        if match == "vs":
            match = ""
        lines.append(
            f"{i:>3}  {cut(ev.get('category', ''), 12):<12} "
            f"{cut(ev.get('eventName', ''), 30):<30} "
            f"{cut(match, 42):<42} "
            f"{cut(ev.get('date', ''), 10):<10} {ev.get('time', '')}"
        )
    if limit is not None and len(events) > limit:
        lines.append(f" ... {len(events) - limit} more (use --limit 0 for all)")
    return lines


def channels_table(channels: list[dict], limit: int | None) -> list[str]:
    lines = [
        "=" * 78,
        f" JIO TV+ CHANNELS ({len(channels)})",
        "=" * 78,
        f"{'#':>3}  {'Group':<14} {'Name':<34} {'Lang':<10} URL",
    ]
    shown = channels if limit is None else channels[:limit]
    for i, ch in enumerate(shown):
        lines.append(
            f"{i:>3}  {cut(ch.get('group', ''), 14):<14} "
            f"{cut(ch.get('name', ''), 34):<34} "
            f"{cut(ch.get('language', ''), 10):<10} {ch.get('url', '')}"
        )
    if limit is not None and len(channels) > limit:
        lines.append(f" ... {len(channels) - limit} more (use --limit 0 for all)")
    return lines


def print_lines(lines: list[str]) -> None:
    print("\n".join(lines))
    print()


def save(out_dir: Path, name: str, data: object) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / name
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def save_text(out_dir: Path, name: str, text: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / name
    path.write_text(text, encoding="utf-8")
    return path


def print_header(provider: dict, base: str,
                 extra: list[tuple[str, str]] | None = None) -> None:
    print("=" * 78)
    print(f" {provider['name']} decrypter (standalone Python)")
    print("=" * 78)
    print(f" Base URL   : {base}")
    print(f" User-Agent : {provider['ua']}")
    for label, value in extra or []:
        print(f" {label:<12} : {value}")
    deps = "Python + cryptography (no Java, no jadx)"
    if requests is not None:
        deps += " + requests"
    print(f" Deps       : {deps}")
    print()


def playztv_keys_lines() -> list[tuple[str, str]]:
    return [
        ("AES key", NATIVE_KEY.decode()),
        ("AES IV", NATIVE_IV.decode()),
        ("XOR key", XOR_KEY.decode()),
        ("Cat suffix", CATEGORY_XOR_SUFFIX),
    ]


def sktech_keys_lines() -> list[tuple[str, str]]:
    return [
        ("V25 key1", SK_V25_KEY1.decode()),
        ("V25 key2", SK_V25_KEY2.decode()),
        ("V25 IV", SK_V25_IV.decode()),
        ("V23 key", SK_V23_KEY.decode()),
        ("V23 IV", SK_V23_IV.decode()),
        ("Legacy key", SK_LEGACY_KEY.decode()),
        ("Legacy IV", SK_LEGACY_IV.decode()),
        ("Fallback key", SK_FALLBACK_KEY.decode()),
        ("Fallback IV", SK_FALLBACK_IV.decode()),
    ]


def livxow_keys_lines() -> list[tuple[str, str]]:
    return [
        ("AES key", LIVXOW_KEY.decode()),
        ("AES IV", LIVXOW_IV.decode()),
        ("Alphabet", LIVXOW_SHUFFLED),
    ]


def cricify_keys_lines() -> list[tuple[str, str]]:
    lines = []
    for i, (key, iv) in enumerate(CRICIFY_KEYS, 1):
        lines.append((f"Key {i}", key.decode("latin-1")))
        lines.append((f"IV {i}", iv.decode("latin-1")))
    return lines


# ===========================================================================
# Provider reports
# ===========================================================================

def report_list_provider(provider: dict, args: argparse.Namespace) -> int:
    base = (args.base_url or resolve_base_url(provider, args.timeout)).rstrip("/")
    out_dir = Path(args.out)
    scheme = provider["scheme"]
    if scheme == "livxow":
        extra = livxow_keys_lines()
    elif scheme == "cricify":
        extra = cricify_keys_lines()
    else:
        extra = []
    print_header(provider, base, extra)

    print(f"[*] Fetching {base}/{provider['categories']} ...")
    raw_cats = fetch(absolute(base, provider["categories"]),
                     timeout=args.timeout, ua=provider["ua"],
                     verify=not args.no_verify)
    cats = parse_list(raw_cats, provider["cat_field"], scheme)
    print(f"[+] {len(cats)} providers/categories decrypted\n")
    table = categories_table(cats, base)
    print_lines(table)
    cat_path = save(out_dir, f"{provider['key']}_categories.json", cats)
    providers_path = save_text(out_dir, f"{provider['key']}_providers.txt",
                               "\n".join(table) + "\n")

    events: list[dict] = []
    ev_path = None
    if provider.get("events"):
        print(f"[*] Fetching {base}/{provider['events']} ...")
        raw_events = fetch(absolute(base, provider["events"]),
                           timeout=args.timeout, ua=provider["ua"],
                           verify=not args.no_verify)
        events = parse_list(raw_events, provider["event_field"], scheme)
        print(f"[+] {len(events)} live events decrypted\n")
        print_lines(events_table(events, None if args.limit == 0 else args.limit))
        ev_path = save(out_dir, f"{provider['key']}_events.json", events)

    if args.category is not None and cats:
        if not 0 <= args.category < len(cats):
            print(f"[-] --category must be between 0 and {len(cats) - 1}")
            return 2
        cat = cats[args.category]
        url = absolute(base, cat.get("api", ""))
        print("=" * 78)
        print(f" CATEGORY {args.category}: {cat.get('name')}")
        print("=" * 78)
        print(f" URL    : {url}")
        print(f" xorKey : {cat.get('xorKey') or '(none)'}")
        print()
        playlist = decrypt_auto(
            fetch(url, timeout=args.timeout, ua=provider["ua"],
                  verify=not args.no_verify),
            xor_key=cat.get("xorKey") or "", scheme=scheme,
        )
        print(playlist)
        path = save(out_dir, f"{provider['key']}_category_{args.category}.json",
                    {"url": url, "playlist": playlist})
        print(f"\n[+] Saved {path}")

    print(f"[+] Saved {providers_path}")
    print(f"[+] Saved {cat_path}")
    if ev_path:
        print(f"[+] Saved {ev_path}")
    return 0


def report_playztv(args: argparse.Namespace) -> int:
    provider = PLAYZTV
    base = (args.base_url or resolve_base_url(provider, args.timeout)).rstrip("/")
    out_dir = Path(args.out)
    print_header(provider, base, playztv_keys_lines())

    print(f"[*] Fetching {base}/categories.txt ...")
    cats = parse_list(
        fetch(base + "/categories.txt", timeout=args.timeout,
              ua=provider["ua"], verify=not args.no_verify),
        "cat", "playztv",
    )
    print(f"[+] {len(cats)} providers/categories decrypted\n")
    table = categories_table(cats, base)
    print_lines(table)
    cat_path = save(out_dir, "categories.json", cats)
    providers_path = save_text(out_dir, "providers.txt", "\n".join(table) + "\n")

    print(f"[*] Fetching {base}/events.txt ...")
    events = parse_list(
        fetch(base + "/events.txt", timeout=args.timeout,
              ua=provider["ua"], verify=not args.no_verify),
        "event", "playztv",
    )
    print(f"[+] {len(events)} live events decrypted\n")
    print_lines(events_table(events, None if args.limit == 0 else args.limit))
    ev_path = save(out_dir, "events.json", events)

    if args.category is not None:
        if not 0 <= args.category < len(cats):
            print(f"[-] --category must be between 0 and {len(cats) - 1}")
            return 2
        cat = cats[args.category]
        url = absolute(base, cat.get("api", ""))
        print("=" * 78)
        print(f" CATEGORY {args.category}: {cat.get('name')}")
        print("=" * 78)
        print(f" URL    : {url}")
        print(f" xorKey : {cat.get('xorKey') or '(none)'}")
        print()
        playlist = decrypt_auto(
            fetch(url, timeout=args.timeout, ua=provider["ua"],
                  verify=not args.no_verify),
            xor_key=cat.get("xorKey") or "", scheme="playztv",
        )
        print(playlist)
        path = save(out_dir, f"category_{args.category}.json",
                    {"url": url, "playlist": playlist})
        print(f"\n[+] Saved {path}")

    print(f"[+] Saved {providers_path}")
    print(f"[+] Saved {cat_path}")
    print(f"[+] Saved {ev_path}")
    return 0


def report_sktech(args: argparse.Namespace) -> int:
    return report_list_provider(SKTECH, args)


def report_livxow(args: argparse.Namespace) -> int:
    return report_list_provider(LIVXOW, args)


def report_cricify(args: argparse.Namespace) -> int:
    provider = CRICIFY
    base = (args.base_url or resolve_base_url(provider, args.timeout)).rstrip("/")
    out_dir = Path(args.out)
    print_header(provider, base, cricify_keys_lines())

    print(f"[*] Fetching {base}/{provider['categories']} ...")
    raw = fetch(absolute(base, provider["categories"]), timeout=args.timeout,
                ua=provider["ua"], verify=not args.no_verify)
    data = safe_json_load(decrypt_auto(raw, scheme="cricify")) or []
    cats = []
    for item in data if isinstance(data, list) else []:
        if not isinstance(item, dict):
            continue
        cats.append({
            "name": item.get("title") or item.get("name") or "",
            "type": item.get("cat") or "",
            "xorKey": "",
            "api": item.get("catLink") or "",
            "raw": item,
        })
    print(f"[+] {len(cats)} providers/categories decrypted\n")
    table = categories_table(cats, base)
    print_lines(table)
    cat_path = save(out_dir, "cricify_categories.json", cats)
    providers_path = save_text(out_dir, "cricify_providers.txt",
                               "\n".join(table) + "\n")

    print(f"[*] Fetching {base}/{provider['events']} ...")
    raw = fetch(absolute(base, provider["events"]), timeout=args.timeout,
                ua=provider["ua"], verify=not args.no_verify)
    data = safe_json_load(decrypt_auto(raw, scheme="cricify")) or []
    events = []
    for item in data if isinstance(data, list) else []:
        if not isinstance(item, dict):
            continue
        info = item.get("eventInfo")
        info = dict(info) if isinstance(info, dict) else {}
        info.setdefault("eventName", item.get("title") or item.get("name") or "")
        info.setdefault("category", item.get("cat") or item.get("category") or "")
        info.setdefault("eventLogo", item.get("image") or "")
        events.append(info)
    print(f"[+] {len(events)} live events decrypted\n")
    print_lines(events_table(events, None if args.limit == 0 else args.limit))
    ev_path = save(out_dir, "cricify_events.json", events)

    if args.category is not None and cats:
        if not 0 <= args.category < len(cats):
            print(f"[-] --category must be between 0 and {len(cats) - 1}")
            return 2
        cat = cats[args.category]
        url = absolute(base, cat.get("api", ""))
        if url:
            print("=" * 78)
            print(f" CATEGORY {args.category}: {cat.get('name')}")
            print("=" * 78)
            print(f" URL    : {url}")
            print()
            playlist = decrypt_auto(
                fetch(url, timeout=args.timeout, ua=provider["ua"],
                      verify=not args.no_verify),
                scheme="cricify",
            )
            print(playlist)
            path = save(out_dir, f"cricify_category_{args.category}.json",
                        {"url": url, "playlist": playlist})
            print(f"\n[+] Saved {path}")
        else:
            print("[-] This Cricify category has no direct catLink")

    print(f"[+] Saved {providers_path}")
    print(f"[+] Saved {cat_path}")
    print(f"[+] Saved {ev_path}")
    return 0


def report_playfy(args: argparse.Namespace) -> int:
    provider = PLAYFY
    base = (args.base_url or resolve_base_url(provider, args.timeout)).rstrip("/")
    out_dir = Path(args.out)
    lora = args.lora or PLAYFY_LORA
    try:
        if provider.get("firebase"):
            entries = firebase_entries(provider, args.timeout)
            lora = entries.get(provider.get("lora_entry", "lora")) or lora
    except Exception:
        pass
    print_header(provider, base, [
        ("Lora", cut(lora, 52)),
        ("Sig", PLAYFY_SIG),
    ])
    print(f"[*] Fetching {base}/{provider['categories']} ...")
    raw = fetch(absolute(base, provider["categories"]), timeout=args.timeout,
                ua=provider["ua"], verify=not args.no_verify)
    text = decrypt_auto(raw, scheme="playfy", ctx={"lora": lora, "sig": args.sig or PLAYFY_SIG})
    data = safe_json_load(text) or []
    cats = []
    for item in data if isinstance(data, list) else []:
        if isinstance(item, dict):
            cats.append({
                "name": item.get("title") or item.get("name") or "",
                "type": item.get("type") or "",
                "xorKey": "",
                "api": item.get("id") or item.get("slug") or "",
                "raw": item,
            })
    print(f"[+] {len(cats)} providers/categories decrypted\n")
    table = categories_table(cats, base)
    print_lines(table)
    cat_path = save(out_dir, "playfy_categories.json", cats)
    providers_path = save_text(out_dir, "playfy_providers.txt",
                               "\n".join(table) + "\n")
    print(f"[+] Saved {providers_path}")
    print(f"[+] Saved {cat_path}")
    return 0


def report_jiotvplus(args: argparse.Namespace) -> int:
    provider = JIOTVPLUS
    out_dir = Path(args.out)
    print_header(provider, provider["playlist"])

    print(f"[*] Fetching {provider['playlist']} ...")
    raw = fetch(provider["playlist"], timeout=args.timeout, ua=provider["ua"],
                verify=not args.no_verify)
    playlist = decrypt_auto(raw, scheme="jiotvplus")
    channels = parse_m3u(playlist)
    print(f"[+] {len(channels)} channels decrypted\n")

    groups: dict[str, int] = {}
    for ch in channels:
        groups[ch["group"] or "(none)"] = groups.get(ch["group"] or "(none)", 0) + 1
    print("=" * 78)
    print(f" GROUPS ({len(groups)})")
    print("=" * 78)
    for group, count in sorted(groups.items(), key=lambda item: (-item[1], item[0])):
        print(f"{count:>5}  {group}")
    print()

    selected = channels
    if args.group:
        selected = [c for c in channels if c["group"].lower() == args.group.lower()]
        if not selected:
            print(f"[-] No channels in group {args.group!r}")
            return 2
        print(f"[+] Group {args.group}: {len(selected)} channels\n")

    print_lines(channels_table(selected, None if args.limit == 0 else args.limit))

    playlist_path = save_text(out_dir, "jiotvplus.m3u", playlist)
    groups_path = save(out_dir, "jiotvplus_groups.json", groups)
    channels_path = save(out_dir, "jiotvplus_channels.json", channels)
    print(f"[+] Saved {playlist_path}")
    print(f"[+] Saved {groups_path}")
    print(f"[+] Saved {channels_path}")
    return 0


REPORTS = {
    "playztv": report_playztv,
    "sktech": report_sktech,
    "jiotvplus": report_jiotvplus,
    "livxow": report_livxow,
    "cricify": report_cricify,
    "playfy": report_playfy,
}


# ===========================================================================
# Single payload mode
# ===========================================================================

def _build_context(args: argparse.Namespace) -> dict:
    ctx: dict = {
        "xor_key": args.xor_key or "",
        "lora": args.lora,
        "sig": args.sig,
    }
    if args.key:
        ctx["key"] = parse_hex_or_text(args.key, 16)
        if args.iv:
            ctx["iv"] = parse_hex_or_text(args.iv, 16)
    if args.api_key:
        ctx["api_key"] = args.api_key
    if args.key_seed:
        ctx["key_seed"] = args.key_seed
    if args.iv_seed:
        ctx["iv_seed"] = args.iv_seed
    if args.cs3:
        info = inspect_cs3(args.cs3)
        raw_candidates = []
        for value in info["keyCandidates"]:
            raw_candidates.append(value.encode("latin-1"))
        ctx["candidates"] = raw_candidates
        ctx["ivs"] = raw_candidates
        ctx["cs3_info"] = info
    return ctx


def run_single(args: argparse.Namespace) -> int:
    if args.file:
        payload = Path(args.file).read_text(encoding="utf-8", errors="replace")
        source = args.file
    else:
        ua = PROVIDERS.get(args.provider, PLAYZTV)["ua"]
        payload = fetch(args.url, timeout=args.timeout, ua=ua,
                        verify=not args.no_verify)
        source = args.url

    ctx = _build_context(args)
    scheme = args.scheme
    if scheme == "auto" and args.provider != "playztv":
        scheme = PROVIDERS[args.provider]["scheme"]

    plain = decrypt_auto(payload, args.xor_key or "", scheme=scheme, ctx=ctx)
    print(f"[+] Source : {source}", file=sys.stderr)
    print(f"[+] Scheme : {scheme}", file=sys.stderr)
    print(f"[+] xorKey : {args.xor_key or '(none)'}", file=sys.stderr)
    if args.cs3:
        info = ctx.get("cs3_info") or {}
        print(f"[+] cs3    : {info.get('file')} "
              f"({len(info.get('keyCandidates') or [])} key candidates)",
              file=sys.stderr)

    if looks_json(plain):
        try:
            plain = json.dumps(json.loads(plain), indent=2, ensure_ascii=False)
        except Exception:
            pass

    if args.save:
        Path(args.save).write_text(plain, encoding="utf-8")
        print(f"[+] Saved  : {args.save}", file=sys.stderr)
    else:
        print(plain)
    return 0


# ===========================================================================
# List / inspect / scan commands
# ===========================================================================

def print_scheme_list(as_json: bool = False) -> int:
    if as_json:
        data = {
            "schemes": SCHEME_INFO,
            "providers": {k: {
                "name": v["name"], "scheme": v["scheme"],
                "default_base": v.get("default_base", ""),
            } for k, v in PROVIDERS.items()},
        }
        print(json.dumps(data, indent=2))
        return 0
    print("=" * 78)
    print(" SUPPORTED DECRYPTION SCHEMES")
    print("=" * 78)
    for name, description in SCHEME_INFO.items():
        print(f" {name:<10} {description}")
    print()
    print("=" * 78)
    print(" BUILT-IN PROVIDER REPORTS")
    print("=" * 78)
    for name, provider in PROVIDERS.items():
        print(f" {name:<10} {provider['name']:<12} "
              f"{provider.get('default_base', '(Firebase)')}")
    print()
    print("=" * 78)
    print(" KEYS")
    print("=" * 78)
    for label, value in (playztv_keys_lines() + sktech_keys_lines() +
                         livxow_keys_lines() + cricify_keys_lines()):
        print(f" {label:<14} {value}")
    return 0


def run_inspect(args: argparse.Namespace) -> int:
    info = inspect_cs3(args.cs3)
    if args.json:
        print(json.dumps(info, indent=2, ensure_ascii=False))
    else:
        print_lines(format_cs3(info))
    return 0


def run_scan(args: argparse.Namespace) -> int:
    if not Path(args.scan).exists():
        print(f"[-] Not found: {args.scan}")
        return 2
    results = scan_dir(args.scan)
    if args.json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
        return 0
    print("=" * 100)
    print(f" CS3 SCAN ({len(results)} plugins)")
    print("=" * 100)
    print(f"{'Plugin':<34} {'Version':<8} {'URLs':>4} {'Keys':>4} {'Crypto':<7} Class")
    for item in results:
        if "error" in item:
            print(f"{Path(item['file']).name:<34} ERROR: {item['error']}")
            continue
        print(f"{Path(item['file']).name:<34} {str(item.get('version')):<8} "
              f"{item.get('urls', 0):>4} {item.get('keyCandidates', 0):>4} "
              f"{'yes' if item.get('crypto') else '-':<7} "
              f"{cut(item.get('pluginClassName'), 50)}")
    return 0


# ===========================================================================
# Main
# ===========================================================================

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Universal standalone CNCVerse / CloudStream .cs3 decrypter. "
                    "Pip packages: cryptography, requests.",
        epilog="Examples: decryptor.py  |  --provider livxow  |  "
               "--cs3 Plugin.cs3  |  --scan ./plugins  |  --file payload.txt",
    )
    parser.add_argument(
        "--provider",
        choices=tuple(PROVIDERS) + ("list",),
        default="playztv",
        help="provider report (default: playztv)",
    )
    parser.add_argument("--base-url", help="API base URL (default: auto via Firebase)")
    parser.add_argument("--out", default="output",
                        help="output directory (default: output)")
    parser.add_argument("--limit", type=int, default=30,
                        help="how many events/channels to print (0 = all, default 30)")
    parser.add_argument("--category", type=int,
                        help="also decrypt this category index and print its playlist")
    parser.add_argument("--group", help="JioTV Plus: only show this group")
    parser.add_argument("--url", help="decrypt one URL payload instead of the report")
    parser.add_argument("--file", help="decrypt one local payload file")
    parser.add_argument("--xor-key", help="XOR key (suffix added automatically for PlayZTV)")
    parser.add_argument("--save", help="save single-payload output to this file")
    parser.add_argument("--timeout", type=int, default=30,
                        help="network timeout in seconds")
    parser.add_argument("--scheme", choices=SCHEMES, default="auto",
                        help="single-payload decryption scheme (default: auto)")
    parser.add_argument("--cs3", help="inspect a .cs3 plugin and use its DEX keys")
    parser.add_argument("--scan", help="inspect every .cs3 under a directory")
    parser.add_argument("--decrypt", action="store_true",
                        help="with --scan: download payloads and decrypt every .cs3")
    parser.add_argument("--fetch-all", action="store_true",
                        help="fetch every .cs3 from --repo, download and decrypt all")
    parser.add_argument("--repo", default=DEFAULT_CS3_REPO,
                        help=f"CloudStream repo JSON (default: {DEFAULT_CS3_REPO})")
    parser.add_argument("--cs3-dir", help="where downloaded .cs3 files are stored")
    parser.add_argument("--max-plugins", type=int, default=0,
                        help="limit plugins processed by --fetch-all (0 = all)")
    parser.add_argument("--jobs", type=int, default=8,
                        help="parallel plugin downloads/decryptions (default: 8)")
    parser.add_argument("--only", help="batch: comma-separated plugin/provider names")
    parser.add_argument("--skip", help="batch: comma-separated plugin/provider names")
    parser.add_argument("--refresh", action="store_true",
                        help="batch: re-download .cs3 files (ignore cached copies)")
    parser.add_argument("--no-probe", action="store_true",
                        help="batch: skip DEX endpoint probing for unknown plugins")
    parser.add_argument("--probe-limit", type=int, default=8,
                        help="batch: max DEX endpoints probed per unknown plugin")
    parser.add_argument("--quiet", action="store_true",
                        help="batch: only print the final summary")
    parser.add_argument("--list-repo", action="store_true",
                        help="list plugins in --repo without downloading")
    parser.add_argument("--dry-run", action="store_true",
                        help="alias for --list-repo (with --fetch-all)")
    parser.add_argument("--strict", action="store_true",
                        help="batch: exit 1 if any plugin fails")
    parser.add_argument("--reuse", action="store_true",
                        help="batch: reuse earlier decrypted data.json/payloads")
    parser.add_argument("--m3u-out", metavar="FILE",
                        help="batch: write merged M3U playlist to FILE")
    parser.add_argument("--no-verify-hash", action="store_true",
                        help="batch: skip sha256 fileHash check on .cs3 downloads")
    parser.add_argument("--json", action="store_true",
                        help="JSON output for --list/--cs3/--scan")
    parser.add_argument("--key", help="generic AES key (text or hex)")
    parser.add_argument("--iv", help="generic AES IV (text or hex)")
    parser.add_argument("--api-key", help="CastleTV API key (base64)")
    parser.add_argument("--key-seed", help="MegaPlay 32-byte key seed")
    parser.add_argument("--iv-seed", help="MegaPlay 16-byte IV seed")
    parser.add_argument("--lora", help="PlayFy lora seed")
    parser.add_argument("--sig", help="PlayFy sig seed")
    parser.add_argument("--no-verify", action="store_true",
                        help="skip TLS certificate verification")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.list_repo:
        return list_repo_plugins(args)
    if args.fetch_all:
        return fetch_all_cs3(args)
    if args.scan and args.decrypt:
        return decrypt_local_cs3(args)
    if args.scan:
        return run_scan(args)
    if args.cs3 and not (args.url or args.file):
        return run_inspect(args)
    if args.provider == "list":
        return print_scheme_list(args.json)
    if args.url or args.file:
        return run_single(args)
    return REPORTS[args.provider](args)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
    except Exception as exc:
        print(f"[-] {exc}")
        raise SystemExit(1)
