"""Reads an edition of an act from the Ministry of Justice's database (cbd.minjust.gov.kg, the `contentRu` of
`GetEdition?editionId=N&lang=ru`, Word-exported HTML) into this repository's files: preambula.md, one statya-NNN.md
per article (statya-NNNN.md once an act passes 999 articles), or tekst.md for an act with no articles.

    python -X utf8 tools/kg_parse.py <GetEdition answer.json> <folder>            # write the files
    python -X utf8 tools/kg_parse.py <GetEdition answer.json> <folder> --legacy   # as the 2026-11-03 build read it

Since issue #1 (2026-12-29) the parser
- keeps every repeal note: "(Утратила силу в соответствии с Законом КР от ...)" under an article, "(Глава утратила
  силу ...)" under a chapter heading, "(Абзац утратил силу ...)", "(Исключена ...)", and a repeal to come ("(Глава
  утрачивает силу с ...)"). The database's other editorial notes ("(В редакции ...)", "(Введен в действие ...)",
  "Внимание! ...", "См. также ...") are still left out;
- gives each article heading its own file where the numbering jumps or goes back (Tax Code 402 -> 409, Civil Code
  part I 244 -> 233-1), when the source sets the heading as one (bold, or straight after a section or chapter
  heading) and it is not quoted text (an amending act setting out the articles it inserts);
- reads "Статья 3171" straight after Статья 317 as Статья 317-1 when the act goes on with Статья 317-2: the source
  lost that superscript.
--legacy reads as the 2026-11-03 build did: those notes left out, and a heading taken only when its number follows
the article before it (by 1 to 5, or the same number with a superscript). On 2,804 of the 2,936 editions the
database still serves, --legacy gives exactly the files that build published; the rest the database has edited
since. Standard library only.
"""
import html as H
import re

BR = re.compile(r'<\s*br\b[^>]*>', re.I)
BLOCK = re.compile(r'<\s*/?\s*(p|div|tr|td|th|li|h[1-6]|table|ul|ol|blockquote|center)\b[^>]*>', re.I)
BOLD = re.compile(r'<\s*(b|strong)\b[^>]*>', re.I)
TAG = re.compile(r'<[^>]+>')
SUP = re.compile(r'<sup\b[^>]*>(.*?)</sup\s*>', re.I | re.S)
STYLE = re.compile(r'<(style|script|head)\b.*?</\1\s*>', re.I | re.S)
COMMENT = re.compile(r'<!--.*?-->', re.S)
B = '\x02'
JOIN = '\x04'  # a <pre> line continuing the one before


def _sup(m):
    t = TAG.sub('', m.group(1)).strip()
    return '-' + t if re.fullmatch(r'\d+', t) else t


PRE = re.compile(r'<pre\b[^>]*>(.*?)</pre\s*>', re.I | re.S)


def _pre(m):
    """A <pre> line of an older document: an indented line (or one after a blank) starts a paragraph, any other
    continues the one before."""
    t = m.group(1)
    plain = H.unescape(TAG.sub('', t)).replace('\xa0', ' ')
    if not plain.strip():
        return '\n'
    lead = len(plain) - len(plain.lstrip(' '))
    return ('\n' if lead >= 2 else JOIN) + t


def lines_of(content):
    """[(text, bold)]: one per paragraph or cell; bold when the paragraph opens in bold."""
    c = COMMENT.sub('', content)
    c = STYLE.sub('', c)
    c = SUP.sub(_sup, c)
    c = PRE.sub(_pre, c)
    c = BR.sub(' ', c)
    c = BLOCK.sub('\n', c)
    c = BOLD.sub(B, c)
    c = TAG.sub('', c)
    c = H.unescape(c)
    # a word hyphenated across two <pre> lines is one word
    c = re.sub(r'([а-яёА-ЯЁ])-[ \xa0]*' + JOIN + r'[ \xa0]*([а-яё])', r'\1\2', c)
    c = c.replace(JOIN, ' ')
    out = []
    for l in c.split('\n'):
        l = l.replace('\xa0', ' ').replace('\u200b', '').replace('\r', ' ').replace('\t', ' ')
        l = re.sub(r'\s+', ' ', l).strip()
        bold = l.startswith(B)
        l = re.sub(r'\s+', ' ', l.replace(B, '')).strip()
        if l:
            out.append((l, bold))
    # a note broken by <br> ("(Глава<br>утратила силу ...)") is one paragraph
    joined = []
    i = 0
    while i < len(out):
        t, b = out[i]
        if t.startswith('(') and t.count('(') > t.count(')'):
            j = i
            while t.count('(') > t.count(')') and j + 1 < len(out) and j - i < 4:
                j += 1
                t = t + ' ' + out[j][0]
            if t.count('(') == t.count(')'):
                joined.append((t, b)); i = j + 1; continue
            t = out[i][0]
        joined.append((t, b)); i += 1
    return joined


