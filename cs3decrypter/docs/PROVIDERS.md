# Provider notes

Each section lists what the provider encrypts, how it is decrypted, and the
constants recovered from the plugin DEX.

## PlayZTV

- Endpoints: `/categories.txt`, `/events.txt`, channel playlists.
- Container: base64 -> JSON list with a `cat` / `event` string field.
- Schemes tried in order: native, primary, fallback AES-CBC; category XOR.
- Keys: `cz14RStkN01PVE5w` / `WTlEvckd2UR41sdk` (native),
  `b/1jml5nk4x5k7pN` / `14nMk8mN5Kl5KL7l` (primary),
  `m5Kl5nk4xK1kN7pN` / `k5K4nM8mKlNL7l15` (fallback).
- Category XOR key: `7hshXvxE74K7mP2xQ9vL` + suffix `K7mP2xQ9vL`.
- Base URL: Firebase project `516859456626`.

## SKTech

- Endpoints: `/categories.txt`, `/events.txt`.
- Schemes: V25 (two derived secrets), V23, legacy hex key, fallback B/C.
- Keys: `V9LQR42pNKc7smaX`, `d2WT1lR4ckEvUsdk`, `I=4dkwPiOuROD+pD`,
  `ST00ZGt3UGlPdVJP`, `l2l5kB7xC5qP1rK1`, `p1K5nP7uB8hH1l19`.
- Base URL: Firebase project `330162934410`; live `https://knskap.pages.dev`.

## JioTV Plus

- Endpoint: `https://sxcce.dpdns.org/jtv.m3u`.
- Format: segmented base64; IV in `[10:34]`, key in `[-54:-10]`.
- Returns input unchanged when it already starts with `#EXTM3U`.

## LivXow

- Endpoints: `/categories.txt`, `/events.txt`.
- Scheme: shuffled alphabet substitution then AES-CBC/PKCS7.
- Key / IV: `M8mkKlNL75K4nl15` / `kN7m5Kl1pN5nk4xK`.

## Cricify

- Endpoints: `/cats.txt`, `/categories/live-events.txt`.
- Scheme: whitespace-stripped base64 then AES-CBC/PKCS7.
- Two key/IV pairs:
  `3hHzxYAgSGI8/ham` / `UqCvkvjecEIz842V`,
  `MqeYGCT4AYKoHKrT` / `oHKrTQuPx8zl8oJ+`.
- Base URL: Firebase project `963020218535`.

## PlayFy

- Endpoint: `/cc.json` returning `{"data": "<base64>"}`.
- Scheme: FNV-1a derived key/IV from `lora` + `sig`, AES-CBC (padding optional).
- Default seeds:
  lora `zH7hY9@lO=8uXk#f%mI/VvJd2G10Z5eU+L6Pi&aEbwA4scBCStQ3KyWqRjDgnoMRP`,
  sig `Mc1pOdG+rjLRsO8tlGCxcBFqGIU`.
- Fallback key / IV: `ouAzyvGQqd5yAi5G` / `QC4a1NX)XXEHq1bf`.
- Firebase project `239487160038` supplies `baseUrl` and `lora`.

## MegaPlay (AniKoto / AnimeSuge)

- Scheme: zero-padded seeded AES-CBC.
- Key seed `i?LMTAx0Q6,:}50U`, IV seed `W0;27ToaUpl_P%'c`.

## CastleTV

- Scheme: AES-CBC whose key is derived from the base64 API key + `T!BgJB`;
  IV equals the derived key.
- Requires the API key at runtime (`--api-key` or `--key`), or a
  DEX-discovered base64 candidate: batch probing and `--cs3` candidate
  mode automatically try every plausible base64 literal from the plugin's
  DEX (`castle_api_key_candidates`).

## Sportzx

- Endpoints: `/cats.json` (V3) and `/events.json` (currently V4).
- Implemented: V3 SXR sponge, V2 HMAC, primary magic, two fallbacks.
- `cats.json` verifies live. `events.json` now uses a version byte `0x04`
  format that the shipped plugin itself does not implement.
- Base URL: Firebase project `234785582029` (`api_url`).
