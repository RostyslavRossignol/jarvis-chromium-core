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

From core 155 (Fury `3d73f83`), laid by `tools/port_series.py 153 153 --take 155:0030,0031 --save`: 153's own canvas noise moved
opaque pixels anywhere, which a WebGL scene without noise contradicts (verify said so) and a checker called masking.

- `patches/fury/0030-canvas-noise.patch`
- `patches/fury/0031-webgl-params.patch`
- `patches/fury/0033-client-rects.patch` (`--take 155:0033`), and for it `components/fury/fury_noise.{h,cc}` inside `0001` are 155's: an edge
  moves by whole layout units, where 153's own noise made numbers no Chrome reports, and a Range is moved as the element is
