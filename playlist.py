#!/usr/bin/env python3
"""
PlugX IPTV - playlist fetcher

Run:
    python playlist.py

Logs in to the panel API with the exact signed request format used by the
Android app, downloads the full catalog, decrypts the stream vault, and writes
fresh JSON + M3U files into the "playlists" folder. Prints a JSON summary.

Options:
    python playlist.py --table     old table view
    python playlist.py --serve     host files over HTTP
"""

import argparse
import base64
import csv
import datetime
import gzip
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import time
import uuid

try:
    import requests
except ImportError:
    sys.exit("Missing dependency. Run: pip install requests cryptography")

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except ImportError:
    sys.exit("Missing dependency. Run: pip install requests cryptography")


API_URL = "https://plugxaura.app/Plugxlive/api.php"

NAME = "Shoeb"
USERNAME = "PLUGX"
PASSWORD = "PLUGX2211"

APP_VERSION_CODE = 14
APP_HEADER_VERSION = 21
ANDROID_RELEASE = "13"
DEVICE_NAME = "Shoeb Device"
DEVICE_ID = None

OUT_DIR = "playlists"
TIMEOUT = 60

SESSION = requests.Session()
SESSION.trust_env = False

MASTER_KEY = bytes.fromhex(
    "0a3a0a9d34c53fa93aa04c48092a01dee1f81f047aa7a2dc37bceeacf2d993fd"
)


DEVICE = DEVICE_ID or str(uuid.uuid4())
clock_offset = 0
session_secret = ""
stream_vault = {}


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def aes_gcm_decrypt(enc_b64, key, aad):
    blob = base64.b64decode(enc_b64)
    return AESGCM(key).decrypt(blob[:12], blob[12:], aad)


def unseal_session(enc_b64, nonce):
    key = hashlib.sha256(
        MASTER_KEY + ("|LOGIN|" + nonce + "|" + DEVICE).encode("utf-8")
    ).digest()
    aad = ("LOGIN:" + nonce + ":" + DEVICE).encode("utf-8")
    return aes_gcm_decrypt(enc_b64, key, aad).decode("utf-8").strip()


def unseal_vault(enc_b64, ts, nonce):
    if not enc_b64 or len(session_secret) != 64:
        return {}
    material = (
        MASTER_KEY
        + b"|"
        + bytes.fromhex(session_secret)
        + ("|VAULT|" + str(ts) + "|" + nonce + "|" + DEVICE).encode("utf-8")
    )
    key = hashlib.sha256(material).digest()
    aad = ("VAULT:" + str(ts) + ":" + nonce + ":" + DEVICE).encode("utf-8")
    plain = aes_gcm_decrypt(enc_b64, key, aad)
    return json.loads(gzip.decompress(plain).decode("utf-8"))


def signed_request(action, payload, token):
    body = {} if payload is None else dict(payload)
    body["action"] = action
    raw = json.dumps(body, separators=(",", ":"), ensure_ascii=False)

    ts = int(time.time()) + clock_offset
    nonce = secrets.token_hex(16)
    message = "\n".join(
        ["POST", action, str(ts), nonce, DEVICE, token or "", sha256_hex(raw.encode("utf-8"))]
    )
    signature = hmac.new(MASTER_KEY, message.encode("utf-8"), hashlib.sha256).hexdigest()

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "PlugX-IPTV/1.0.21 (Android {})".format(ANDROID_RELEASE),
        "X-PlugX-Ver": str(APP_HEADER_VERSION),
        "X-PlugX-Ts": str(ts),
        "X-PlugX-Nonce": nonce,
        "X-PlugX-Dev": DEVICE,
        "X-PlugX-Sig": signature,
    }
    if token:
        headers["X-PlugX-Auth"] = token
        headers["Authorization"] = "Bearer " + token
    return raw, headers, {"ts": ts, "nonce": nonce}


def process_response(data, meta):
    global session_secret, stream_vault

    server_ts = data.get("server_ts")
    if isinstance(server_ts, (int, float)) and server_ts > 0:
        pass

    enc_session = data.get("enc_session", "")
    if enc_session:
        fresh = unseal_session(enc_session, meta["nonce"])
        if len(fresh) == 64:
            session_secret = fresh

    vault_holder = data if "enc_vault" in data else (data.get("data") or {})
    enc_vault = vault_holder.get("enc_vault", "") if isinstance(vault_holder, dict) else ""
    decoded = unseal_vault(enc_vault, meta["ts"], meta["nonce"])
    if decoded:
        stream_vault.update(decoded)


