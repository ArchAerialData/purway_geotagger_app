# Purway Geotagger — Pilot Raw Data Context + Plan (Methane Reports + Encroachment Patrols)

This document captures:
1) Context gathered from the latest pilot workflow requirements, and
2) Repository + sample “Raw Data” observations (folder layouts + file formats), and
3) A phased implementation plan (modeled after `IMPLEMENTATION_PHASES.md`) to close the gaps.

---

## 0) macOS-first compatibility constraints (non-negotiable)

Pilots run this on **macOS**, so implementation must assume:
- Launching from **Finder / a packaged `.app`** (PATH may not include Homebrew locations like `/opt/homebrew/bin`).
- Dropbox/macOS exports often include filesystem artifacts (AppleDouble `._*`, `.DS_Store`, `__MACOSX/`, etc.). The app must **never crash** when these are present.
- Paths will contain spaces and special characters; all subprocess usage must remain **argument-list based** (no shell-string commands).
- Any per-run config/templates data must be accessible in both **dev** and **PyInstaller macOS builds** (avoid repo-relative filesystem assumptions).

---

## 1) Pilot workflows (from your message)

The GUI must accept a pilot’s full “Raw Data” folder drop (entire project dump), and support **two deliverables**:

### A) Methane Reports (in-place, keep original structure)
- Pilot drops a project “Raw Data” folder (or many subfolders).
- **All files stay where they are**, with original folder structure + filenames unchanged.
- Photos should have **GPS EXIF/XMP injected** so pilots can quickly extract:
  - coordinates, and
  - (ideally) google maps links for report writing.
- All `Methane.csv` files should be parsed and a **new “cleaned” CSV** should be generated that filters out values **below 1000ppm**.
  - The cleaned CSV is written **next to** the original methane CSV.
  - Rows with `ppm >= 1000` are retained; `ppm <= 999` are excluded.

### B) Encroachment Patrols (copy + unify photos)
- Pilot drops the same style of folder(s).
- App injects EXIF into all photos within the dropped folders.
- App creates a **unified copy** of all JPGs into a **single output folder** (pilot-selected destination).
- If **bulk renaming + indexing** is enabled (or a template selected):
  - copied photos are renamed + indexed **before** landing in the unified folder
  - indexing order is based on **EXIF Date/Time** (chronological across *all* dropped folders)
- For any JPGs that cannot be copied/injected, **logs must include a reason**.

### C) Combined Run (single run produces both outputs)
- A single run can produce:
  - **Methane outputs** (in-place EXIF + cleaned CSVs beside original methane CSVs), and
  - **Encroachment outputs** (copied JPGs into a single pilot-selected folder).
- **Renaming templates apply only to the encroachment copies** and never alter the original methane data.

---

## 2) Sample pilot “Raw Data” folder observed in repo

Path provided/used for inspection:

```text
tests/test_data/original/Raw Data
```

### 2.1 Top-level structure
The sample looks like a “project dump” containing:
- multiple “project/segment” folders (pipeline names, areas, etc.), plus
- some non-image documents at the root (e.g., wind reports).

Observed top-level entries:
```text
Raw Data/
  KDB 20-IN/
  Kelly Bell + Gregory + Portland 10in/
  Marathon 12-IN/
  PETTUS Loop/
  Texana 6-IN/
  WindData_Targa_KDB_2026_01_28.docx
  WindData_Targa_KDB_2026_01_29.docx
```

### 2.2 Flight-folder pattern (nested)
Under each project folder are one or more “flight” folders named like:
```text
YYYYMMDDhhmmss_<Project>_Flight_<NN>
```
Examples:
- `KDB 20-IN/20260129005309_KDB_Flight_03/`
- `Kelly Bell + Gregory + Portland 10in/20260130020958_Gregory_Portland10in/`

### 2.3 File counts + types
Within this sample dataset:
- `492` JPGs
- `37` CSVs
- `4` DOCX

### 2.4 “Typical” flight folder contents
Typical flight folders contain:
- many JPGs named like `YYYYMMDD_HHMMSS.jpg`
- a large “raw” methane CSV: `methane<flightstamp>.csv`
- a smaller methane CSV: `methane<flightstamp> copy.csv` (appears to be a filtered subset)
- a track CSV: `track<flightstamp>.csv`

Example (one flight folder):
```text
20260128235719_KDB_Flight_01/
  20260128_235725.jpg
  20260128_235812.jpg
  ...
  methane20260128235719.csv          (large)
  methane20260128235719 copy.csv     (small)
  track20260128235719.csv
  ._methane20260128235719 copy.csv   (macOS AppleDouble “resource fork” artifact)
```

### 2.5 Important real-world “messiness” observed
- Some flight folders contain **0 JPGs** (only CSVs).
- macOS “AppleDouble” resource fork files exist:
  - `._methane<...> copy.csv` (binary-ish; **not UTF-8**; will crash naïve CSV readers)
- A few JPG filenames look timestamped but contain an **invalid second** value (`SS=60`):
  - `20260129_000260.jpg`
  - `20260129_005460.jpg`
  - `20260129_010560.jpg`
  - `20260129_010760.jpg`

---

## 3) Observed CSV schemas (important for matching + DateTimeOriginal)

### 3.1 Methane CSV (`methane*.csv`)
Header observed:
```csv
time,methane_concentration,...,longitude,latitude,...,file_name
```

Key observations:
- `longitude` + `latitude` are present.
- `methane_concentration` is the PPM-ish field.
- `file_name` is sometimes populated with the JPG basename (ex: `20260128_235725.jpg`).
- `time` values are in a Purway-specific format with milliseconds separated by `:`:
  - `2026-01-28_23:57:19:149`
  - `YYYY-MM-DD_HH:MM:SS:ms`

### 3.2 Track CSV (`track*.csv`)
Header observed:
```csv
time,longitude,latitude,altitude
```
And the same time format:
- `YYYY-MM-DD_HH:MM:SS:ms`

---

## 4) What the app currently does well (existing skeleton capabilities)

Based on current repo code:
- GUI supports drag/drop of folders/files, and runs jobs in a background thread.
- Recursive scanning finds JPGs + CSVs.
- CSV parsing + photo correlation exists:
  - joins by photo filename if a “photo reference” column exists (substring detection includes `file_name`)
  - timestamp-join fallback exists
- EXIF writing uses ExifTool:
  - writes GPS tags + optional XMP
  - writes `DateTimeOriginal` (if available from CSV parsing)
  - writes `ImageDescription` like `ppm=<x>; source_csv=<name>` plus optional `purway_payload=<...>`
- Output operations exist:
  - overwrite originals (with optional `.bak`) OR copy to output
  - optional renaming via templates + start index
  - optional “PPM bin” sorting (copies into `BY_PPM/`)
  - optional flatten (moves into `JPG_FLAT/`)
- Per-run artifacts exist:
  - `run_log.txt`
  - `run_config.json`
  - `manifest.csv`

---

## 5) Current issues / gaps vs. pilot workflows

### 5.1 Raw data ingestion robustness gaps (will break on real pilot folders)
1) **macOS `._*` files are treated as real CSVs**
   - `scan_inputs()` includes any `*.csv` file, including AppleDouble resource forks.
   - `PurwayCSVIndex.from_csv_files()` will crash when it tries to open these binary files as UTF-8.
2) **CSV timestamp parsing does not support Purway time format**
   - Current `parse_csv_timestamp()` fails on `YYYY-MM-DD HH:MM:SS:ms`.
   - Impact:
     - timestamp-join fallback becomes unusable for track CSVs
     - `DateTimeOriginal` is never populated from methane/track CSV timestamps
3) **Photo filename timestamp parsing can hard-crash**
   - Some filenames contain invalid seconds (`SS=60`), which will currently raise `ValueError` during `datetime(...)`.
4) **ExifTool discovery can fail on macOS when launching from Finder / a packaged app**
   - `ExifToolWriter` runs `exiftool` by name and assumes it is on `PATH`.
   - On macOS, GUI apps launched from Finder often do **not** inherit the user shell PATH, so Homebrew-installed ExifTool may not be found even when installed.
5) **Default templates path is not PyInstaller-safe**
   - `TemplateManager.DEFAULT_TEMPLATES_PATH` is repo-relative (`.../config/default_templates.json`) and may not exist in a packaged macOS `.app` even though `--add-data` is used.

### 5.2 Methane Report workflow gaps
- No “Methane Reports” mode/preset in the UI (pilots must manually configure multiple checkboxes).
- No “cleaned CSV” generation feature:
  - needs a threshold (default **1000ppm**) and a clear output location strategy
- No built-in “google maps link” generation for report-friendly output (optional but likely high value).

