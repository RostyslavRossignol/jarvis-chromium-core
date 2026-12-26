#!/usr/bin/env python3
"""port_series.py <major> <from> [--take <major>:<number>,<number>] [--save]: lays <from>'s own patches (fury, jarvis) over <major>'s sources one by one; a hunk that does not land is
put by the edits of port_edits.py; what landed with fuzz or by an edit is written again as a clean patch of this version.
--take: those patches from another core's series instead (153 took 155's noise: port_series.py 153 153 --take 155:0030,0031 --save)."""
import re, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import check_series as cs
import port_edits as fixes
major, source, save = sys.argv[1], sys.argv[2], '--save' in sys.argv
target = ROOT / 'versions' / major
base = ROOT / 'versions' / source / 'patches'
version = (target / 'chromium_version.txt').read_text().strip()
tree = cs.Tree(version)
work = ROOT / 'build' / 'port' / major
shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
git = lambda *a: subprocess.run(['git', '-c', 'core.autocrlf=false', '-c', 'user.name=x', '-c', 'user.email=x', '-C', str(work), *a], stdout=subprocess.PIPE, check=True).stdout
git('init', '-q')
have, out, bad = set(), {}, 0
names = [n.relative_to(base).as_posix() for n in cs.read_series(base)]
taken = {}
if '--take' in sys.argv:
    other, numbers = sys.argv[sys.argv.index('--take') + 1].split(':')
    for number in numbers.split(','):
        name, = [n for n in names if n.startswith('fury/%s-' % number)]
        taken[name] = ROOT / 'versions' / other / 'patches' / name