ART = re.compile(r'^Статья\s+(\d+)(?:-(\d+))?(?=[\s.]|$)\.?\s*(.*)$')
STRUCT = re.compile(r'^(ЧАСТЬ|РАЗДЕЛ|Раздел|ГЛАВА|Глава|ПАРАГРАФ|Параграф|ПОДРАЗДЕЛ|Подраздел|§)\s', re.U)
NOTE = re.compile(r'^\((?:В\s+редакции|Утратил|Глав|Исключ|Наименование|Абзац|Введен|Раздел|Часть|Утвержден|Пункт|Подпункт|Статья|Дополнен|Изложен)')
SEE = re.compile(r'^См\.\s+также\s+[^:\s]')
WARN = re.compile(r'^Внимание!')
# a repeal note: "(Утратила силу в соответствии с ...)", "(Глава утратила силу ...)", "(Абзац утратил силу ...)"
REPEAL = re.compile(r'^\([^()]{0,120}?(?:[Уу]тратил[аио]?\s+силу|[Уу]трачива(?:ет|ют)\s+силу|[Ии]сключен[аоы]?\b)')
GAP = 5


def key_of(n, sub):
    return 'statya-%03d' % n + ('-%s' % sub if sub else '')


def _quote_state(inq, l):
    """Inside quoted text after line l? An amending act sets out new text from a line that opens with a quotation
    mark to one that ends with a closing mark and a full stop or semicolon ("...";  ...».)."""
    s = l.strip()
    opens = s[:1] in '"«“„'
    closes = re.search(r'["»”][.;]$', s) is not None
    if opens and not closes:
        return True
    if closes and not (opens and len(s) < 3):
        return False
    return inq


def parse(content, mode='legacy', log=None, kept=None):
    """{file key: text}. log, if a list, receives (previous, new) for each heading taken out of sequence."""
    L = lines_of(content)
    heads = {re.match(r'Статья \d+-\d+', l).group(0) for l, _ in L if re.match(r'Статья \d+-\d+', l)}
    cur = 'preambula'
    buf = {cur: []}
    held = []
    prev = None          # (n, sub) of the article being filled
    last_text = ''
    inq = False          # inside quoted text
    for l, bold in L:
        was_inq = inq
        if not (l.startswith('(') and l.endswith(')')):  # a note's own quotation marks say nothing of the text's
            inq = _quote_state(inq, l)
        if WARN.match(l) or SEE.match(l):
            continue
        if NOTE.match(l) and (l.endswith(')') or l.startswith('(Утратил')) and not (mode == 'fixed' and REPEAL.match(l)):
            continue
        m = ART.match(l)
        if m:
            n, sub = int(m.group(1)), m.group(2)
            if mode == 'fixed' and prev and sub is None and n - prev[0] > GAP and not was_inq and not last_text.endswith(':'):
                # a superscript the source lost: "Статья 3171" after Статья 317 is Статья 317-1, when the act goes
                # on with the next one (Статья 317-2) written with its superscript
                ps, ns = str(prev[0]), str(n)
                if ns.startswith(ps) and len(ns) - len(ps) in (1, 2) and ns[len(ps)] != '0':
                    rest = int(ns[len(ps):])
                    if rest > (int(prev[1]) if prev[1] else 0) and ('Статья %d-%d' % (prev[0], rest + 1)) in heads:
                        n, sub = prev[0], str(rest)
                        l = 'Статья %d-%s' % (n, sub) + l[len('Статья ') + len(m.group(1)):]
            ok = prev is None or (0 < n - prev[0] <= GAP) or (n == prev[0] and sub is not None)
            if not ok and mode == 'fixed':
                # out of sequence: a heading only when set as one (bold, or straight after a section or chapter
                # heading), and not inside quoted text (an amending act quoting the articles it sets out)
                ok = (bold or bool(held)) and not was_inq and not last_text.endswith(':') and key_of(n, sub) not in buf
                if ok and log is not None:
                    log.append((prev, (n, sub)))
                if not ok and kept is not None:
                    why = 'quoted' if (was_inq or last_text.endswith(':') or last_text[:1] in '"«“') else (
                        'repeated' if key_of(n, sub) in buf else 'plain')
                    kept.append((cur, '%d%s' % (n, '-' + sub if sub else ''), why))
            if ok:
                cur = key_of(n, sub)
                if cur in buf:  # the same number again: kept in the file it repeats
                    buf[cur].extend(held + [l])
                else:
                    buf[cur] = held + ['# ' + l]
                held = []
                prev = (n, sub)
                last_text = l
                inq = False  # quoted text does not run past an article heading
                continue
        if STRUCT.match(l) or (held and mode == 'fixed' and REPEAL.match(l)):
            held.append(l)
            last_text = l
            continue
        if held:
            buf[cur].extend(held)
            held = []
        buf[cur].append(l)
        last_text = l
    if held:
        buf[cur].extend(held)
    out = {k: '\n'.join(v) + '\n' for k, v in buf.items() if v}
    if list(out) == ['preambula']:
        return {'tekst': out['preambula']}
    if any(re.match(r'statya-\d{4}', k) for k in out):  # four digits once an act passes 999 articles
        out = {('statya-%04d' % int(k[7:10]) + k[10:]) if re.match(r'statya-\d{3}(-|$)', k) else k: v for k, v in out.items()}
    return out


def main(argv):
    import json
    import os
    if len(argv) < 2:
        raise SystemExit(__doc__)
    content = json.load(open(argv[0], 'rb'))['contentRu'] or ''
    files = parse(content, 'legacy' if '--legacy' in argv else 'fixed')
    os.makedirs(argv[1], exist_ok=True)
    for key, text in files.items():
        with open(os.path.join(argv[1], key + '.md'), 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(text)
    print('%d files in %s' % (len(files), argv[1]))


if __name__ == '__main__':
    import sys
    main(sys.argv[1:])