def api(action, payload=None, token=None):
    global clock_offset

    resp = None
    meta = {}
    for attempt in range(1, 4):
        raw, headers, meta = signed_request(action, payload, token or "")
        try:
            resp = SESSION.post(API_URL, data=raw.encode("utf-8"),
                                headers=headers, timeout=TIMEOUT)
        except requests.RequestException as exc:
            if attempt == 3:
                sys.exit("[!] Network error: {}".format(exc))
            time.sleep(3 * attempt)
            continue

        body = None
        try:
            body = resp.json()
        except ValueError:
            pass

        if isinstance(body, dict):
            server_ts = body.get("server_ts")
            if isinstance(server_ts, (int, float)) and server_ts > 0:
                clock_offset = int(server_ts) - int(time.time())

        if resp.status_code in (409, 429) or resp.status_code >= 500:
            if attempt < 3:
                wait = 5 * attempt
                print("[i] Server busy (HTTP {}), retrying in {}s ...".format(
                    resp.status_code, wait), file=sys.stderr)
                time.sleep(wait)
                continue
        break

    try:
        data = resp.json()
    except ValueError:
        sys.exit("[!] HTTP {}: server did not return JSON\n{}".format(
            resp.status_code, resp.text[:500]))

    if not resp.ok or not data.get("ok", False):
        reason = data.get("error") or "HTTP {}".format(resp.status_code)
        sys.exit("[!] {} failed: {}".format(action, reason))

    process_response(data, meta)
    return data


def login():
    payload = {
        "name": NAME,
        "username": USERNAME,
        "password": PASSWORD,
        "device_id": DEVICE,
        "device_name": DEVICE_NAME,
        "version_code": APP_VERSION_CODE,
    }
    data = api("login", payload)
    token = data.get("token") or ""
    if not token:
        sys.exit("[!] Login succeeded but no token was returned.")
    return token, data


def bootstrap(token):
    data = api("bootstrap", None, token)
    if "playlists" not in data and isinstance(data.get("data"), dict):
        merged = dict(data["data"])
        merged.setdefault("ok", True)
        return merged
    return data


def safe_name(text, fallback="playlist"):
    text = re.sub(r"[^\w\-. ]+", "_", str(text or ""), flags=re.UNICODE).strip(" ._")
    return text[:80] or fallback


def logo_of(channel):
    for key in ("logo", "logo_url", "image", "tvg-logo", "tvg_logo", "icon", "stream_icon"):
        value = channel.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def vault_entry(channel_id):
    return stream_vault.get(str(channel_id)) or stream_vault.get(channel_id) or {}


def stream_url_of(channel_id):
    url = vault_entry(channel_id).get("u", "")
    return url.strip() if isinstance(url, str) else ""


def headers_of(channel_id):
    headers = vault_entry(channel_id).get("h") or {}
    if isinstance(headers, str):
        try:
            headers = json.loads(headers)
        except ValueError:
            return {}
    return headers if isinstance(headers, dict) else {}


def enrich(channel):
    item = dict(channel)
    entry = vault_entry(channel.get("id"))
    stream = stream_url_of(channel.get("id"))
    headers = headers_of(channel.get("id"))
    item["stream_url"] = stream
    item["vault_headers"] = headers
    item["headers"] = headers
    item["license_type"] = entry.get("lt") or ""
    item["license_key"] = entry.get("lk") or ""
    item["license_url"] = entry.get("lu") or ""
    item["drm_id"] = entry.get("di") or ""
    item["manifest_type"] = entry.get("m") or ""
    cookie = headers.get("Cookie") or headers.get("cookie") or ""
    item["cookie"] = cookie
    encoded_cookie = cookie.replace("_", "%5F")
    lic = item["license_key"]
    keys = []
    if lic:
        if lic.startswith("{") and '"keys"' in lic:
            try:
                parsed = json.loads(lic)
                for k in parsed.get("keys", []):
                    keys.append({"keyId": k.get("kid", ""), "key": k.get("k", "")})
            except Exception:
                pass
        else:
            for part in lic.split(","):
                if ":" in part:
                    kid, key = part.split(":", 1)
                    if kid and key:
                        keys.append({"keyId": kid.strip(), "key": key.strip()})
    item["keys"] = keys
    pipe = stream
    params = []
    if encoded_cookie:
        params.append("Cookie=" + encoded_cookie)
    if item["license_type"]:
        scheme = "widevine" if "widevine" in item["license_type"].lower() else "clearkey"
        params.append("drmScheme=" + scheme)
    if lic:
        params.append("drmLicense=" + lic.replace("%", "%25").replace(":", "%3A").replace(",", "%2C"))
    if params and pipe:
        pipe += "?|" + "&".join(params)
    item["pipe"] = pipe
    item["url"] = stream
    return item