own = [n for n in names if n.startswith(('fury/', 'jarvis/')) and not re.search(fixes.DROP, n) and not (int(major) <= fixes.GONE.get(n, 0))]
# The build patches of this version come between; ours are written against the tree without them, as Fury's series is.
for name in own:
    path = taken.get(name, base / name)
    text = path.read_bytes().replace(b'\r\n', b'\n')
    for file, created in cs.patch_files(path):
        if file in have: continue
        have.add(file)
        data = None if created else tree.read(file)
        if data is None:
            if not created: print('MISSING', major, name, file)
            continue
        (work / file).parent.mkdir(parents=True, exist_ok=True); (work / file).write_bytes(data)
    git('add', '-A', '-f'); git('commit', '-q', '--allow-empty', '-m', 'before')
    # A section whose file is not there is left out, said by MISSING, and put elsewhere by an edit.
    parts = re.split(rb'(?m)^(?=--- )', text)
    head, parts = parts[0], parts[1:]
    kept, hunks = [], {}
    for part in parts:
        files = re.search(rb'^--- (\S+).*\n\+\+\+ (\S+)', part)
        file = re.sub(r'^[ab]/', '', (files.group(2) if files.group(2) != b'/dev/null' else files.group(1)).decode())
        options = fixes.EDITS.get((name, file), {})
        if int(major) <= options.get('instead', 0):
            # Never given to `patch`: it would find this context in another function, land there and say no more than "fuzz".
            hunks[file] = [''.join(l[1:] + '\n' for l in h.splitlines() if l.startswith('+')) for h in re.split(r'(?m)^@@ .*\n', part.decode())[1:]]
            continue
        if files.group(1) == b'/dev/null' or (work / file).exists(): kept.append(part)
    result = subprocess.run(['patch', '-p1', '--ignore-whitespace', '--binary', '-d', str(work), '--no-backup-if-mismatch', '--batch'], input=b''.join(kept), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    said = result.stdout.decode('utf-8', 'replace')
    rejects = sorted(work.rglob('*.rej'))
    rejected = {r.relative_to(work).as_posix()[:-4]: r.read_text('utf-8', 'replace') for r in rejects}
    for r in rejects: r.unlink()
    for r in work.rglob('*.orig'): r.unlink()
    done = set()
    for (patch, file), options in fixes.EDITS.items():
        if patch != name or (file not in rejected and file not in hunks and not options.get('always')) or not (work / file).exists(): continue
        lines = (work / file).read_text('utf-8', 'surrogateescape')
        # {ADDED}: the lines the hunk that did not land adds.
        added = ''.join(l[1:] + '\n' for l in rejected.get(file, '').splitlines() if l.startswith('+') and not l.startswith('+++'))
        for was, now in options.get('sub', ()):
            assert was in added, was
            added = added.replace(was, now)
        # {H0}, {H1}...: the lines each hunk of a section put by hand adds.
        def by_hunk(new):
            for i, h in enumerate(hunks.get(file, ())): new = new.replace('{H%d}' % i, h)
            return new
        options = {**options, 'try': [[(old, by_hunk(new).replace('{ADDED}', added).replace('{INC}', ''.join(l for l in added.splitlines(True) if l.startswith('#include'))).replace('{REST}', ''.join(l for l in added.splitlines(True) if not l.startswith('#include')))) for old, new in edits] for edits in options['try']]}
        for edits in options['try']:
            changed = lines; ok = True
            for old, new in edits:
                if isinstance(old, re.Pattern):
                    ok = len(old.findall(changed)) == 1
                    if ok: changed = old.sub(lambda _: new, changed)
                else:
                    ok = changed.count(old) == 1
                    if ok: changed = changed.replace(old, new)
                if not ok: break
            if ok:
                (work / file).write_text(changed, 'utf-8', 'surrogateescape', newline='\n'); done.add(file); break
    for file in hunks:
        if file not in done: bad += 1; print('\n######## UNPLACED', major, name, file, '(put by hand only: its anchors are not there)')
    for patch, last, file, was, now in fixes.RENAMES:
        if int(major) > last or patch not in (None, name): continue
        for touched in ([file] if file else sorted({f for f, _ in cs.patch_files(path)})):
            if not (work / touched).exists(): continue
            lines = (work / touched).read_text('utf-8', 'surrogateescape')
            if was not in lines:
                assert not file, (major, name, file, was)
                continue
            (work / touched).write_text(lines.replace(was, now), 'utf-8', 'surrogateescape', newline='\n'); done.add(touched)
    for file, reject in rejected.items():
        if file in done: continue
        bad += 1; print('\n######## UNPLACED', major, name, file); print(reject)
        for hunk in re.findall(r'(?m)^@@ -(\d+),(\d+)', reject): pass
        source_text = (work / file).read_text('utf-8', 'replace').splitlines()
        # Where the hunk's own context stands now.
        context = [l[1:] for l in reject.splitlines() if l[:1] in (' ', '-') and len(l.strip()) > 14 and not l.startswith('---')]
        hits = [i for i, l in enumerate(source_text) if l in context]
        shown = set()
        for i in hits[:40]: shown.update(range(max(0, i - 4), min(len(source_text), i + 7)))
        last = None
        for i in sorted(shown)[:90]:
            if last is not None and i != last + 1: print('   ...')
            print('%5d %s' % (i + 1, source_text[i])); last = i
    git('add', '-A', '-f')
    diff = git('diff', '--cached', '--no-color', '--src-prefix=a/', '--dst-prefix=b/', '--no-renames')
    if rejected or 'fuzz' in said or 'offset' in said or len(kept) != len(parts) or done:
        head = re.split(rb'(?m)^diff --git ', head)[0]
        out[name] = head + diff
    else: out[name] = text
    git('commit', '-q', '--allow-empty', '-m', name)
print('%s: %d own patches, %d places left' % (major, len(own), bad))
if save and not bad:
    p = target / 'patches'
    # Patches of our own that only this version has (151's 0010) stay as they are, after the ported ones.
    for n in (n.relative_to(p).as_posix() for n in cs.read_series(p)):
        if n.startswith('jarvis/') and n not in out and n not in names: out[n] = (p / n).read_bytes()
    lic = {f.name: f.read_bytes() for f in (base / 'fury').iterdir() if not f.name.endswith('.patch')}
    for d in ('fury', 'jarvis'): shutil.rmtree(p / d, ignore_errors=True); (p / d).mkdir()
    for n, b in lic.items(): (p / 'fury' / n).write_bytes(b)
    for n, b in out.items(): (p / n).write_bytes(b)
    series = (p / 'series').read_text('utf-8').splitlines()
    first = next(i for i, l in enumerate(series) if l.startswith('fury/'))
    series = [l for l in series if not l.startswith(('fury/', 'jarvis/'))]
    series[first:first] = [n for n in out if n.startswith('fury/')]
    series += [n for n in out if n.startswith('jarvis/')]
    (p / 'series').write_text('\n'.join(series) + '\n', 'utf-8', newline='\n')
    print('saved')
