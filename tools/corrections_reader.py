"""Correction commits and Redates: lines, for a repository's own reader (shipped as tools/corrections_reader.py).

A reader that picks an act's version by the In-force trailers of the commits touching it imports this module to read
corrections as gitlaw_common's on.py and global-law's tools/law.py do:

    import corrections_reader as cr
    commit = <the act's last commit on or before day, leaving out cr.skip() and dating each by cr.day_of()>
    files = cr.corrected(day, act_path, {path: blob id of each file of the act in that commit})

- A correction commit (Kind: correction) whose `Corrects: <act> <from>..<to>` names a range is applied on the days
  inside it: each file it names (Files:, else the .md files it changes under its Act-path) takes the correction's
  version, or is absent when the correction's tree lacks it. An open range (<from>..) ends the day before the act's
  next ordinary commit with a later In-force day. Such a commit is not itself a version of the act (skip()).
- A correction that names no range (Corrects: <commit>, or prose) is an ordinary version on its own In-force day.
- Lexifina's `Redates: <commit> <day>` lines correct or supply a commit's in-force day (day_of()).

Finding these means reading every commit message, so a long history lists them in data/corrections.tsv, complete
through the commit its first line names (`python tools/corrections_reader.py --index` rewrites it); a read scans only
the commits after that one. Standard library only.
"""
import datetime as dt
import re
import subprocess
import sys

INDEX = 'data/corrections.tsv'
# kind 'range': from, to ('' when open), act path, files (named by Files:, joined by '|'; '' = what the commit changes)
# kind 'redates': from = the day, act_path = the commit (or prefix) it dates
COLUMNS = ['commit', 'kind', 'from', 'to', 'act_path', 'files', 'in_force']
SPAN = re.compile(r'(?:(.*\S)\s+)?(\d{4}-\d{2}-\d{2})\.\.(\d{4}-\d{2}-\d{2})?')
REDATES = re.compile(r'^Redates:\s*([0-9a-f]{7,40})\s+(\d{4}-\d{2}-\d{2})\s*$', re.M)
FORMAT = ('%H%x1e%an%x1e%(trailers:key=Kind,valueonly,separator=%x1f)%x1e%(trailers:key=Corrects,valueonly,'
          'separator=%x1f)%x1e%(trailers:key=Act-path,valueonly,separator=%x1f)%x1e%(trailers:key=Files,valueonly,'
          'separator=%x1f)%x1e%(trailers:only,unfold)%x1d')
REF = 'main'
_ROWS: dict = {}
_FILES: dict = {}


def _git(*args: str) -> str:
    return subprocess.run(['git', '-c', 'core.quotePath=false', *args], capture_output=True, text=True,
                          encoding='utf-8', check=True).stdout


def _under(path: str, base: str) -> bool:
    return path == base or path.startswith(base + '/')


def scan(span: str) -> list[list[str]]:
    """Index rows (COLUMNS) for the commits in `span` (a rev-list range), oldest first: one per range a correction
    names and one per Redates: line of Lexifina's commits. Reads commit messages only."""
    out = _git('log', '--no-merges', '--reverse', '--grep=^Kind: *correction', '--grep=^Redates:', f'--format={FORMAT}',
               span)
    rows = []
    for rec in out.split('\x1d'):
        h, author, kind, cor, apath, named, block = (rec.strip('\n').split('\x1e') + [''] * 6)[:7]
        if not h:
            continue
        if author == 'Lexifina':
            rows += [[h, 'redates', day, '', target, '', ''] for target, day in REDATES.findall(block)]
        if 'correction' not in [k.strip() for k in kind.split('\x1f')]:
            continue
        own = (re.findall(r'^In-force:\s*(\d{4}-\d{2}-\d{2})', block, re.M) or [''])[0]
        given = [p.strip().rstrip('/') for p in apath.split('\x1f') if p.strip()]
        listed = [p.strip() for p in named.split('\x1f') if p.strip()]
        lines = [c for c in cor.split('\x1f') if c.strip()]
        for i, line in enumerate(lines):
            m = SPAN.fullmatch(line.strip())
            if m and (m.group(1) or i < len(given)):
                # as on.py: the i-th Act-path, else the folder the Files share (one act), else the act's name
                dirs = {p.rsplit('/', 1)[0] for p in listed if '/' in p}
                base = given[i] if i < len(given) else dirs.pop() if len(dirs) == 1 and len(lines) == 1 else m.group(1)
                rows.append([h, 'range', m.group(2), m.group(3) or '', base,
                             '|'.join(p for p in listed if _under(p, base)), own])
    return rows


