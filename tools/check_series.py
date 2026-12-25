#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Copyright (c) 2026 The Jarvis Browser Authors.
# Use of this source code is governed by a BSD-style license that can be
# found in the LICENSE file.
"""
Checks that a version's patch series applies to Chromium's sources at its tag -- without the 6 GB tarball.

A CI build takes a day and a half, and a patch that does not apply costs its first hour. This fetches, from Google's
public repositories, only the files the series touches (chromium/src at the version's tag; third_party/webrtc, v8 and the
other nested repositories at the revision the tag's DEPS pins), lays them out as a miniature tree, and applies the series
to it in order with the build's own command (`patch -p1 --ignore-whitespace --no-backup-if-mismatch`, default fuzz).

    python tools/check_series.py 159                    # versions/159 as committed
    python tools/check_series.py 156 --version 156.0.8078.82 --series versions/157/patches
                                                        # would 157's series apply to 156? (port planning)
    python tools/check_series.py 159 --keep DIR         # leave the patched miniature tree in DIR

Exit code 0 only if every hunk applied. Hunks that needed fuzz are listed (and with --offsets, those that
applied at another line): the build accepts them, but they say the context moved, so read them. What this cannot tell: whether the patched tree compiles.
"""

import argparse
import base64
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_CACHE = _ROOT / 'build' / 'check_cache'
_GITHUB_RAW = 'https://raw.githubusercontent.com/chromium/chromium/{ref}/{path}'
_GITILES = '{repo}/+/{ref}/{path}?format=TEXT'
_SRC_REPO = 'https://chromium.googlesource.com/chromium/src'
_MISSING = b'\0missing\0'
# About eight minutes in all: many builds started together are throttled by the servers for a while.
_ATTEMPTS = 10
# In the tarball only as unpacked CIPD packages: there is no public file to check a patch against.
_TARBALL_ONLY = ('third_party/typescript/', 'third_party/node/')


def _get(url):
    """The body of url, None for a 404; other failures are retried, then raised."""
    for attempt in range(_ATTEMPTS):
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'check-series'})
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            if attempt == _ATTEMPTS - 1:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == _ATTEMPTS - 1:
                raise
        time.sleep(min(90, 3 * 2 ** attempt))
    return None


def _cached(key, fetch):
    path = _CACHE / key
    if path.exists():
        data = path.read_bytes()
        return None if data == _MISSING else data
    data = fetch()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_MISSING if data is None else data)
    return data


def _gitiles(repo, ref, path):
    data = _get(_GITILES.format(repo=repo, ref=ref, path=path))
    return None if data is None else base64.b64decode(data)


class Tree:
    """Files of one Chromium version, fetched on demand and cached under build/check_cache/<version>."""

    def __init__(self, version):
        self.version = version
        self._deps = None

    def _src(self, path):
        def fetch():
            data = _get(_GITHUB_RAW.format(ref=self.version, path=path))
            if data is None:  # GitHub's mirror says 404 for a missing file and for a missing tag alike
                data = _gitiles(_SRC_REPO, 'refs/tags/' + self.version, path)
            return data
        return _cached('{}/src/{}'.format(self.version, path), fetch)

    def deps(self):
        """{'third_party/webrtc': (repo url, revision), ...} from the tag's DEPS."""
        if self._deps is None:
            text = self._src('DEPS')
            if text is None:
                raise RuntimeError('Chromium {} has no DEPS: is the version right?'.format(self.version))
            scope = {'Var': lambda name: scope['vars'][name], 'Str': str}
            exec(text.decode('utf-8'), scope)  # pylint: disable=exec-used
            self._deps = {}
            for name, value in scope['deps'].items():
                url = value.get('url') if isinstance(value, dict) else value
                if not isinstance(url, str) or '@' not in url or not name.startswith('src/'):
                    continue
                repo, revision = url.format(**scope['vars']).rsplit('@', 1)
                self._deps[name[len('src/'):]] = (repo, revision)
            # The tarball carries GN's sources in tools/gn; DEPS names them only as a CIPD package of that revision.
            gn_version = str(scope['vars'].get('gn_version', ''))
            if gn_version.startswith('git_revision:'):
                self._deps['tools/gn'] = ('https://gn.googlesource.com/gn', gn_version.split(':', 1)[1])
        return self._deps

    def read(self, path):
        """The file's bytes at this version, or None if it does not exist there."""
        nested = [name for name in self.deps() if path.startswith(name + '/')]
        if not nested:
            return self._src(path)
        name = max(nested, key=len)
        repo, revision = self.deps()[name]
        inner = path[len(name) + 1:]
        # tools/gn is both: bootstrap/ belongs to chromium/src, the rest to GN's repository.
        return _cached('{}/src/{}'.format(self.version, path),
                       lambda: _gitiles(repo, revision, inner) or self._src(path))


def _without_tarball_only(patch_bytes, skipped):
    """The patch without its sections for files that exist only in the tarball; their paths are added to skipped."""
    sections = re.split(rb'(?m)^(?=--- )', patch_bytes)
    kept = []
    for section in sections:
        match = re.match(rb'--- (?:a/)?(\S+)', section)
        path = match.group(1).decode('utf-8', 'replace') if match else ''
        if path.startswith(_TARBALL_ONLY):
            skipped.append(path)
        else:
            kept.append(section)
    return b''.join(kept)


