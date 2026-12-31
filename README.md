# jarvis-chromium-core

The browser cores of Jarvis Browser: **Chromium for Windows x64, built from Google's source tarball with the Fury
fingerprint patch series**, on GitHub-hosted runners, in the open. One core a Chrome major, so that a profile whose
User-Agent says Chrome 157 runs Chromium 157.

| Core | Chromium | Fury series | ungoogled-chromium-windows | Own patches |
|---|---|---|---|---|
| 159 | `159.0.8154.113` | `748657e`, 52 patches | `159.0.8154.112-1.1` | 0001 0002 0003 0004 |
| 158 | `158.0.8127.89` | `4971227`, 52 patches | `158.0.8127.88-1.1` | 0001 0002 0003 0004 |
| 157 | `157.0.8103.81` | `7d31ae5`, 48 patches + 3 from 158's | `157.0.8103.78-1.1` | 0001 0002 0004 |
| 156 | `156.0.8078.82` | `3d73f83` (155's), 37 patches + 6 from 158's, one hunk ported | `156.0.8078.79-1.1` | 0001 0002 0004 |
| 155 | `155.0.8059.86` | `3d73f83`, 37 patches + 6 from 158's | `155.0.8059.84-1.1` | 0001 0002 0004 |
| 154 | `154.0.8037.97` | ported from 155's, 41 patches | `154.0.8037.97-1.1` | 0001 0002 0004 |
| 153 | `153.0.8010.55` | `a98ff87`, 28 patches + 4 from 158's, 0030, 0031 and 0033 from 155's | `153.0.8010.52-1.1` | 0001 0002 0004 |
| 152 | `152.0.7977.82` | ported from 153's, 29 patches | `152.0.7977.82-1.1` | 0001 0002 0004 |
| 151 | `151.0.7922.173` | ported from 153's, 29 patches | `151.0.7922.173-1.1` | 0001 0002 0004 |
| 150 | `150.0.7871.186` | ported from 153's, 29 patches | `150.0.7871.186-1.1` | 0001 0002 0004 |
| 149 | `149.0.7827.200` | ported from 153's, 29 patches | `149.0.7827.200-1.1` | 0001 0002 0004 |
| 148 | `148.0.7778.215` | ported from 153's, 29 patches | `148.0.7778.215-1.1` | 0001 0002 0004 |
| 147 | `147.0.7727.137` | ported from 153's, 29 patches | `147.0.7727.137-1.1` | 0001 0002 0004 |
| 146 | `146.0.7680.177` | ported from 153's, 29 patches | `146.0.7680.177-1.1` | 0001 0002 0004 |
| 145 | `145.0.7632.159` | ported from 153's, 29 patches | `145.0.7632.159-1.1` | 0001 0002 0004 |
| 144 | `144.0.7559.132` | ported from 153's, 29 patches | `144.0.7559.132-1.1` | 0001 0002 0004 |
| 143 | `143.0.7499.192` | ported from 153's, 29 patches | `143.0.7499.192-1.1` | 0001 0002 0004 |
| 142 | `142.0.7444.175` | ported from 153's, 29 patches | `142.0.7444.175-1.2` | 0001 0002 0004 |
| 141 | `141.0.7390.122` | ported from 153's, 29 patches | `141.0.7390.122-1.1` | 0001 0002 0004 |

Each core is a directory, `versions/<major>/`:

    chromium_version.txt   the Chromium version (Google's lite tarball, sha256 checked against Google's .hashes)
    revision.txt           our revision of that version; the release is <chromium_version>-<revision>
    downloads.ini          the toolchain of that version (ungoogled-chromium-windows, unmodified)
    flags.windows.gn       the GN arguments
    patches/series         the order: fury/ (fingerprint, BSD-3-Clause), ungoogled-chromium/windows/ (build only), jarvis/
    SOURCES.md             where every part was taken from, and what was ported or taken from a later series

[Fury](https://github.com/furyteamtop/fury-antidetect-browser)'s `core/patches` and
[ungoogled-chromium-windows](https://github.com/ungoogled-software/ungoogled-chromium-windows)'s toolchain list, CI scheme
and build-only patches are BSD-3-Clause. Nothing else is changed: no ungoogled-chromium patch set, no domain substitution,
no binary pruning. Flags that change what pages can observe are left at Chromium's defaults, so a core differs from Chrome
only where the fingerprint series makes it differ.

An older core has an older series: Fury wrote less by then. `versions/<major>/SOURCES.md` says what each has; the table
of what an older core lacks is in "Older cores" below.

## Own patches (`patches/jarvis/`)

Every one is off until the fingerprint config asks for it, and says in its header what it does and what it does not.

| Patch | Config key | What |
|---|---|---|
| 0001-win-fp-crt-fd | (`--fury-fp-fd`) | The config is read from an inherited C-runtime descriptor on Windows. |
| 0002-host-resolver-rules-from-config | `network.hostResolverRules` | Chromium's host mapping rules (the syntax of `--host-resolver-rules`) from the config, so the command line carries no flag and no "unsupported flag" bar appears. The switch still works. |
| 0003-webgl-image-noise | `noise.webglSeed`, `noise.webglLevel` | One noise for every way a WebGL or WebGPU canvas is read back. 158 and 159 only. |
| 0004-window-app-id | `window.appId` | The profile's own AppUserModelID: every open profile is its own taskbar button. |

A package says what it can do: `jarvis-core.json` beside `chrome.exe` (and as a release asset) lists the keys above under
`capabilities`, taken from the `# Capability:` line of each patch in that core's series.

### What the WebGL noise does and does not

Fury spoofs the GPU's names, limits and extension lists, and noises a WebGL picture two different ways (edge coverage for
`readPixels`, the 2D canvas's rule for `toDataURL`). With `noise.webglSeed` one rule decides `readPixels` (into an array or a
pixel pack buffer), `toDataURL`, `toBlob`, `convertToBlob` and a copy drawn into a 2D canvas: partly covered pixels move
their coverage by one step, and (`noise.webglLevel` 1, the default) opaque pixels that are a blend across a contrast edge
move one colour channel by one. Flat areas and transparent pixels never move; the same picture is the same after a
restart and another seed gives another. `noise.webglLevel` 2 also moves the steps of smooth ramps; it is off by default
because it has not been measured against the checkers. `0` is edge coverage only.

It does not make one GPU's picture into another's. Shaded interiors are exact below level 2, so a page that compares
them against a table of known cards can still tell the family of the real one; no noise can make the pixels of the card a
profile names. Not covered at all: readbacks in other formats than RGBA/UNSIGNED_BYTE (float buffers), a pixel pack buffer
read in pieces, WebGPU's own buffer readbacks, a WebGL canvas turned into an ImageBitmap or a video stream first, the
outermost ring of a partial read, and timing.

## Build

`.github/workflows/build.yml` builds one core: on a tag `<chromium_version>-<revision>` (the core is found by the tag,
which must be what `versions/<major>/` says), or by hand with the input `major`. Each of up to 16 stages builds for
3.5 hours and hands the tree to the next as an artifact; the last one publishes
`jarvis-chromium-core_<chromium_version>-<revision>_windows_x64.zip` with its `.sha256` and its `.json` manifest.
Before the first stage the series is applied to the files it touches, fetched at the version's tag
(`tools/check_series.py`): a patch that does not apply fails in a minute, not in the third hour. `verify.yml` then
runs `verify/verify.mjs` against the package on a clean runner and releases it only if every claim holds.

    python core_version.py                 # the cores and their tags
    python tools/check_series.py 159       # does the series apply? (no build)
    git tag 159.0.8154.113-1 && git push origin 159.0.8154.113-1

Locally on Windows (Visual Studio 2022 with C++, Windows SDK 10.0.28000, Python 3.12, 7-Zip, about 150 GB free):

    pip install httplib2==0.22.0 clang==21.1.7
    python build.py 159

`build/src` holds one version at a time; `build.py` refuses to build another over it.

## Adding a core

    python tools/add_version.py 160.0.8195.45 --fury <commit> --ugcw <tag> [--jarvis-from 159]
    python tools/check_series.py 160

`add_version.py` lays out `versions/<major>/` from the three upstream parts and copies the own patches from the nearest
core; `check_series.py` says which hunks need porting. After `tools/port_series.py`, `python tools/check_places.py <major> <from>` says whether
every added line stands in the function it stands in at the source: `patch` lands in the wrong one without a word. A rebuild of an existing core raises `revision.txt`.

## Older cores

What a core lacks against 159's series (Fury's patch numbers). "Older" means the patch is there in the form Fury had
then.

| Core | Not there | Older |
|---|---|---|
| 158 | nothing | nothing of substance (0010, 0030, 0131 differ by a few lines: 159's compile fixes) |
| 157 | 0907 (default extensions); jarvis 0003 | 0030 canvas noise (no noise masks, no noise for a GPU canvas copied to 2D), 0010, 0012, 0020, 0040 audio, 0071, 0131 |
| 156, 155 | 0042 network voices, 0063/0064/0065 CDM, 0071 WebRTC synthetic candidates, 0123 built-in AI, 0136 mobile APIs, 0305 background window, 0905 badge, 0907; jarvis 0003 | 0030, 0031 WebGL parameters, 0032, 0040, 0041 voices, 0010, 0012, 0020, 0130, 0131, 0135, 0302, 0904 |
| 154 | as 155, and 0302, 0303 (Fury's launch restrictions, not used) | as 155 |
| 153 | all of the above and 0051/0052 font filters, 0130-0136 phone personas, 0904 taskbar name | 0050 fonts, 0001, 0020, 0040, 0041, 0081 |
| 152 to 141 | as 153, and 0302, 0303 (not used); 0083 is not needed there (ICU writes that date) | as 153: its series, ported |

## Status

- The builds are **not code-signed**. Windows Smart App Control and SmartScreen treat them as unknown software.
- Every series is checked against Google's sources at the version's tag before a build; the own patches' call sites
  have not been compiled anywhere but in CI.

## The setup agent's net

Beside the cores this repository publishes one more optional download of Jarvis Browser: a small net (MAI-UI-2B, Apache-2.0) and the
engine it runs on (llama.cpp, MIT). `net/release.json` pins where the files come from and what they must be; a push of it runs
`.github/workflows/net.yml`, which takes them from their authors, makes the model smaller with llama.cpp's own `llama-quantize` and
publishes the release `net-*` only if every file is byte for byte the one that was tried. `net/NOTICE.md` says what is in it.

## Licenses

Chromium is BSD-3-Clause (its own `LICENSE`). The Fury patch series is BSD-3-Clause
(`versions/<major>/patches/fury/LICENSE`, `NOTICE.fury`). The files taken from ungoogled-chromium and
ungoogled-chromium-windows are BSD-3-Clause (`ungoogled-chromium/LICENSE`, `LICENSE.ungoogled-chromium-windows`) and
keep their headers. The net's files are Apache-2.0 and MIT (`net/`). Everything else here is BSD-3-Clause (`LICENSE`). See `NOTICE`.

"Chrome", "Chromium" and "Widevine" are trademarks of Google LLC. This project is not affiliated with Google, with the
Fury project or with ungoogled-chromium.
