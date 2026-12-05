#!/usr/bin/env python3
"""Offline tests for the universal decrypter (no network required)."""

import base64
import sys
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