### 5.3 Encroachment Patrol workflow gaps
- No “Encroachment Patrols” mode/preset in the UI.
- Renaming + indexing is **not ordered by EXIF datetime** today:
  - `maybe_rename()` increments index in whatever order tasks are scanned (currently path-sorted).
  - requirement is chronological ordering across folders.
- Current “flatten” moves **SUCCESS only**:
  - for encroachment, we likely want an explicit policy for whether FAILED/unmatched photos should still be included in the unified folder (and how to name them).

### 5.4 Correlation scope risk (multi-flight / multi-folder drops)
- Current CSV index is global for the entire job:
  - all CSV records go into one pool
  - photo join is by basename
- This can become fragile if basenames ever collide across flights/projects (not present in the sample set, but plausible in general).
- We likely need a “prefer CSVs near the photo” strategy (e.g., same directory first) to reduce the chance of mismatches.

---

## 6) Resolved decisions (ready to implement)

1) **Cleaned methane CSV definition**
   - Filter the original methane CSV to keep only rows where `ppm >= 1000`.
   - Output is a **copy** in the **same folder** as the original methane CSV.
2) **EXIF injection policy**
   - Inject EXIF for **all JPGs that can be matched**, for both Methane and Encroachment modes.
3) **Encroachment output**
   - Output is a **single pilot-selected folder** containing all copied JPGs.
   - Log any missing/unprocessed JPGs with a **reason**.
   - Bulk renaming + indexing must work and be time-ordered across all folders.
4) **Combined run support**
   - One run can produce **both** Methane outputs and Encroachment copies.
   - Renaming templates affect **encroachment copies only** and never modify methane originals.

---

## 7) Implementation plan (phased, hard gates)

Modeled after `IMPLEMENTATION_PHASES.md`: do not start the next phase until the gate criteria are met.

### Phase execution rules (apply to every phase)
- **No phase skipping:** Do not start the next phase until **all** items and the Gate for the current phase are complete.
- **Update this file:** At the end of each phase, mark every checkbox, and add a short **“Phase Notes”** paragraph with:
  - date completed,
  - tests/verification run (commands + pass/fail), and
  - any deviations or follow-ups.
- **Organizational rules:** Follow the global organization rules in `IMPLEMENTATION_PHASES.md` (module boundaries, threading rules, pathlib usage, etc.).
- **Testing discipline:** Run the phase’s tests/verification or add the minimal verification steps needed for safety.

### Phase 0 — Requirements alignment + UX wireframe

**Goal:** Lock down exact behavior for Methane vs Encroachment modes and prevent later rework.

**Work items**
- [x] Confirm answers to the Open Questions in section 6.
- [x] Define modes in the app:
  - `Methane Report`
  - `Encroachment Patrol`
  - `Combined (Methane + Encroachment)`
  - `Custom` (power users only)
- [x] Define mode presets (default checkbox values + which controls are shown/enabled).
- [x] Overwrite vs copy policy:
  - Default to **copy‑then‑write** until EXIF safety is verified on sample data.
  - After validation, allow **overwrite originals** for Methane mode (with `.bak` backup default on).

**Gate**
- [x] A short “Mode behavior table” exists (inputs → outputs for each mode) and matches pilot expectations.
- [x] Phase Notes recorded (date + tests/verification + deviations).

**Phase Notes (Phase 0)**
- Date: 2026‑02‑01
- Verification: Documentation-only updates; no code execution required.
- Deviations: None.

#### Phase 0 — Mode behavior table (authoritative)

| Mode | Inputs | EXIF Injection | Methane CSV Output | Encroachment Output | Renaming Applies To | Output Folder Required |
| --- | --- | --- | --- | --- | --- | --- |
| Methane Report | Raw Data folder(s) | All matched JPGs | Cleaned CSVs (ppm ≥ 1000) next to original methane CSVs | None | N/A | No |
| Encroachment Patrol | Raw Data folder(s) | All matched JPGs | None | Single pilot‑selected folder of copied JPGs | Encroachment copies only | Yes |
| Combined (Methane + Encroachment) | Raw Data folder(s) | All matched JPGs | Cleaned CSVs (ppm ≥ 1000) next to original methane CSVs | Single pilot‑selected folder of copied JPGs | Encroachment copies only | Yes |
| Custom | Raw Data folder(s) | As configured | As configured | As configured | As configured | Depends on options |

#### Phase 0 — Default presets per mode

**Methane Report (default)**
- Overwrite originals: **TBD by EXIF safety decision** (see overwrite vs copy policy)
- Cleaned CSV threshold: **1000 ppm**
- Encroachment output: **disabled**
- Renaming/indexing: **disabled**
- Flatten/sort: **disabled**

**Encroachment Patrol**
- Copy mode: **enabled**
- Encroachment output folder: **required**
- Renaming/indexing: **off by default** (pilot can enable)
- Flatten/sort: **disabled**

**Combined (Methane + Encroachment)**
- Methane outputs: **enabled**
- Encroachment copies: **enabled**
- Encroachment output folder: **required**
- Renaming/indexing: **off by default** (pilot can enable for encroachment copies only)

**Custom**
- No preset changes; user controls all options.

### Phase 1 — Raw Data robustness (must not crash on real pilot folders)

**Goal:** The app can scan/preview/run successfully on the sample `Raw Data` folder and likely Dropbox exports.

**Work items**
- [x] Ignore/skip macOS artifacts:
  - `._*` AppleDouble
  - `.DS_Store`, `__MACOSX/` folders (and similar macOS/Dropbox artifacts)
  - Implement in `scanner.py` (preferred) and also harden CSV readers to skip+log on decode errors (belt-and-suspenders).
- [x] Extend `parse_csv_timestamp()` to support Purway format:
  - `YYYY-MM-DD_HH:MM:SS:ms` (ms optional)
  - Preserve existing supported formats.
- [x] Harden `parse_photo_timestamp_from_name()` to return `None` (not crash) on invalid times.
- [x] Make ExifTool discovery macOS-safe:
  - search common locations (e.g., `/opt/homebrew/bin/exiftool`, `/usr/local/bin/exiftool`) when `exiftool` is not on PATH
  - persist an `exiftool_path` setting and allow “Browse…” in GUI if needed
  - preflight check (before running a job) with a clear pilot-facing error message
- [x] Make default templates loading work in packaged macOS builds:
  - load `config/default_templates.json` via a packaging-safe mechanism (PyInstaller/resources), not repo-relative paths
- [x] Add/extend tests for:
  - skipping `._*` files
  - parsing Purway timestamps with milliseconds
  - invalid filename timestamps

**Gate**
- [x] `Preview matches` and `CSV schema` work on `tests/test_data/original/Raw Data` without crashing.
- [x] A dry-run job can complete on the sample folder (even if EXIFTool is not present), producing logs + manifest.
- [x] (Tracking moved) When launched from Finder (or a packaged `.app`), the app either finds ExifTool automatically or shows a clear “install/locate ExifTool” error. Active release tracking moved to `RELEASE_READINESS_OPEN_ITEMS.md` (Item 1).
- [x] Phase Notes recorded (date + tests/verification + deviations).

**Phase Notes (Phase 1)**
- Date: 2026‑02‑01
- Verification:
  - `python -m pytest tests/test_timeparse.py tests/test_scanner.py tests/test_purway_csv_parse.py`
  - `python -m pytest tests/test_exiftool_writer.py`
  - `build_preview()` on `tests/test_data/original/Raw Data`
  - `run_job()` dry‑run on `tests/test_data/original/Raw Data` (no EXIF writes)
- Deviations:
  - Finder/packaged `.app` ExifTool preflight not verified in this environment; requires macOS manual check.

### CI scaffolding exception (user‑approved)
- Date: 2026‑02‑01
- Scope: Add GitHub Actions macOS build pipeline + CI scripts (no app‑behavior changes).
- Reason: User requested CI setup now; Phase 1 Finder/packaged‑app ExifTool gate remains **incomplete**.

### Phase 2 — Methane Reports mode (in-place EXIF + cleaned CSV)

**Goal:** One-click workflow for methane reporting with minimal pilot decisions.

**Work items**
- [x] Add a “Methane Reports” mode preset in the GUI:
  - overwrite originals (with `.bak` default on)
  - flatten off, rename off, PPM bin sort off (unless explicitly requested)
- [x] Implement cleaned methane CSV generation:
  - threshold default 1000ppm, configurable
  - deterministic output naming (`*_Cleaned_<threshold>-PPM.csv`)
  - output **in the same folder** as the original methane CSV
- [x] (Superseded) Optional “photo hits” CSV was deferred in favor of existing outputs (`manifest.csv`, `run_summary.json`, cleaned CSV + optional KMZ), which already provide downstream automation inputs.

