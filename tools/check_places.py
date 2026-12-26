#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Copyright (c) 2026 The Jarvis Browser Authors.
# Use of this source code is governed by a BSD-style license that can be
# found in the LICENSE file.
"""
check_places.py <major> <from>: does every line the own patches add stand in the function it stands in at <from>?

`patch` accepts a hunk whose context is found in another function, and says no more than "fuzz"; written again as a clean patch it
says nothing at all. Up to 150 that gave the window's size for its position, and compiled. Prints only what differs, by the first
added line of each place; a difference is to be read, not always mended (another name in that version, a place chosen by hand).
Run after tools/port_series.py, on Linux.
"""
import difflib
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import check_series as cs  # pylint: disable=wrong-import-position


def _function(lines, at):
    """The nearest line above that begins a function or a type in column 0; file scope when a closing brace comes first."""
    for i in range(at - 1, -1, -1):
        if lines[i].startswith('}') and not lines[at].startswith(' '):
            return '<file scope>'
        if re.match(r'[A-Za-z_].*\(', lines[i]) or re.match(r'(class|struct|namespace|enum|interface)\b', lines[i]):
            return lines[i].split('(')[0].strip()
    return ''


def places(major):
    """{(patch, file, first added line): [function, ...]}"""
    version_dir = ROOT / 'versions' / major
    tree = cs.Tree((version_dir / 'chromium_version.txt').read_text().strip())
    base, work = version_dir / 'patches', ROOT / 'build' / 'places' / major
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    out, have = {}, set()
    for path in cs.read_series(base):
        name = path.relative_to(base).as_posix()
        files = [f for f, _ in cs.patch_files(path)]
        for file, created in cs.patch_files(path):
            if file in have or file.startswith(cs._TARBALL_ONLY):
                continue
            have.add(file)
            data = None if created else tree.read(file)
            if data is not None:
                (work / file).parent.mkdir(parents=True, exist_ok=True)
                (work / file).write_bytes(data)
        read = lambda f: (work / f).read_text('utf-8', 'replace').splitlines() if (work / f).exists() else []
        before = {f: read(f) for f in files}
        subprocess.run(['patch', '-p1', '--ignore-whitespace', '--binary', '-d', str(work), '--no-backup-if-mismatch', '--batch'],
                       input=cs._without_tarball_only(path.read_bytes().replace(b'\r\n', b'\n'), []), stdout=subprocess.DEVNULL, check=False)
        if not name.startswith(('fury/', 'jarvis/')):
            continue
        for file in files:
            if not file.endswith(('.cc', '.h')) or not before[file]:
                continue
            after = read(file)
            for tag, _, _, start, end in difflib.SequenceMatcher(None, before[file], after, autojunk=False).get_opcodes():
                code = [l.strip() for l in after[start:end] if l.strip() and not l.strip().startswith('//')]
                if tag == 'equal' or not code or all(l.startswith('#include') for l in code):
                    continue
                first = next((l for l in code if re.search(r'\w', l)), code[0])
                out.setdefault((name, file, first), []).append(_function(after, start))
    return out


def main():
    major, source = sys.argv[1:3]
    here, there = places(major), places(source)
    for key in sorted(set(here) | set(there)):
        if here.get(key) != there.get(key):
            print('{} {}\n  {}\n    {}: {}\n    {}: {}'.format(*key, source, there.get(key), major, here.get(key)))


if __name__ == '__main__':
    main()
