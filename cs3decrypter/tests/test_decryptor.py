#!/usr/bin/env python3
"""Offline tests for the universal decrypter (no network required)."""

import base64
import json
import struct
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import decryptor as d  # noqa: E402


def pkcs7(data: bytes) -> bytes:
    n = 16 - len(data) % 16
    return data + bytes([n]) * n


def test_playfy_derivation_matches_live_key():
    key, iv = d.playfy_derive_key_iv(d.PLAYFY_LORA, d.PLAYFY_SIG)
    assert key == b"BR4weRP=5A/Y&8%5"
    assert iv == b"Va+XYCKnkinUMDvk"


def test_wrapped_payload_detection():
    wrapped = '{"data": "YWJjZA=="}'
    assert d.is_wrapped_payload(wrapped)
    assert d.unwrap_payload(wrapped) == "YWJjZA=="
    assert not d.is_wrapped_payload('{"other": 1}')


def test_generic_aes_roundtrip():
    key = b"0123456789abcdef"
    iv = b"fedcba9876543210"
    plain = '{"hello": "world"}'
    ciphertext = d.aes_encrypt(pkcs7(plain.encode()), key, iv)
    payload = base64.b64encode(ciphertext).decode()
    assert d.decrypt_generic_aes(payload, key, iv) == plain


def test_megaplay_roundtrip():
    key = (d.MEGA_KEY_SEED + b"\x00" * 32)[:32]
    iv = (d.MEGA_IV_SEED + b"\x00" * 16)[:16]
    plain = '[{"id": "1", "title": "Test"}]'
    ciphertext = d.aes_encrypt(pkcs7(plain.encode()), key, iv)
    payload = base64.b64encode(ciphertext).decode()
    assert d.decrypt_megaplay(payload) == plain


def test_cricify_roundtrip_uses_second_key_pair():
    key, iv = d.CRICIFY_KEYS[1]
    plain = '[{"id": "1", "title": "Sports"}]'
    ciphertext = d.aes_encrypt(pkcs7(plain.encode()), key, iv)
    payload = base64.b64encode(ciphertext).decode()
    assert d.decrypt_cricify(payload) == plain


def test_livxow_roundtrip():
    plain = '{"ok": true}'
    ciphertext = d.aes_encrypt(pkcs7(plain.encode()), d.LIVXOW_KEY, d.LIVXOW_IV)
    standard = base64.b64encode(ciphertext).decode()
    payload = d.substitute(standard, d.LIVXOW_STANDARD, d.LIVXOW_SHUFFLED)
    assert d.decrypt_livxow(payload) == plain


def test_playztv_fallback_roundtrip():
    plain = '{"event": "ok"}'
    ciphertext = d.aes_encrypt(pkcs7(plain.encode()), d.FALLBACK_KEY, d.FALLBACK_IV)
    payload = base64.b64encode(ciphertext).decode()
    assert d.decrypt_playztv(payload) == plain


def test_xor_roundtrip():
    plain = "#EXTM3U\n#EXTINF:-1,Test\nhttps://example.com/x.m3u8\n"
    key = "Nx123OTT0923J129"
    full = (key + d.CATEGORY_XOR_SUFFIX).encode()
    raw = bytes(b ^ full[i % len(full)] for i, b in enumerate(plain.encode()))
    payload = base64.b64encode(raw).decode()
    assert d.decrypt_playztv(payload, xor_key=key) == plain


def test_auto_detects_plaintext():
    plain = "#EXTM3U\n#EXTINF:-1,Test\nhttps://example.com/x.m3u8\n"
    assert d.decrypt_auto(plain) == plain


@pytest.mark.parametrize("scheme", list(d.SCHEME_INFO))
def test_scheme_registry_has_descriptions(scheme):
    assert d.SCHEME_INFO[scheme]


def test_iter_plugin_entries_finds_nested_plugins():
    repo = {
        "pluginLists": ["https://example.com/list.json"],
        "plugins": [
            {"name": "One", "url": "https://example.com/One.cs3"},
            {"name": "Two", "downloadUrl": "https://example.com/Two.cs3"},
            {"name": "NotAPlugin", "url": "https://example.com/page.html"},
        ],
    }
    entries = d.iter_plugin_entries(repo)
    assert {e["name"] for e in entries} == {"One", "Two"}
    assert d.repo_list_urls(repo) == ["https://example.com/list.json"]