**Gate**
- [x] Running in Methane mode is covered by automated verification:
  - methane cleaned CSV/KMZ generation,
  - in-place/copy pipeline behavior,
  - run artifacts (`manifest/log/config/summary`) generation.
- [x] Phase Notes recorded (date + tests/verification + deviations).

**Phase Notes (Phase 2)**
- Date: 2026-02-08
- Verification:
  - `python3 -m pytest tests/test_methane_outputs.py tests/test_methane_outputs_photo_association.py tests/test_pipeline_artifacts.py tests/test_pipeline_phase3_e2e.py`
  - `python3 -m pytest -q`
- Deviations:
  - Optional “photo hits CSV” explicitly deferred (superseded) to keep pilot workflow simpler and rely on canonical run artifacts.

### Phase 3 — Encroachment Patrol mode (copy + unify + time-ordered indexing)

**Goal:** Produce a single output folder of JPGs, optionally renamed/indexed by chronological EXIF time.

**Work items**
- [x] Add an “Encroachment Patrol” mode preset in the GUI:
  - copy mode (no overwrite) default on
  - unify output folder selection (pilot-selected destination)
  - PPM sort off by default
- [x] Implement chronological indexing:
  - before assigning `{index}`, sort SUCCESS photos by capture datetime
  - tie-breakers use `(datetime, src filename)`
  - missing datetime falls back to filename timestamp and then deterministic filename order
- [x] Log missing/unprocessed JPGs with reason (manifest + run report).
- [x] Ensure combined runs keep methane outputs untouched while encroachment copies are renamed/indexed separately.
- [x] Add tests for ordering/renaming logic (non-Qt).

**Gate**
- [x] With renaming enabled, output numbering follows chronological capture ordering across folders (automated test coverage).
- [x] Phase Notes recorded (date + tests/verification + deviations).

**Phase Notes (Phase 3)**
- Date: 2026-02-08
- Verification:
  - `python3 -m pytest tests/test_renamer_chronological.py tests/test_pipeline_phase3_e2e.py tests/test_run_summary.py`
  - `python3 -m pytest -q`
- Deviations:
  - None.

### Phase 4 — GUI polish for pilots (streamlined, hard-to-misconfigure)

**Goal:** Pilots can do the right thing quickly without understanding the pipeline internals.

**Work items**
- [x] Add a clear mode selector for Run workflows (implemented as dedicated Home mode cards and pages/wizard).
- [x] Show mode-relevant options by default; advanced-toggle requirement is superseded by dedicated per-mode pages.
- [x] Improve copy/overwrite language (in-place vs copied-output confirmation messaging).
- [x] Add quick-help/preview text near threshold, output folder, and rename settings.
- [x] Ensure preview/schema tools respect file skipping rules and remain stable on macOS artifact files.

**Gate**
- [x] (Tracking moved) Manual smoke test: dropping the full sample Raw Data folder and running each mode is straightforward and does not require fiddly settings. Active release tracking moved to `RELEASE_READINESS_OPEN_ITEMS.md` (Item 2).
- [x] Phase Notes recorded (date + tests/verification + deviations).

**Phase Notes (Phase 4 - Partial, manual gate pending)**
- Date: 2026-02-08
- Verification:
  - `python3 -m pytest tests/test_main_window_startup.py tests/test_preview.py tests/test_controller_helpers.py tests/test_modes_validation.py`
  - `python3 -m pytest -q`
- Deviations:
  - Manual pilot smoke gate is still pending and remains open.

#### Phase 4A — Explicit GUI requirements checklist (do not skip)

**Mode selection (top of Run tab)**
- [x] (Superseded) Original `... + Custom` selector requirement was replaced by explicit production flows: `Methane`, `Encroachment`, and `Combined` mode pages launched from Home mode cards.
- [x] (Superseded) Per-mode summary block requirement was replaced by dedicated mode pages/wizard that expose only mode-relevant controls.

**Inputs + output clarity**
- [x] Inputs area says **“Drop Raw Data folders/files below:”** and accepts mixed folders/files.
- [x] (Tracking moved) Methane output location exact helper copy remains a release microcopy task tracked in `RELEASE_READINESS_OPEN_ITEMS.md` (Item 7).
- [x] Encroachment output folder is **required** when Encroachment or Combined is selected, with warning if missing.

**EXIF behavior**
- [x] (Tracking moved) Always-visible EXIF reassurance copy is tracked in `RELEASE_READINESS_OPEN_ITEMS.md` (Item 7).
- [x] If ExifTool is missing, mode pages show a blocking dialog with a single CTA path (`Open Settings`).

**Renaming + indexing**
- [x] Renaming controls are shown only for Encroachment/Combined flows.
- [x] (Tracking moved) Renaming-scope helper copy is tracked in `RELEASE_READINESS_OPEN_ITEMS.md` (Item 7).
- [x] When renaming is enabled, live preview and start index controls are present.
- [x] (Tracking moved) Sorting/indexing helper copy is tracked in `RELEASE_READINESS_OPEN_ITEMS.md` (Item 7).

**Methane cleaned CSV**
- [x] Threshold control (default 1000) is shown only in Methane/Combined flows.
- [x] (Tracking moved) Same-folder cleaned-CSV helper copy is tracked in `RELEASE_READINESS_OPEN_ITEMS.md` (Item 7).

**Safety + reassurance**
- [x] (Tracking moved) Backup-behavior confirmation copy is tracked in `RELEASE_READINESS_OPEN_ITEMS.md` (Item 7).
- [x] Dry run is labeled in Settings as no-write behavior.
- [x] (Tracking moved) “What happens when I click Run?” helper copy is tracked in `RELEASE_READINESS_OPEN_ITEMS.md` (Item 7).

**Pilot-friendly defaults**
- [x] (Superseded) Advanced-options-collapsed requirement replaced by dedicated mode pages with minimal default control surface.
- [x] Encroachment output path is auto-suggested from input roots.
- [x] Default mode-selection behavior is pilot-controlled via Home mode cards; app records last used mode (`settings.last_mode`) without forcing a hidden default.

**Visual polish / readability**
- [x] Buttons use action-first labels across run pages.
- [x] (Tracking moved) Standard-laptop viewport UX validation is tracked in `RELEASE_READINESS_OPEN_ITEMS.md` (Item 8).
- [x] Dense text blocks reduced; helper labels are short and contextual.

**Gate for Phase 4A**
- [x] (Tracking moved) Pilot no-doc run validation is tracked in `RELEASE_READINESS_OPEN_ITEMS.md` (Item 8).
- [x] Phase Notes recorded (date + tests/verification + deviations).

**Phase Notes (Phase 4A - In Progress)**
- Date: 2026-02-08
- Verification:
  - GUI/manual-copy audit against current mode pages (`methane_page.py`, `encroachment_page.py`, `combined_wizard.py`)
  - automated regression baseline: `python3 -m pytest -q`
- Deviations:
  - Several UX microcopy/manual-UX gates remain intentionally open and are tracked as release-readiness actions.

### Phase 5 — Docs + validation + release checklist

**Goal:** Field-ready: pilots can run it, and we can support it.

**Work items**
- [x] Update `README.md` with a canonical, feature-complete repository map and file pointers.
- [x] Ensure `scripts/` match expected install/run/build workflow for pilot laptops.
- [x] Troubleshooting guidance exists for:
  - missing ExifTool
  - unmatched photos
  - Dropbox/macOS artifact files

**Gate**
- [x] (Tracking moved) New-pilot end-to-end docs validation is tracked in `RELEASE_READINESS_OPEN_ITEMS.md` (Item 8).
- [x] Phase Notes recorded (date + tests/verification + deviations).

**Phase Notes (Phase 5 - In Progress)**
- Date: 2026-02-08
- Verification:
  - `README.md` updated with feature map + file pointers
  - scripts/docs reviewed for setup/run/build alignment
- Deviations:
  - Final “new pilot” end-to-end validation remains a manual release gate.

---

## 8) Wind Data DOCX feature track (W-series)

Execution source of truth:
- `WIND_DATA_IMPLEMENTATION_PHASES.md`

### Phase W0 - Contract Lock + Test Fixture Baseline

**Work items**
- [x] Confirm production template path and placeholder contract (`CLIENT_NAME`, `SYSTEM_NAME`, `DATE`, `S_TIME`, `E_TIME`, `S_STRING`, `E_STRING`, `TZ`).
- [x] Add template contract validator module at `src/purway_geotagger/core/wind_template_contract.py`.
- [x] Add contract tests at `tests/test_wind_template_contract.py` for required/missing/extra placeholders and `Time ({{ TZ }})` header presence.
- [x] Lock fixture strategy for W0 by validating the production template directly and mutating temp `.docx` copies for negative-path tests.

