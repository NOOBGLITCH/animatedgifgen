# cs3decrypter

Standalone Python tools for CloudStream `.cs3` plugins and the encrypted
CNCVerse payloads used by PlayZTV, SKTech, JioTV Plus, LivXow, Cricify,
PlayFy, MegaPlay, CastleTV and Sportzx.

A `.cs3` file is a ZIP archive (`manifest.json`, `classes.dex`, `res/`). It is
**not** encrypted itself. The provider payloads it downloads
(`categories.txt`, `events.txt`, channel lists, playlists) are.

```
cs3decrypter/
├── decryptor.py        universal standalone decrypter (starts here)
├── cs3decrypter.py     advanced .cs3 inspector / extractor / decrypt CLI
├── docs/
│   └── PROVIDERS.md    per-provider schemes, endpoints and keys
├── tests/              offline pytest suite (no network)
├── examples/           captured payload examples
├── output/             generated files (gitignored)
├── requirements.txt
└── pyproject.toml
```

## Install

Pure Python. One required pip package: `cryptography`.

```bash
cd cs3decrypter
pip install -r requirements.txt      # or: pip install cryptography
```

Optional extras:

```bash
pip install requests    # nicer HTTP (stdlib fallback works without it)
pip install rich        # reserved for prettier terminal output
pip install pytest      # run the offline tests
```

No Java or jadx is needed for decryption. Java + jadx are only used by the
optional `cs3decrypter.py extract --decompile` command.

## Quick start

```bash
cd cs3decrypter

# default PlayZTV report: base URL, UA, keys, categories, live events
python3 decryptor.py

# other built-in providers
python3 decryptor.py --provider sktech
python3 decryptor.py --provider jiotvplus
python3 decryptor.py --provider livxow
python3 decryptor.py --provider cricify
python3 decryptor.py --provider playfy
python3 decryptor.py --provider sportzx

# print everything / one category playlist
python3 decryptor.py --limit 0
python3 decryptor.py --category 12
```

Output is written to `output/` (override with `--out DIR`).

## Universal single-payload mode

```bash
# auto-detect the scheme
python3 decryptor.py --file payload.txt
python3 decryptor.py --url https://example.com/events.txt

# force a scheme
python3 decryptor.py --file payload.txt --scheme sktech
python3 decryptor.py --url https://sxcce.dpdns.org/jtv.m3u --scheme jiotvplus
python3 decryptor.py --file payload.txt --scheme playfy --lora '...' --sig '...'

# generic AES / XOR
python3 decryptor.py --file payload.txt --scheme aes --key 0123456789abcdef --iv fedcba9876543210
python3 decryptor.py --file payload.txt --scheme xor --xor-key Nx123OTT0923J129

# special schemes
python3 decryptor.py --file payload.txt --scheme castle --api-key BASE64KEY
python3 decryptor.py --file payload.txt --scheme megaplay --key-seed 'i?LMTAx0Q6,:}50U'

# save the plaintext
python3 decryptor.py --file payload.txt --save out.json
```

`--key` / `--iv` accept plain text or hex (`0x...` or 32+ hex characters).
Keys are auto-detected when exactly 16 / 24 / 32 bytes.

## Fetch and decrypt every `.cs3` in a repo

This is the advanced batch mode. It reads a CloudStream `plugins.json`,
downloads every `.cs3`, inspects each plugin, and decrypts whatever payloads it
exposes. Known CNCVerse providers use their dedicated schemes; unknown plugins
are probed with key candidates recovered from their own DEX.

```bash
# default: all 47 plugins from the CNCVerse repository
python3 decryptor.py --fetch-all

# limit for a quick test
python3 decryptor.py --fetch-all --max-plugins 5

# use another CloudStream repo
python3 decryptor.py --fetch-all \
    --repo https://example.com/plugins.json \
    --cs3-dir output/cs3

# decrypt every .cs3 already on disk (no downloads)
python3 decryptor.py --scan /path/to/plugins --decrypt

# fast parallel run (8 workers, input order preserved) + filters
python3 decryptor.py --fetch-all --jobs 8 --only playztv,sktech,cricify
python3 decryptor.py --fetch-all --jobs 8 --skip megaplay,castle --quiet
python3 decryptor.py --fetch-all --refresh          # ignore cached .cs3
python3 decryptor.py --fetch-all --no-probe         # skip DEX probing
python3 decryptor.py --fetch-all --probe-limit 12   # probe more DEX endpoints

# preview a repo without downloading anything
python3 decryptor.py --list-repo
python3 decryptor.py --list-repo --json --only playztv,sktech

# re-run instantly from earlier decrypted output + merged playlist
python3 decryptor.py --fetch-all --reuse --m3u-out output/all_channels.m3u

# CI-friendly: fail if any plugin fails
python3 decryptor.py --fetch-all --strict
```

Batch flags: `--jobs N`, `--only a,b`, `--skip a,b`, `--refresh`,
`--no-probe`, `--probe-limit N`, `--quiet`, `--reuse`, `--strict`,
`--m3u-out FILE`, `--no-verify-hash`. Downloads verify `fileSize`
and `sha256-` `fileHash` when the repo provides them. Known providers try
every discovered base URL (Firebase → known bases, cached per run) and
keep partial results; unknown plugins probe DEX base URLs × endpoint
paths, then absolute `.txt/.json/.m3u` URLs in parallel, rejecting HTML
error pages. HTTP reuses connections per thread, only retries 429/5xx
and network errors (with backoff), and never retries 404s.

Exit codes: `0` at least one plugin decrypted, `1` none decrypted (or
any failure with `--strict`), `2` no plugins matched.

