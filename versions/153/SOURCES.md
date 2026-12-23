# Core 153

| Part | Taken from |
|---|---|
| Chromium | `153.0.8010.55`, Google's lite tarball |
| `patches/fury/` | furyteamtop/fury-antidetect-browser `core/patches` at `a98ff87` (its series for 153.0.8010.37), 28 patches |
| `patches/ungoogled-chromium/windows/`, `downloads.ini` | ungoogled-software/ungoogled-chromium-windows `153.0.8010.52-1.1` (for 153.0.8010.52), 20 build-only patches, unmodified |
| `patches/ungoogled-chromium/core/` | ungoogled-software/ungoogled-chromium `153.0.8010.52`, 1 build-only patch(es), unmodified |
| `flags.windows.gn` | that tag's `flags.windows.gn` plus the build-only flags of ungoogled-chromium `flags.gn` |
| `patches/jarvis/` | this repository |

## Taken from a later Fury series

Unmodified from Fury `4971227` (its series for 158.0.8127.89), because they stand on nothing but the config and apply
here with no failed hunk and no identifier that this version lacks (`tools/check_series.py`):

- `patches/fury/0083-last-modified-timezone.patch`
- `patches/fury/0122-network-information.patch`
- `patches/fury/0906-translate-without-api-key.patch`
- `patches/fury/0908-extensions-except-keeps-the-rest.patch`