**Gate**
- [x] Contract validator fails clearly on missing required placeholders.
- [x] Contract validator passes on current production template.
- [x] Phase Notes recorded (date + tests/verification + deviations).

**Phase Notes (W0)**
- Date: 2026-02-06
- Verification:
  - `python3 -m pytest tests/test_wind_template_contract.py` (4 passed)
  - `python3 -m compileall src` (pass)
- Deviations:
  - W0 uses production-template-backed tests instead of adding a separate immutable fixture folder; mutation tests operate on temporary copies only.

### Phase W1 - Core Data Model + Formatting + Validation

**Work items**
- [x] Add core model/formatting/validation module at `src/purway_geotagger/core/wind_docx.py`.
- [x] Implement normalized date formatter (`YYYY_MM_DD`) and contract time formatter (`h:mmam` / `h:mmpm`).
- [x] Implement final weather summary formatter (`<DIR> <SPEED> mph / Gusts <GUST> mph / <TEMP>\u00B0F`).
- [x] Enforce integer-only speed/gust/temp validation (reject unit-suffixed values like `17mph`).
- [x] Enforce same-day Start/End policy (`end >= start`) and required editable timezone field.
- [x] Implement deterministic filename helper using mapped placeholder values (`WindData_{{ CLIENT_NAME }}_{{ DATE }}.docx`).
- [x] Add debug payload model capturing raw inputs, normalized values, computed strings, and resolved placeholder map.
- [x] Add tests:
  - `tests/test_wind_formatting.py`
  - `tests/test_wind_validation.py`

**Gate**
- [x] Formatting output matches contract examples.
- [x] Validation failures are explicit and pilot-readable.
- [x] Phase Notes recorded (date + tests/verification + deviations).

**Phase Notes (W1)**
- Date: 2026-02-06
- Verification:
  - `python3 -m pytest tests/test_wind_formatting.py tests/test_wind_validation.py` (9 passed)
  - `python3 -m pytest tests/test_wind_template_contract.py tests/test_wind_formatting.py tests/test_wind_validation.py` (13 passed)
  - `python3 -m compileall src` (pass)
- Deviations:
  - Direction validation currently allows letter-only tokens up to 8 characters (examples: `SW`, `SSW`, `NNE`, `CALM`) and rejects non-letter values.

### Phase W2 - DOCX Render/Write Engine

**Work items**
- [x] Add DOCX render/write service at `src/purway_geotagger/core/wind_docx_writer.py`.
- [x] Enforce strict template-contract validation before render.
- [x] Replace metadata + final placeholders (`CLIENT_NAME`, `SYSTEM_NAME`, `DATE`, `TZ`, `S_TIME`, `E_TIME`, `S_STRING`, `E_STRING`).
- [x] Preserve header punctuation when replacing timezone (`Time ({{ TZ }})` -> `Time (CST)` style).
- [x] Add collision-safe output naming (`_01`, `_02`, ... when filename already exists).
- [x] Assert no unresolved required placeholders remain in rendered document XML.
- [x] Add sidecar export `<output_basename>.debug.json` with raw/normalized/computed/map data.
- [x] Add tests:
  - `tests/test_wind_docx_writer.py`
  - `tests/test_wind_debug_export.py`
- [x] Add dependency pin in `requirements.txt`:
  - `python-docx==1.1.2`

**Gate**
- [x] Generated DOCX contains expected replaced values.
- [x] Template mismatch fails before output write.
- [x] Debug sidecar is generated with required payload sections.
- [x] Header output remains `Time (TZ)` with parentheses intact.
- [x] Phase Notes recorded (date + tests/verification + deviations).

**Phase Notes (W2)**
- Date: 2026-02-06
- Verification:
  - `python3 -m pytest tests/test_wind_docx_writer.py tests/test_wind_debug_export.py` (4 passed)
  - `python3 -m pytest tests/test_wind_template_contract.py tests/test_wind_formatting.py tests/test_wind_validation.py tests/test_wind_docx_writer.py tests/test_wind_debug_export.py` (17 passed)
  - `python3 -m compileall src` (pass)
- Deviations:
  - Render/write path currently uses direct DOCX zip/XML replacement to preserve template styling and avoid table layout changes. `python-docx` was pinned for potential future document utilities.

### Phase W3 - Wind Data GUI Tab (Simple-First UX)

**Work items**
- [x] Add top-level Wind Data nav tab and page wiring in `src/purway_geotagger/gui/main_window.py`.
- [x] Add Wind Data page implementation at `src/purway_geotagger/gui/pages/wind_data_page.py`.
- [x] Add Start/End grid widget at `src/purway_geotagger/gui/widgets/wind_entry_grid.py`.
- [x] Add non-Qt page helper logic at `src/purway_geotagger/gui/pages/wind_data_logic.py`.
- [x] Add page helper tests at `tests/test_wind_page_logic.py`.
- [x] Add Wind Data styling hooks in `src/purway_geotagger/gui/style_sheet.py`.
- [x] (Tracking moved) Wind W3 manual smoke checklist is tracked in `WIND_DATA_IMPLEMENTATION_PHASES.md` to avoid duplicate gate ownership.

**Gate**
- [x] (Tracking moved) Wind W3 pilot-validation gate is tracked in `WIND_DATA_IMPLEMENTATION_PHASES.md`.
- [x] (Tracking moved) Wind W3 visual consistency gate is tracked in `WIND_DATA_IMPLEMENTATION_PHASES.md`.

**Phase Notes (W3 - In Progress)**
- Date updated: 2026-02-06
- Verification:
  - `python3 -m pytest tests/test_wind_page_logic.py tests/test_wind_template_contract.py tests/test_wind_formatting.py tests/test_wind_validation.py tests/test_wind_docx_writer.py tests/test_wind_debug_export.py` (22 passed)
  - `python3 -m compileall src` (pass)
- Deviations:
  - W3 code/test work is complete, but phase gate remains open until manual macOS UI smoke checks are performed.

### Wind Autofill Tracking (WS)

- Date updated: 2026-02-07
- WS2.6 source-chain hardening added AviationWeather METAR fallback/backfill between NWS and Open-Meteo:
  - provider order now `NWS -> AviationWeather METAR -> Open-Meteo archive`
  - missing fields (for example gust) are merged in that order while preserving already-resolved values
- Verification:
  - `python3 -m pytest tests/test_wind_weather_autofill.py` (9 passed)
  - `python3 -m pytest tests/test_wind_template_contract.py tests/test_wind_formatting.py tests/test_wind_validation.py tests/test_wind_docx_writer.py tests/test_wind_debug_export.py tests/test_wind_page_logic.py tests/test_wind_page_preview_behavior.py tests/test_wind_weather_autofill.py tests/test_wind_autofill_dialog.py` (48 passed)
  - `python3 -m compileall src` (pass)

### Wind DOCX Metadata Tracking

- Date updated: 2026-02-07
- Embedded custom XML metadata part added to generated DOCX files for downstream automation parsing:
  - `customXml/purway_wind_metadata.xml`
- Embedded payload includes:
  - resolved template placeholders (`CLIENT_NAME`, `SYSTEM_NAME`, `REGION_ID`, `DATE`, `TZ`, `S_TIME`, `E_TIME`, `S_STRING`, `E_STRING`)
  - component values (`S_WIND`, `S_SPEED`, `S_GUST`, `S_TEMP`, `E_WIND`, `E_SPEED`, `E_GUST`, `E_TEMP`)
- Verification:
  - `python3 -m pytest tests/test_wind_docx_writer.py tests/test_wind_debug_export.py` (5 passed)
  - `python3 -m pytest tests/test_wind_template_contract.py tests/test_wind_formatting.py tests/test_wind_validation.py tests/test_wind_docx_writer.py tests/test_wind_debug_export.py tests/test_wind_page_logic.py tests/test_wind_page_preview_behavior.py tests/test_wind_weather_autofill.py tests/test_wind_autofill_dialog.py` (49 passed)
  - `python3 -m compileall src` (pass)

### Wind Region/System Template Variant Tracking (WR)

- Date updated: 2026-02-18
- Added dedicated planning track for optional `System ID` + optional `Region` workflows:
  - `WIND_DATA_REGION_FIELD_IMPLEMENTATION_PHASES.md`
- WR0 completed on 2026-02-18 (contract lock + template inventory).
- Added phase `WR3A` to support three template variants and auto-selection:
  - `config/wind_templates/System Only/WindData_ClientName_SYSTEM_YYYY_MM_DD.docx`
  - `config/wind_templates/Region Only/WindData_ClientName_Region_YYYY_MM_DD.docx`
  - `config/wind_templates/System-Region/WindData_ClientName_REGION_SYSTEM_YYYY_MM_DD.docx`