`--reuse` skips provider/DEX network fetches when a previous run left a
valid `data.json`/`payloads.json`, which makes repeat runs near-instant.

Reports (`cs3_report.json`) include `generatedAt`, `durationSeconds`,
per-plugin `seconds`, and batch `totals` (categories/events/channels/
payload URLs).

Output layout:

```
output/
├── cs3/                       downloaded .cs3 files
├── cs3_decrypted/
│   └── PlayZTVProvider/
│       ├── inspect.json       manifest, URLs, UA, keys
│       ├── data.json          decrypted categories/events
│       ├── categories.txt
│       └── events.txt
├── cs3_report.json            machine-readable summary (+ totals, timing)
├── cs3_report.md              human-readable summary
└── all_channels.m3u           only with --m3u-out (merged, de-duplicated)
```

Live results from the default repo:

| Plugin | Categories | Events | Channels |
| --- | ---: | ---: | ---: |
| PlayZTVProvider | 167 | 166 | - |
| SKTechProvider | 104 | 86 | - |
| JioTVPlusProvider | - | - | 1848 |
| LivXowProvider | 58 | 102 | - |
| PlayFyProvider | 41 | - | - |
| SportzxProvider | 79 | - | - |
| CricifyProvider | 68 | 63 | - |

## `.cs3` inspection and key discovery

```bash
# list every supported scheme and all recovered keys
python3 decryptor.py --provider list

# inspect one plugin: manifest, SHA-256, provider guess, base URLs,
# endpoint paths, probe URLs, user agents, crypto strings, key candidates
# (all classes*.dex files are merged)
python3 decryptor.py --cs3 PlayZTVProvider.cs3
python3 decryptor.py --cs3 PlayZTVProvider.cs3 --json

# inspect every .cs3 under a directory
python3 decryptor.py --scan /path/to/plugins

# decrypt an unknown payload using key candidates found in a plugin DEX
# (tries CBC/ECB/CTR/CFB/OFB + repeating XOR, base64 or hex payloads;
#  CastleTV API keys are also auto-discovered from DEX literals)
python3 decryptor.py --file payload.txt --cs3 UnknownProvider.cs3
```

## Advanced CLI

`cs3decrypter.py` is the heavier toolbox. Decryption commands only need
`cryptography`; `extract --decompile` needs Java 17 + jadx.

```bash
python3 cs3decrypter.py info PlayZTVProvider.cs3
python3 cs3decrypter.py extract PlayZTVProvider.cs3 -o Plugin --decompile
python3 cs3decrypter.py keys PlayZTVProvider.cs3
python3 cs3decrypter.py decrypt -f events.enc -o events.json --pretty
python3 cs3decrypter.py fetch https://playztv.space/events.txt -o events.json --pretty
python3 cs3decrypter.py fetch 'https://m3u-tvb2.pages.dev/boomtbb.txt' \
    --xor-key Nx123OTT0923J129 -o boom.m3u
python3 cs3decrypter.py categories
python3 cs3decrypter.py category --index 12 -o movie.m3u
python3 cs3decrypter.py selftest
python3 cs3decrypter.py doctor
```

## Supported schemes

| Scheme | Provider | Algorithm |
| --- | --- | --- |
| `playztv` | PlayZTV | native / primary / fallback AES-CBC + category XOR |
| `sktech` | SKTech | V25 / V23 / legacy / fallback AES |
| `jiotvplus` | JioTV Plus | segmented base64 with embedded key/IV |
| `livxow` | LivXow | alphabet substitution + AES-CBC |
| `cricify` | Cricify | two AES-CBC key/IV pairs |
| `playfy` | PlayFy | FNV-1a key/IV derivation + AES-CBC |
| `megaplay` | AniKoto / AnimeSuge | seeded AES-CBC |
| `castle` | CastleTV | API-key-derived AES-CBC |
| `sportzx` | Sportzx | SXR3 sponge / V2 HMAC / primary / fallbacks |
| `aes` | generic | AES-CBC with `--key` and optional `--iv` |
| `xor` | generic | repeating XOR with `--xor-key` |
| `auto` | any | try every scheme and validate the result |

Per-provider endpoints, constants and notes live in
[`docs/PROVIDERS.md`](docs/PROVIDERS.md).

## Verified live results

| Provider | Result |
| --- | --- |
| PlayZTV | 167 categories, 167 events |
| SKTech | 104 categories, 88 events |
| JioTV Plus | 1848 channels in 14 groups |
| LivXow | 58 categories, events |
| Cricify | 68 categories, live events |
| PlayFy | 41 categories |
| Sportzx | 79 categories (`events.json` currently V4, see docs) |

## Tests

Offline, no network:

```bash
pip install pytest
python3 -m pytest -q
```

## Requirements

| Requirement | Needed for | Install |
| --- | --- | --- |
| Python 3.9+ | everything | Termux: `pkg install python` · Windows/macOS: python.org · Linux: `sudo apt install python3` |
| `cryptography` (pip) | all decryption | `pip install -r requirements.txt` |
| `requests` (pip, optional) | nicer HTTP | `pip install requests` |
| Java 17+ | only `extract --decompile` | Termux: `pkg install openjdk-17` · Linux: `sudo apt install openjdk-17-jdk` |
| jadx | only `extract --decompile` | auto-downloaded, or <https://github.com/skylot/jadx/releases> |

Termux note: if `pip install cryptography` tries to compile and fails, use
`pkg install python-cryptography` or `pkg install rust clang` first.

## Notes

- Firebase remote config resolves the current API domain when it changes;
  known domains are tried if Firebase is unreachable.
- Responses are cached by providers, so output can change between runs.
- Only use this on content you are allowed to access.
