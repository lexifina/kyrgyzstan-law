# Structure

| Folder | What it holds | Path | Example |
| --- | --- | --- | --- |
| `act/` | The constitutions, by the year they were adopted | `act/<year>/konstitutsiya/` | `act/2021/konstitutsiya/statya-044.md` (the Kyrgyz text in `ky/`) |
| `code/` | The 22 codes, each in a folder named after it | `code/<name>/` | `code/trudovoy-kodeks-kyrgyzskoy-respubliki/statya-001.md` |
| `konst-zakon/` | Constitutional laws, by the day they were enacted and their number | `konst-zakon/<year>/<month>-<day>-n<number>/` | `konst-zakon/2021/06-26-n79/` |
| `zakon/` | Laws, likewise | `zakon/<year>/<month>-<day>-n<number>/` | `zakon/2009/02-09-n43/` |
| `data/` | Tables, charts and `data/paths.json`, which maps each act id to its folder | | |
| `tools/` | The reader (`on.py`, `v_sile_na.py`), checks and tests | | |
| `vulnerabilities/`, `visualisations/` | Detector results and charts | | |

Each article is one file, `statya-NNN.md`; each act folder has a `README.md` listing its provisions.

## Layout moves

On 2026-11-10 the constitutional laws and laws moved from folders named by their id (`zakon-2009-02-09-n43/`) to
`<kind>/<year>/<month>-<day>-n<number>/`, the 2021 Constitution to `act/2021/konstitutsiya/` and three codes to `code/`.
On 2026-12-17 the other 19 codes moved from the top level into `code/<name>/`, and the folder of the 1993 Constitution
(repealed on 2 July 2010) to `act/1993/konstitutsiya/`. Both moves are pure renames; no law text changed. History before
a move is under the old folder names: `tools/on.py` and `tools/v_sile_na.py` take an act id or its folder and read both.