def write_files(catalog, playlists, categories, sub_categories, channels,
                by_playlist, cat_names):
    os.makedirs(OUT_DIR, exist_ok=True)

    clean_catalog = {k: v for k, v in catalog.items()
                     if k not in ("enc_vault", "enc_session", "_meta")}
    with open(os.path.join(OUT_DIR, "catalog.json"), "w", encoding="utf-8") as fh:
        json.dump(clean_catalog, fh, ensure_ascii=False, indent=2)

    with open(os.path.join(OUT_DIR, "stream_vault.json"), "w", encoding="utf-8") as fh:
        json.dump(stream_vault, fh, ensure_ascii=False, indent=2)

    files = {}
    for playlist in playlists:
        pid = playlist.get("id")
        name = playlist.get("name") or "Playlist {}".format(pid)
        items = sorted(by_playlist.get(pid, []),
                       key=lambda c: (c.get("channel_number") or 0,
                                      str(c.get("name") or "")))
        enriched_items = [enrich(ch) for ch in items]

        lines = ["#EXTM3U"]
        for channel in enriched_items:
            url = channel.get("stream_url") or ""
            if not url:
                continue
            title = (channel.get("name") or "Channel {}".format(channel.get("id"))).strip()
            attrs = ['tvg-id="{}"'.format(channel.get("id")),
                     'tvg-name="{}"'.format(title)]
            logo = logo_of(channel)
            if logo:
                attrs.append('tvg-logo="{}"'.format(logo))
            category = cat_names.get(channel.get("category_id"))
            if category:
                attrs.append('group-title="{}"'.format(category))
            entry = "#EXTINF:-1 " + " ".join(attrs) + "," + title
            prop_lines = []
            lic_type = channel.get("license_type") or ""
            lic_key = channel.get("license_key") or ""
            lic_url = channel.get("license_url") or ""
            if lic_type:
                prop_lines.append("#KODIPROP:inputstream.adaptive.license_type=" + str(lic_type))
            if lic_key:
                prop_lines.append("#KODIPROP:inputstream.adaptive.license_key=" + str(lic_key))
            if lic_url:
                prop_lines.append("#KODIPROP:inputstream.adaptive.license_url=" + str(lic_url))
            headers = channel.get("vault_headers") or {}
            for key, value in headers.items():
                if value is None:
                    continue
                lk = str(key).lower()
                if lk == "user-agent":
                    prop_lines.append("#EXTVLCOPT:http-user-agent=" + str(value))
                elif lk in ("referer", "referrer"):
                    prop_lines.append("#EXTVLCOPT:http-referrer=" + str(value))
                elif lk == "cookie":
                    prop_lines.append("#EXTHTTP:" + json.dumps({"Cookie": str(value)}))
                else:
                    prop_lines.append("#EXTVLCOPT:http-header={}: {}".format(key, value))
            lines.extend(prop_lines)
            lines.append(entry)
            lines.append(url)

        base = "{:02d}_{}".format(pid if isinstance(pid, int) else 0,
                                  safe_name(name, "playlist_{}".format(pid)))
        m3u_name = base + ".m3u"
        json_name = base + ".json"

        with open(os.path.join(OUT_DIR, m3u_name), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")

        payload = {
            "playlist": playlist,
            "categories": [c for c in categories if c.get("playlist_id") == pid],
            "sub_categories": [s for s in sub_categories if s.get("playlist_id") == pid],
            "channels": enriched_items,
        }
        with open(os.path.join(OUT_DIR, json_name), "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)

        files[pid] = {"m3u": m3u_name, "json": json_name,
                      "channels": len(enriched_items)}

    # all_playlists.m3u groups channels strictly by provider (like the worker's /all.m3u),
    # so each playlist endpoint maps to one clean group-title.
    # Provider slug -> group-title, matching the worker's SLUG_OVERRIDES exactly.
    PROVIDER_NAMES = {
        1: "jiohotstar", 2: "jiomblive", 3: "sonyliv", 4: "vzy", 5: "fancode",
        6: "slivevents", 7: "willow", 8: "jiostb", 10: "yupptv", 12: "sunnext",
        13: "dangal", 14: "wowkidz", 16: "opplex", 17: "zee5", 21: "tataplay",
        22: "primevideo", 26: "fancode",
    }
    pl_names = {p.get("id"): p.get("name") for p in playlists}
    # Fallback name -> slug for playlists added dynamically (e.g. Prime Video)
    NAME_SLUGS = {
        "prime video live events": "primevideo", "prime video": "primevideo",
        "opplex tv": "opplex", "tataplay": "tataplay", "tata play": "tataplay",
        "fanCode": "fancode", "jiomblive": "jiomblive",
    }
    combined = ["#EXTM3U"]
    for playlist in playlists:
        pid = playlist.get("id")
        provider = PROVIDER_NAMES.get(pid)
        if not provider:
            nm = (pl_names.get(pid) or "General").lower()
            provider = NAME_SLUGS.get(nm) or nm.replace(" ", "").replace("+", "")
        for channel in sorted(by_playlist.get(pid, []), key=lambda c: (c.get("channel_number") or 0, str(c.get("name") or ""))):
            ch = enrich(channel)
            url = ch.get("stream_url") or ""
            if not url:
                continue
            title = (ch.get("name") or "Channel {}".format(ch.get("id"))).strip()
            attrs = ['tvg-id="{}"'.format(ch.get("id")), 'tvg-name="{}"'.format(title)]
            logo = logo_of(ch)
            if logo:
                attrs.append('tvg-logo="{}"'.format(logo))
            attrs.append('group-title="{}"'.format(provider))
            entry = "#EXTINF:-1 " + " ".join(attrs) + "," + title
            prop_lines = []
            lt = ch.get("license_type") or ""
            lk = ch.get("license_key") or ""
            lu = ch.get("license_url") or ""
            if lt:
                prop_lines.append("#KODIPROP:inputstream.adaptive.license_type=" + str(lt))
            if lk:
                prop_lines.append("#KODIPROP:inputstream.adaptive.license_key=" + str(lk))
            if lu:
                prop_lines.append("#KODIPROP:inputstream.adaptive.license_url=" + str(lu))
            for key, value in (ch.get("vault_headers") or {}).items():
                if value is None:
                    continue
                l = str(key).lower()
                if l == "user-agent":
                    prop_lines.append("#EXTVLCOPT:http-user-agent=" + str(value))
                elif l in ("referer", "referrer"):
                    prop_lines.append("#EXTVLCOPT:http-referrer=" + str(value))
                elif l == "cookie":
                    prop_lines.append("#EXTHTTP:" + json.dumps({"Cookie": str(value)}))
                else:
                    prop_lines.append("#EXTVLCOPT:http-header={}: {}".format(key, value))
            combined.extend(prop_lines)
            combined.extend([entry, url])

    with open(os.path.join(OUT_DIR, "all_playlists.m3u"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(combined) + "\n")
    # Combined JSON: one array per provider slug, with full channel info.
    combined_json = {}
    for playlist in playlists:
        pid = playlist.get("id")
        items = sorted(by_playlist.get(pid, []), key=lambda c: (c.get("channel_number") or 0, str(c.get("name") or "")))
        combined_json[str(pid)] = [enrich(ch) for ch in items]
    with open(os.path.join(OUT_DIR, "all.json"), "w", encoding="utf-8") as fh:
        json.dump(combined_json, fh, ensure_ascii=False, indent=2)


    with open(os.path.join(OUT_DIR, "channels.csv"), "w", encoding="utf-8",
              newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["playlist_id", "playlist", "category_id", "category",
                         "channel_id", "channel_number", "name", "logo", "stream_url"])
        pl_names = {p.get("id"): p.get("name") for p in playlists}
        for channel in channels:
            writer.writerow([
                channel.get("playlist_id"),
                pl_names.get(channel.get("playlist_id"), ""),
                channel.get("category_id"),
                cat_names.get(channel.get("category_id"), ""),
                channel.get("id"),
                channel.get("channel_number"),
                channel.get("name"),
                logo_of(channel),
                stream_url_of(channel.get("id")),
            ])

    files["_all"] = {"m3u": "all_playlists.m3u", "json": "all.json"}
    return files


def print_table(playlists, categories, channels, by_playlist):
    cat_count = {}
    for category in categories:
        pid = category.get("playlist_id")
        cat_count[pid] = cat_count.get(pid, 0) + 1

    known_ids = {p.get("id") for p in playlists}
    for pid in by_playlist:
        if pid not in known_ids:
            playlists.append({"id": pid, "name": "Playlist {}".format(pid)})

    playlists = sorted(playlists, key=lambda p: (p.get("id") is None, p.get("id")))

    header = "{:>4}  {:<30} {:>10} {:>9}".format(
        "ID", "Playlist", "Categories", "Channels")
    print()
    print(header)
    print("-" * len(header))
    for playlist in playlists:
        pid = playlist.get("id")
        name = playlist.get("name") or "Playlist {}".format(pid)
        print("{:>4}  {:<30} {:>10,} {:>9,}".format(
            str(pid), str(name)[:30], cat_count.get(pid, 0),
            len(by_playlist.get(pid, []))))
    print("-" * len(header))
    print("{:>4}  {:<30} {:>10,} {:>9,}".format(
        "", "TOTAL ({} playlists)".format(len(playlists)),
        len(categories), len(channels)))


def build_summary(playlists, categories, channels, by_playlist, files):
    cat_count = {}
    for category in categories:
        pid = category.get("playlist_id")
        cat_count[pid] = cat_count.get(pid, 0) + 1

    rows = []
    seen = set()
    for playlist in playlists:
        pid = playlist.get("id")
        seen.add(pid)
        info = files.get(pid, {})
        rows.append({
            "id": pid,
            "name": playlist.get("name") or "Playlist {}".format(pid),
            "categories": cat_count.get(pid, 0),
            "channels": len(by_playlist.get(pid, [])),
            "m3u": info.get("m3u"),
            "json": info.get("json"),
        })
    for pid, items in by_playlist.items():
        if pid not in seen:
            info = files.get(pid, {})
            rows.append({
                "id": pid,
                "name": "Playlist {}".format(pid),
                "categories": cat_count.get(pid, 0),
                "channels": len(items),
                "m3u": info.get("m3u"),
                "json": info.get("json"),
            })

    rows.sort(key=lambda r: (r["id"] is None,
                             (0, r["id"]) if isinstance(r["id"], int)
                             else (1, str(r["id"]))))

    return {
        "generated_at": datetime.datetime.now(datetime.timezone.utc)
                                         .isoformat(timespec="seconds"),
        "api": API_URL,
        "account": {"name": NAME, "username": USERNAME},
        "totals": {
            "playlists": len(rows),
            "categories": len(categories),
            "channels": len(channels),
            "stream_urls": len([c for c in channels if stream_url_of(c.get("id"))]),
        },
        "playlists": rows,
        "all_playlists": files.get("_all", {}),
    }


def local_ip():
    import socket
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
        finally:
            sock.close()
    except Exception:
        return "127.0.0.1"


def serve(summary, port=8080):
    import functools
    import http.server
    import urllib.parse

    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

    out_dir = os.path.abspath(OUT_DIR)
    handler = functools.partial(Handler, directory=out_dir)

    try:
        server = http.server.ThreadingHTTPServer(("0.0.0.0", port), handler)
    except OSError as exc:
        sys.exit("[!] Cannot start server on port {}: {}".format(port, exc))

    base = "http://{}:{}".format(local_ip(), port)
    lines = []
    for row in summary["playlists"]:
        if row.get("m3u"):
            lines.append((row, base + "/" + urllib.parse.quote(row["m3u"])))

    with open(os.path.join(out_dir, "urls.txt"), "w", encoding="utf-8") as fh:
        fh.write("ALL\t{}/all_playlists.m3u\n".format(base))
        for row, url in lines:
            fh.write("[{}] {}\t{}\n".format(row["id"], row["name"], url))

    print("\nServing playlist URLs on {}  (Ctrl+C to stop)".format(base),
          file=sys.stderr)
    for row, url in lines:
        print("  [{:>2}] {:<28} {}".format(str(row["id"]), str(row["name"])[:28], url),
              file=sys.stderr)
    print("  [ALL] {:<28} {}/all_playlists.m3u".format("all playlists", base),
          file=sys.stderr)
    print("\nSame URL also saved to {}".format(os.path.join(out_dir, "urls.txt")),
          file=sys.stderr)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.", file=sys.stderr)
    finally:
        server.server_close()


# Cloudflare API settings for auto-upload (worker reads these from KV)
CF_ACCOUNT_ID = "845d638d02c896c498bdd27eb06479a0"
CF_KV_NAMESPACE = "0c1901e7e1d74c32904bba8988f7d703"
CF_API_TOKEN = os.environ.get("CF_API_TOKEN", "")
CF_KV_KEY = "catalog:PLUGX"


def upload_to_worker(playlists, by_playlist, channels):
    """Upload generated catalog to Cloudflare KV so the worker serves fresh data."""
    if not CF_API_TOKEN:
        print("[i] CF_API_TOKEN not set; skipping worker upload.", file=sys.stderr)
        return False
    providers = {}
    for playlist in playlists:
        pid = playlist.get("id")
        slug_map = {
            1:"jiohotstar", 2:"jiomblive", 3:"sonyliv", 4:"vzy", 5:"fancode",
            6:"slivevents", 7:"willow", 8:"jiostb", 10:"yupptv", 12:"sunnext",
            13:"dangal", 14:"wowkidz", 16:"opplex", 17:"zee5", 21:"tataplay",
            22:"primevideo", 26:"fancode",
        }
        name = (playlist.get("name") or "").lower()
        slug = slug_map.get(pid) or name.replace(" ", "").replace("+", "")
        if "prime" in name:
            slug = "primevideo"
        providers[slug] = [enrich(ch) for ch in by_playlist.get(pid, [])]
    all_m3u = ""
    try:
        with open(os.path.join(OUT_DIR, "all_playlists.m3u"), "r", encoding="utf-8") as fh:
            all_m3u = fh.read()
    except OSError:
        pass
    payload = json.dumps({"providers": providers, "all_m3u": all_m3u}, ensure_ascii=False)
    url = "https://api.cloudflare.com/client/v4/accounts/{}/storage/kv/namespaces/{}/values/{}".format(
        CF_ACCOUNT_ID, CF_KV_NAMESPACE, CF_KV_KEY)
    try:
        r = SESSION.put(url, data=payload.encode("utf-8"),
                        headers={"Authorization": "Bearer " + CF_API_TOKEN,
                                 "Content-Type": "application/json"}, timeout=TIMEOUT)
        if r.ok:
            print("[i] Uploaded {} providers / {} channels to worker KV.".format(
                len(providers), len(channels)), file=sys.stderr)
            return True
        print("[!] Upload failed: HTTP {} {}".format(r.status_code, r.text[:200]), file=sys.stderr)
    except Exception as e:
        print("[!] Upload error: {}".format(e), file=sys.stderr)
    return False


def main():
    global OUT_DIR

    parser = argparse.ArgumentParser(description="Fetch PlugX IPTV playlists")
    parser.add_argument("--table", action="store_true",
                        help="print the human-readable table instead of JSON")
    parser.add_argument("--verbose", action="store_true",
                        help="show progress messages on stderr")
    parser.add_argument("--out", default=OUT_DIR,
                        help="output folder (default: {})".format(OUT_DIR))
    parser.add_argument("--serve", action="store_true",
                        help="serve the .m3u files over HTTP and print playlist URLs")
    parser.add_argument("--port", type=int, default=8080,
                        help="HTTP port used with --serve (default: 8080)")
    args = parser.parse_args()
    OUT_DIR = args.out

    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    if args.verbose:
        print("[i] Logging in as {} ...".format(USERNAME), file=sys.stderr)

    token, _ = login()
    if args.verbose:
        print("[i] Login OK. Downloading catalog (bootstrap) ...", file=sys.stderr)

    catalog = bootstrap(token)
    playlists = catalog.get("playlists") or []
    categories = catalog.get("categories") or []
    sub_categories = catalog.get("sub_categories") or []
    channels = catalog.get("channels") or []

    by_playlist = {}
    for channel in channels:
        pid = channel.get("playlist_id")
        by_playlist.setdefault(pid, []).append(channel)

    cat_names = {c.get("id"): c.get("name") for c in categories}

    if args.verbose:
        print("[i] Decrypted {} stream entries. Writing files ...".format(
            len(stream_vault)), file=sys.stderr)

    files = write_files(catalog, playlists, categories, sub_categories,
                        channels, by_playlist, cat_names)
    upload_to_worker(playlists, by_playlist, channels)
    summary = build_summary(playlists, categories, channels, by_playlist, files)

    with open(os.path.join(OUT_DIR, "summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)

    if args.table:
        print_table(playlists, categories, channels, by_playlist)
    else:
        print(json.dumps(summary, ensure_ascii=False, indent=2))

    if args.serve:
        serve(summary, args.port)


if __name__ == "__main__":
    main()
