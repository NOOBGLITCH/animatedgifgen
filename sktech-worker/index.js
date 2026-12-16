var __defProp = Object.defineProperty;
var __name = (target, value) => __defProp(target, "name", { value, configurable: true });

// src/index.js
var __defProp2 = Object.defineProperty;
var __name2 = /* @__PURE__ */ __name((target, value) => __defProp2(target, "name", { value, configurable: true }), "__name");
var API_BASE = "https://dk05.pages.dev/";
var V25_KEY1 = "V9LQR42pNKc7smaX";
var V25_KEY2 = "d2WT1lR4ckEvUsdk";
var V25_IV = "I=4dkwPiOuROD+pD";
var V23_KEY = "d2WT1lR4ckEvUsdk";
var V23_IV = "ST00ZGt3UGlPdVJP";
var LEGACY_KEY_HEX = "6c326c356b4237784335715031724b31";
var LEGACY_IV_HEX = "70314b356e50377542386848316c3139";
var KIDS_TV_SLUG = "channels/S0lEUzE3Njg5MTQ4NzU2NjU.txt";
var TOP_EVENTS_TO_FETCH = 200;
var USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36";
var CACHE_TTL_MS = 6e4;
var MAX_EVENTS_ON_DASHBOARD = 200;
var CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, OPTIONS, HEAD",
  "Access-Control-Allow-Headers": "Content-Type, Accept",
  "Access-Control-Max-Age": "86400"
};
var SECURITY_HEADERS = {
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "no-referrer-when-downgrade",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()"
};
var cacheStore = /* @__PURE__ */ new Map();
function cacheGet(key) {
  const entry = cacheStore.get(key);
  if (!entry) return null;
  if (Date.now() > entry.expiresAt) {
    cacheStore.delete(key);
    return null;
  }
  return entry.value;
}
__name(cacheGet, "cacheGet");
__name2(cacheGet, "cacheGet");
function cacheSet(key, value, ttl = CACHE_TTL_MS) {
  cacheStore.set(key, { value, expiresAt: Date.now() + ttl });
  if (cacheStore.size > 200) {
    const now = Date.now();
    for (const [k, v] of cacheStore) {
      if (now > v.expiresAt) cacheStore.delete(k);
    }
  }
}
__name(cacheSet, "cacheSet");
__name2(cacheSet, "cacheSet");
var TABLE = new Uint8Array([
  0,
  1,
  2,
  3,
  4,
  5,
  6,
  7,
  8,
  9,
  10,
  11,
  12,
  13,
  14,
  15,
  16,
  17,
  18,
  19,
  20,
  21,
  22,
  23,
  24,
  25,
  26,
  27,
  28,
  29,
  30,
  31,
  32,
  33,
  34,
  35,
  36,
  37,
  38,
  39,
  40,
  41,
  42,
  43,
  44,
  45,
  46,
  47,
  48,
  49,
  50,
  51,
  52,
  53,
  54,
  55,
  56,
  57,
  58,
  59,
  60,
  61,
  62,
  63,
  64,
  69,
  71,
  77,
  78,
  75,
  65,
  66,
  85,
  86,
  67,
  68,
  89,
  72,
  76,
  73,
  70,
  80,
  79,
  90,
  81,
  83,
  82,
  87,
  84,
  88,
  74,
  91,
  92,
  93,
  94,
  95,
  96,
  101,
  103,
  109,
  110,
  107,
  97,
  98,
  117,
  118,
  99,
  100,
  121,
  104,
  108,
  105,
  102,
  112,
  111,
  122,
  113,
  115,
  114,
  119,
  116,
  120,
  106,
  123,
  124,
  125,
  126,
  127
]);
function stripWhitespace(str) {
  let out = "";
  for (const c of str) {
    if (c !== " " && c !== "\n" && c !== "\r" && c !== "	") out += c;
  }
  return out;
}
__name(stripWhitespace, "stripWhitespace");
__name2(stripWhitespace, "stripWhitespace");
function substituteBase64(str) {
  let out = "";
  for (const c of str) {
    const code = c.charCodeAt(0);
    out += code < 128 ? String.fromCharCode(TABLE[code]) : c;
  }
  return out;
}
__name(substituteBase64, "substituteBase64");
__name2(substituteBase64, "substituteBase64");
function base64ToBytes(b64) {
  const stripped = b64.replace(/=/g, "");
  const padding = (4 - stripped.length % 4) % 4;
  const padded = stripped + "=".repeat(padding);
  const binary = atob(padded);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return bytes;
}
__name(base64ToBytes, "base64ToBytes");
__name2(base64ToBytes, "base64ToBytes");
function bytesToUtf8(bytes) {
  return new TextDecoder().decode(bytes);
}
__name(bytesToUtf8, "bytesToUtf8");
__name2(bytesToUtf8, "bytesToUtf8");
function utf8ToBytes(str) {
  return new TextEncoder().encode(str);
}
__name(utf8ToBytes, "utf8ToBytes");
__name2(utf8ToBytes, "utf8ToBytes");
function hexToBytes(hex) {
  return new Uint8Array(hex.match(/.{2}/g).map((b) => parseInt(b, 16)));
}
__name(hexToBytes, "hexToBytes");
__name2(hexToBytes, "hexToBytes");
function v23ByteSwap(data) {
  const arr = new Uint8Array(data);
  for (let i = 0; i + 1 < arr.length; i += 2) {
    const tmp = arr[i];
    arr[i] = arr[i + 1];
    arr[i + 1] = tmp;
  }
  arr.reverse();
  return arr;
}
__name(v23ByteSwap, "v23ByteSwap");
__name2(v23ByteSwap, "v23ByteSwap");
async function aesDecrypt(cipherText, keyBytes, ivBytes) {
  const key = await crypto.subtle.importKey(
    "raw",
    keyBytes,
    { name: "AES-CBC" },
    false,
    ["decrypt"]
  );
  const plain = await crypto.subtle.decrypt(
    { name: "AES-CBC", iv: ivBytes },
    key,
    cipherText
  );
  return bytesToUtf8(new Uint8Array(plain));
}
__name(aesDecrypt, "aesDecrypt");
__name2(aesDecrypt, "aesDecrypt");
async function sktechV23Decrypt(rawBody) {
  const keyBytes = utf8ToBytes(V23_KEY);
  const ivBytes = utf8ToBytes(V23_IV);
  const step1 = base64ToBytes(substituteBase64(stripWhitespace(rawBody)));
  const step2 = v23ByteSwap(step1);
  const innerB64 = bytesToUtf8(step2);
  const cipher = base64ToBytes(innerB64);
  return await aesDecrypt(cipher, keyBytes, ivBytes);
}
__name(sktechV23Decrypt, "sktechV23Decrypt");
__name2(sktechV23Decrypt, "sktechV23Decrypt");
async function sktechLegacyDecrypt(rawBody) {
  const keyBytes = hexToBytes(LEGACY_KEY_HEX);
  const ivBytes = hexToBytes(LEGACY_IV_HEX);
  const step1 = base64ToBytes(substituteBase64(stripWhitespace(rawBody)));
  const step2 = bytesToUtf8(step1);
  const step3 = step2.split("").reverse().join("");
  const cipher = base64ToBytes(step3);
  if (cipher.length > 0 && cipher.length % 16 === 0) {
    try {
      return await aesDecrypt(cipher, keyBytes, ivBytes);
    } catch {
    }
  }
  return bytesToUtf8(cipher);
}
__name(sktechLegacyDecrypt, "sktechLegacyDecrypt");
__name2(sktechLegacyDecrypt, "sktechLegacyDecrypt");
async function aesDecryptBytes(cipherText, keyBytes, ivBytes) {
  const key = await crypto.subtle.importKey(
    "raw",
    keyBytes,
    { name: "AES-CBC" },
    false,
    ["decrypt"]
  );
  const plain = await crypto.subtle.decrypt(
    { name: "AES-CBC", iv: ivBytes },
    key,
    cipherText
  );
  return new Uint8Array(plain);
}
async function sktechV25Decrypt(rawBody) {
  const clean = stripWhitespace(rawBody);
  let v25In = clean;
  try {
    const arr = clean.split("");
    for (let i = 0; i < arr.length - 1; i += 2) {
      const tmp = arr[i];
      arr[i] = arr[i + 1];
      arr[i + 1] = tmp;
    }
    const rev = arr.reverse().join("");
    const s2 = bytesToUtf8(base64ToBytes(rev));
    if (s2.endsWith("BA@GBA@GBA@GBA@G")) v25In = s2.slice(0, -16);
  } catch {
  }
  const src = v25In.startsWith("==") ? v25In.split("").reverse().join("") : v25In;
  const dec = base64ToBytes(src);
  const ct = dec.length > 12 && dec.length % 16 === 12 ? dec.slice(12) : dec;
  if (ct.length === 0 || ct.length % 16 !== 0) {
    throw new Error("V25 bad ciphertext length");
  }
  const ivBytes = utf8ToBytes(V25_IV);
  for (const keyStr of [V25_KEY1, V25_KEY2]) {
    const pt = await aesDecryptBytes(ct, utf8ToBytes(keyStr), ivBytes);
    for (let i = 0; i < pt.length - 1; i += 2) {
      const tmp = pt[i];
      pt[i] = pt[i + 1];
      pt[i + 1] = tmp;
    }
    const txt = bytesToUtf8(pt).trimStart();
    if (txt.startsWith("{") || txt.startsWith("[")) return txt;
  }
  throw new Error("V25 decrypt failed");
}
async function sktechDecrypt(rawBody) {
  const attempts = [sktechLegacyDecrypt, sktechV25Decrypt, sktechV23Decrypt];
  let legacyFallback = null;
  for (const attempt of attempts) {
    try {
      const result = await attempt(rawBody);
      if (!result) continue;
      if (attempt === sktechLegacyDecrypt) legacyFallback = result;
      const trimmed = result.trimStart();
      if (trimmed.startsWith("{") || trimmed.startsWith("[") || trimmed.startsWith("#")) {
        return result;
      }
    } catch {
    }
  }
  return legacyFallback;
}
__name(sktechDecrypt, "sktechDecrypt");
__name2(sktechDecrypt, "sktechDecrypt");
async function fetchDecrypted(path) {
  const cacheKey = `decrypt:${path}`;
  const cached = cacheGet(cacheKey);
  if (cached) return cached;
  const url = path.startsWith("http") ? path : `${API_BASE}${path}`;
  const resp = await fetch(url, {
    headers: { "User-Agent": USER_AGENT, "Accept": "*/*" },
    cf: { cacheTtl: 60, cacheEverything: true }
  });
  if (!resp.ok) throw new Error(`HTTP ${resp.status} for ${url}`);
  const decrypted = await sktechDecrypt(await resp.text());
  if (!decrypted) throw new Error(`Decryption failed for ${url}`);
  cacheSet(cacheKey, decrypted);
  return decrypted;
}
__name(fetchDecrypted, "fetchDecrypted");
__name2(fetchDecrypted, "fetchDecrypted");
function parseNestedJson(jsonStr) {
  try {
    const parsed = JSON.parse(jsonStr);
    if (!Array.isArray(parsed)) return parsed;
    return parsed.map((item) => {
      if (!item || typeof item !== "object" || Array.isArray(item)) return item;
      const keys = Object.keys(item);
      if (keys.length === 1 && typeof item[keys[0]] === "string") {
        const val = item[keys[0]].trim();
        if (val.startsWith("{") || val.startsWith("[")) {
          try {
            return JSON.parse(val);
          } catch {
            return item;
          }
        }
      }
      return item;
    });
  } catch {
    return jsonStr;
  }
}
__name(parseNestedJson, "parseNestedJson");
__name2(parseNestedJson, "parseNestedJson");
async function fetchEventStreams(event) {
  if (event.streams && Array.isArray(event.streams) && event.streams.length > 0) {
    const items = event.streams;
    const m3u8Streams = items.filter((s) => s.link && s.link.includes(".m3u8"));
    const mpdStreams = items.filter((s) => s.link && s.link.includes(".mpd"));
    const embedStreams = items.filter((s) => !s.link && s.tokenApi);
    return {
      streams: items,
      m3u8Streams,
      mpdStreams,
      embedCount: embedStreams.length,
      m3u8Count: m3u8Streams.length,
      mpdCount: mpdStreams.length
    };
  }
  if (!event.links || typeof event.links !== "string") {
    if (Array.isArray(event.links)) {
      const items = event.links.map((link, idx) => ({
        name: `Stream ${idx + 1}`,
        link: typeof link === "string" ? link : link?.link || ""
      }));
      const m3u8Streams = items.filter((s) => s.link && s.link.includes(".m3u8"));
      const mpdStreams = items.filter((s) => s.link && s.link.includes(".mpd"));
      return {
        streams: items,
        m3u8Streams,
        mpdStreams,
        embedCount: 0,
        m3u8Count: m3u8Streams.length,
        mpdCount: mpdStreams.length
      };
    }
    return { streams: [], m3u8Streams: [], mpdStreams: [], embedCount: 0, m3u8Count: 0, mpdCount: 0 };
  }
  try {
    const raw = await fetchDecrypted(event.links);
    const parsed = parseNestedJson(raw);
    let items = Array.isArray(parsed) ? parsed : [];
    items = await Promise.all(
      items.map(async (s) => {
        if (!s.link && typeof s.links === "string" && s.links.endsWith(".txt")) {
          try {
            const subRaw = await fetchDecrypted(s.links);
            if (subRaw) {
              const subParsed = parseNestedJson(subRaw);
              if (Array.isArray(subParsed) && subParsed.length > 0) {
                const firstSub = subParsed[0];
                return {
                  ...s,
                  link: firstSub.link || firstSub.url || firstSub.api || s.link,
                  api: firstSub.api || s.api || "",
                  scheme: firstSub.scheme ?? s.scheme ?? 0,
                  tokenApi: firstSub.tokenApi || s.tokenApi || ""
                };
              }
            }
          } catch {
          }
        }
        return s;
      })
    );
    const m3u8Streams = items.filter((s) => s.link && s.link.includes(".m3u8"));
    const mpdStreams = items.filter((s) => s.link && s.link.includes(".mpd"));
    const embedStreams = items.filter((s) => !s.link && s.tokenApi);
    return {
      streams: items,
      m3u8Streams,
      mpdStreams,
      embedCount: embedStreams.length,
      m3u8Count: m3u8Streams.length,
      mpdCount: mpdStreams.length
    };
  } catch {
    return { streams: [], m3u8Streams: [], mpdStreams: [], embedCount: 0, m3u8Count: 0, mpdCount: 0 };
  }
}
__name(fetchEventStreams, "fetchEventStreams");
__name2(fetchEventStreams, "fetchEventStreams");
async function fetchEventsWithStreams() {
  const raw = parseNestedJson(await fetchDecrypted("events.txt"));
  const allEvents = Array.isArray(raw) ? raw : [];
  const sorted = [...allEvents].sort((a, b) => {
    if (a.visible !== false && b.visible === false) return -1;
    if (a.visible === false && b.visible !== false) return 1;
    return (a.priority ?? 999) - (b.priority ?? 999);
  });
  const top = sorted.filter((e) => e.visible !== false).slice(0, TOP_EVENTS_TO_FETCH);
  const enriched = await Promise.all(
    top.map(async (ev) => ({ ...ev, _streams: await fetchEventStreams(ev) }))
  );
  const getEventKey = /* @__PURE__ */ __name((ev) => {
    if (typeof ev.links === "string" && ev.links) return ev.links;
    return `${ev.eventName || ""}_${ev.teamAName || ""}_${ev.date || ""}_${ev.time || ""}`;
  }, "getEventKey");
  const enrichedMap = new Map(enriched.map((e) => [getEventKey(e), e]));
  return sorted.map(
    (e) => e.visible !== false && enrichedMap.has(getEventKey(e)) ? enrichedMap.get(getEventKey(e)) : e
  );
}
__name(fetchEventsWithStreams, "fetchEventsWithStreams");
__name2(fetchEventsWithStreams, "fetchEventsWithStreams");
function mergeHeaders(extra = {}) {
  return { ...CORS, ...SECURITY_HEADERS, ...extra };
}
__name(mergeHeaders, "mergeHeaders");
__name2(mergeHeaders, "mergeHeaders");
function jsonResponse(data, status = 200, extraHeaders = {}) {
  const body = JSON.stringify(data, null, 2);
  return new Response(body, {
    status,
    headers: mergeHeaders({
      "Content-Type": "application/json;charset=utf-8",
      "Cache-Control": "public, max-age=30, s-maxage=60",
      ...extraHeaders
    })
  });
}
__name(jsonResponse, "jsonResponse");
__name2(jsonResponse, "jsonResponse");
function m3uResponse(body) {
  return new Response(body, {
    headers: mergeHeaders({
      "Content-Type": "audio/x-mpegurl;charset=utf-8",
      "Cache-Control": "public, max-age=30, s-maxage=60"
    })
  });
}
__name(m3uResponse, "m3uResponse");
__name2(m3uResponse, "m3uResponse");
function htmlResponse(body) {
  return new Response(body, {
    headers: mergeHeaders({
      "Content-Type": "text/html;charset=utf-8",
      "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
      "Pragma": "no-cache",
      "Expires": "0"
    })
  });
}
__name(htmlResponse, "htmlResponse");
__name2(htmlResponse, "htmlResponse");
function esc(str) {
  return (str || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#x27;");
}
__name(esc, "esc");
__name2(esc, "esc");
function tryParseJson(str) {
  if (!str || typeof str !== "string") return str || "";
  try {
    return JSON.parse(str);
  } catch {
    return str;
  }
}
__name(tryParseJson, "tryParseJson");
__name2(tryParseJson, "tryParseJson");
function truncate(str, max = 60) {
  return str.length > max ? str.slice(0, max) + "..." : str;
}
__name(truncate, "truncate");
__name2(truncate, "truncate");
function hexToBase64(hex) {
  const matches = hex.match(/.{2}/g);
  if (!matches) return "";
  return btoa(String.fromCharCode(...matches.map((b) => parseInt(b, 16))));
}
__name(hexToBase64, "hexToBase64");
__name2(hexToBase64, "hexToBase64");
function buildM3uEntry(name, link, api, groupTitle) {
  const lines = [];
  if (link && link.includes(".mpd") && api && api.includes(":")) {
    const [keyIdHex, keyHex] = api.split(":");
    if (keyIdHex.length === 32 && keyHex.length === 32) {
      lines.push("#KODIPROP:inputstreamaddon=inputstream.adaptive");
      lines.push("#KODIPROP:inputstream.adaptive.manifest_type=mpd");
      lines.push("#KODIPROP:inputstream.adaptive.license_type=org.w3.clearkey");
      lines.push(`#KODIPROP:inputstream.adaptive.license_key=${hexToBase64(keyIdHex)}:${hexToBase64(keyHex)}`);
    }
  }
  const extinf = groupTitle ? `#EXTINF:-1 group-title="${groupTitle}",${name}` : `#EXTINF:-1,${name}`;
  lines.push(extinf);
  lines.push(link);
  return lines.join("\n");
}
__name(buildM3uEntry, "buildM3uEntry");
__name2(buildM3uEntry, "buildM3uEntry");
function formatCountdown(ms) {
  const abs = Math.abs(ms);
  const totalSec = Math.floor(abs / 1e3);
  const days = Math.floor(totalSec / 86400);
  const hours = Math.floor(totalSec % 86400 / 3600);
  const mins = Math.floor(totalSec % 3600 / 60);
  if (days > 0) return `${days}d ${hours}h`;
  if (hours > 0) return `${hours}h ${mins}m`;
  return `${mins}m`;
}
__name(formatCountdown, "formatCountdown");
__name2(formatCountdown, "formatCountdown");
function getEventStatus(event) {
  const result = { status: "unknown", countdown: "", startTime: null, endTime: null };
  if (!event.date || !event.time) return result;
  const parts = event.date.split("/");
  if (parts.length !== 3) return result;
  const [day, month, year] = parts.map(Number);
  if (!day || !month || !year) return result;
  const timeParts = event.time.split(":");
  const startDate = new Date(
    year,
    month - 1,
    day,
    parseInt(timeParts[0] || 0),
    parseInt(timeParts[1] || 0),
    parseInt(timeParts[2] || 0)
  );
  result.startTime = startDate;
  let endDate;
  if (event.end_date && event.end_time) {
    const endParts = event.end_date.split("/");
    const endTimeParts = event.end_time.split(":");
    if (endParts.length === 3) {
      endDate = new Date(
        parseInt(endParts[2]),
        parseInt(endParts[1]) - 1,
        parseInt(endParts[0]),
        parseInt(endTimeParts[0] || 0),
        parseInt(endTimeParts[1] || 0),
        parseInt(endTimeParts[2] || 0)
      );
    }
  }
  if (!endDate || isNaN(endDate)) {
    endDate = new Date(startDate.getTime() + 3 * 60 * 60 * 1e3);
  }
  result.endTime = endDate;
  const now = /* @__PURE__ */ new Date();
  const msTillStart = startDate - now;
  const msTillEnd = endDate - now;
  if (msTillEnd < 0) {
    result.status = "past";
    result.countdown = "Ended";
    return result;
  }
  if (msTillStart <= 0) {
    result.status = "live";
    const elapsed = now - startDate;
    result.countdown = `Live for ${formatCountdown(elapsed)}`;
    return result;
  }
  if (msTillStart < 2 * 60 * 60 * 1e3) {
    result.status = "soon";
    result.countdown = `Starts in ${formatCountdown(msTillStart)}`;
    return result;
  }
  result.status = "later";
  result.countdown = `Starts in ${formatCountdown(msTillStart)}`;
  return result;
}
__name(getEventStatus, "getEventStatus");
__name2(getEventStatus, "getEventStatus");
function getDateGroup(dateStr, timeStr) {
  if (!dateStr) return "unknown";
  const parts = dateStr.split("/");
  if (parts.length !== 3) return "unknown";
  const [day, month, year] = parts.map(Number);
  if (!day || !month || !year) return "unknown";
  const eventDate = new Date(year, month - 1, day);
  const today = /* @__PURE__ */ new Date();
  today.setHours(0, 0, 0, 0);
  const eventDay = new Date(eventDate);
  eventDay.setHours(0, 0, 0, 0);
  const diffDays = Math.round((eventDay - today) / (1e3 * 60 * 60 * 24));
  if (diffDays < 0) return "past";
  if (diffDays === 0) return "today";
  if (diffDays === 1) return "tomorrow";
  return "upcoming";
}
__name(getDateGroup, "getDateGroup");
__name2(getDateGroup, "getDateGroup");
function badgeForCategory(cat) {
  const c = (cat || "").toLowerCase();
  if (c.includes("football")) return "badge-success";
  if (c.includes("cricket")) return "badge-warning";
  if (c.includes("basket")) return "badge-error";
  if (c.includes("volley")) return "badge-info";
  if (c.includes("box") || c.includes("wwe")) return "badge-secondary";
  if (c.includes("motor") || c.includes("f1")) return "badge-accent";
  return "badge-ghost";
}
__name(badgeForCategory, "badgeForCategory");
__name2(badgeForCategory, "badgeForCategory");
var FAVICON_SVG = "data:image/svg+xml," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="6" fill="#6366f1"/><text x="16" y="22" font-family="Arial,sans-serif" font-size="16" font-weight="bold" fill="white" text-anchor="middle">SK</text></svg>');
var CAT_COLORS = {
  Football: "#4caf50",
  Cricket: "#ff9800",
  Basketball: "#ff5722",
  Volleyball: "#2196f3",
  Boxing: "#f44336",
  Tennis: "#9c27b0",
  Motorsport: "#e91e63",
  Golf: "#009688",
  Rugby: "#795548",
  Darts: "#607d8b",
  Cycling: "#3f51b5"
};
function buildDashboardHtml(events, fetchError) {
  const visible = events.filter((e) => e.visible !== false);
  const totalLive = visible.length;
  const catSet = /* @__PURE__ */ new Set();
  for (const e of visible) {
    if (e.category) catSet.add(e.category.trim());
  }
  const playzCatOrder = ["Cricket", "Tennis", "Football", "Motorsports"];
  const categories = ["All", ...playzCatOrder, ...[...catSet].filter((c) => !playzCatOrder.includes(c))];
  const catIcons = {
    Football: "sports_soccer",
    Cricket: "sports_cricket",
    Basketball: "sports_basketball",
    Volleyball: "sports_volleyball",
    Boxing: "sports_mma",
    Tennis: "sports_tennis",
    Motorsport: "sports_motorsports",
    Golf: "sports_golf",
    Rugby: "sports_rugby",
    Darts: "ads_click",
    Cycling: "directions_bike"
  };
  function catIcon(cat) {
    return catIcons[cat] || "live_tv";
  }
  function istTime(timeStr) {
    if (!timeStr) return "";
    const parts = String(timeStr).trim().split(":");
    let h = parseInt(parts[0], 10);
    const m = parts[1] || "00";
    if (isNaN(h)) return timeStr;
    const ampm = h >= 12 ? "PM" : "AM";
    h = h % 12 || 12;
    return `${h}:${m} ${ampm} IST`;
  }
  function playzStatus(e) {
    const st = getEventStatus(e);
    if (st.status === "live") return { label: "LIVE NOW", cls: "badge-error", live: true };
    if (st.status === "past") return { label: "EXPIRED", cls: "badge-neutral", live: false };
    const dg = getDateGroup(e.date, e.time);
    if (dg === "today") return { label: "TODAY", cls: "badge-warning", live: false };
    return { label: "UPCOMING", cls: "badge-info", live: false };
  }
  function streamPipe(s) {
    let raw = String(s.link || "").trim();
    if (!raw) return "";
    const ck = String(s.api || "").trim();
    if (!raw.includes("?|") && ck.includes(":")) {
      raw = raw + "?|drmScheme=clearkey&drmLicense=" + ck;
    }
    return raw;
  }
  function onlineUrl(pipe) {
    if (!pipe) return "";
    return "https://browserplay-tgapp.pages.dev/?url=" + pipe;
  }
  function streamRow(s, eventTitle, idx) {
    const link = String(s.link || "").trim();
    const name = esc(s.name || `Stream ${idx + 1}`);
    const type = link.includes(".mpd") ? "mpd" : link.includes(".m3u8") ? "m3u8" : link ? "other" : "embed";
    const label = type === "mpd" ? "DASH" : type === "m3u8" ? "HLS" : type === "embed" ? "EMBED" : "URL";
    const cls = type === "mpd" ? "badge-warning" : type === "m3u8" ? "badge-success" : "badge-info";
    const cleanUrl = link.split("|")[0];
    const clearkey = String(s.api || "").trim();
    const pipe = streamPipe(s);
    const online = onlineUrl(pipe);
    const tokenApi = String(s.tokenApi || "");
    if (!link) {
      return `<div class="bg-base-100/80 rounded-xl p-3 border border-white/10 space-y-2">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex flex-wrap items-center gap-1">
            <span class="badge badge-outline badge-sm font-semibold">${name}</span>
            <span class="badge ${cls} badge-xs">${label}</span>
          </div>
          <div class="flex flex-wrap items-center gap-1.5 ml-auto">
            ${tokenApi ? `<button onclick="copyAttr(this)" data-copy="${esc(tokenApi)}" class="btn btn-xs btn-ghost gap-1"><span class="material-icons-round" style="font-size:14px;">content_copy</span>Copy Embed</button>` : ""}
          </div>
        </div>
        <div class="text-[11px] text-base-content/50 italic">No direct stream URL in this entry.</div>
      </div>`;
    }
    return `<div class="bg-base-100/80 rounded-xl p-3 border border-white/10 space-y-2">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div class="flex flex-wrap items-center gap-1">
          <span class="badge badge-outline badge-sm font-semibold">${name}</span>
          <span class="badge ${cls} badge-xs">${label}</span>
          ${clearkey ? '<span class="badge badge-warning badge-xs">ClearKey</span>' : ""}
        </div>
        <div class="flex flex-wrap items-center gap-1.5 ml-auto">
          ${online ? `<button onclick="openPip(this)" data-online="${esc(online)}" class="btn btn-xs btn-secondary gap-1" title="Play in popup player (PiP)"><span class="material-icons-round" style="font-size:14px;">picture_in_picture_alt</span>PiP</button>` : ""}

        </div>
      </div>

    </div>`;
  }
  function cardHtml(e, idx) {
    const st = playzStatus(e);
    const cat = e.category || "Live";
    const teamA = e.teamAName || "";
    const teamB = e.teamBName || "";
    const title = teamA && teamB ? `${teamA} vs ${teamB}` : teamA || e.eventName || "Live Event";
    const eventName = e.eventName && e.eventName !== title ? e.eventName : "";
    const dt = [e.date, istTime(e.time)].filter(Boolean).join(" \u2022 ");
    const endStr = [e.end_date, istTime(e.end_time)].filter(Boolean).join(" \u2022 ");
    const streamSet = e._streams || {};
    const streamList = Array.isArray(streamSet.streams) ? streamSet.streams : [];
    const linkCount = streamList.length;
    const pinKey = typeof e.links === "string" && e.links ? e.links : title;
    const searchText = [title, eventName, teamA, teamB, cat, typeof e.links === "string" ? e.links : ""].filter(Boolean).join(" ");
    let streamsHtml = "";
    if (linkCount) {
      streamsHtml = `<div class="space-y-2 links-box" data-idx="${idx}"><div class="text-xs text-base-content/50 italic">Expand to load streams\u2026</div></div>`;
    } else if (e.links) {
      streamsHtml = `<div class="flex flex-wrap items-center justify-between gap-2 bg-base-100/70 rounded-xl p-3 border border-white/10">
        <span class="text-xs text-base-content/60">Stream channels available</span>
        <div class="flex items-center gap-1.5">
          <a href="/channels/${esc(e.links)}" target="_blank" rel="noopener" class="btn btn-xs btn-outline btn-primary gap-1"><span class="material-icons-round" style="font-size:14px;">data_object</span>JSON</a>
          <a href="/channels/${esc(e.links)}?format=m3u" target="_blank" rel="noopener" class="btn btn-xs btn-outline btn-secondary gap-1"><span class="material-icons-round" style="font-size:14px;">playlist_play</span>M3U</a>
        </div>
      </div>`;
    } else {
      streamsHtml = '<div class="text-xs text-base-content/50 italic">No streams available for this event.</div>';
    }
    return `<div class="collapse collapse-arrow event-card bg-base-200/90 rounded-2xl border ${st.live ? "border-error/50 ring-1 ring-error/20" : "border-white/10"} ${st.label === "EXPIRED" ? "opacity-70 hover:opacity-100" : ""} hover:border-primary/40 transition-all duration-200 shadow-lg" data-cat="${esc(cat)}" data-status="${esc(st.label)}" data-title="${esc(searchText)}" data-key="${esc(pinKey)}">
      <input type="checkbox" />
      <div class="collapse-title p-4 pr-10 space-y-2">
        <div class="flex items-center justify-between gap-2 text-[11px]">
          <span class="badge badge-ghost badge-xs gap-1 max-w-[48%] truncate">
            <span class="material-icons-round text-primary" style="font-size:12px;">${catIcon(cat)}</span>
            <span class="truncate">${esc(cat)}</span>
          </span>
          <div class="flex items-center gap-1 shrink-0">
            ${e.isHot ? '<span class="badge badge-secondary badge-xs">HOT</span>' : ""}
            <span class="badge ${st.cls} badge-xs gap-1 font-semibold">${st.live ? '<span class="w-1.5 h-1.5 rounded-full bg-white animate-pulse"></span>' : ""}${st.label}</span>
            <span class="badge badge-primary badge-outline badge-xs">${linkCount} links</span>
            <button type="button" onclick="event.preventDefault(); event.stopPropagation(); togglePin(this.closest('.event-card'))" class="btn btn-ghost btn-xs px-1 min-h-0 h-5 relative z-10 text-base-content/40 hover:text-base-content pin-btn" title="Pin / Unpin"><span class="material-icons-round" style="font-size:14px;">push_pin</span></button>
          </div>
        </div>
        ${eventName ? `<div class="text-[11px] text-base-content/50 truncate">${esc(eventName)}</div>` : ""}
        <div class="flex items-center gap-2 min-w-0">
          ${e.teamAFlag ? `<img src="${esc(e.teamAFlag)}" loading="lazy" decoding="async" class="w-6 h-6 rounded-full object-contain bg-base-100 p-0.5 shrink-0" onerror="this.style.display='none'" />` : ""}
          <span class="font-semibold text-sm leading-snug truncate">${esc(title)}</span>
          ${e.teamBFlag ? `<img src="${esc(e.teamBFlag)}" loading="lazy" decoding="async" class="w-6 h-6 rounded-full object-contain bg-base-100 p-0.5 shrink-0" onerror="this.style.display='none'" />` : ""}
        </div>
        ${dt ? `<div class="flex items-center gap-1 text-[11px] text-base-content/60"><span class="material-icons-round" style="font-size:13px;">schedule</span><span>${esc(dt)}</span></div>` : ""}
      </div>
      <div class="collapse-content px-4 pb-4 space-y-2.5">
        ${endStr ? `<div class="text-[11px] text-base-content/60 bg-base-100/60 px-2.5 py-1.5 rounded-lg border border-white/5">Ends: <b>${esc(endStr)}</b></div>` : ""}
        ${streamsHtml}
      </div>
    </div>`;
  }
  const streamsData = visible.slice(0, MAX_EVENTS_ON_DASHBOARD).map((e) => {
    const ss = e._streams || {};
    const list = Array.isArray(ss.streams) ? ss.streams : [];
    return { title: [e.teamAName, e.teamBName].filter(Boolean).join(" vs ") || e.eventName || "Live Event", streams: list.map((s) => ({ name: s.name || "", link: s.link || "", api: s.api || "", tokenApi: s.tokenApi || "" })) };
  });
  const cardsHtml = visible.length ? visible.slice(0, MAX_EVENTS_ON_DASHBOARD).map((e, i) => cardHtml(e, i)).join("\n") : '<div class="col-span-full alert alert-warning"><span>No events available right now. Check back soon!</span></div>';
  const catOptions = categories.map((c) => `<option value="${esc(c === "All" ? "" : c)}">${esc(c)}${c === "All" ? "" : ` (${visible.filter((e) => (e.category || "").trim() === c).length})`}</option>`).join("");
  return `<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <link rel="icon" href="${FAVICON_SVG}" type="image/svg+xml" />
  <title>Live Events \u2014 SKTech</title>
  <link href="https://cdn.jsdelivr.net/npm/daisyui@4.12.14/dist/full.min.css" rel="stylesheet" type="text/css" />
  <script src="https://cdn.tailwindcss.com"><\/script>
  <link href="https://fonts.googleapis.com/icon?family=Material+Icons+Round" rel="stylesheet" />
  <script src="https://cdn.jsdelivr.net/npm/hls.js@1"><\/script>
  <script src="https://cdn.dashjs.org/v4.7.4/dash.all.min.js"><\/script>
  <style>
    .material-icons-round { font-size: 18px; vertical-align: middle; }
    .mono-box { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; word-break: break-all; }
    .no-scrollbar::-webkit-scrollbar { display: none; }
    .no-scrollbar { -ms-overflow-style: none; scrollbar-width: none; }
    .event-card { content-visibility: auto; contain-intrinsic-size: auto 190px; }
    .collapse-content { overflow: visible; }
  </style>
</head>
<body class="min-h-screen bg-[#0b0f17] text-base-content bg-[radial-gradient(ellipse_at_top,_var(--tw-gradient-stops))] from-primary/10 via-[#0b0f17] to-[#0b0f17]">
  <header class="sticky top-0 z-30 bg-base-100/80 backdrop-blur-md border-b border-white/10">
    <div class="max-w-7xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
      <div class="flex items-center gap-2.5">
        <div class="w-9 h-9 rounded-xl bg-primary/15 border border-primary/30 flex items-center justify-center text-primary">
          <span class="material-icons-round" style="font-size:22px;">live_tv</span>
        </div>
        <div>
          <div class="flex items-center gap-2">
            <span class="text-base font-extrabold tracking-tight">SKTech</span>
            <div class="join bg-base-200/80 border border-white/10 rounded-lg p-0.5">
              <button id="tab-events" onclick="switchTab('events')" class="btn btn-xs btn-primary join-item">Events</button>
              <button id="tab-providers" onclick="switchTab('providers')" class="btn btn-xs btn-ghost join-item">Providers</button>
            </div>
            <span id="event-count" class="badge badge-primary badge-sm font-semibold">${totalLive} matches</span>
          </div>
          <p class="text-[11px] text-base-content/50 mt-0.5">IST (12h) \u2022 Click any match for streams &amp; DRM <span id="updated-at" class="text-primary/70"></span></p>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <div class="join bg-base-200/80 border border-white/10 rounded-lg">
          <span class="flex items-center pl-2.5 text-base-content/40">
            <span class="material-icons-round" style="font-size:16px;">search</span>
          </span>
          <input id="search" type="text" placeholder="Search match... (/)" class="input input-ghost input-sm w-40 sm:w-60 focus:outline-none" />
          <button id="clear-search" class="btn btn-sm btn-ghost join-item hidden" title="Clear search">
            <span class="material-icons-round" style="font-size:16px;">close</span>
          </button>
        </div>
        <select id="cat-filter" class="select select-bordered select-sm bg-base-200/80 border-white/10 max-w-[160px]">
          ${catOptions}
        </select>
        <button id="expand-all" class="btn btn-sm btn-ghost bg-base-200/60 border border-white/10 btn-square" title="Expand / Collapse All">
          <span class="material-icons-round">unfold_more</span>
        </button>
        <button id="refresh-btn" class="btn btn-sm btn-ghost bg-base-200/60 border border-white/10 btn-square" title="Refresh">
          <span class="material-icons-round">refresh</span>
        </button>
        <button onclick="openKidsModal()" class="btn btn-sm btn-ghost bg-base-200/60 border border-white/10 btn-square" title="Kids TV">
          <span class="material-icons-round">child_care</span>
        </button>
        <button onclick="openIptvModal()" class="btn btn-sm btn-ghost bg-base-200/60 border border-white/10 btn-square" title="IPTV &amp; M3U">
          <span class="material-icons-round">settings_input_antenna</span>
        </button>
        <button onclick="openApiModal()" class="btn btn-sm btn-ghost bg-base-200/60 border border-white/10 btn-square" title="API Explorer">
          <span class="material-icons-round">build</span>
        </button>
      </div>
    </div>
  </header>

  <section class="max-w-7xl mx-auto px-4 pt-4 space-y-2.5">
    <div id="status-pills" class="flex items-center gap-2 overflow-x-auto no-scrollbar pb-1"></div>
    <div id="cat-pills" class="flex items-center gap-2 overflow-x-auto no-scrollbar pb-1"></div>
  </section>

  ${fetchError ? `<div class="max-w-7xl mx-auto px-4 pt-2"><div class="alert alert-error py-2 text-xs"><span>Data sync issue: ${esc(fetchError)}</span></div></div>` : ""}

  <main class="max-w-7xl mx-auto p-4 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5 items-start" id="events-list">
    ${cardsHtml}
  </main>
  <script type="application/json" id="streams-data">${JSON.stringify(streamsData).replace(/</g, "\\u003c")}<\/script>
  <div id="empty-state" class="hidden max-w-7xl mx-auto px-4 pb-6">
    <div class="alert alert-warning justify-between">
      <span>No matches found for this filter.</span>
      <button onclick="resetFilters()" class="btn btn-xs btn-neutral">Reset Filters</button>
    </div>
  </div>

  <main class="hidden max-w-7xl mx-auto p-4 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5 items-start" id="providers-list"></main>

  <dialog id="pip-modal" class="modal backdrop-blur-sm">
    <div class="modal-box max-w-4xl w-11/12 bg-base-200 border border-white/15 p-3.5 space-y-2.5">
      <div class="flex items-center justify-between gap-2">
        <div class="flex items-center gap-2 min-w-0">
          <span class="w-2 h-2 rounded-full bg-error animate-pulse"></span>
          <span id="pip-title" class="text-sm font-semibold truncate">Player</span>
        </div>
        <div class="flex items-center gap-1.5 shrink-0">
          <a id="pip-newtab" href="#" target="_blank" rel="noopener" class="btn btn-xs btn-primary gap-1">
            <span class="material-icons-round" style="font-size:14px;">open_in_new</span>
            Open in New Tab
          </a>
          <button id="pip-close" class="btn btn-xs btn-ghost">
            <span class="material-icons-round" style="font-size:16px;">close</span>
          </button>
        </div>
      </div>
      <iframe id="pip-iframe" class="w-full h-[65vh] rounded-xl bg-black border border-white/10" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen></iframe>
    </div>
    <form method="dialog" class="modal-backdrop"><button>close</button></form>
  </dialog>

  <dialog id="playerModal" class="modal backdrop-blur-sm">
    <div class="modal-box max-w-4xl w-11/12 bg-base-200 border border-white/15 p-3.5 space-y-2.5">
      <div class="flex items-center justify-between gap-2">
        <div class="flex items-center gap-2 min-w-0">
          <span class="w-2 h-2 rounded-full bg-error animate-pulse"></span>
          <div class="min-w-0">
            <h3 class="text-sm font-bold truncate" id="playerModalTitle">Live Web Player</h3>
            <p class="text-[11px] text-base-content/50 truncate" id="playerModalSubtitle">Select a stream to begin playback</p>
          </div>
        </div>
        <div class="flex items-center gap-1.5 shrink-0">
          <button onclick="togglePip()" class="btn btn-xs btn-ghost gap-1" title="Picture in Picture">
            <span class="material-icons-round" style="font-size:14px;">picture_in_picture_alt</span>
          </button>
          <button onclick="openInVlc()" class="btn btn-xs btn-ghost gap-1" title="Open in VLC">VLC</button>
          <form method="dialog"><button class="btn btn-xs btn-circle btn-ghost"><span class="material-icons-round" style="font-size:16px;">close</span></button></form>
        </div>
      </div>
      <div class="relative bg-black aspect-video rounded-xl overflow-hidden flex items-center justify-center">
        <video id="videoElement" class="w-full h-full object-contain" controls playsinline></video>
        <iframe id="iframeElement" class="hidden w-full h-full border-0" allow="encrypted-media; autoplay" allowfullscreen></iframe>
        <div id="playerFallbackNotice" class="hidden absolute inset-0 bg-base-300/95 flex flex-col items-center justify-center p-6 text-center">
          <div class="w-12 h-12 rounded-2xl bg-warning/20 text-warning border border-warning/30 flex items-center justify-center mb-3">
            <span class="material-icons-round" style="font-size:24px;">shield</span>
          </div>
          <h4 class="text-base font-bold mb-1">Browser CORS Protection</h4>
          <p class="text-xs text-base-content/60 max-w-md mb-4">This stream server blocks direct browser playback. Open it in VLC, TiviMate, or any IPTV player.</p>
          <div class="flex items-center gap-2">
            <button onclick="openInVlc()" class="btn btn-sm btn-warning gap-1.5">Open in VLC</button>
            <button onclick="copyCurrentStreamUrl()" class="btn btn-sm btn-outline gap-1.5">Copy Raw URL</button>
          </div>
        </div>
      </div>
      <div class="flex items-center justify-between gap-2 text-[11px] bg-base-100/70 p-2 rounded-lg">
        <span class="mono-box truncate" id="currentStreamUrlDisplay"></span>
        <button onclick="copyCurrentStreamUrl()" class="btn btn-xs btn-ghost shrink-0 gap-1"><span class="material-icons-round" style="font-size:14px;">content_copy</span>Copy</button>
      </div>
    </div>
  </dialog>

  <dialog id="iptvModal" class="modal backdrop-blur-sm">
    <div class="modal-box max-w-2xl bg-base-200 border border-white/15 p-5 space-y-3">
      <div class="flex items-center justify-between pb-2 border-b border-white/10">
        <div class="flex items-center gap-2">
          <span class="material-icons-round text-primary">settings_input_antenna</span>
          <h3 class="text-base font-bold">IPTV &amp; M3U Setup Guide</h3>
        </div>
        <form method="dialog"><button class="btn btn-xs btn-circle btn-ghost"><span class="material-icons-round" style="font-size:16px;">close</span></button></form>
      </div>
      <div class="p-3 rounded-xl bg-base-100/70 border border-white/10">
        <div class="text-xs font-bold text-primary mb-1">Complete Events M3U Playlist</div>
        <div class="flex items-center gap-2 mt-1">
          <input type="text" readonly value="${API_BASE || "https://sktech-worker.colfrazier1973.workers.dev/"}events?format=m3u" class="input input-xs w-full font-mono bg-base-300/60 border-white/10" id="m3uFullInput" />
          <button onclick="copyElText('m3uFullInput')" class="btn btn-xs btn-primary shrink-0">Copy</button>
        </div>
      </div>
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs text-base-content/70">
        <div class="p-3 rounded-xl bg-base-100/60 border border-white/10"><b class="text-base-content">VLC Media Player</b><p class="mt-0.5">Press Ctrl+N, paste the M3U URL, and press Play.</p></div>
        <div class="p-3 rounded-xl bg-base-100/60 border border-white/10"><b class="text-base-content">TiviMate / OTT Navigator</b><p class="mt-0.5">Add Playlist \u2192 M3U Playlist \u2192 Paste URL \u2192 Auto-refresh.</p></div>
        <div class="p-3 rounded-xl bg-base-100/60 border border-white/10"><b class="text-base-content">Apple TV / Infuse</b><p class="mt-0.5">Use GSE Smart IPTV, IPTVX, or Infuse to load the M3U URL.</p></div>
        <div class="p-3 rounded-xl bg-base-100/60 border border-white/10"><b class="text-base-content">Kodi Media Center</b><p class="mt-0.5">Enable PVR IPTV Simple Client \u2192 Configure M3U URL.</p></div>
      </div>
    </div>
  </dialog>

  <dialog id="kidsModal" class="modal backdrop-blur-sm">
    <div class="modal-box max-w-xl bg-base-200 border border-white/15 p-5 space-y-3">
      <div class="flex items-center justify-between pb-2 border-b border-white/10">
        <div class="flex items-center gap-2">
          <span class="material-icons-round text-primary">child_care</span>
          <h3 class="text-base font-bold">Kids TV Channels</h3>
        </div>
        <form method="dialog"><button class="btn btn-xs btn-circle btn-ghost"><span class="material-icons-round" style="font-size:16px;">close</span></button></form>
      </div>
      <p class="text-xs text-base-content/50">Live kids channels decrypted from upstream provider.</p>
      <div class="flex items-center gap-2">
        <a href="/kids?format=m3u" target="_blank" rel="noopener" class="btn btn-xs btn-primary gap-1">Open M3U Playlist</a>
        <a href="/kids" target="_blank" rel="noopener" class="btn btn-xs btn-ghost gap-1">JSON API</a>
      </div>
      <div id="kids-channels" class="space-y-2 max-h-[50vh] overflow-y-auto">
        <div class="text-xs text-base-content/50">Click to fetch channels</div>
      </div>
    </div>
  </dialog>

  <dialog id="apiModal" class="modal backdrop-blur-sm">
    <div class="modal-box max-w-3xl bg-base-200 border border-white/15 p-5 space-y-3">
      <div class="flex items-center justify-between pb-2 border-b border-white/10">
        <div class="flex items-center gap-2">
          <span class="material-icons-round text-primary">build</span>
          <h3 class="text-base font-bold">Developer REST API</h3>
        </div>
        <form method="dialog"><button class="btn btn-xs btn-circle btn-ghost"><span class="material-icons-round" style="font-size:16px;">close</span></button></form>
      </div>
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs">
        <a href="/events" target="_blank" class="p-3 rounded-xl bg-base-100/70 border border-white/10 hover:border-primary/40"><div class="font-mono text-primary font-bold">GET /events</div><div class="text-base-content/50 text-[11px] mt-0.5">Plain JSON list of live sports events</div></a>
        <a href="/events?format=m3u" target="_blank" class="p-3 rounded-xl bg-base-100/70 border border-white/10 hover:border-primary/40"><div class="font-mono text-primary font-bold">GET /events?format=m3u</div><div class="text-base-content/50 text-[11px] mt-0.5">All live events as M3U IPTV playlist</div></a>
        <a href="/events/with-streams" target="_blank" class="p-3 rounded-xl bg-base-100/70 border border-white/10 hover:border-primary/40"><div class="font-mono text-primary font-bold">GET /events/with-streams</div><div class="text-base-content/50 text-[11px] mt-0.5">Events enriched with resolved streams</div></a>
        <a href="/raw" target="_blank" class="p-3 rounded-xl bg-base-100/70 border border-white/10 hover:border-primary/40"><div class="font-mono text-primary font-bold">GET /raw</div><div class="text-base-content/50 text-[11px] mt-0.5">Raw mapped event dictionary</div></a>
        <a href="/kids" target="_blank" class="p-3 rounded-xl bg-base-100/70 border border-white/10 hover:border-primary/40"><div class="font-mono text-primary font-bold">GET /kids</div><div class="text-base-content/50 text-[11px] mt-0.5">Kids television channels and streams</div></a>
        <a href="/health" target="_blank" class="p-3 rounded-xl bg-base-100/70 border border-white/10 hover:border-primary/40"><div class="font-mono text-primary font-bold">GET /health</div><div class="text-base-content/50 text-[11px] mt-0.5">Health metrics, cache status &amp; uptime</div></a>
      </div>
    </div>
  </dialog>

  <button id="scroll-top" onclick="window.scrollTo({top:0,behavior:'smooth'})" class="btn btn-circle btn-primary btn-sm fixed bottom-5 right-5 z-40 shadow-lg hidden" title="Back to top">
    <span class="material-icons-round">arrow_upward</span>
  </button>

  <div id="toast" class="toast toast-end hidden z-50">
    <div class="alert alert-success py-2 px-4 text-sm shadow-lg">
      <span class="material-icons-round">check_circle</span>
      <span id="toast-msg">Copied!</span>
    </div>
  </div>

  <footer class="max-w-7xl mx-auto px-4 py-6 text-center text-xs text-base-content/40 border-t border-white/5 mt-6">
    Press <kbd class="kbd kbd-xs">/</kbd> to search \u2022 Times shown in IST (12-hour AM/PM) \u2022 SKTech Edge Service
  </footer>

  <script>
    var activeTab = "events";
    var activeCat = "";
    var activeStatus = "";
    var allExpanded = false;
    var providersLoaded = false;
    var allProviders = [];
    var pinnedEvents = [];
    var hlsInstance = null;
    var dashInstance = null;
    var currentStreamUrl = "";
    try { pinnedEvents = JSON.parse(localStorage.getItem("pinnedEvents") || "[]"); } catch (err) { pinnedEvents = []; }

    function byId(id) { return document.getElementById(id); }
    function escHtml(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]; }); }
    function normText(s) { return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); }
    function matchSearch(haystack, q) { var nq = normText(q).trim(); if (!nq) return true; var nh = normText(haystack); return nq.split(/\s+/).filter(Boolean).every(function (tok) { return nh.indexOf(tok) >= 0; }); }
    function showToast(msg) { var t = byId("toast"); var m = byId("toast-msg"); if (!t || !m) return; m.textContent = msg; t.classList.remove("hidden"); clearTimeout(window._toastTimer); window._toastTimer = setTimeout(function () { t.classList.add("hidden"); }, 1800); }
    function copyText(text, label) {
      if (!text) return;
      var done = function () { showToast("Copied: " + (label || "link")); };
      var fallback = function () {
        try {
          var ta = document.createElement("textarea");
          ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
          document.body.appendChild(ta); ta.select(); ta.setSelectionRange(0, text.length);
          var ok = document.execCommand("copy");
          document.body.removeChild(ta);
          if (ok) { done(); return true; }
        } catch (err) {}
        return false;
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done).catch(function () { if (!fallback()) { try { window.prompt("Copy this link:", text); } catch (err) { showToast("Copy failed - long-press to copy"); } } });
      } else if (!fallback()) { try { window.prompt("Copy this link:", text); } catch (err) { showToast("Copy failed - long-press to copy"); } }
    }
    function copyAttr(el) { if (el && el.getAttribute("data-copy")) copyText(el.getAttribute("data-copy"), "PIPE URL"); }
    function copyElText(id) { var el = byId(id); if (el) copyText(el.value || el.textContent, "M3U URL"); }

    function cards() { return Array.prototype.slice.call(document.querySelectorAll("#events-list .event-card")); }
    function cardKey(card) { return card.getAttribute("data-key") || ""; }
    function isPinned(card) { return pinnedEvents.indexOf(cardKey(card)) >= 0; }
    function markPinned(card, pinned) {
      if (!card) return;
      card.classList.toggle("border-warning/60", pinned);
      card.classList.toggle("ring-1", pinned);
      card.classList.toggle("ring-warning/25", pinned);
      var btn = card.querySelector("[data-pinkey], .pin-btn") || card.querySelector("button[title*='pin' i]");
      if (btn) { btn.classList.toggle("text-warning", pinned); btn.classList.toggle("text-base-content/40", !pinned); }
    }
    function applyPinnedOnLoad() {
      cards().forEach(function (c) { markPinned(c, isPinned(c)); });
    }
    function reorderPinned() {
      var list = byId("events-list");
      if (!list) return;
      var all = cards();
      all.forEach(function (c, i) { if (c.getAttribute("data-orig") === null) c.setAttribute("data-orig", String(i)); });
      var sorted = all.slice().sort(function (a, b) {
        var pa = isPinned(a) ? 0 : 1;
        var pb = isPinned(b) ? 0 : 1;
        if (pa !== pb) return pa - pb;
        return parseInt(a.getAttribute("data-orig") || "0", 10) - parseInt(b.getAttribute("data-orig") || "0", 10);
      });
      sorted.forEach(function (c) { list.appendChild(c); });
    }
    function togglePin(card) {
      if (!card) return;
      var key = cardKey(card);
      if (!key) return;
      var idx = pinnedEvents.indexOf(key);
      if (idx >= 0) pinnedEvents.splice(idx, 1); else pinnedEvents.unshift(key);
      try { localStorage.setItem("pinnedEvents", JSON.stringify(pinnedEvents)); } catch (err) {}
      markPinned(card, idx < 0);
      reorderPinned();
      renderStatusPills();
      applyFilters();
      showToast(idx >= 0 ? "Unpinned event" : "Pinned event");
    }


    var streamsDataCache = null;
    function getStreamsData() {
      if (streamsDataCache) return streamsDataCache;
      var el = byId("streams-data");
      try { streamsDataCache = el ? JSON.parse(el.textContent) : []; } catch (err) { streamsDataCache = []; }
      return streamsDataCache;
    }
    function pipeFor(s) {
      var raw = String((s && s.link) || "").trim();
      if (!raw) return "";
      var ck = String((s && s.api) || "").trim();
      if (raw.indexOf("?|") < 0 && ck.indexOf(":") >= 0) raw += "?|drmScheme=clearkey&drmLicense=" + ck;
      return raw;
    }
    function buildIntentUrl(url, pkg, title) {
      if (!url) return "#";
      var clean = String(url).indexOf("https://") === 0 ? String(url).slice(8) : String(url).indexOf("http://") === 0 ? String(url).slice(7) : String(url);
      var scheme = String(url).indexOf("https://") === 0 ? "https" : "http";
      var fb = ";S.browser_fallback_url=" + encodeURIComponent("https://play.google.com/store/apps/details?id=" + pkg + "&hl=en_IN");
      return "intent://" + clean + "#Intent;package=" + pkg + ";scheme=" + scheme + ";type=video/*;S.title=" + encodeURIComponent(title || "Live") + fb + ";end";
    }
    function streamRowHtml(s, title, idx) {
      var name = escHtml(s.name || ("Stream " + (idx + 1)));
      var link = String(s.link || "").trim();
      var type = link.indexOf(".mpd") >= 0 ? "mpd" : link.indexOf(".m3u8") >= 0 ? "m3u8" : link ? "other" : "embed";
      var label = type === "mpd" ? "DASH" : type === "m3u8" ? "HLS" : type === "embed" ? "EMBED" : "URL";
      var cls = type === "mpd" ? "badge-warning" : type === "m3u8" ? "badge-success" : "badge-info";
      var ck = String(s.api || "").trim();
      if (!link) {
        var tok = String(s.tokenApi || "");
        return '<div class="bg-base-100/80 rounded-xl p-3 border border-white/10 space-y-2"><div class="flex flex-wrap items-center justify-between gap-2"><span class="badge badge-outline badge-sm font-semibold">' + name + '</span><span class="badge ' + cls + ' badge-xs">' + label + '</span>' + (tok ? '<button onclick="event.stopPropagation(); copyAttr(this)" data-copy="' + escHtml(tok) + '" class="btn btn-xs btn-ghost gap-1"><span class="material-icons-round" style="font-size:14px;">content_copy</span>Copy Embed</button>' : "") + '</div><div class="text-[11px] text-base-content/50 italic">No direct stream URL in this entry.</div></div>';
      }
      var online = "https://browserplay-tgapp.pages.dev/?url=" + pipeFor(s);
      var pipeUrl = pipeFor(s);
      var nsIntent = buildIntentUrl(pipeUrl, "com.genuine.leone", title + " - " + (s.name || "Stream"));
      var playifyIntent = buildIntentUrl(pipeUrl, "com.appnix.playify", title + " - " + (s.name || "Stream"));
      var rawLink = String(s.link || "").trim();
      var mpdUrl = rawLink.split("?|")[0].split("|")[0];
      var drmKey = String(s.api || "").trim();
      if (!drmKey) { var dm = rawLink.match(/drmLicense=([^&\\s]+)/); if (dm) drmKey = dm[1]; }
      function box(label, val, color) {
        if (!val) return "";
        return '<div onclick="event.stopPropagation(); copyAttr(this)" data-copy="' + escHtml(val) + '" class="flex items-center justify-between gap-2 bg-base-200/80 p-2 rounded-lg cursor-pointer border border-transparent hover:border-primary/40" title="Click to copy ' + label + '"><div class="mono-box"><span class="' + color + ' font-semibold">' + label + ':</span> ' + escHtml(val) + '</div><button type="button" onclick="event.stopPropagation(); copyAttr(this)" data-copy="' + escHtml(val) + '" class="btn btn-ghost btn-xs shrink-0" title="Copy ' + label + '"><span class="material-icons-round" style="font-size:14px;">content_copy</span></button></div>';
      }
      var boxes = '<div class="text-[11px] space-y-1">'
        + box("PLAYER", online, "text-info")
        + box("MPD", mpdUrl, "text-primary")
        + box("DRM", drmKey, "text-warning")
        + box("PIPE", pipeFor(s), "text-success")
        + '</div>';
      return '<div class="bg-base-100/80 rounded-xl p-3 border border-white/10 space-y-2"><div class="flex flex-wrap items-center justify-between gap-2"><div class="flex flex-wrap items-center gap-1"><span class="badge badge-outline badge-sm font-semibold">' + name + '</span><span class="badge ' + cls + ' badge-xs">' + label + '</span>' + (ck ? '<span class="badge badge-warning badge-xs">ClearKey</span>' : "") + '</div><div class="flex flex-wrap items-center gap-1.5 ml-auto"><button onclick="event.stopPropagation(); openPip(this)" data-online="' + escHtml(online) + '" class="btn btn-xs btn-secondary gap-1 pip-btn" type="button"><span class="material-icons-round" style="font-size:14px;">picture_in_picture_alt</span>PiP</button><a href="' + escHtml(nsIntent) + '" class="btn btn-xs btn-info gap-1"><span class="material-icons-round" style="font-size:14px;">play_arrow</span>NS Player</a><a href="' + escHtml(playifyIntent) + '" class="btn btn-xs btn-primary gap-1"><span class="material-icons-round" style="font-size:14px;">bolt</span>Playify</a></div></div>' + boxes + '</div>';
    }
    function loadCardStreams(card) {
      if (!card) return;
      var box = card.querySelector(".links-box");
      if (!box || box.getAttribute("data-loaded") === "1") return;
      var data = getStreamsData()[Number(box.getAttribute("data-idx"))];
      box.setAttribute("data-loaded", "1");
      if (!data || !data.streams || !data.streams.length) { box.innerHTML = '<div class="text-xs text-base-content/50 italic">No streams found.</div>'; return; }
      box.innerHTML = data.streams.map(function (s, i) { return streamRowHtml(s, data.title, i); }).join("");
    }
    function wireLazyStreams() {
      var list = byId("events-list");
      if (!list || list.getAttribute("data-wired") === "1") return;
      list.setAttribute("data-wired", "1");
      list.addEventListener("change", function (e) {
        var cb = e.target;
        if (cb && cb.checked) loadCardStreams(cb.closest(".event-card"));
      });
    }

    function renderStatusPills() {
      var list = cards();
      var counts = { "LIVE NOW": 0, "TODAY": 0, "UPCOMING": 0, "EXPIRED": 0 };
      var pinnedCount = 0;
      list.forEach(function (c) { var s = c.getAttribute("data-status") || ""; counts[s] = (counts[s] || 0) + 1; if (isPinned(c)) pinnedCount++; });
      var items = [
        { k: "", label: "All (" + list.length + ")", cls: "btn-ghost bg-base-200/70 border border-white/10" },
        { k: "PINNED", label: "Pinned (" + pinnedCount + ")", cls: "btn-warning btn-outline" },
        { k: "LIVE NOW", label: "Live Now (" + counts["LIVE NOW"] + ")", cls: "btn-error btn-outline", dot: true },
        { k: "TODAY", label: "Today (" + counts["TODAY"] + ")", cls: "btn-warning btn-outline" },
        { k: "UPCOMING", label: "Upcoming (" + counts["UPCOMING"] + ")", cls: "btn-info btn-outline" },
        { k: "EXPIRED", label: "Expired (" + counts["EXPIRED"] + ")", cls: "btn-neutral btn-outline" }
      ];
      var html = "";
      items.forEach(function (it) {
        var active = activeStatus === it.k;
        html += '<button type="button" data-status="' + escHtml(it.k) + '" class="btn btn-xs rounded-full shrink-0 gap-1.5 ' + (active ? "btn-primary" : it.cls) + '">' + (it.dot ? '<span class="w-1.5 h-1.5 rounded-full bg-current animate-pulse"></span>' : "") + escHtml(it.label) + "</button>";
      });
      var bar = byId("status-pills"); if (bar) bar.innerHTML = html;
    }
    function selectStatus(st) { activeStatus = st; renderStatusPills(); applyFilters(); }

    function renderCatPills() {
      var counts = {};
      var list = cards();
      list.forEach(function (c) { var k = c.getAttribute("data-cat") || "Other"; counts[k] = (counts[k] || 0) + 1; });
      var base = ["Cricket", "Tennis", "Football", "Motorsports"];
      var names = [];
      base.concat(Object.keys(counts)).forEach(function (n) { if (names.indexOf(n) < 0) names.push(n); });
      var icons = { Football: "sports_soccer", Cricket: "sports_cricket", Basketball: "sports_basketball", Volleyball: "sports_volleyball", Boxing: "sports_mma", Tennis: "sports_tennis", Motorsport: "sports_motorsports", Motorsports: "sports_motorsports", Golf: "sports_golf", Rugby: "sports_rugby", Darts: "ads_click", Cycling: "directions_bike" };
      var html = '<button type="button" data-catbtn="" class="btn btn-xs rounded-full ' + (!activeCat ? "btn-primary" : "btn-ghost bg-base-200/70 border border-white/10") + ' gap-1 shrink-0"><span class="material-icons-round" style="font-size:14px;">apps</span>All</button>';
      names.forEach(function (n) {
        var active = activeCat === n;
        html += '<button type="button" data-catbtn="' + escHtml(n) + '" class="btn btn-xs rounded-full ' + (active ? "btn-primary" : "btn-ghost bg-base-200/70 border border-white/10") + ' gap-1 shrink-0"><span class="material-icons-round" style="font-size:14px;">' + (icons[n] || "live_tv") + "</span>" + escHtml(n) + " (" + (counts[n] || 0) + ")</button>";
      });
      var bar = byId("cat-pills"); if (bar) bar.innerHTML = html;
    }
    function selectCat(cat) { activeCat = cat; var sel = byId("cat-filter"); if (sel) sel.value = cat; renderCatPills(); applyFilters(); }

    function resetFilters() {
      activeCat = ""; activeStatus = "";
      var s = byId("search"); if (s) s.value = "";
      var sel = byId("cat-filter"); if (sel) sel.value = "";
      var clr = byId("clear-search"); if (clr) clr.classList.add("hidden");
      renderStatusPills(); renderCatPills(); applyFilters();
    }

    function applyFilters() {
      var q = (byId("search") && byId("search").value) || "";
      var cat = activeCat || (byId("cat-filter") && byId("cat-filter").value) || "";
      var list = cards();
      var shown = 0;
      list.forEach(function (card) {
        var status = card.getAttribute("data-status") || "";
        var cardCat = (card.getAttribute("data-cat") || "").toLowerCase();
        var ok = matchSearch(card.getAttribute("data-title") || card.textContent || "", q);
        if (ok && cat) ok = cardCat.indexOf(cat.toLowerCase().replace(/s$/, "")) >= 0;
        if (ok && activeStatus) ok = activeStatus === "PINNED" ? isPinned(card) : status === activeStatus;
        card.style.display = ok ? "" : "none";
        if (ok) shown++;
      });
      var count = byId("event-count"); if (count) count.textContent = shown + " matches";
      var empty = byId("empty-state"); if (empty) empty.classList.toggle("hidden", shown > 0 || !list.length);
    }

    function switchTab(tab) {
      activeTab = tab;
      var pills = byId("status-pills"), cats = byId("cat-pills"), ev = byId("events-list"), pv = byId("providers-list"), empty = byId("empty-state");
      if (pills) pills.classList.toggle("hidden", tab !== "events");
      if (cats) cats.classList.toggle("hidden", tab !== "events");
      if (ev) ev.classList.toggle("hidden", tab !== "events");
      if (pv) pv.classList.toggle("hidden", tab !== "providers");
      if (empty) empty.classList.toggle("hidden", tab !== "events");
      var te = byId("tab-events"), tp = byId("tab-providers");
      if (te) te.className = "btn btn-xs join-item " + (tab === "events" ? "btn-primary" : "btn-ghost");
      if (tp) tp.className = "btn btn-xs join-item " + (tab === "providers" ? "btn-primary" : "btn-ghost");
      var count = byId("event-count");
      if (tab === "providers") { if (!providersLoaded) loadProviders(); else { renderProviders(allProviders); applyProviderFilter(); } }
      else { if (count) count.textContent = cards().length + " matches"; applyFilters(); }
    }

    async function loadProviders() {
      var box = byId("providers-list");
      if (!box) return;
      box.innerHTML = '<div class="col-span-full flex justify-center py-16"><span class="loading loading-spinner loading-lg text-primary"></span></div>';
      try {
        var res = await fetch("/providers", { cache: "no-store" });
        var data = await res.json();
        if (data && data.error) throw new Error(data.error);
        allProviders = Array.isArray(data) ? data : [];
        providersLoaded = true;
        renderProviders(allProviders);
        applyProviderFilter();
      } catch (err) {
        box.innerHTML = '<div class="col-span-full alert alert-error justify-between"><span>Error: ' + escHtml(err.message) + '</span><button onclick="loadProviders()" class="btn btn-xs btn-neutral">Retry</button></div>';
      }
    }
    function providerData(p) { if (p && typeof p.cat === "string") { try { return JSON.parse(p.cat); } catch (err) { return p; } } return p || {}; }
    function renderProviders(list) {
      var box = byId("providers-list"); if (!box) return;
      if (!list.length) { box.innerHTML = '<div class="col-span-full alert alert-warning"><span>No providers found.</span></div>'; return; }
      box.innerHTML = list.map(function (raw) {
        var p = providerData(raw);
        var name = p.name || "Provider";
        var logo = p.logo || "";
        var type = p.type || "cat";
        var link = p.api || p.link || "";
        var online = link && link.indexOf("http") === 0 ? "https://browserplay-tgapp.pages.dev/?url=" + link : "";
        var nsIntent = buildIntentUrl(link, "com.genuine.leone", name);
        var playifyIntent = buildIntentUrl(link, "com.appnix.playify", name);
        return '<div class="provider-card bg-base-200/90 rounded-2xl border border-white/10 hover:border-primary/40 transition-all p-4 space-y-2.5 shadow-lg" data-name="' + escHtml(name) + '">' +
          '<div class="flex items-center justify-between gap-2">' +
            '<div class="flex items-center gap-2.5 min-w-0">' +
              (logo ? '<img loading="lazy" decoding="async" src="' + escHtml(logo) + '" class="w-8 h-8 rounded-lg object-contain bg-base-100 p-0.5 shrink-0" onerror="this.remove()" />' : '<span class="material-icons-round text-primary">tv</span>') +
              '<span class="font-semibold text-sm truncate">' + escHtml(name) + '</span>' +
            '</div>' +
            '<span class="badge badge-outline badge-xs shrink-0">' + escHtml(type) + '</span>' +
          '</div>' +
          (link ? '<div class="text-[11px] bg-base-100/70 p-2 rounded-lg mono-box truncate" title="' + escHtml(link) + '">' + escHtml(link) + '</div>' +
            '<div class="flex items-center gap-1.5 justify-end">' +
              (online ? '<button onclick="event.stopPropagation(); openPip(this)" data-online="' + escHtml(online) + '" class="btn btn-xs btn-secondary gap-1 pip-btn" type="button"><span class="material-icons-round" style="font-size:14px;">picture_in_picture_alt</span>PiP</button>' : "") +
              (link ? '<a href="' + escHtml(nsIntent) + '" class="btn btn-xs btn-info gap-1"><span class="material-icons-round" style="font-size:14px;">play_arrow</span>NS Player</a><a href="' + escHtml(playifyIntent) + '" class="btn btn-xs btn-primary gap-1"><span class="material-icons-round" style="font-size:14px;">bolt</span>Playify</a>' : "") +

            '</div>'
          : '<div class="text-[11px] text-base-content/50 italic">Category group (no direct URL)</div>') +
          '</div>';
      }).join("");
    }
    function applyProviderFilter() {
      var q = (byId("search") && byId("search").value) || "";
      var list = Array.prototype.slice.call(document.querySelectorAll("#providers-list .provider-card"));
      var shown = 0;
      list.forEach(function (card) { var ok = matchSearch(card.getAttribute("data-name") || "", q); card.style.display = ok ? "" : "none"; if (ok) shown++; });
      var count = byId("event-count"); if (count) count.textContent = shown + " providers";
    }

    function openPip(el) {
      if (!el || !el.getAttribute) return;
      var target = el.getAttribute("data-online") || el.getAttribute("data-copy") || "";
      if (!target) return;
      var frame = byId("pip-iframe");
      var nt = byId("pip-newtab");
      var modal = byId("pip-modal");
      if (frame) frame.src = target;
      if (nt) nt.href = target;
      if (!modal) return;
      try { if (!modal.open) modal.showModal(); } catch (err) { try { modal.setAttribute("open", ""); } catch (e2) {} }
    }
    function closePip() { var f = byId("pip-iframe"); if (f) f.src = "about:blank"; var m = byId("pip-modal"); if (m && m.open) m.close(); }
    var pipClose = byId("pip-close"); if (pipClose) pipClose.addEventListener("click", closePip);
    var pipModalEl = byId("pip-modal");
    if (pipModalEl && pipModalEl.addEventListener) pipModalEl.addEventListener("close", function () { var f = byId("pip-iframe"); if (f) f.src = "about:blank"; });

    function playStream(el) {
      if (!el) return;
      playDirectStream(el.getAttribute("data-url") || "", el.getAttribute("data-name") || "Stream", el.getAttribute("data-title") || "Live Event", el.getAttribute("data-type") || "m3u8", el.getAttribute("data-clearkey") || "");
    }

    function playDirectStream(url, name, eventTitle, type, clearkey) {
      if (!url) return;
      var cleanUrl = String(url).split("|")[0];
      currentStreamUrl = cleanUrl;
      byId("playerModalTitle").textContent = eventTitle || "Live Stream";
      byId("playerModalSubtitle").textContent = name + " (" + String(type || "").toUpperCase() + ")";
      byId("currentStreamUrlDisplay").textContent = cleanUrl;
      var video = byId("videoElement"), iframe = byId("iframeElement"), notice = byId("playerFallbackNotice");
      notice.classList.add("hidden"); iframe.classList.add("hidden"); video.classList.remove("hidden");
      if (hlsInstance) { hlsInstance.destroy(); hlsInstance = null; }
      if (dashInstance) { dashInstance.reset(); dashInstance = null; }
      var m = byId("playerModal"); if (m) m.showModal();
      if (type === "mpd" || cleanUrl.indexOf(".mpd") >= 0) {
        try {
          dashInstance = dashjs.MediaPlayer().create();
          dashInstance.initialize(video, cleanUrl, true);
          if (clearkey && clearkey.indexOf(":") >= 0) {
            var parts = clearkey.split(":");
            var protData = { "org.w3.clearkey": { "clearkeys": {} } };
            protData["org.w3.clearkey"].clearkeys[parts[0]] = parts[1];
            dashInstance.setProtectionData(protData);
          }
          dashInstance.on(dashjs.MediaPlayer.events.ERROR, function (e) { console.warn("DASH playback issue", e); notice.classList.remove("hidden"); });
        } catch (err) { console.warn("Dash.js error", err); notice.classList.remove("hidden"); }
      } else if (type === "m3u8" || cleanUrl.indexOf(".m3u8") >= 0) {
        if (window.Hls && Hls.isSupported()) {
          hlsInstance = new Hls({ enableWorker: true, lowLatencyMode: true });
          hlsInstance.loadSource(cleanUrl);
          hlsInstance.attachMedia(video);
          hlsInstance.on(Hls.Events.MANIFEST_PARSED, function () { video.play().catch(function () {}); });
          hlsInstance.on(Hls.Events.ERROR, function (event, data) { if (data.fatal) { console.warn("HLS fatal error", data); notice.classList.remove("hidden"); } });
        } else if (video.canPlayType("application/vnd.apple.mpegurl")) {
          video.src = cleanUrl; video.play().catch(function () {});
        } else { notice.classList.remove("hidden"); }
      } else {
        video.src = cleanUrl; video.play().catch(function () { notice.classList.remove("hidden"); });
      }
    }

    function togglePip() {
      var video = byId("videoElement"); if (!video) return;
      if (document.pictureInPictureElement) document.exitPictureInPicture();
      else if (video.requestPictureInPicture) video.requestPictureInPicture().catch(function () {});
    }
    function openInVlc() { if (currentStreamUrl) { window.location.href = "vlc://" + currentStreamUrl; showToast("Launching in VLC..."); } }
    function copyCurrentStreamUrl() { if (currentStreamUrl) copyText(currentStreamUrl, "stream URL"); }

    function openKidsModal() {
      var m = byId("kidsModal"); if (m) m.showModal();
      var list = byId("kids-channels");
      if (!list || list.getAttribute("data-loaded") === "1") return;
      fetch("/kids").then(function (r) { return r.json(); }).then(function (data) {
        var arr = Array.isArray(data) ? data : (data && data.channels) || [];
        list.innerHTML = "";
        if (!arr.length) { list.innerHTML = '<div class="text-xs text-base-content/50">No channels found.</div>'; return; }
        arr.forEach(function (ch) {
          var name = ch.name || "Kids Channel";
          var link = ch.link || ch.url || "";
          var row = document.createElement("div");
          row.className = "flex items-center justify-between p-2.5 rounded-xl bg-base-100/70 border border-white/10";
          var label = document.createElement("span");
          label.className = "font-semibold text-xs";
          label.textContent = name;
          var btn = document.createElement("button");
          btn.className = "btn btn-xs btn-primary gap-1";
          btn.textContent = "Play";
          btn.addEventListener("click", function () { playDirectStream(link, name, "Kids TV", link.indexOf(".mpd") >= 0 ? "mpd" : "m3u8", ch.api || ""); });
          row.appendChild(label); row.appendChild(btn); list.appendChild(row);
        });
        list.setAttribute("data-loaded", "1");
      }).catch(function () { list.innerHTML = '<div class="text-xs text-base-content/50">Failed to load channels.</div>'; });
    }
    function openIptvModal() { var m = byId("iptvModal"); if (m) m.showModal(); }
    function openApiModal() { var m = byId("apiModal"); if (m) m.showModal(); }

    document.addEventListener("click", function (e) {
      var stBtn = e.target.closest ? e.target.closest("[data-status]") : null;
      if (stBtn) { selectStatus(stBtn.getAttribute("data-status") || ""); return; }
      var catBtn = e.target.closest ? e.target.closest("[data-catbtn]") : null;
      if (catBtn) { selectCat(catBtn.getAttribute("data-catbtn") || ""); return; }
      var pip = e.target.closest ? e.target.closest(".pip-btn,[data-online]") : null;
      if (pip) { openPip(pip); return; }
      var cp = e.target.closest ? e.target.closest("[data-copy]") : null;
      if (cp && cp.getAttribute("data-copy")) copyText(cp.getAttribute("data-copy"), "link");
    });
    var searchEl = byId("search");
    var searchTimer = null;
    if (searchEl) searchEl.addEventListener("input", function () {
      var clr = byId("clear-search"); if (clr) clr.classList.toggle("hidden", !searchEl.value);
      clearTimeout(searchTimer);
      searchTimer = setTimeout(function () { if (activeTab === "providers") applyProviderFilter(); else applyFilters(); }, 120);
    });
    var catEl = byId("cat-filter");
    if (catEl) catEl.addEventListener("change", function (e) { activeCat = e.target.value; renderCatPills(); applyFilters(); });
    var clearBtn = byId("clear-search");
    if (clearBtn) clearBtn.addEventListener("click", function () { if (searchEl) searchEl.value = ""; clearBtn.classList.add("hidden"); if (activeTab === "providers") applyProviderFilter(); else applyFilters(); });
    var expandBtn = byId("expand-all");
    if (expandBtn) expandBtn.addEventListener("click", function () {
      allExpanded = !allExpanded;
      document.querySelectorAll("#events-list input[type=checkbox]").forEach(function (cb) { cb.checked = allExpanded; if (allExpanded) loadCardStreams(cb.closest(".event-card")); });
    });
    var refreshBtn = byId("refresh-btn");
    if (refreshBtn) refreshBtn.addEventListener("click", function () { window.location.reload(); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "/" && document.activeElement && document.activeElement.tagName !== "INPUT" && document.activeElement.tagName !== "TEXTAREA") { e.preventDefault(); if (searchEl) searchEl.focus(); }
      if (e.key === "Escape" && document.activeElement === searchEl) { if (searchEl) searchEl.value = ""; if (clearBtn) clearBtn.classList.add("hidden"); applyFilters(); }
    });
    window.addEventListener("scroll", function () { var b = byId("scroll-top"); if (b) b.classList.toggle("hidden", window.scrollY < 300); }, { passive: true });

    wireLazyStreams();
    applyPinnedOnLoad();
    reorderPinned();
    renderStatusPills();
    renderCatPills();
    applyFilters();
  <\/script>
</body>
</html>`;
}
__name(buildDashboardHtml, "buildDashboardHtml");
__name2(buildDashboardHtml, "buildDashboardHtml");

async function handleDashboard() {
  let events = [];
  let fetchError = null;
  try {
    events = await fetchEventsWithStreams();
  } catch (err) {
    fetchError = err.message;
  }
  return htmlResponse(buildDashboardHtml(events, fetchError));
}
__name(handleDashboard, "handleDashboard");
__name2(handleDashboard, "handleDashboard");
async function handleHealthRoute() {
  let eventsStatus = "ok";
  let eventsDetail = "";
  try {
    const raw = await fetchDecrypted("events.txt");
    const parsed = parseNestedJson(raw);
    const count3 = Array.isArray(parsed) ? parsed.length : 0;
    eventsDetail = `${count3} events loaded`;
  } catch (err) {
    eventsStatus = "error";
    eventsDetail = err.message;
  }
  return jsonResponse({
    status: eventsStatus === "ok" ? "healthy" : "degraded",
    version: "2.0.0",
    uptime: Math.floor(performance.now() / 1e3) + "s",
    cache: {
      entries: cacheStore.size,
      ttl_ms: CACHE_TTL_MS
    },
    endpoints: {
      dashboard: "/",
      events: "/events",
      raw: "/raw",
      kids: "/kids",
      health: "/health",
      providers: "/providers",
      channels: "/channels/:slug"
    },
    events: {
      status: eventsStatus,
      detail: eventsDetail
    }
  });
}
__name(handleHealthRoute, "handleHealthRoute");
__name2(handleHealthRoute, "handleHealthRoute");
var DEFAULT_KIDS_CHANNELS = [
  {
    name: "Cartoon Network HD",
    logo: "https://upload.wikimedia.org/wikipedia/commons/8/80/Cartoon_Network_2010_logo.svg",
    link: "https://daiconnect.com/live/hls/tvup/rk-cartoonclassics/578f4b7eb725168349ec0af81b21d388/index.m3u8",
    type: "HLS"
  },
  {
    name: "Pogo TV",
    logo: "https://upload.wikimedia.org/wikipedia/en/thumb/0/07/Pogo_TV_logo.svg/512px-Pogo_TV_logo.svg.png",
    link: "https://pub-ca49e522c3c5499996e6b20e5dce3edb.r2.dev/sktech/hls/master.m3u8",
    type: "HLS"
  },
  {
    name: "Disney Channel",
    logo: "https://upload.wikimedia.org/wikipedia/commons/3/3d/2022_Disney_Channel_logo.svg",
    link: "http://88.212.15.19/live/test_disney/playlist.m3u8",
    type: "HLS"
  },
  {
    name: "Disney Junior",
    logo: "https://upload.wikimedia.org/wikipedia/commons/4/4b/Disney_Junior_logo.svg",
    link: "http://88.212.15.19/live/disney_channel_hun/index.m3u8",
    type: "HLS"
  },
  {
    name: "Nickelodeon (Nick India)",
    logo: "https://upload.wikimedia.org/wikipedia/commons/7/7a/Nickelodeon_2023.svg",
    link: "https://pub-ca49e522c3c5499996e6b20e5dce3edb.r2.dev/sktech/hls/master.m3u8",
    type: "HLS"
  },
  {
    name: "Hungama TV",
    logo: "https://upload.wikimedia.org/wikipedia/en/thumb/1/12/Hungama_TV_logo.svg/512px-Hungama_TV_logo.svg.png",
    link: "https://pub-ca49e522c3c5499996e6b20e5dce3edb.r2.dev/sktech/hls/master.m3u8",
    type: "HLS"
  },
  {
    name: "Sonic Nickelodeon",
    logo: "https://upload.wikimedia.org/wikipedia/en/2/23/Sonic_Nickelodeon.png",
    link: "https://pub-ca49e522c3c5499996e6b20e5dce3edb.r2.dev/sktech/hls/master.m3u8",
    type: "HLS"
  },
  {
    name: "Discovery Kids",
    logo: "https://upload.wikimedia.org/wikipedia/commons/b/be/Discovery_Kids_2016_logo.svg",
    link: "https://pub-ca49e522c3c5499996e6b20e5dce3edb.r2.dev/sktech/hls/master.m3u8",
    type: "HLS"
  },
  {
    name: "Sony YAY!",
    logo: "https://upload.wikimedia.org/wikipedia/en/4/43/Sony_YAY%21_logo.png",
    link: "https://pub-ca49e522c3c5499996e6b20e5dce3edb.r2.dev/sktech/hls/master.m3u8",
    type: "HLS"
  },
  {
    name: "Kids Zone",
    logo: "https://iili.io/Bxcji2n.jpg",
    link: "https://pub-ca49e522c3c5499996e6b20e5dce3edb.r2.dev/sktech/hls/master.m3u8",
    type: "HLS"
  },
  {
    name: "Cartoon Classics",
    logo: "https://images-3.rakuten.tv/storage/global-live-channel/translation/artwork/3227c06e-333b-4b1b-b657-3e3ab99ebd06-width200-quality90.jpeg",
    link: "https://daiconnect.com/live/hls/tvup/rk-cartoonclassics/578f4b7eb725168349ec0af81b21d388/index.m3u8",
    type: "HLS"
  },
  {
    name: "Baby TV",
    logo: "https://upload.wikimedia.org/wikipedia/en/e/ec/BabyTV_logo.svg",
    link: "https://pub-ca49e522c3c5499996e6b20e5dce3edb.r2.dev/sktech/hls/master.m3u8",
    type: "HLS"
  },
  {
    name: "Toonami",
    logo: "https://upload.wikimedia.org/wikipedia/commons/0/0f/Toonami_2012.svg",
    link: "https://pub-ca49e522c3c5499996e6b20e5dce3edb.r2.dev/sktech/hls/master.m3u8",
    type: "HLS"
  },
  {
    name: "Boomerang",
    logo: "https://upload.wikimedia.org/wikipedia/commons/9/90/Boomerang_2014_logo.svg",
    link: "https://pub-ca49e522c3c5499996e6b20e5dce3edb.r2.dev/sktech/hls/master.m3u8",
    type: "HLS"
  },
  {
    name: "CBeebies",
    logo: "https://upload.wikimedia.org/wikipedia/commons/a/ab/CBeebies_2023_logo.svg",
    link: "https://pub-ca49e522c3c5499996e6b20e5dce3edb.r2.dev/sktech/hls/master.m3u8",
    type: "HLS"
  },
  {
    name: "Chutti TV (Tamil)",
    logo: "https://upload.wikimedia.org/wikipedia/en/6/69/Chutti_TV_Logo.png",
    link: "https://pub-ca49e522c3c5499996e6b20e5dce3edb.r2.dev/sktech/hls/master.m3u8",
    type: "HLS"
  },
  {
    name: "Kushi TV (Telugu)",
    logo: "https://upload.wikimedia.org/wikipedia/en/1/15/Kushi_TV_Logo.png",
    link: "https://pub-ca49e522c3c5499996e6b20e5dce3edb.r2.dev/sktech/hls/master.m3u8",
    type: "HLS"
  },
  {
    name: "Kochu TV (Malayalam)",
    logo: "https://upload.wikimedia.org/wikipedia/en/2/29/Kochu_TV_Logo.png",
    link: "https://pub-ca49e522c3c5499996e6b20e5dce3edb.r2.dev/sktech/hls/master.m3u8",
    type: "HLS"
  }
];
async function handleKidsRoute(format) {
  let channels = [];
  try {
    const rawKids = await fetchDecrypted(KIDS_TV_SLUG);
    const parsed = parseNestedJson(rawKids);
    if (Array.isArray(parsed) && parsed.length > 0 && typeof parsed[0] === "object") {
      channels = parsed;
    }
  } catch (err) {
  }
  const directM3U = [];
  const slugStreams = [];
  for (const ch of channels) {
    if (typeof ch !== "object" || !ch) continue;
    const name = ch.name || ch.title || "Kids Channel";
    const logo = ch.logo || ch.image || "";
    const api = ch.api || ch.catLink || "";
    const links = ch.links || "";
    const linkNames = ch.link_names || [];
    if (api.startsWith("http") && api.includes(".m3u")) {
      directM3U.push({ name, url: api, logo });
    } else if (api && !api.startsWith("http")) {
      slugStreams.push({ name, slug: api, logo, linkNames });
    } else if (links) {
      slugStreams.push({ name, slug: links, logo, linkNames });
    }
  }
  DEFAULT_KIDS_CHANNELS.forEach((k) => {
    directM3U.push({
      name: k.name,
      url: k.link,
      logo: k.logo,
      type: k.type
    });
  });
  const enrichedSlugs = await Promise.all(
    slugStreams.map(async (ch) => {
      try {
        const raw = await fetchDecrypted(ch.slug);
        const parsedStreams = JSON.parse(raw);
        const streams = Array.isArray(parsedStreams) ? parsedStreams : [];
        return {
          name: ch.name,
          slug: ch.slug,
          logo: ch.logo || "",
          link_names: ch.linkNames || [],
          streams: streams.map((s) => ({
            name: s.name || "",
            link: s.link || "",
            scheme: s.scheme ?? 0,
            api: s.api || "",
            tokenApi: tryParseJson(s.tokenApi)
          })),
          links: streams.map((s) => s.link).filter(Boolean),
          m3u8_count: streams.filter((s) => s.link && s.link.includes(".m3u8")).length,
          mpd_count: streams.filter((s) => s.link && s.link.includes(".mpd")).length
        };
      } catch {
        return {
          name: ch.name,
          slug: ch.slug,
          logo: ch.logo || "",
          link_names: ch.linkNames || [],
          streams: [],
          links: [],
          error: "Decryption failed"
        };
      }
    })
  );
  if (format === "m3u") {
    const m3uLines = [];
    for (const ch of directM3U) {
      const cleanUrl = (ch.url || "").split("|")[0];
      m3uLines.push(`#EXTINF:-1 tvg-logo="${ch.logo || ""}" group-title="Kids TV",${ch.name}
${cleanUrl}`);
    }
    for (const ch of enrichedSlugs) {
      if (ch.error || !ch.streams) continue;
      for (const st of ch.streams) {
        if (st.link) {
          const cleanUrl = st.link.split("|")[0];
          m3uLines.push(`#EXTINF:-1 tvg-logo="${ch.logo || ""}" group-title="Kids TV",${ch.name} - ${st.name}
${cleanUrl}`);
        }
      }
    }
    return m3uResponse("#EXTM3U\n" + m3uLines.join("\n") + "\n");
  }
  const unifiedChannels = [
    ...directM3U.map((ch) => ({
      name: ch.name,
      logo: ch.logo || "",
      link: ch.url,
      type: ch.type || "m3u"
    })),
    ...enrichedSlugs.flatMap(
      (ch) => (ch.streams || []).map((s) => ({
        name: `${ch.name} ${s.name ? `- ${s.name}` : ""}`.trim(),
        logo: ch.logo || "",
        link: s.link,
        type: s.link?.includes(".mpd") ? "mpd" : "m3u8"
      }))
    )
  ];
  return jsonResponse({
    category: {
      name: "Kids TV",
      slug: KIDS_TV_SLUG,
      endpoints: {
        json: "/kids",
        m3u: "/kids?format=m3u",
        raw_channels: `/channels/${KIDS_TV_SLUG}`
      }
    },
    summary: {
      total_channels: unifiedChannels.length,
      direct_m3u_count: directM3U.length,
      decryptable_slugs: enrichedSlugs.length,
      total_streams: unifiedChannels.length
    },
    channels_list: unifiedChannels,
    channels: {
      direct_m3u: directM3U.map((s) => ({
        name: s.name,
        url: s.url,
        logo: s.logo || "",
        type: s.type || "m3u"
      })),
      decryptable: enrichedSlugs
    }
  });
}
__name(handleKidsRoute, "handleKidsRoute");
__name2(handleKidsRoute, "handleKidsRoute");
__name2(handleKidsRoute, "handleKidsRoute");
async function handleChannelsRoute(slug, format) {
  if (!slug) {
    return jsonResponse({ error: "No slug provided" }, 400);
  }
  if (slug.includes("..") || slug.includes("//")) {
    return jsonResponse({ error: "Invalid slug" }, 400);
  }
  let streams = [];
  let title2 = null;
  let decryptError = null;
  const candidateSlugs = [slug];
  if (!slug.startsWith("channels/")) candidateSlugs.push(`channels/${slug}`);
  if (slug.startsWith("channels/")) candidateSlugs.push(slug.replace(/^channels\//, ""));
  for (const s of candidateSlugs) {
    try {
      const raw = await fetchDecrypted(s);
      if (raw) {
        const parsed = parseNestedJson(raw);
        if (Array.isArray(parsed) && parsed.length > 0) {
          streams = parsed;
          break;
        }
      }
    } catch (e) {
      if (!decryptError) decryptError = e.message;
    }
  }
  try {
    const eventsRaw = await fetchDecrypted("events.txt").catch(() => null);
    if (eventsRaw) {
      const parsedEvents = parseNestedJson(eventsRaw);
      const events = Array.isArray(parsedEvents) ? parsedEvents : [];
      const match = events.find((e) => e.links === slug || e.links === `channels/${slug}`);
      if (match) {
        title2 = match.teamAName || match.eventName || null;
      }
    }
  } catch {
  }
  const resolvedStreams = await Promise.all(
    streams.map(async (s) => {
      let subLink = s.link || s.url || "";
      let subApi = s.api || "";
      let subScheme = s.scheme ?? 0;
      let subTokenApi = s.tokenApi || "";
      if (!subLink && typeof s.links === "string" && s.links.endsWith(".txt")) {
        try {
          const subRaw = await fetchDecrypted(s.links);
          if (subRaw) {
            const subParsed = parseNestedJson(subRaw);
            if (Array.isArray(subParsed) && subParsed.length > 0) {
              const firstSub = subParsed[0];
              if (firstSub) {
                subLink = firstSub.link || firstSub.url || firstSub.api || "";
                if (firstSub.api) subApi = firstSub.api;
                if (firstSub.scheme !== void 0) subScheme = firstSub.scheme;
                if (firstSub.tokenApi) subTokenApi = firstSub.tokenApi;
                if (firstSub.name && !s.name) s.name = firstSub.name;
              }
            }
          }
        } catch {
        }
      }
      return {
        ...s,
        link: subLink,
        api: subApi || s.api || "",
        scheme: subScheme,
        tokenApi: subTokenApi || s.tokenApi || ""
      };
    })
  );
  const cleanStreams = resolvedStreams.map((s, idx) => {
    let rawLink = s.link || s.links || s.url || s.api || "";
    if (Array.isArray(rawLink)) rawLink = rawLink[0] || "";
    const isDirect = typeof rawLink === "string" && (rawLink.startsWith("http://") || rawLink.startsWith("https://"));
    const directUrl = isDirect ? rawLink : rawLink ? `${API_BASE}${rawLink}` : "";
    const cleanUrl = isDirect ? rawLink.split("|")[0] : directUrl;
    return {
      name: s.name || s.title || s.link_names && s.link_names[0] || `Channel Feed ${idx + 1}`,
      link: isDirect ? rawLink : s.link || directUrl,
      url: cleanUrl || directUrl || rawLink,
      slug: s.links || s.slug || "",
      logo: s.logo || s.image || "",
      type: rawLink.includes(".m3u8") ? "m3u8" : rawLink.includes(".mpd") ? "mpd" : isDirect ? "direct" : s.tokenApi ? "embed" : "stream",
      scheme: s.scheme ?? 0,
      api: s.api || "",
      tokenApi: tryParseJson(s.tokenApi),
      link_names: s.link_names || []
    };
  });
  if (format === "m3u") {
    const lines = cleanStreams.filter((s) => s.url || s.link).map((s) => buildM3uEntry(s.name, s.url || s.link, s.api));
    return m3uResponse("#EXTM3U\n" + lines.join("\n") + "\n");
  }
  if (cleanStreams.length === 0 && decryptError) {
    return jsonResponse({
      slug,
      streams: [],
      error: "Decryption failed for this slug",
      debug: decryptError,
      note: "This may use a different encryption scheme or expired data"
    });
  }
  if (title2) {
    return jsonResponse({
      [title2]: {
        slug,
        streams: cleanStreams
      }
    });
  }
  return jsonResponse({
    slug,
    streams: cleanStreams
  });
}
__name(handleChannelsRoute, "handleChannelsRoute");
__name2(handleChannelsRoute, "handleChannelsRoute");
async function handleEventsRoute() {
  const raw = parseNestedJson(await fetchDecrypted("events.txt"));
  const events = Array.isArray(raw) ? raw : [];
  const enriched = await Promise.all(
    events.map(async (ev) => {
      if (ev.streams && Array.isArray(ev.streams) && ev.streams.length > 0) return ev;
      if (!ev.links || typeof ev.links !== "string") return ev;
      try {
        const rawStreams = await fetchDecrypted(ev.links);
        const parsed = JSON.parse(rawStreams);
        const streams = Array.isArray(parsed) ? parsed : [];
        return {
          ...ev,
          streams: streams.map((s) => ({
            name: s.name || "",
            link: s.link || "",
            scheme: s.scheme ?? 0,
            api: s.api || "",
            tokenApi: tryParseJson(s.tokenApi)
          })),
          links: streams.map((s) => s.link).filter(Boolean),
          m3u8_count: streams.filter((s) => s.link && s.link.includes(".m3u8")).length,
          mpd_count: streams.filter((s) => s.link && s.link.includes(".mpd")).length
        };
      } catch {
        return { ...ev, streams: [], links: [], error: "Decryption failed" };
      }
    })
  );
  return jsonResponse(enriched);
}
__name(handleEventsRoute, "handleEventsRoute");
__name2(handleEventsRoute, "handleEventsRoute");
async function handleEventsWithStreamsRoute() {
  return jsonResponse(await fetchEventsWithStreams());
}
__name(handleEventsWithStreamsRoute, "handleEventsWithStreamsRoute");
__name2(handleEventsWithStreamsRoute, "handleEventsWithStreamsRoute");
async function handleEventsM3URoute() {
  const events = await fetchEventsWithStreams();
  const m3uLines = [];
  for (const ev of events) {
    if (ev.visible === false) continue;
    if (!ev._streams || !ev._streams.streams) continue;
    const title2 = ev.teamAName || ev.eventName || "Event";
    const cat = ev.category || "General";
    const streams = ev._streams.streams;
    for (const st of streams) {
      if (!st.link) continue;
      const label = `${title2} - ${st.name || "Stream"}`;
      m3uLines.push(buildM3uEntry(label, st.link, st.api, cat));
    }
  }
  return m3uResponse("#EXTM3U\n" + m3uLines.join("\n") + "\n");
}
__name(handleEventsM3URoute, "handleEventsM3URoute");
__name2(handleEventsM3URoute, "handleEventsM3URoute");
async function handleProvidersRoute() {
  const data = parseNestedJson(await fetchDecrypted("categories.txt"));
  return jsonResponse(data);
}
__name(handleProvidersRoute, "handleProvidersRoute");
__name2(handleProvidersRoute, "handleProvidersRoute");
async function handleRawRoute() {
  const events = await fetchEventsWithStreams();
  const result = {};
  for (const ev of events) {
    if (ev.visible === false) continue;
    if (!ev.links) continue;
    const slugStr = typeof ev.links === "string" ? ev.links : "";
    const title2 = ev.teamAName || ev.eventName || (slugStr ? slugStr.split("/").pop() : "Event");
    const streams = ev._streams?.streams || [];
    result[title2] = {
      slug: ev.links,
      streams: streams.map((s) => ({
        name: s.name || "",
        link: s.link || "",
        scheme: s.scheme ?? 0,
        api: s.api || "",
        tokenApi: tryParseJson(s.tokenApi)
      }))
    };
  }
  return jsonResponse(result);
}
__name(handleRawRoute, "handleRawRoute");
__name2(handleRawRoute, "handleRawRoute");
async function handleRawPathRoute(filePath) {
  if (filePath.includes("..")) {
    return jsonResponse({ error: "Invalid path" }, 400);
  }
  const data = parseNestedJson(await fetchDecrypted(filePath));
  return jsonResponse(data);
}
__name(handleRawPathRoute, "handleRawPathRoute");
__name2(handleRawPathRoute, "handleRawPathRoute");
async function handleRequest(request, env2) {
  if (env2 && env2.API_BASE) API_BASE = env2.API_BASE;
  const { pathname, searchParams } = new URL(request.url);
  const format = searchParams.get("format") || "json";
  if (request.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: CORS });
  }
  try {
    if (pathname === "/kids") return handleKidsRoute(format);
    if (pathname === "/health" || pathname === "/health/") return handleHealthRoute();
    if (pathname.startsWith("/channels/")) return handleChannelsRoute(pathname.slice("/channels/".length), format);
    if (pathname === "/events" && format === "m3u") return handleEventsM3URoute();
    if (pathname === "/events") return handleEventsRoute();
    if (pathname === "/events/with-streams") return handleEventsWithStreamsRoute();
    if (pathname === "/providers") return handleProvidersRoute();
    if (pathname === "/raw" || pathname === "/raw/") return handleRawRoute();
    if (pathname.startsWith("/raw/")) return handleRawPathRoute(pathname.slice(5));
    if (env2 && env2.ASSETS) {
      const assetResp = await env2.ASSETS.fetch(request);
      if (assetResp.status !== 404) {
        return assetResp;
      }
    }
    return handleDashboard();
  } catch (err) {
    return jsonResponse({ error: err.message }, 500);
  }
}
__name(handleRequest, "handleRequest");
__name2(handleRequest, "handleRequest");
var workers_default = {
  async fetch(request, env2, executionContext) {
    return handleRequest(request, env2);
  }
};
export {
  workers_default as default
};
//# sourceMappingURL=index.js.map