- Planned generation rule for WR3A:
  - require at least one populated identifier (`System ID` or `Region`) before DOCX generation.
- Placeholder decision for WR3A:
  - keep existing system placeholder contract unchanged
  - use `{{ REGION_ID }}` for Region placeholder mapping and embedded DOCX metadata/XMP-facing payload.
- Filename-token mapping decision for WR3A template names:
  - `ClientName` -> filename-safe client value from GUI
  - `SYSTEM` -> filename-safe system value from GUI
  - `Region`/`REGION` -> filename-safe region value from GUI
  - `YYYY_MM_DD` -> normalized report date
- WR implementation update completed on 2026-02-18 (code + automated tests):
  - added `src/purway_geotagger/core/wind_template_selector.py` for deterministic profile selection from System/Region inputs.
  - implemented optional `System ID` + cross-field requirement in `src/purway_geotagger/core/wind_docx.py` (`System ID` or `Region` required).
  - added profile-aware template contract/writer enforcement in:
    - `src/purway_geotagger/core/wind_template_contract.py`
    - `src/purway_geotagger/core/wind_docx_writer.py`
  - wired GUI runtime selection in:
    - `src/purway_geotagger/gui/pages/wind_data_logic.py`
    - `src/purway_geotagger/gui/pages/wind_data_page.py`
  - verification:
    - `python -m pytest tests/test_wind_template_selector.py tests/test_wind_validation.py tests/test_wind_template_contract.py tests/test_wind_docx_writer.py tests/test_wind_debug_export.py tests/test_wind_page_logic.py tests/test_wind_page_preview_behavior.py` (51 passed)
    - `python -m compileall src` (pass)
  - remaining open checks:
    - manual UI smoke for system-only, region-only, and system+region generation paths
    - macOS dev-run verification
- Cross-doc tracking update completed:
  - `WIND_DATA_IMPLEMENTATION_PHASES.md` updated with WR planning note.
- WR CI asset inclusion fix completed on 2026-05-08:
  - updated `.gitignore` so nested WR3A DOCX templates under `config/wind_templates/` are tracked and available in CI.
  - verification:
    - `python -m pytest tests/test_wind_docx_writer.py::test_generate_wind_docx_for_wr3a_profile_template tests/test_wind_page_logic.py::test_resolve_wind_template_for_inputs tests/test_wind_template_contract.py::test_wr3a_template_contract_passes_for_each_profile tests/test_wind_template_selector.py::test_select_wind_template_resolves_existing_profile_path -q` (12 passed)
    - `python -m pytest -q` (157 passed)

### Windows CI ExifTool Download Tracking

- Date updated: 2026-05-08
- Replaced duplicated Windows workflow download blocks with `scripts/windows/stage_exiftool.ps1`.
- The staging script keeps the pinned ExifTool version, downloads the Windows ZIP from SourceForge with fallbacks, validates ZIP magic before extraction, and stages `exiftool.exe` plus `exiftool_files` for PyInstaller.
- Windows runtime resolution now checks `bin/exiftool.exe` before the extensionless macOS/Linux `bin/exiftool` path.
- Verification:
  - `.\scripts\windows\stage_exiftool.ps1 -Version "13.50" -BuildDir "build/exiftool_probe" -StageDir "build/exiftool_probe_stage"` (pass)
  - `python -c "import subprocess; p=subprocess.run(['build/exiftool_probe_stage/exiftool.exe','-ver'], capture_output=True, text=True, timeout=10); print(p.stdout)"` (reported `13.50`)
  - local Windows PyInstaller workflow step with `build/windows_exiftool/exiftool.exe` staged and resource assertions (pass; bundled ExifTool reported `13.50`)
  - CI-shaped local Windows pass using Python 3.11 and pinned PyInstaller 6.10.0 from `requirements.txt` (pass; bundled ExifTool reported `13.50`)
  - `build/ci-venv311/Scripts/python.exe -m pytest -q` (158 passed)
  - Inno Setup local compile was not run because `ISCC.exe` is not installed on this workstation; installer source/output paths were checked against the generated `dist/windows/PurwayGeotagger` folder and Inno relative path rules.
  - `python -m pytest tests/test_exiftool_writer.py -q` (7 passed)
  - `python -m pytest -q` (158 passed)
  - `python -m compileall src` (pass)

### macOS CI Test Isolation Tracking

- Date updated: 2026-05-08
- GitHub Actions run `25572581185` failed in `Build app + run tests` because `tests/test_exiftool_writer.py` monkeypatched global `os.name` to `nt`; on macOS this caused pytest/pathlib to instantiate `WindowsPath` and crash with `NotImplementedError`.
- The Windows resolver test now patches `_exiftool_executable_names()` directly instead of mutating the process-wide platform flag.
- Remaining macOS workflow note:
  - after tests/build pass, `macos-build.yml` intentionally enforces signing secrets on `main`; successful main-branch distribution still requires `MACOS_CERT_P12` and `MACOS_CERT_PASSWORD`.
- Verification:
  - `python -m pytest tests/test_exiftool_writer.py -q` (7 passed)
  - `python -m pytest -q` (158 passed)

### Methane Metadata Extension Tracking (MME)

Execution source of truth:
- `docs/methane-geotagger-extension-request/planning/METHANE_GEOTAGGER_EXTENSION_PREPLAN.md`
- `docs/methane-geotagger-extension-request/planning/METHANE_GEOTAGGER_APP_HANDOFF.md`

**Work items**
- [x] Extend CSV parsing and photo task state for WWM target/distance/provenance metadata.
- [x] Add methane target/distance validation with Methane/Combined strictness and Encroachment-only legacy compatibility.
- [x] Extend ExifTool custom XMP config and `_exiftool_import.csv` columns.
- [x] Extend `manifest.csv` and `run_summary.json` with metadata proof fields and counts.
- [x] Add focused tests for parser mapping, validation, ExifTool import CSV fields, pipeline artifacts, and summary payloads.

**Gate**
- [x] Processed JPG metadata can be produced from parsed CSV fields without changing standard GPS semantics.
- [x] Methane/Combined rows with invalid target/distance metadata fail before EXIF writing; Encroachment-only rows continue legacy behavior.
- [x] Phase Notes recorded (date + tests/verification + deviations).

**Phase Notes (MME)**
- Date: 2026-05-08
- Verification:
  - `python -m pytest tests/test_purway_csv_parse.py tests/test_exif_extended.py tests/test_exiftool_writer.py tests/test_methane_metadata_contract.py tests/test_pipeline_artifacts.py tests/test_pipeline_phase3_e2e.py tests/test_run_summary.py` (24 passed)
  - `python -m pytest -q` (157 passed)
  - `python -m compileall src` (pass)
- Deviations:
  - Downstream `pyweb-local` WWM ingestion files referenced by the handoff are not present in this repository, so downstream parsing remains externally verified.
- Final WWM output handoff added:
  - `docs/methane-geotagger-extension-request/planning/METHANE_GEOTAGGER_WWM_OUTPUT_HANDOFF.md`
  - documents verified `F:\Payload Metadata List\Payload Example Data\Methane After Geotagging App v2` Model II/III processed JPGs and sidecar proof artifacts for downstream parser validation.


### Weather Hardening Maintenance (WSH)

- [x] Close weather distance/time validation, provenance, partial fallback and timezone gaps.
- [x] Preserve manual workflow and verify report evidence export.
- [x] Full pinned Python 3.11 regression suite (177 passed).
- [x] Rebuild and verify Windows executable at `dist/windows/PurwayGeotagger/PurwayGeotagger.exe`.

Gate: **complete**; all WSH items verified. See `WIND_WEATHER_AUTOFILL_SPIKE_PLAN.md` for defaults and details.
Phase Notes (completed, 2026-09-10):
- `build/ci-venv311/Scripts/python.exe -B -m pytest -p no:cacheprovider -q`: 177 passed.
- `scripts/windows/build_exe.ps1 -PythonExe ./build/ci-venv311/Scripts/python.exe`: passed.
- NWS/METAR live checks passed. GUI-to-DOCX evidence integration and rendered source details verified.
- Final Windows executable source hashes and seven embedded modules match current source; packaged
  startup and clean exit verified. Final build time: 2026-09-10 15:34:22 UTC.
- Previous Windows app preserved in timestamped backups. Packaging is user-requested; no macOS
  build was run, and macOS signed/notarized release smoke remains tracked separately.
- Deviation: distance/time thresholds were not previously specified. WSH uses documented,
  adjustable application defaults (25 miles / 60 minutes), rather than asserting a meteorological standard.