def test_safe_plugin_name():
    assert d.safe_plugin_name("CNC Verse Mobile") == "CNC_Verse_Mobile"
    assert d.safe_plugin_name("../../evil") == "evil"


def test_plugin_matches_provider():
    assert d.plugin_matches_provider(
        "PlayZTVProvider", {"pluginClassName": "com.cncverse.PlayZTVPlugin"}
    )["scheme"] == "playztv"
    assert d.plugin_matches_provider("AniKoto", {})["scheme"] == "megaplay"
    assert d.plugin_matches_provider("Unknown", {}) is None


def test_plugin_probe_urls_prefers_relative_endpoints():
    info = {
        "baseUrls": ["https://api.example.com"],
        "endpointPaths": ["/cats.txt", "/events.json"],
        "urls": ["https://cdn.example.com/other/cats.txt"],
    }
    urls = d.plugin_probe_urls(info, limit=4)
    assert urls[:2] == [
        "https://api.example.com/cats.txt",
        "https://api.example.com/events.json",
    ]
    assert "https://cdn.example.com/other/cats.txt" in urls
    assert len(urls) == 3


def test_plugin_probe_urls_falls_back_to_common_paths():
    info = {"baseUrls": ["https://api.example.com"], "endpointPaths": []}
    urls = d.plugin_probe_urls(info, limit=3)
    assert urls == [
        "https://api.example.com/cats.txt",
        "https://api.example.com/categories.txt",
        "https://api.example.com/category.txt",
    ]


def test_payload_has_data_rejects_html():
    assert d.payload_has_data('{"id": 1, "title": "A"}')
    assert d.payload_has_data("#EXTM3U\n#EXTINF:-1,A\n")
    assert not d.payload_has_data("<html><body>404</body></html>")
    assert not d.payload_has_data("")


def test_filter_plugins_only_and_skip():
    entries = [
        {"name": "PlayZTVProvider", "url": "https://x/PlayZTVProvider.cs3"},
        {"name": "SKTechProvider", "url": "https://x/SKTechProvider.cs3"},
        {"name": "AniKoto", "url": "https://x/AniKoto.cs3"},
    ]
    assert [e["name"] for e in d.filter_plugins(entries, "playztv", None)] == [
        "PlayZTVProvider"
    ]
    assert [e["name"] for e in d.filter_plugins(entries, None, "megaplay")] == [
        "PlayZTVProvider", "SKTechProvider"
    ]
    assert d.filter_plugins(entries, None, None) == entries


def test_record_status_values():
    assert d.record_status({"decrypted": {"channels": 5}}) == "5 channels"
    assert d.record_status(
        {"decrypted": {"categories": 2, "events": 3}}
    ) == "2 cats / 3 events"
    assert d.record_status({"decrypted": {"urls": ["u"]}}) == "1 payload URL(s)"
    assert d.record_status({"error": "boom"}) == "error"
    assert d.record_status({}) == "no payload"


def _aes_mode_encrypt(data: bytes, key: bytes, mode_name: str,
                      iv: bytes | None = None) -> bytes:
    mode = d.modes.ECB() if mode_name == "ECB" else getattr(d.modes, mode_name)(iv)
    enc = d.Cipher(d.algorithms.AES(key), mode).encryptor()
    return enc.update(data) + enc.finalize()


def test_generic_aes_ecb_and_hex_payload():
    key = b"0123456789abcdef"
    plain = '{"mode": "ecb"}'
    ct = _aes_mode_encrypt(pkcs7(plain.encode()), key, "ECB")
    assert d.decrypt_generic_aes(base64.b64encode(ct).decode(), key, key) == plain
    assert d.decrypt_generic_aes(ct.hex(), key, key) == plain


def test_generic_aes_ctr_payload():
    key = b"K" * 32
    iv = b"I" * 16
    plain = '[{"title": "ctr"}]'
    ct = _aes_mode_encrypt(plain.encode(), key, "CTR", iv)
    payload = base64.b64encode(ct).decode()
    assert d.decrypt_generic_aes(payload, key, iv) == plain