def rows() -> list[list[str]]:
    """Index rows for REF: data/corrections.tsv when it is there, then a scan of the commits after it."""
    if REF not in _ROWS:
        try:
            lines = _git('show', f'{REF}:{INDEX}').splitlines()
        except subprocess.CalledProcessError:
            lines = []
        tip = lines[0].split()[-1] if lines and lines[0].startswith('# complete through ') else ''
        ok = tip and subprocess.run(['git', 'merge-base', '--is-ancestor', tip, REF], capture_output=True).returncode == 0
        _ROWS[REF] = ([l.split('\t') for l in lines[2:] if l.strip()] + scan(f'{tip}..{REF}')) if ok else scan(REF)
    return _ROWS[REF]


def skip() -> set[str]:
    """The ranged correction commits: not versions of their act (as on.py and global-law's tools/law.py read them)."""
    return {r[0] for r in rows() if r[1] == 'range'}


def day_of(commit: str, day: str) -> str:
    """The commit's in-force day: the latest Redates: line naming it (in full or by a prefix), else `day`."""
    red = [r for r in rows() if r[1] == 'redates' and (r[4] == commit or (len(r[4]) < 40 and commit.startswith(r[4])))]
    return red[-1][2] if red else day


def _files(row: list[str]) -> dict[str, str | None]:
    """{path: blob id, or None when the correction's tree lacks it} of the files a correction sets."""
    key = (row[0], row[4])
    if key not in _FILES:
        out: dict[str, str | None] = {}
        named = [p for p in row[5].split('|') if p]
        if named:
            out = dict.fromkeys(named)
            for entry in _git('ls-tree', '-r', row[0], '--', *named).splitlines():
                meta, _, p = entry.partition('\t')
                out[p] = meta.split()[2]
        else:
            f = _git('diff-tree', '-r', '-z', '--no-renames', '--no-commit-id', f'{row[0]}^', row[0], '--',
                     row[4]).split('\0')
            for meta, p in zip(f[0::2], f[1::2]):
                if p.endswith('.md') and not p.endswith('/README.md'):
                    out[p] = None if meta.split()[4] == 'D' else meta.split()[3]
        _FILES[key] = out
    return _FILES[key]


def _end(row: list[str]) -> str:
    if row[3]:
        return row[3]
    later, fixes = [], skip()
    # the act's next ordinary commit: a documentation commit (a layout move, a restored text) is not a version of
    # the act, as global-law's tools/law.py reads it
    for line in _git('log', '--no-merges', '--format=%H%x09%(trailers:key=In-force,valueonly,separator=)%x09'
                     '%(trailers:key=Kind,valueonly,separator=%x2C)', REF, '--', row[4]).splitlines():
        h, d, kind = (line.split('\t') + ['', ''])[:3]
        d = day_of(h, d.strip())
        if h not in fixes and d > row[2] and 'documentation' not in kind:
            later.append(d)
    return (dt.date.fromisoformat(min(later)) - dt.timedelta(days=1)).isoformat() if later else '9999-12-31'


_PATHS: dict = {}


def _same_act(base: str, target: str) -> bool:
    """base and target name one act's folder after and before a layout move (data/paths.json maps each act id to
    its folder; before the move the folder was named by the act id)."""
    if REF not in _PATHS:
        try:
            import json
            _PATHS[REF] = json.loads(_git('show', f'{REF}:data/paths.json')).get('paths', {})
        except (subprocess.CalledProcessError, ValueError):
            _PATHS[REF] = {}
    paths = _PATHS[REF]
    return paths.get(target) == base or paths.get(base) == target


def corrected(day: str, target: str, files: dict[str, str]) -> dict[str, str]:
    """`files` ({path: blob id} at or under `target` on `day`) with every ranged correction holding the day applied,
    in commit order. A correction made after a layout move names the act's new folder: read by its old folder (a day
    before the move), its files are read under that folder."""
    for row in rows():
        if row[1] != 'range' or not row[2] <= day:
            continue
        near = _under(row[4], target) or _under(target, row[4])
        moved = not near and _same_act(row[4], target)
        if not (near or moved):
            continue
        if day <= _end(row):
            for path, blob in _files(row).items():
                if moved:
                    path = target + path[len(row[4]):]
                if not _under(path, target):
                    continue
                if blob is None:
                    files.pop(path, None)
                else:
                    files[path] = blob
    return files


def write_index() -> None:
    tip = _git('rev-parse', REF).strip()
    found = scan(REF)
    with open(INDEX, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(f'# complete through {tip}\n' + '\t'.join(COLUMNS) + '\n')
        fh.writelines('\t'.join(r) + '\n' for r in found)
    print(f'{INDEX}: {len(found)} row(s), through {tip[:12]}')


if __name__ == '__main__':
    if sys.argv[1:] == ['--index']:
        write_index()
    else:
        sys.exit(__doc__)