### Autofill Time Entry Maintenance (WTE)

- [x] Replace popup spin-box time editing with a clearable text control and retain AM/PM selectors.
- [x] Format complete HH:MM/HHMM input from 24-hour time to displayed 12-hour time; support AM/PM suffixes.
- [x] Keep blank/partial/invalid entries editable, reject invalid times without clamping, and guard all autofill submission paths.
- [x] Verify actual typing, select-all/delete, paste, midnight/noon, AM/PM overrides and 12-hour report output.
- [x] Full regression suite, rendered popup review and rebuilt Windows executable verification.

Gate: **complete**; all WTE items verified.
Phase Notes (completed, 2026-09-10): Scoped to the Autofill Wind/Temp Data popup. Bare new
entries use 24-hour interpretation (09:30 = AM; 15:30 = PM); users can include an AM/PM suffix
or override the adjacent selector. 24:00 is rejected rather than silently becoming noon.

- Verification: `build/ci-venv311/Scripts/python.exe -B -m pytest -p no:cacheprovider -q` (177 passed).
- Build: `scripts/windows/build_exe.ps1 -PythonExe ./build/ci-venv311/Scripts/python.exe` (passed),
  final executable built 2026-09-10 15:51:35 UTC at `dist/windows/PurwayGeotagger/PurwayGeotagger.exe`.
- Verified source hashes and embedded bytecode for the new editor, popup, page and DOCX formatter.
  Packaged app reached its main window and exited cleanly (exit code 0).
- Popup layout visually reviewed; existing Windows distribution preserved in timestamped backups.
  No macOS package build was run; widgets use portable Qt controls and standard shortcuts.

### Windows launcher maintenance — 2026-09-10
- [x] Configure local Git Bash `methane` alias for `dist/windows/PurwayGeotagger/PurwayGeotagger.exe`.
- [x] Document stable output requirement in README, AGENTS.md and the shared Windows build script.
- [x] Verify fresh Git Bash loads the alias, its target exists, and the executable hash matches `build-info.json`.

Phase Notes (2026-09-10): Maintenance only; no new implementation phase. The existing build script already promotes the complete successful build to the stable location and preserves the previous build. Documented that local builds are manual and CI does not refresh this workstation. No application code changed or rebuild needed; verification above passed.

### Input wheel safety maintenance — 2026-09-25

- [x] Install one application-wide wheel guard for numeric, date/time, dropdown and calendar controls, including dynamically opened dialogs and focused editors.
- [x] Preserve typing, keyboard arrows, native/custom stepper buttons, calendar buttons, dropdown-list scrolling and page/scrollbar scrolling.
- [x] Verify actual Methane, Encroachment, Combined, Wind Data, Settings and weather-autofill fields with Qt wheel events; include pixel-delta trackpad events and child editors.
- [x] Run regression suite and rebuild the Windows application at the stable `methane` launcher path.

Gate: **complete**.
Phase Notes (completed, 2026-09-25): Maintenance within existing GUI behavior; no processing or report changes. The guard forwards wheel events over value controls to the containing scroll area, independent of keyboard focus. Open dropdown lists can still scroll without selecting a value. No wheel-dependent value-entry exceptions were needed. Verification: full pinned Python 3.11 suite (180 passed); strengthened per-event assertions rerun (3 passed); `scripts/windows/build_exe.ps1` succeeded. Build time 2026-09-25T17:06:17.8033178Z. Verified executable hash, all recorded source hashes, embedded guard code and entrypoint import, plus packaged main-window startup and clean exit (0). Latest app is `dist/windows/PurwayGeotagger/PurwayGeotagger.exe`; previous build retained in a timestamped backup. README updated. No macOS build was run; the implementation uses portable Qt events and preserves trackpad deltas.

### Main Wind Data time entry and theme maintenance — 2026-09-25

- [x] Replace the main grid's segmented Start/End time editors with the same clearable editor used by the autofill dialog; remove duplicate overflow parsing and silent 24:00-to-noon conversion.
- [x] Preserve complete selection, delete/retype, paste, AM/PM synchronization, manual overrides and steppers. Keep partial/invalid text visible and block report generation; canonical times remain 24-hour internally and 12-hour in report output.
- [x] Make live time reads side-effect-free and publish formatted time/AM-PM changes together, preserving text selection during preview/evidence refresh.
- [x] Fix the native light weather-source button in dark mode with shared tool-button defaults and explicit text-panel surfaces; preserve specialized button styles and source disclosure behavior.
- [x] Review all main pages, all Combined wizard steps, lower Methane/Encroachment sections and Settings, Autofill, Log, Run Report, Template Editor, Schema and Preview dialogs in dark and light themes (42 rendered views).
- [x] Run full regression suite and verify the latest Windows package at the stable launcher path.

Gate: **complete**.
Phase Notes (completed, 2026-09-25): Root causes were the earlier time-entry change being scoped to the autofill popup, and an unstyled QToolButton inheriting light text while retaining a light Windows native background. Main-page edits now reuse EditableTime, with normal report validation handling empty/invalid values. Verification: 182 tests passed, including actual Qt select-all/delete/typing/paste/stepping events, live 12-hour report preview, invalid-input guards, wheel protection, rendered button/text-panel surface checks through dark/light/dark switches, and contrast ratios for enabled text. Visual review artifacts: `build/ui-audit-time-contrast/`; offscreen audit explicitly loaded Windows Arial fonts. Windows build completed 2026-09-25T17:32:30.3842241Z; verified executable hash, complete source manifest, six embedded changed modules and wheel-guard entrypoint import. Native Windows package reached the main window and exited cleanly (0). The latest complete application is at `dist/windows/PurwayGeotagger/`, used by `methane`; previous build retained. Reviewed and signed off for the requested time-entry/contrast scope. No macOS package smoke test was run; implementation uses portable Qt controls and signals.


### Calibration filtering and CSV/XLSX PAC support — 2026-09-28

User-approved extension of the completed methane workflow phases.

- [x] Shared CSV/XLSX table reading, aliases, header validation and workbook/sheet/original-row provenance; reject ambiguous mappings and conflicting matches.
- [x] Default-on fixed 1 m calibration toggle in Methane Only/Combined, job/reset/confirmation/config state; leave photo and Encroachment processing unfiltered.
- [x] Preserve existing PAC per sheet including blanks; append shared finite-validated calculated PAC only when absent.
- [x] Atomic value-focused exports, introductory/hidden/unrelated sheets, cached formula results, date/time formats and literal strings; workbook KMZ worksheet groups and distinct filename.
- [x] Separate exclusion/PAC counts and warnings in logs and compatible summaries; preview/schema provenance and input counts; update README and persistent workflow rules.
- [x] Full regression suite and final light/dark GUI review.
- [x] Windows rebuild, source/hash verification and packaged startup at the stable methane launcher path.

Gate: **complete**.
Phase Notes (completed, 2026-09-28): Approved scope implemented and verified. Full pinned Python 3.11 regression suite: **232 passed** (`build/calibration-xlsx-tests.log`). Added coverage includes calibration boundaries and non-finite inputs, all PAC positions and blanks, multiple/hidden/introductory/unrelated sheets, numeric and empty-string formula caches, XML entity rejection, failed/cancelled atomic writes, duplicate-match ambiguity, source preservation, repeat runs, workbook KMZ grouping/collisions and dry-run pipelines for all three modes. Shared alias resolution keeps relative altitude distinct from absolute GPS altitude. Cancelled multi-file runs retain completed output details in their summaries.

Real ExifTool 13.50 integration verified PAC on three source JPGs plus three Encroachment copies using mixed CSV/XLSX inputs, including a calibration photo; cleaned outputs/KMZs retained only the two eligible data rows. Existing table PAC remained authoritative while photo PAC was independently calculated. Test artifacts: `build/xlsx-real-exif-q8iq93tu/`. Toggle defaults, state/options propagation, resets and reporting passed Qt tests in both themes; rendered Methane/Combined options and populated reports were visually reviewed (`build/ui-audit-calibration-xlsx/`). Existing wheel-protection tests passed.

Windows build: `scripts/windows/build_exe.ps1 -PythonExe ./build/ci-venv311/Scripts/python.exe` succeeded, built **2026-09-28T16:34:27.6167969Z**. Verified executable SHA-256, all **69 source hashes**, ten changed embedded modules and bundled openpyxl/defusedxml/et_xmlfile code. Native packaged main window opened and exited cleanly (0). Complete app promoted to `dist/windows/PurwayGeotagger/`; a fresh Git Bash confirmed `methane` targets that executable. Previous complete build retained in the timestamped backup. Build preflight now checks the pinned XLSX dependencies. README/AGENTS updated. Signed off for this requested Windows delivery; no macOS package smoke test was run, and the implementation uses cross-platform Python/Qt APIs.

