"""Adds the Kyrgyz (state-language) text of the Constitution of 5 May 2021 to the kyrgyzstan-law repository, beside
the Russian text, as one commit on top of main (append-only; plumbing only, the working tree is never checked out).

    python -X utf8 tools/constitution/append_ky.py --repo DIR --src DIR [--dry-run]

What it does:

1. Reads the Kyrgyz edition of the Constitution (document 112213, edition 1202952) from the Ministry of Justice's
   Central Database of Legal Information through the open API its web application uses (EDITION_URL; saved in
   --src, downloaded when missing) and prints its sha256.
2. Splits it as the Russian text in act/2021/konstitutsiya/ is split, into act/2021/konstitutsiya/ky/:
   uvod.md (the referendum line, the title, the enactment line and the preamble), berene-NNN.md (one per article,
   "# N-берене", preceded by the section and chapter headings that open there as "## " lines, then one line per
   paragraph), zaver.md (the signature) and README.md.
3. Checks that the paragraphs written, in order, are exactly the source's paragraphs (markup and whitespace aside)
   and that there are 116 articles numbered 1 to 116, and prints "N/N match".
4. Commits them authored by the Constitution (as the Russian text's first commit is), dated noon Bishkek time
   on 2021-05-05 (in force on official publication, Law No. 59 of 5 May 2021, Article 7(1)); committer
   Lexifina <kyrgyzstan-law@lexifina.com>, now (never earlier than main's last committer date). main is moved to
   the new commit locally; nothing is pushed.

Only the Python standard library is used (plus git).
"""
import argparse
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

EDITION_URL = 'https://cbd.minjust.gov.kg/api/v1/GetEdition?editionId=1202952&lang=kg'
PAGE_URL = 'https://cbd.minjust.gov.kg/112213/edition/1202952/kg'
UA = {'User-Agent': 'lexifina-watch/1.0 (+https://lexifina.com/watch)'}
DIR = 'act/2021/konstitutsiya/ky'


def paras(raw):
    h = json.loads(raw)['contentRu']
    h = re.sub(r'(?s)<style.*?</style>', '', h)
    h = re.sub(r'(?i)<br\s*/?>', ' ', h)
    out = []
    for chunk in re.split(r'(?i)<p\b', h)[1:]:
        m = re.match(r'[^>]*?class=["\']?(\w+)', chunk)
        body = chunk.split('>', 1)[1] if '>' in chunk else ''
        body = re.split(r'(?i)</?(?:td|tr|table)\b', body)[0]
        t = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', body)).replace('\xa0', ' ')).strip()
        if t:
            out.append((m.group(1) if m else '', t))
    return out


def git(repo, *a, inp=None, env=None):
    r = subprocess.run(['git', '-C', repo, *a], input=inp, capture_output=True, env=env)
    if r.returncode:
        sys.exit('git %s: %s' % (a[0], r.stderr.decode('utf-8', 'replace')))
    return r.stdout.decode('utf-8').strip()


