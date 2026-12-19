# Hotspot probability at 256 endpoints

This batch repeats the 64-endpoint sweep in 06_sensitivity_experiments.
Each archived configuration changes only k (8 to 16) and injection rate
(0.02, 0.03, 0.04 to 0.005, 0.0075, 0.010 respectively).
The offered load per endpoint is divided by four so the expected total
load and demand on destination 0 match across sizes. This does not test
scaling at constant per-endpoint load. Fat-Tree switch radix and resources
change with k. No other hotspot locations are tested here.

The design crosses Mesh/dor, Torus/min_adapt and Fat-Tree/nca with
10%, 20%, 30%, 40%, three rates and seeds 101, 202, 303, 404, 505.
All 180 attempts are recorded. The 30 attempts at 20% and rates 0.005
and 0.010 exactly reproduce the corresponding 07_scale_256 inputs,
stop status, sample count, exit code, final latency and both flit rates.
These replications do not increase the independent sample size.

## Results

All 165 attempts with expected destination demand below one flit per
cycle converged by the simulator criterion. At 0.010 per endpoint,
mean latency in cycles at 10%, 20%, 30% was 50.13, 52.23, 54.58 for
Mesh, 46.13, 46.40, 47.49 for Torus and 13.52, 13.63, 14.12 for Fat-Tree.
These are comparisons of configurations, including routing.

At 40% and 0.010 the expected demand is 256 x 0.40 x 0.010 = 1.024.
This exceeds the one-flit-per-cycle ejection capacity, even when a
finite run meets the convergence criterion. Treat these as overload tests.

| Configuration | Convergence (C) | Sample limit (M) | Threshold exit (T) |
|---|---:|---:|---:|
| Mesh/dor | 1 | 4 | 0 |
| Torus/min_adapt | 1 | 3 | 1 |
| Fat-Tree/nca | 0 | 5 | 0 |

runs.csv gives all attempts and paths. The archived BookSim build returns
255 for final statistics and 0 for the threshold exit (Torus seed 101).
comparison.csv reports both sizes with sample standard deviation and
finite-window means only for five available final values (C or M).
No latency is imputed for a T stop. overlap.csv identifies the replications.

## Reproduction

From the repository root with Python 3.10+ on Linux or Windows with Ubuntu
WSL, verify the published logs, tables and file hashes without running BookSim.

~~~sh
python -B 09_sensitivity_256/analyse.py --verify
~~~

To simulate independently, use a new directory and the executable from
06_sensitivity_experiments. The runner checks its archived SHA-256 and
each generated configuration against the 256-endpoint reference.

~~~sh
python -B 09_sensitivity_256/run.py sensitivity_repeat --jobs 6
python -B 09_sensitivity_256/analyse.py sensitivity_repeat
~~~