def patch_files(patch_path):
    """[(path, created)] for the files a patch touches, in order."""
    out = []
    old = None
    for line in patch_path.read_text(encoding='utf-8', errors='surrogateescape').splitlines():
        if line.startswith('--- '):
            old = line[4:].split('\t')[0].strip()
        elif line.startswith('+++ ') and old is not None:
            new = line[4:].split('\t')[0].strip()
            path = new if new != '/dev/null' else old
            out.append((re.sub(r'^[ab]/', '', path), old == '/dev/null'))
            old = None
    return out


def read_series(patches_dir):
    series = []
    for line in (patches_dir / 'series').read_text(encoding='utf-8').splitlines():
        line = line.split('#')[0].strip().rstrip('!').strip()
        if line:
            series.append(patches_dir / line)
    return series


def find_patch():
    for candidate in (shutil.which('patch'), r'C:\Program Files\Git\usr\bin\patch.exe'):
        if candidate and Path(candidate).exists():
            return candidate
    raise RuntimeError('GNU patch not found (on Windows it comes with Git: C:\\Program Files\\Git\\usr\\bin)')


def check(version, patches_dir, keep=None, only=None, quiet=False):
    """Applies the series to a miniature tree. Returns (failures, warnings, offsets): lists of (patch, text)."""
    tree = Tree(version)
    series = read_series(patches_dir)
    work = Path(keep) if keep else Path(tempfile.mkdtemp(prefix='check-series-'))
    if keep and work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)
    patch_bin = find_patch()
    failures, warnings, offsets = [], [], []
    have = set()
    skipped = []
    try:
        for patch_path in series:
            name = patch_path.relative_to(patches_dir).as_posix()
            for path, created in patch_files(patch_path):
                if path in have:
                    continue
                have.add(path)
                if path.startswith(_TARBALL_ONLY):
                    continue
                data = None if created else tree.read(path)
                if data is None:
                    if not created:
                        warnings.append((name, 'no such file at {}: {}'.format(version, path)))
                    continue
                target = work / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            # The repository stores every patch with LF (.gitattributes); a Windows checkout with core.autocrlf may not.
            result = subprocess.run(
                [patch_bin, '-p1', '--ignore-whitespace', '--binary', '-d', str(work), '--no-backup-if-mismatch',
                 '--batch'],
                input=_without_tarball_only(patch_path.read_bytes().replace(b'\r\n', b'\n'), skipped),
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
            text = result.stdout.decode('utf-8', errors='replace')
            while skipped:
                warnings.append((name, 'not checked, the file is only in the tarball: {}'.format(skipped.pop())))
            current = None
            for line in text.splitlines():
                if line.startswith('patching file '):
                    current = line[len('patching file '):].strip()
                elif 'FAILED' in line or 'can\'t find file' in line or 'No file to patch' in line \
                        or 'Reversed' in line or 'malformed' in line:
                    failures.append((name, '{}: {}'.format(current, line.strip())))
                elif 'fuzz' in line:
                    warnings.append((name, '{}: {}'.format(current, line.strip())))
                elif 'offset' in line:
                    offsets.append((name, '{}: {}'.format(current, line.strip())))
            if result.returncode != 0 and not any(f[0] == name for f in failures):
                failures.append((name, 'patch exited {}: {}'.format(result.returncode, text.strip()[-300:])))
            if only and name == only:
                break
            if not quiet:
                state = 'FAIL' if any(f[0] == name for f in failures) else 'ok  '
                print('{} {}'.format(state, name), flush=True)
    finally:
        if not keep:
            shutil.rmtree(work, ignore_errors=True)
    return failures, warnings, offsets


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('major', help='the directory under versions/')
    parser.add_argument('--version', help='another Chromium version than versions/<major>/chromium_version.txt')
    parser.add_argument('--series', help='another patches directory (with its series file) than versions/<major>/patches')
    parser.add_argument('--offsets', action='store_true', help='also list the hunks that applied at another line')
    parser.add_argument('--keep', help='leave the patched miniature tree in this directory (it is emptied first)')
    args = parser.parse_args()

    version_dir = _ROOT / 'versions' / args.major
    version = args.version or (version_dir / 'chromium_version.txt').read_text(encoding='utf-8').strip()
    patches_dir = Path(args.series).resolve() if args.series else version_dir / 'patches'
    print('Chromium {} <- {}'.format(version, patches_dir))
    failures, warnings, offsets = check(version, patches_dir, keep=args.keep)
    for name, text in offsets if args.offsets else []:
        print('offs {}: {}'.format(name, text))
    for name, text in warnings:
        print('warn {}: {}'.format(name, text))
    for name, text in failures:
        print('FAIL {}: {}'.format(name, text))
    print('{} failed hunks or files, {} warnings (fuzz, missing files), {} hunks at an offset'.format(
        len(failures), len(warnings), len(offsets)))
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
