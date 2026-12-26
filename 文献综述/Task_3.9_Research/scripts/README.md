# Task 3.9 Verification & Metric Scripts

All scripts in this directory are self-contained on **Python 3.9+ standard library** (zero external dependencies required to run the core verification suite) and do not modify the original FYP repository or earlier Task 3.6/3.7/3.8 archives.

## Commands

Run the full verification suite:
```bash
python3 scripts/run_all_checks.py
```

Run individual checks:
```bash
python3 scripts/validate_dataset.py
python3 scripts/validate_experiment_configs.py
python3 scripts/verify_ground_truth_isolation.py
python3 scripts/verify_scenario_consistency.py
python3 scripts/test_metrics.py
```

Estimate Pilot budget (using assumed parameters; add optional `--input-price-per-1m` and `--output-price-per-1m` for USD projection):
```bash
python3 scripts/estimate_experiment_budget.py
python3 scripts/estimate_experiment_budget.py --input-price-per-1m 0.50 --output-price-per-1m 1.50
```
