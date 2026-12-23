# Core 155

| Part | Taken from |
|---|---|
| Chromium | `155.0.8059.86`, Google's lite tarball |
| `patches/fury/` | furyteamtop/fury-antidetect-browser `core/patches` at `3d73f83` (its series for 155.0.8059.39), 37 patches |
| `patches/ungoogled-chromium/windows/`, `downloads.ini` | ungoogled-software/ungoogled-chromium-windows `155.0.8059.84-1.1` (for 155.0.8059.84), 21 build-only patches, unmodified |
| `flags.windows.gn` | that tag's `flags.windows.gn` plus the build-only flags of ungoogled-chromium `flags.gn` |
| `patches/jarvis/` | this repository |

## Taken from a later Fury series

Unmodified from Fury `4971227` (its series for 158.0.8127.89), because they stand on nothing but the config and apply
here with no failed hunk and no identifier that this version lacks (`tools/check_series.py`):

- `patches/fury/0051-font-platform-filter.patch`
- `patches/fury/0052-font-access-filter.patch`
- `patches/fury/0083-last-modified-timezone.patch`
- `patches/fury/0122-network-information.patch`
- `patches/fury/0906-translate-without-api-key.patch`
- `patches/fury/0908-extensions-except-keeps-the-rest.patch`

