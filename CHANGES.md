# Changes

Fixes to this repository's text and how it is built, newest first. Each correction commit names what it corrects in
its message and trailers.

## 29 December 2026: repeal notes kept, and every article in its own file (issue #1, reported by thestarfarer)

- **Repeal notes.** The parser left out the database's repeal notes ("(Утратила силу в соответствии с Законом КР от
  ...)", "(Глава утратила силу ...)", "(Абзац утратил силу ...)", "(Исключена ...)"), so a repealed provision read as
  in force: 689 files showed only their article's heading. 694 notes are back; 567 of those files now show the
  note. The 122 one-line files left are articles whose text is on their heading line, and one article the
  source gives no text.
- **Articles filed inside another article's file.** Where the numbering jumps or goes back, the parser filed the
  next articles inside the article before them: in the Tax Code, Статья 409 to 476 inside statya-402.md; in the Civil
  Procedure Code, 404 to 439 inside statya-393.md; in the Civil Code part I, 233-1 to 233-19 inside statya-244.md; in
  the Family Code, 163 to 177 inside statya-125.md; in the Code on non-tax revenues, 51-1 and 51-2 inside
  statya-052.md; and 41 more in 13 laws. All 185 now have their own files. "Статья 3171" of the Code of Offences
  is Статья 317-1, and "Статья 1124" of the Law on customs regulation is Статья 112-4 (the source lost their
  superscripts). The "Статья N" headings left inside other files (522 in 149
  files) are text an amending act quotes, or numbers the source repeats.
- 283 acts were corrected, one correction commit each, from the day of their version on.
- The Tax Code's articles were checked word for word against the database's edition (all 494, among them 390 to 396
  and 409 to 420). The parser is `tools/kg_parse.py`; REPRODUCE-acts.md gives the details and the counts.