def test_xor_candidate_bruteforce():
    plain = '{"xor": true}'
    kb = b"secretkey123"
    raw = bytes(b ^ kb[i % len(kb)] for i, b in enumerate(plain.encode()))
    payload = base64.b64encode(raw).decode()
    assert d.decrypt_with_candidates(payload, [kb]) == plain


def test_castle_key_from_dex_candidate():
    api_key = base64.b64encode(b"castle-api-material-123").decode()
    key = d.castle_derive_key(api_key)
    plain = '{"castle": 1}'
    payload = base64.b64encode(
        d.aes_encrypt(pkcs7(plain.encode()), key, key)).decode()
    assert d.decrypt_castle(payload, api_key) == plain
    ctx = {"candidates": [api_key.encode("latin-1")]}
    assert d.decrypt_scheme(payload, "castle", ctx) == plain
    info = {"keyCandidates": [api_key, "not a key!", "short"],
            "fillArrays": []}
    assert d.castle_api_key_candidates(info) == [api_key]


def _minimal_dex(strings: list[str]) -> bytes:
    table_off = 0x70
    header = bytearray(table_off + 4 * len(strings))
    header[0:4] = b"dex\n"
    struct.pack_into("<I", header, 0x38, len(strings))
    struct.pack_into("<I", header, 0x3C, table_off)
    blob = bytearray(header)
    offsets = []
    for s in strings:
        offsets.append(len(blob))
        raw = s.encode()
        assert len(raw) < 128
        blob += bytes([len(raw)]) + raw + b"\x00"
    for i, off in enumerate(offsets):
        struct.pack_into("<I", blob, table_off + i * 4, off)
    return bytes(blob)


def test_inspect_cs3_merges_multiple_dex_files(tmp_path):
    path = tmp_path / "Multi.cs3"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("manifest.json", json.dumps(
            {"name": "Multi", "version": 3,
             "pluginClassName": "com.example.Multi"}))
        zf.writestr("classes.dex", _minimal_dex(["https://a.example.com"]))
        zf.writestr("classes2.dex", _minimal_dex(
            ["/cats.txt", "0123456789abcdef"]))
    info = d.inspect_cs3(path)
    assert info["dexFiles"] == ["classes.dex", "classes2.dex"]
    assert "https://a.example.com" in info["urls"]
    assert "/cats.txt" in info["endpointPaths"]
    assert "0123456789abcdef" in info["keyCandidates"]
    assert info["sha256"]


def test_report_totals_and_merged_m3u(tmp_path):
    records = [
        {"name": "JioTVPlusProvider",
         "decrypted": {"channels": 2, "categories": 0, "events": 0}},
        {"name": "PlayZTVProvider",
         "decrypted": {"categories": 5, "events": 4, "channels": 0,
                       "urls": ["https://x/y.m3u"]}},
    ]
    assert d.report_totals(records) == {
        "categories": 5, "events": 4, "channels": 2, "payloadUrls": 1}
    dec_dir = tmp_path / "cs3_decrypted"
    plugin_dir = dec_dir / "JioTVPlusProvider"
    plugin_dir.mkdir(parents=True)
    duplicate = {"name": "News", "url": "https://x/news.m3u8",
                 "group": "News", "logo": ""}
    (plugin_dir / "data.json").write_text(json.dumps(
        {"channels": [duplicate, duplicate]}), encoding="utf-8")
    out = d.export_merged_m3u(records, dec_dir, tmp_path / "all.m3u")
    text = out.read_text(encoding="utf-8")
    assert text.startswith("#EXTM3U")
    assert text.count("#EXTINF") == 1
    assert 'group-title="News"' in text


def test_load_cached_plugin_data(tmp_path):
    plugin_dir = tmp_path / "PlayZTVProvider"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "data.json").write_text(json.dumps(
        {"base": "https://b", "categories": [{}], "events": [],
         "channels": [], "payloads": {"categories": "[]"}}),
        encoding="utf-8")
    cached = d.load_cached_plugin_data(plugin_dir)
    assert cached["categories"] == 1
    assert cached["payloads"] == ["categories"]
    assert d.load_cached_plugin_data(tmp_path / "missing") is None