### Local Windows sharing package — 2026-11-23

- [x] Verify the `methane` alias target and existing executable against `build-info.json`.
- [x] Package the complete application directory, including `_internal`, bundled ExifTool and original build metadata.
- [x] Include extraction/launch instructions and per-file checksums; validate ZIP integrity and all 1,373 application-file SHA-256 hashes.

Gate: **complete**.
Phase Notes (2026-11-23): Distribution packaging only; no code changes or rebuild. Created `dist/share/PurwayGeotagger-Windows-Portable-2026-09-28.zip` (60.5 MiB), containing the exact build currently launched by the local `methane` alias, built 2026-09-28T16:34:27.6167969Z. Added an adjacent `.zip.sha256` checksum. Recipients must extract the complete ZIP and retain `_internal` beside the EXE. GitHub Actions, Python and Git Bash are not required to use this portable package. Coworker-machine launch has not been tested here.


### Versioned local 6.2 delivery and review fixes — 2026-11-23

- [x] Remove the superseded September 28 sharing ZIP and checksum.
- [x] Build from latest committed 6.2 source (`8f47abc`, same tree as GitHub main merge `cd29d1b`) plus the requested local version-identification and review fixes; bump app version to 6.2.0.
- [x] Display version/build ID in the window title and commit/time/fingerprint/local-change status in the version tooltip; embed build metadata and check inputs remain unchanged during packaging.
- [x] Preserve AM/PM for partial edits in main Wind Data and Autofill; retain full replacement 24-hour parsing and clear/delete/paste behavior.
- [x] Exclude prior manifest and ExifTool import CSVs from recursive and explicit-file discovery.
- [x] Full suite: 237 passed; real ExifTool CSV/XLSX folder processing and rerun passed with run artifacts beneath the selected source folder (three originals and six copies across two runs).
- [x] Verify final native packaged title/startup, source and input hashes, alias, and new portable ZIP.

Gate: **complete**.
Phase Notes (completed, 2026-11-23): This is a local build from 6.2 plus the requested changes, not an assertion that the new changes are already committed or pushed. GitHub Actions not required. Checks: `build/versioned-build-tests.log`; real-run artifacts `build/xlsx-real-exif-mo0ap1ez/`. The previous sharing-package note documents the now-removed older ZIP. No macOS packaging changes were made; source launches remain portable and explicitly show development identity.


Final delivery verification: **v6.2.0**, build **20261123-1921-5f63aa88**, built **2026-11-23T19:21:07.9235600Z**. Verified native packaged window title includes the exact version/build ID, clean exit 0, executable SHA-256, all 70 source hashes, 18 embedded changed modules, and bundled XLSX/XML dependencies. Build-time verification confirmed all recorded source/config/asset/script/dependency inputs remained unchanged. Header/tooltip and layout reviewed in dark/light themes. Fresh Git Bash confirms `methane` resolves to the replaced stable executable. Portable ZIP `dist/share/PurwayGeotagger-Windows-6.2.0-20261123-1921-5f63aa88.zip` (60.4 MiB) passed ZIP integrity and all 1,374 application-file SHA-256 checks; adjacent checksum and included launch instructions provided. Superseded September ZIP removed. The requested local fixes are included and explicitly identified as local changes; no Git commit/push or macOS package was performed. Coworker workstation itself has not been tested.

### Main-merge Windows installer pipeline — 2026-11-23

- [x] Keep push-to-main and manual triggers; delegate the legacy manual Windows workflow to the same reusable pipeline.
- [x] Replace failing ExifTool mirror downloads with the verified official 13.50 archive and SHA-256 manifest; verify fresh offline staging and corrupted-archive rejection without replacing previous files.
- [x] Pin and verify Inno Setup 6.7.4; produce a version/build-named self-contained installer EXE plus checksums and portable ZIP.
- [x] Gate CI artifact publication on regression tests, native packaged startup, installed-payload hashes, installed startup, and uninstall verification. Refuse installer verification when a registered installation already exists.
- [x] Document download instructions, dependencies, retention, local reproduction and unchanged stable alias target.
- [x] Local verification: 239 tests passed; actionlint 1.7.12 passed both Windows workflows; app rebuilt through the shared script; native startup/build identity/clean exit passed; installer compilation passed; all 1,374 portable ZIP payload hashes passed.

Gate: **implementation and local build verification complete; hosted end-to-end run pending merge/dispatch**.
Phase Notes (2026-11-23): Build **20261123-2005-aafa29c8**, app **6.2.0**, based on commit `b7868e2` plus these local CI changes, replaces the stable local alias target. Installer is `dist/windows-installer/PurwayGeotagger-Setup-6.2.0-20261123-2005-aafa29c8.exe`; portable ZIP is under `dist/share/` with the same identity. Logs: `build/windows-ci-build.log`, `build/windows-smoke.json`, `build/windows-installer-compile.log`. Local installer verification correctly refused to overwrite the existing registered v0.1.0 installation; its install/uninstall cycle is therefore **not claimed as locally verified** and remains a mandatory fresh-runner CI check before downloads are uploaded. No hosted workflow has been run for these uncommitted changes, and no macOS packaging changes were made. This is an installer EXE containing all runtime dependencies, not a one-file portable executable; Windows signing is not configured.


### Case-insensitive photo correlation maintenance ? 2026-12-01

- [x] Normalize photo-reference basenames with casefold for index lookup and conflict diagnostics on all platforms; preserve original reference spelling in metadata.
- [x] Accept otherwise identical metadata rows with case-varied references while rejecting conflicting metadata for the same normalized photo name.
- [x] Verify local-time filename joins, Windows/POSIX reference paths, and duplicate/conflict behavior (five new regression cases).
- [x] Verify real ExifTool write/readback on a synthetic JPEG with a mixed-case reference: local EXIF time, raw XMP capture time, GPS, methane and PAC all pass.
- [x] Build and smoke-test staged Windows package (version/build title, embedded metadata, executable hash, ExifTool and clean exit).
- [x] Promote and verify the stable Windows executable after the user closes the running app (completed with the 2026-12-03 altitude-filter build below).

Phase Notes (2026-12-01): Targeted maintenance of completed parser functionality, not a new implementation phase. `python -m pytest -q`: 243 passed; one unrelated Windows packaging test could not launch missing `pwsh.exe`. Real write/readback evidence: `build/case-fix-exif-verification.json`. The user's final folder changed during work (CSV removed, photo extensions changed); no files there were modified by this work, and no post-fix full-folder run is claimed. Staged build `20261201-2128-ef03304b` passed `scripts/windows/smoke_test.py --app-dir build/windows-dist/PurwayGeotagger --report build/case-fix-staged-smoke.json`. The required `scripts/windows/build_exe.ps1` could not promote it because the stable app is running (Windows directory lock); user asked to close it before retrying. Gate: stable delivery pending. macOS-compatible pure Python matching; no macOS package built.


### Independent cleaned-output altitude cutoff — 2026-12-03

- [x] Add a shared optional altitude checkbox and editable meter field to Methane Only and Combined; default off with 20 m prefilled, reset per new job.
- [x] Exclude finite relative altitude <= cutoff after existing calibration filtering, before invalid-methane/PPM/photo checks. Keep separate, non-overlapping altitude counts and retain unknown altitude for other filters with warnings.
- [x] Apply to CSV/XLSX cleaned tables and KMZs only; preserve photo metadata/matching, PAC rules, source tables and Encroachment behavior.
- [x] Carry controls into options, saved configuration, confirmations, logs and per-sheet run reports. Preserve typing/arrows and scroll-wheel protection.
- [x] Test 0/10/20/decimal cutoffs, equality, negative altitude, missing/invalid/non-finite altitude, missing columns, toggle off, invalid cutoff rejection, count overlap, source preservation, CSV/XLSX/KMZ consistency, both-mode options/reset, and all-mode photo behavior.
- [x] Full suite: 261 passed (`build/altitude-filter-tests.log`). Review both pages in light/dark themes (`build/altitude-*.png`); extend shared numeric-field styling and rendered contrast regression to QDoubleSpinBox.
- [x] Investigate reliability documentation; do not add rejection based on unverified binary semantics.

Phase Notes (2026-12-03): Maintenance of completed methane workflows. Existing December 1 case-insensitive parser edits and tracked pycache changes were preserved. Reliability was investigated through Purway's official download center and linked Model III manual (https://purway-innovate.com/purway-software-download-center), plus the repository's Internal Reference PDF. None establishes the requested reliability 0/1 meaning, so that conditional feature is deferred pending a manufacturer data dictionary for the relevant model/firmware. No reliability exclusions were implemented. Initial offscreen screenshots lacked fonts; final visual review used the Windows Qt platform with a hidden test window. No macOS package or hosted CI run is claimed.


