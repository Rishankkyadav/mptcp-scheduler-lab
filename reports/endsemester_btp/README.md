# NSUT BTP end-semester report

This folder contains the editable LaTeX report, the compiled PDF preview, the figures used in the report, and the derived tables that document the plotted results.

## Files

- `ENDSEM_BTP_REPORT.tex` — report source.
- `ENDSEM_BTP_REPORT.pdf` — compiled preview of the current source.
- `VIVA_PREPARATION_GUIDE.tex` and `VIVA_PREPARATION_GUIDE.pdf` — short, plain-language presentation and viva notes, including the model/Linux distinction, key results, limitations, and likely questions.
- `figures/` — vector PDF and 300 dpi PNG versions of the 11 report figures.
- `data/` — the report-aligned simulation records, derived summary values, and Linux observation tables used to create the figures.
- `scripts/generate_report_assets.py` — reproducible figure and summary-table generator. It reads the project's canonical source evidence and writes report assets only in this folder.
- `FIGURE_INDEX.md` — figure titles, evidence sources, and interpretation limits.

## NSUT logo and front matter

The supplied NSUT logo is included and used on the cover and declaration pages at:

```text
figures/nsut_logo.png
```

Keep this file alongside the LaTeX source when compiling. The cover and declaration follow the group's mid-semester layout; the declaration wording is carried over, with the date updated for this report.

## Compile

The document uses `fontspec`, so compile with XeLaTeX or LuaLaTeX. The source prefers Times New Roman when installed and falls back to TeX Gyre Termes on systems that do not have it.

Compile the viva guide from this folder in the same way, keeping `figures/nsut_logo.png` in place:

```bash
xelatex VIVA_PREPARATION_GUIDE.tex
```

With Overleaf, upload `ENDSEM_BTP_REPORT.tex` and the complete `figures/` folder, then select XeLaTeX as the compiler. Keep the relative directory structure intact. The data and Python script are not needed merely to compile the existing figures.

From this folder, a local XeLaTeX installation can compile it with:

```bash
xelatex ENDSEM_BTP_REPORT.tex
xelatex ENDSEM_BTP_REPORT.tex
```

The second pass fills the table of contents, list of figures, and list of tables. A compatible Tectonic installation can also compile the source in one command:

```bash
tectonic ENDSEM_BTP_REPORT.tex
```

## Regenerate the figures

From the project root, with the project virtual environment active:

```bash
.venv/bin/python reports/endsemester_btp/scripts/generate_report_assets.py
```

The generator uses `results/report_aligned/runs.csv` and the corresponding seed-0 traces for the simulation figures. It reads the archived Linux transfer summaries and path-choice trace for the Linux figures. It validates the 120 simulation rows, the 24 scenario/scheduler cells with five seeds each, and the Linux counts before writing the assets.

## Evidence and interpretation

- The six-scheduler, four-scenario, five-seed comparison is a Python discrete-event simulation. Its loss-event and out-of-order-byte fields are model-derived proxies, not packet-capture measurements or full TCP retransmission behavior.
- The Linux evidence is a separate, virtual Debian testbed experiment. It verifies a two-subflow MPTCP handoff and records kernel path choices. The one-run 16 MiB stock/proposed comparison uses different kernel releases and unseeded `netem` loss, so it is descriptive and does not establish a general performance improvement.
- The three 64 MiB transfers are stock-kernel feasibility repetitions. They are separate from the focused 16 MiB comparison.
- The 95% margins shown for the five-seed model results are descriptive normal-approximation margins, not hypothesis tests.
- ECF- and BLEST-style entries are simplified project baselines. `olaps_ucb1_proxy` is a UCB1-inspired proxy; it is not a reproduction of the published OLAPS algorithm.

The declaration has no date. Check whether the department requires any additional signatures or binding details before submission.
