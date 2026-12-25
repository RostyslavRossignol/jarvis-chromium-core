#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Copyright (c) 2026 The Jarvis Browser Authors.
# Use of this source code is governed by a BSD-style license that can be
# found in the LICENSE file.
"""
Lays out versions/<major>/ for a Chromium version from its three upstream parts. Adding a core is this, then
tools/check_series.py, then a build:

    python tools/add_version.py 159.0.8154.113 --fury 748657e --ugcw 159.0.8154.112-1.1 [--jarvis-from 158]

  --fury   the commit of furyteamtop/fury-antidetect-browser whose core/patches (BSD-3) are taken, unmodified
  --ugcw   the tag of ungoogled-software/ungoogled-chromium-windows whose downloads.ini (the toolchain), flags and
           build-only Windows patches are taken, unmodified
  --jarvis-from  the existing core whose patches/jarvis/ are copied (default: the nearest existing major); they are
           then checked, and ported by hand where check_series.py says so

Both repositories are cloned into build/upstream/ (or fetched, if already there). An existing versions/<major>/ keeps
its revision.txt and its patches/jarvis/; everything else in it is written again.
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_UPSTREAM = _ROOT / 'build' / 'upstream'
_FURY = 'https://github.com/furyteamtop/fury-antidetect-browser'
_UGCW = 'https://github.com/ungoogled-software/ungoogled-chromium-windows'
_UGC = 'https://github.com/ungoogled-software/ungoogled-chromium'

# ungoogled-chromium-windows patches that change what the browser does rather than how the tree builds: left out, the
# core should differ from Chrome only where the fingerprint series makes it differ.
_UGCW_LEFT_OUT = (
    'windows-disable-encryption.patch',
    'windows-disable-machine-id.patch',
    'windows-fix-building-without-safebrowsing.patch',
    'windows-compile-mini-installer.patch',
    'windows-disable-download-warning-prompt.patch',
)
# Needed to build where the tree has no crubit (before 157): without it gn does not resolve athm_ffi_bindings. From 157 on
# the bindings are built, and the feature stays as Chrome has it.
_UGCW_LEFT_OUT_FROM = {'windows-disable-private-verification-tokens.patch': 157}
# Build-only patches of ungoogled-chromium itself, each taken for the majors below the one named. DevTools before 155 is
# bundled by rollup, whose native module for Windows Google's tarball does not carry: this one runs the WebAssembly
# build of rollup that the tarball has in third_party/node.
_UGC_TAKEN_BEFORE = {'core/ungoogled-chromium/build-with-wasm-rollup.patch': 155}
# The build-only flags of ungoogled-chromium's flags.gn, added to ungoogled-chromium-windows's flags.windows.gn -- each
# only while ungoogled-chromium itself still sets it at that version (gn refuses an arg the tree no longer declares).
# Its flags that change what pages see (enable_reporting=false, enable_mdns=false, safe_browsing_mode=0, ...) are not
# taken.
_UGC_BUILD_FLAGS = (
    ('clang_use_chrome_plugins=false', 'after:is_clang=true'),
    ('enable_widevine=true', None),
    ('disable_fieldtrial_testing_config=true', None),
    ('exclude_unwind_tables=true', None),
    ('treat_warnings_as_errors=false', None),
    ('use_official_google_api_keys=false', None),
    ('google_api_key=""', None),
    ('google_default_client_id=""', None),
    ('google_default_client_secret=""', None),
    ('use_unofficial_version_number=false', None),
    ('enable_hangout_services_extension=false', None),
    ('enable_remoting=false', None),
)


def _git(repo, *args, text=True):
    result = subprocess.run(['git', '-C', str(repo), *args], stdout=subprocess.PIPE, check=True)
    return result.stdout.decode('utf-8') if text else result.stdout


def _clone(url, name):
    repo = _UPSTREAM / name
    if repo.exists():
        subprocess.run(['git', '-C', str(repo), 'fetch', '-q', '--tags', 'origin'], check=True)
    else:
        _UPSTREAM.mkdir(parents=True, exist_ok=True)
        subprocess.run(['git', 'clone', '-q', '--no-checkout', url, str(repo)], check=True)
    return repo


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode('utf-8'))


def _series_names(text):
    names = []
    for line in text.splitlines():
        line = line.split('#')[0].strip().rstrip('!').strip()
        if line:
            names.append(line)
    return names


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('version', help='the exact Chromium version, e.g. 159.0.8154.113')
    parser.add_argument('--fury', required=True)
    parser.add_argument('--ugcw', required=True)
    parser.add_argument('--jarvis-from')
    parser.add_argument('--fury-repo', help='an existing clone to read instead of build/upstream/fury')
    parser.add_argument('--ugcw-repo')
    parser.add_argument('--ugc-repo')
    args = parser.parse_args()

    major = args.version.split('.')[0]
    target = _ROOT / 'versions' / major
    fury = Path(args.fury_repo) if args.fury_repo else _clone(_FURY, 'fury')
    ugcw = Path(args.ugcw_repo) if args.ugcw_repo else _clone(_UGCW, 'ungoogled-chromium-windows')
    ugc = Path(args.ugc_repo) if args.ugc_repo else _clone(_UGC, 'ungoogled-chromium')

    fury_commit = _git(fury, 'rev-parse', '--short=7', args.fury + '^{commit}').strip()
    fury_version = _git(fury, 'show', fury_commit + ':core/CHROMIUM_VERSION').strip()
    ugc_commit = _git(ugcw, 'ls-tree', args.ugcw, 'ungoogled-chromium').split()[2]
    ugc_version = _git(ugc, 'show', ugc_commit + ':chromium_version.txt').strip()
    for name, version in (('Fury ' + fury_commit, fury_version), ('ungoogled-chromium-windows ' + args.ugcw, ugc_version)):
        if version.split('.')[0] != major:
            print('warning: {} is for Chromium {}, not {}'.format(name, version, major), file=sys.stderr)

    jarvis_keep = None
    patches = target / 'patches'
    if (patches / 'jarvis').is_dir():
        jarvis_keep = {path.name: path.read_bytes() for path in (patches / 'jarvis').iterdir()}
    elif args.jarvis_from or any((_ROOT / 'versions').iterdir()):
        others = [p.name for p in (_ROOT / 'versions').iterdir() if (p / 'patches' / 'jarvis').is_dir()]
        source = args.jarvis_from or min(others, key=lambda name: (abs(int(name) - int(major)), -int(name)))
        jarvis_keep = {path.name: path.read_bytes()
                       for path in (_ROOT / 'versions' / source / 'patches' / 'jarvis').iterdir()}
    jarvis_order = None
    if (patches / 'series').exists():
        jarvis_order = [n for n in _series_names((patches / 'series').read_text(encoding='utf-8')) if n.startswith('jarvis/')]
    for stale in ('fury', 'ungoogled-chromium', 'jarvis'):
        shutil.rmtree(patches / stale, ignore_errors=True)

    _write(target / 'chromium_version.txt', args.version + '\n')
    if not (target / 'revision.txt').exists():
        _write(target / 'revision.txt', '1\n')

    # 1. Fury: the patches its own series names, in its order, byte for byte.
    fury_series = _series_names(_git(fury, 'show', fury_commit + ':core/patches/series'))
    for name in fury_series:
        _write(patches / 'fury' / name, _git(fury, 'show', '{}:core/patches/{}'.format(fury_commit, name), text=False))
    _write(patches / 'fury' / 'LICENSE', _git(fury, 'show', fury_commit + ':core/patches/LICENSE', text=False))
    _write(patches / 'fury' / 'NOTICE.fury', _git(fury, 'show', fury_commit + ':NOTICE', text=False))

    # 2. ungoogled-chromium-windows: the toolchain, and its build-only patches in its order.
    _write(target / 'downloads.ini', _git(ugcw, 'show', args.ugcw + ':downloads.ini', text=False))
    ugcw_series = _series_names(_git(ugcw, 'show', args.ugcw + ':patches/series'))
    left_out = set(_UGCW_LEFT_OUT) | {name for name, since in _UGCW_LEFT_OUT_FROM.items() if int(major) >= since}
    ugcw_taken = [name for name in ugcw_series if name.rsplit('/', 1)[-1] not in left_out]
    ugcw_left = [name.rsplit('/', 1)[-1] for name in ugcw_series if name.rsplit('/', 1)[-1] in left_out]
    for name in ugcw_taken:
        _write(patches / name, _git(ugcw, 'show', '{}:patches/{}'.format(args.ugcw, name), text=False))

    # and ungoogled-chromium's own, where the version needs them.
    ugc_taken = []
    for path, before in _UGC_TAKEN_BEFORE.items():
        there = subprocess.run(['git', '-C', str(ugc), 'cat-file', '-e', '{}:patches/{}'.format(ugc_commit, path)],
                               stderr=subprocess.DEVNULL, check=False).returncode == 0
        if int(major) < before and there:
            name = 'ungoogled-chromium/core/' + path.rsplit('/', 1)[-1]
            _write(patches / name, _git(ugc, 'show', '{}:patches/{}'.format(ugc_commit, path), text=False))
            ugc_taken.append(name)

    # 3. Flags.
    flags = _git(ugcw, 'show', args.ugcw + ':flags.windows.gn').splitlines()
    ugc_flags = set(_git(ugc, 'show', ugc_commit + ':flags.gn').split())
    dropped = []
    for flag, where in _UGC_BUILD_FLAGS:
        if flag not in ugc_flags:
            dropped.append(flag)
        elif where and where.split(':', 1)[1] in flags:
            flags.insert(flags.index(where.split(':', 1)[1]) + 2, flag)
        else:
            flags.append(flag)
    header = [
        '# gn args for the Windows x64 core: ungoogled-chromium-windows {} flags.windows.gn plus the build-only flags of'.format(major),
        '# ungoogled-chromium flags.gn (no Google API keys, no chrome clang plugins, warnings not fatal). Flags of ungoogled that',
        '# change what pages see (enable_reporting=false, enable_mdns=false, safe_browsing_mode=0, ...) are left out: the core',
        '# should differ from Chrome only where the Fury series makes it differ.',
    ]
    _write(target / 'flags.windows.gn', '\n'.join(header + flags) + '\n')

    # 4. Jarvis's own, and the series.
    jarvis_names = []
    for name, data in sorted((jarvis_keep or {}).items()):
        _write(patches / 'jarvis' / name, data)
        jarvis_names.append('jarvis/' + name)
    if jarvis_order and sorted(jarvis_order) == sorted(jarvis_names):
        jarvis_names = jarvis_order
    series = [
        '# Applied in this order by build.py (ungoogled-chromium\'s utils/patches.py), on Google\'s lite tarball of',
        '# versions/{}/chromium_version.txt.'.format(major),
        '#',
        '# 1. The Fury fingerprint series (BSD-3, furyteamtop/fury-antidetect-browser core/patches @ {}), its own order.'.format(fury_commit),
        *('fury/' + name for name in fury_series),
        '#',
        '# 2. Build fixes for Windows from ungoogled-chromium-windows {} (BSD-3) -- the ones that change how the'.format(args.ugcw),
        '#    tree builds with its toolchain, not how the browser behaves. Left out: {}.'.format(
            ', '.join(name[len('windows-'):-len('.patch')] for name in ugcw_left)),
        *ugcw_taken,
        *(['# From ungoogled-chromium {}, build only.'.format(ugc_version)] if ugc_taken else []),
        *ugc_taken,
        '#',
        '# 3. Jarvis.',
        *jarvis_names,
    ]
    _write(patches / 'series', '\n'.join(series) + '\n')

    _write(target / 'SOURCES.md', '\n'.join([
        '# Core {}'.format(major),
        '',
        '| Part | Taken from |',
        '|---|---|',
        '| Chromium | `{}`, Google\'s lite tarball |'.format(args.version),
        '| `patches/fury/` | furyteamtop/fury-antidetect-browser `core/patches` at `{}` (its series for {}), {} patches |'.format(
            fury_commit, fury_version, len(fury_series)),
        '| `patches/ungoogled-chromium/windows/`, `downloads.ini` | ungoogled-software/ungoogled-chromium-windows `{}` (for {}), {} build-only patches, unmodified |'.format(
            args.ugcw, ugc_version, len(ugcw_taken)),
        *(['| `patches/ungoogled-chromium/core/` | ungoogled-software/ungoogled-chromium `{}`, {} build-only patch(es), unmodified |'.format(
            ugc_version, len(ugc_taken))] if ugc_taken else []),
        '| `flags.windows.gn` | that tag\'s `flags.windows.gn` plus the build-only flags of ungoogled-chromium `flags.gn`{} |'.format(
            '' if not dropped else ' (no longer there: ' + ', '.join(dropped) + ')'),
        '| `patches/jarvis/` | this repository |',
        '',
    ]))
    print('versions/{}: Chromium {}, {} Fury patches @ {} (for {}), {} Windows build patches @ {} (for {}), {} Jarvis patches'.format(
        major, args.version, len(fury_series), fury_commit, fury_version, len(ugcw_taken), args.ugcw, ugc_version, len(jarvis_names)))
    if dropped:
        print('flags ungoogled-chromium no longer sets at this version, left out:', ', '.join(dropped))
    print('Next: python tools/check_series.py {}'.format(major))


if __name__ == '__main__':
    main()
