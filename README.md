# Steel Decarbonization Model

AMPL–Python framework for analysing decarbonisation pathways in the **Indian steel sector, 2025–2050**, with the code behind every result and figure of *India risks losing feasible pathways to low-carbon steel*.

## Requirements

* AMPL with a licensed Gurobi installation (through `amplpy`)
* Python 3.12

```bash
pip install -r requirements.txt
python -m amplpy.modules install gurobi
python -m amplpy.modules activate <licence-uuid>
```

The figures use the font *Source Code Pro* (matplotlib falls back to a default font if it is missing).

## Repository Structure

```text
├── Model/                         # The optimisation model (model.mod includes everything else)
│   ├── model.mod  definitions.mod  parameters.mod  variables.mod  yreport.mod
│   └── modules/                   # One file per process unit, cost, emissions and capacity
│
├── Analyses/
│   ├── plot_style.py              # Shared figure fonts and sizes (imported by every plot script)
│   ├── run_helpers.py             # Shared helpers for long runs (imported by every run script)
│   ├── Structural/
│   │   ├── Feasibility drivers/   # 110,592-run factorial sweep and Sobol analysis
│   │   ├── Fuel availability/     # Reads the sweep
│   │   └── H2 delay/              # Reads the sweep
│   ├── Monte Carlo/               # Cost uncertainty (488,580 solves): uncertainty and violin figures
│   ├── Adaptive Planning/         # Regret and stranded capital under uncertain hydrogen arrival
│   └── CBAM/                      # EU CBAM benchmarks imposed year by year, 2025-2050
│
├── requirements.txt
├── README.md
└── LICENSE
```

Each analysis folder holds the same four things:

* `run_<study>.py`: solves (or computes) the study and writes **all** results to one Excel file
* the Excel file with the results
* `plot_<figure>.py`: reads only that Excel file and draws the figure
* the figure as `.png` (the plot script writes `.png` and `.pdf`)

`plot_style.py` and `run_helpers.py` are needed: every run and plot script imports them, so they sit in `Analyses/` next to the studies. The model is found through the folder structure, so keep `Model/` and `Analyses/` side by side.

## Figures

| Figure | Script | Output |
|---|---|---|
| H2 delay | `Analyses/Structural/H2 delay/plot_delay_bars.py` | `delay_bars.png` |
| Feasibility drivers | `Analyses/Structural/Feasibility drivers/plot_feasibility_drivers.py` | `feasibility_drivers.png` |
| Fuel availability | `Analyses/Structural/Fuel availability/plot_fuel_availability.py` | `fuel_availability.png` |
| Cost uncertainty | `Analyses/Monte Carlo/plot_uncertainty_risk.py` | `uncertainty_risk.png` |
| Cost violin | `Analyses/Monte Carlo/plot_cost_violin.py` | `cost_violin.png` |
| Regret | `Analyses/Adaptive Planning/plot_regret.py` | `regret.png` |

The CBAM results quoted in the text are in `Analyses/CBAM/cbam_by_year.xlsx`.

## Running the analyses

The feasibility sweep comes first: fuel availability, H2 delay and the Monte Carlo read `Analyses/Structural/Feasibility drivers/feasibility_drivers.xlsx`. The regret study is independent.

| Analysis | Run script → results | Solves | Time (10 workers) |
|---|---|---|---|
| Feasibility drivers | `run_feasibility_drivers.py` → `feasibility_drivers.xlsx` | 110,592 | ~3–4 h |
| Fuel availability | `run_fuel_availability.py` → `fuel_availability.xlsx` | none (reads the sweep) | seconds |
| H2 delay | `run_delay.py` → `delay.xlsx` | none (reads the sweep) | seconds |
| Monte Carlo | `run_monte_carlo.py` → `monte_carlo.xlsx` | 488,580 | ~11 h |
| Adaptive planning | `run_regret.py` → `regret.xlsx` (act: hydrogen planned from 2030), then `run_inaction.py --ladder` → `inaction.xlsx` (wait: no hydrogen planned) | 10,000 + 9,001 | ~40 min |
| CBAM | `run_cbam_years.py` → `cbam_by_year.xlsx` | ~60,000 | ~2 h |

Run a script from its own folder, for example:

```bash
cd "Analyses/Structural/Feasibility drivers"
python run_feasibility_drivers.py -j 6
python plot_feasibility_drivers.py
```

The run scripts:

* **start** the study if no results exist,
* **continue** where they stopped if a run was interrupted (results are saved as they come in a `*_progress.csv` file, which is removed once the Excel file is written; failed solves are retried),
* **skip** solving if the Excel file already exists. Use `--fresh` to solve everything again.

Other options: `-j 6` (parallel workers, default 10; a value close to the number of physical CPU cores is recommended); `--check 5` (feasibility sweep: re-solve 5 random cases and compare with the stored results).

## Results files

Each run script writes only the data that its figure reads, so every figure can be redrawn without solving anything:

* `Monte Carlo/monte_carlo.xlsx`: sheet `ef1.8` (the solves of the 1.8 target, with the columns the uncertainty plot reads) and sheet `plot_violin`.
* `Adaptive Planning/regret.xlsx` (act) and `inaction.xlsx` (wait): the solves of all worlds; the regret figure reads sheet `regret_by_cohort` of `inaction.xlsx`.
* `Structural/Feasibility drivers/feasibility_drivers.xlsx`: the sweep. The H2-delay and fuel-availability studies and the Monte Carlo read it.
* `Structural/H2 delay/delay.xlsx` and `Structural/Fuel availability/fuel_availability.xlsx`: one sheet each, as drawn.
* `CBAM/cbam_by_year.xlsx`: the CBAM results quoted in the text. The per-year solve files are not included; `run_cbam_years.py` regenerates them.

The figures follow the Nature Communications layout: bold lowercase panel letters and no panel titles.

## Reproducibility

The structural studies are deterministic and should reproduce the same results across runs, apart from negligible solver and floating-point differences.

The Monte Carlo uses a fixed random seed (`20260824`) and draw sequence, so the same uncertainty realisations are generated on every run. Solver execution order may vary across machines, so intermediate files may not be byte-identical, but results for the same structural pathway and draw are reproducible.

The regret analysis seeds its random number generator separately for each hydrogen arrival year (`BASE_SEED + year`, `BASE_SEED = 20260821`), so the same 1,000 worlds are reproduced regardless of parallel solve order.

Solves need a valid Gurobi licence tied to the machine; if they fail with "License not valid", activate it again.