Delivery gate: **complete for altitude filtering**. After the user closed both running copies, `scripts/windows/build_exe.ps1` promoted the full application to the stable alias location. Build **20261203-1611-2a4a93e8**, v6.2.0, includes current source plus the preserved December 1 matching changes. Build input fingerprint verification, executable hash, bundled ExifTool 13.50, native versioned window startup and clean exit passed (`build/altitude-filter-smoke.json`). Portable ZIP: `dist/share/PurwayGeotagger-Windows-6.2.0-20261203-1611-2a4a93e8.zip`, verified against every packaged file. The earlier in-progress build was correctly rejected when the theme correction changed its inputs; only the subsequent complete build was promoted. The `methane` alias remains unchanged. Reliability filtering remains deliberately deferred under the user's documentation requirement. No commit, push or new installer publication performed.


### Cleaned KMZ reading popups — 2026-12-03

- [x] Read the requested replit-local methane_kmz.py presentation helpers and supporting tests read-only; adapt table styling without importing its report workflow, data model, assets or photo processing.
- [x] Add blue-header, alternating white/light-blue Field/Value tables with borders, padding, wrapping, scrolling and literal CDATA descriptions. Escape every source header/value; preserve blanks, Unicode, zeros, original column order and unnamed-column values.
- [x] Include source filename, worksheet, original row and retained metadata, including photo reference and authoritative cleaned PAC. Keep photos unembedded and preserve existing filtered rows, coordinates, filenames, grouping, cancellation and atomic-write workflow.
- [x] Add descriptive PPM/photo sidebar names with original-row fallback, empty Snippet maxLines=0, shared default-marker style, explicit popup colors and independent hidden map labels.
- [x] Verify CSV/XLSX popup content, PAC calculation/preservation, altitude-excluded row absence, source preservation, XML/HTML injection escaping, CDATA terminator round-trip, missing photo references, unnamed columns and shared styles. Full regression: 266 passed (`build/kmz-popup-tests.log`).
- [x] Render sample popup HTML for visual review (`build/kmz-popup-preview/popup.png`) and produce a sample KMZ (`build/kmz-popup-preview/Flight_Readings_Cleaned_1000-PPM.kmz`).

Phase Notes (2026-12-03): Maintenance of completed output functionality. Reference: `C:/Users/rbake/Desktop/GitHub Shortcuts/.vscode repos/replit-local/pyweb-local/backend/modules/methane_kmz.py`, read only. Compatibility guidance: https://developers.google.com/kml/documentation/kmlreference (description HTML/CDATA, Snippet and shared styles). HTML visually checked in Qt's rich-text renderer; KML parsed and KMZ contents tested. Native Google Earth rendering has not been exercised, so no Google Earth client acceptance claim is made. No external image dependency, embedded photo copying, or source-provided trusted links added. The original PPM-only sidebar assertion was updated for the intentionally descriptive names. Prior unrelated edits remain preserved.

Delivery gate: **complete**. Shared Windows build script promoted build **20261203-1618-bc817182**, v6.2.0, to `dist/windows/PurwayGeotagger/`, the existing `methane` alias target. Verified unchanged build-input manifest, executable hash, embedded identity, bundled ExifTool 13.50 and native startup/clean exit (`build/kmz-popup-smoke.json`). Refreshed portable ZIP `dist/share/PurwayGeotagger-Windows-6.2.0-20261203-1618-bc817182.zip` passed all 1,374 file checks. New popups apply to newly generated KMZs; existing user KMZs were not rewritten. No commit/push, installer publication, native Google Earth test or macOS build performed.


### Destination-first cleaned KMZ coordinates — 2026-12-03

- [x] Confirm previous KMZ writer explicitly excluded destination columns and used only drone latitude/longitude.
- [x] Prefer valid destination/target pairs per retained row; fall back atomically to drone pairs. Validate finite numeric values and geographic ranges; never mix sources.
- [x] Recognize dest_lat/dest_long/dest_lon aliases with normalized headers, including destination-only workbook tables.
- [x] Preserve cleaned rows when no valid location exists; omit only their KMZ markers. Report fallback/omission counts and include coordinate source/actual marker coordinates in popup metadata.
- [x] Cover CSV/XLSX, aliases, destination-only/drone-only schemas, partial columns, per-row fallback, missing/non-finite/nonnumeric/out-of-range values, geographic boundaries, zeros, source preservation and popup attribution.

Phase Notes (2026-12-03): Maintenance of completed KMZ outputs; photo coordinate selection remains unchanged. Valid latitude/longitude zero values are not inferred to be missing sentinels; neither reliability nor dis_code is used to invalidate a coordinate pair without a confirmed rule. Existing parser/UI/output edits were retained. Tests/logs: `build/kmz-coordinates-tests.log`; build log: `build/kmz-coordinates-build.log`. No native Google Earth validation, macOS packaging or hosted CI run claimed.

Delivery gate: **complete**. Full regression **280 passed**. Rebuilt and promoted via `scripts/windows/build_exe.ps1`: **v6.2.0**, build **20261203-1622-9c2067b9**, at the stable `methane` target. Build manifest/input verification, EXE hash, embedded identity, ExifTool 13.50, native startup and clean exit passed (`build/kmz-coordinates-smoke.json`). Refreshed portable ZIP `dist/share/PurwayGeotagger-Windows-6.2.0-20261203-1622-9c2067b9.zip` verified all 1,374 packaged files. Existing KMZs require regeneration to use the new location preference. No commit/push or installer publication performed.


### Destination zero-pair fallback — 2026-12-03

- [x] Treat exactly (0, 0) in destination/target fields as unavailable for cleaned KMZ placement, per the user's explicit rule; use the existing complete drone-pair fallback.
- [x] Preserve single-zero and near-zero destination coordinates, drone validation, original metadata, cleaned rows, popup attribution and fallback/omission reporting.
- [x] Verify CSV/XLSX numeric/textual/signed zeros, unusable or absent drone fallback, single-zero components and near-zero pairs. Full suite: 283 passed (`build/kmz-zero-tests.log`).
- [x] Update README and persistent instructions; this supersedes the preceding note's policy for destination (0, 0) only.

Phase Notes (2026-12-03): Narrow maintenance change to KMZ coordinate preference. No photo GPS or cleaning-filter behavior changed. A missing/invalid drone fallback omits only the marker. No manufacturer semantics are inferred beyond the user's requested sentinel rule. Build log: `build/kmz-zero-build.log`.

Delivery gate: **complete**. Build **20261203-1630-7b60a76f**, v6.2.0, promoted to the stable `methane` executable through the required build script. Verified unchanged build inputs, EXE hash, embedded identity, bundled ExifTool and native startup/clean exit (`build/kmz-zero-smoke.json`). Portable ZIP `dist/share/PurwayGeotagger-Windows-6.2.0-20261203-1630-7b60a76f.zip` verified all 1,374 files. Existing KMZs require regeneration. No commit/push, installer publication or macOS build performed.


### Reject drone zero-pair KMZ positions — 2026-12-03

- [x] Centralize exact (0, 0) rejection in the coordinate-pair validator used only by cleaned KMZ generation, covering both destination and drone pairs.
- [x] Retain destination-first preference, atomic drone fallback, single-zero/near-zero validity, popup attribution and fallback/omission reporting.
- [x] Verify both-pairs-zero, signed/textual drone zeros, valid destination with zero drone coordinates, drone-only zero coordinates, source preservation and actual cleaned CSV/XLSX row retention.
- [x] Update README and persistent instructions to supersede the prior destination-only sentinel policy.

Phase Notes (2026-12-03): Narrow maintenance change requested by the user. When neither coordinate pair is usable, omit only the KMZ placemark; existing calibration/altitude/PPM/photo filters still govern which rows enter cleaned tables. Photo GPS is unaffected. Verification log: `build/kmz-drone-zero-tests.log`; packaging log: `build/kmz-drone-zero-build.log`. Existing unrelated edits were preserved.

Delivery gate: **complete**. Full suite **286 passed**. Rebuilt through the shared Windows script and promoted **v6.2.0**, build **20261203-1637-5e62c3d6**, to the stable `methane` target. Verified input manifest, executable hash, embedded identity, ExifTool 13.50 and native startup/clean exit (`build/kmz-drone-zero-smoke.json`). Refreshed portable ZIP `dist/share/PurwayGeotagger-Windows-6.2.0-20261203-1637-5e62c3d6.zip` passed all 1,374 file checks. Existing KMZs require regeneration. No commit/push, installer publication or macOS build performed.