def put(repo, tree, parts, blob, kind='100644 blob '):
    entries = {}
    if tree:
        for ln in git(repo, 'ls-tree', '-z', tree).split('\0'):
            if ln:
                meta, name = ln.split('\t', 1)
                entries[name] = meta
    if len(parts) == 1:
        entries[parts[0]] = kind + blob
    else:
        sub = entries.get(parts[0])
        entries[parts[0]] = '040000 tree ' + put(repo, sub.split()[2] if sub else None, parts[1:], blob, kind)
    data = ''.join('%s\t%s\0' % (m, n) for n, m in entries.items())
    return git(repo, 'mktree', '-z', '--missing', inp=data.encode('utf-8'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True)
    ap.add_argument('--src', required=True)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    os.makedirs(a.src, exist_ok=True)
    fn = os.path.join(a.src, 'ed1202952_kg.json')
    if not os.path.exists(fn):
        with urllib.request.urlopen(urllib.request.Request(EDITION_URL, headers=UA), timeout=60) as r:
            open(fn, 'wb').write(r.read())
    raw = open(fn, 'rb').read()
    sha = hashlib.sha256(raw).hexdigest()
    ps = paras(raw)
    first = next(i for i, (c, _) in enumerate(ps) if c.startswith('tkZagolovok'))
    sig = next(i for i, (c, t) in enumerate(ps) if i > first and c == 'MsoNormal')
    files, order = {}, []
    files['uvod.md'] = [t for _, t in ps[:first]]
    order += files['uvod.md']
    pending, nums, cur = [], [], None
    for c, t in ps[first:sig]:
        order.append(t)
        if c == 'tkZagolovok5':
            m = re.match(r'^(\d+)-берене\.?$', t)
            if not m:
                sys.exit('article heading not understood: ' + t)
            n = int(m.group(1)); nums.append(n)
            cur = 'berene-%03d.md' % n
            files[cur] = ['## ' + x for x in pending] + ['# %d-берене' % n]
            pending = []
        elif c.startswith('tkZagolovok'):
            pending.append(t)
        else:
            if cur is None or pending:
                sys.exit('text outside an article: ' + t[:60])
            files[cur].append(t)
    files['zaver.md'] = [t for _, t in ps[sig:]]
    order += files['zaver.md']
    if nums != list(range(1, 117)) or pending:
        sys.exit('articles: %d, not 1..116 in order' % len(nums))
    written = []
    for name in ['uvod.md'] + ['berene-%03d.md' % n for n in nums] + ['zaver.md']:
        written += [re.sub(r'^#+ ', '', x) for x in files[name]]
    norm = lambda s: re.sub(r'\W+', '', s.replace('-берене', '-берене.')).replace('.', '')
    ok = sum(1 for x, y in zip(written, order) if norm(x) == norm(y))
    print('source sha256 %s; %d articles; %d/%d paragraphs match' % (sha, len(nums), ok, len(order)))
    body = re.sub(r'(?s)<style.*?</style>', '', json.loads(raw)['contentRu'])
    full = re.sub(r'\W+', '', html.unescape(re.sub(r'<[^>]+>', ' ', body)))
    whole = re.sub(r'\W+', '', ''.join(x if not re.match(r'^\d+-берене$', x) else x + '.' for x in written))
    print('whole text equals the page text (letters and digits):', whole == full)
    if ok != len(order) or len(written) != len(order) or whole != full:
        sys.exit('check failed')
    if a.dry_run:
        return
    readme = ('# Кыргыз Республикасынын Конституциясы (кыргыз тилинде)\n\n'
              'The Constitution of the Kyrgyz Republic of 5 May 2021 in Kyrgyz, the state language (Article 13(1)); '
              'the Russian text is in the parent folder. Official text from the Central Database of Legal '
              'Information of the Ministry of Justice: <%s> (edition 1202952 of 05.05.2021, retrieved through %s, '
              'sha256 %s). One file per article (berene-NNN.md), with uvod.md (referendum line, title, enactment '
              'line, preamble) and zaver.md (signature). Reproduce with tools/constitution/append_ky.py.\n'
              % (PAGE_URL, EDITION_URL, sha))
    repo = os.path.abspath(a.repo)
    head = git(repo, 'rev-parse', 'refs/remotes/origin/main')
    floor = int(git(repo, 'log', '-1', '--format=%ct', head))
    stamp = max(int(time.time()), floor + 1)
    tree = git(repo, 'rev-parse', head + '^{tree}')
    blobs = {k: '\n\n'.join(v) + '\n' for k, v in files.items()}
    blobs['README.md'] = readme
    ent = ''.join('100644 blob %s\t%s\0' % (git(repo, 'hash-object', '-w', '--stdin', inp=s.encode('utf-8')), k)
                  for k, s in blobs.items())
    sub = git(repo, 'mktree', '-z', inp=ent.encode('utf-8'))
    tree = put(repo, tree, DIR.split('/'), sub, '040000 tree ')
    me = open(os.path.abspath(__file__), encoding='utf-8').read()
    tree = put(repo, tree, ['tools', 'constitution', 'append_ky.py'],
               git(repo, 'hash-object', '-w', '--stdin', inp=me.encode('utf-8')))
    env = dict(os.environ, GIT_AUTHOR_NAME='Конституция КР от 5 мая 2021 года',
               GIT_AUTHOR_EMAIL='doc-112213@cbd-minjust.invalid', GIT_AUTHOR_DATE='2021-05-05T12:00:00+06:00',
               GIT_COMMITTER_NAME='Lexifina', GIT_COMMITTER_EMAIL='kyrgyzstan-law@lexifina.com',
               GIT_COMMITTER_DATE='%d +0000' % stamp)
    msg = ('Кыргыз Республикасынын Конституциясы: Kyrgyz text (state language)\n\n'
           'Kind: constitution\nLanguage: ky\nIn-force: 2021-05-05\n'
           'In-force-basis: Law No. 59 of 5 May 2021, Article 7(1): in force on official publication (Erkin-Too '
           'No. 41 (3220), 5 May 2021)\nSource: %s\nSource-sha256: %s\n' % (PAGE_URL, sha))
    c = git(repo, 'commit-tree', tree, '-p', head, '-F', '-', inp=msg.encode('utf-8'), env=env)
    git(repo, 'update-ref', 'refs/heads/main', c)
    print(c)


if __name__ == '__main__':
    main()
