# 256-endpoint BookSim2 scale experiment

This extension uses the five-seed archive at 0dcc43a49fc928015021a3a1e8779dbfe0277955.
The 256-endpoint runs reuse the original main settings with k increased from 8 to 16 and n held at 2.
The routing functions remain mesh/dor, torus/min_adapt and fattree/nca. The two-level Fat-Tree
has 32 switches and 512 directed inter-switch channels. Router radix and resources change with size.
All cases use one-flit packets, 16 VCs and 16 flits per VC, with the archived latency stopping rule.
Seeds are 101, 202, 303, 404 and 505.

- 210 main attempts use uniform traffic and a single 20% hotspot at node 0, across three configurations, seven rates and five seeds.
- 90 additional location attempts use two more destinations, three rates, the same configurations and all five seeds.
- Six separate 64-endpoint checks (0.04, seed 101, both patterns on all configurations) exactly matched archived final latency and both flit rates.

## Matched traffic

Each per-endpoint offered rate at 256 endpoints is one quarter of the corresponding 64-endpoint rate.
The pairs are 0.02/0.005, 0.04/0.010, 0.06/0.015, 0.07/0.01750, 0.075/0.01875,
0.08/0.020 and 0.10/0.025 flits per endpoint per cycle. The position sweep uses pairs 3, 5 and 6.
This matches total offered traffic and expected hotspot demand (N times 0.2 times the rate).
The 256-endpoint destination service bound is 0.01953125. At 0.020 and 0.025 the hotspot is overloaded.
The other destinations share the remaining probability equally.

Nodes 0, 3 and 27 on the 8 by 8 Mesh correspond to 0, 7 and 119 on the 16 by 16 Mesh
(corner, near the midpoint of the first row, and near the centre). The same labels are used
on Torus and Fat-Tree without implying that these have Mesh geometry.

## Results

C denotes convergence before the sampling limit. M denotes a final statistic at the ten-period limit.
T denotes a latency threshold exit without final statistics. Main counts C/M/T are 182/8/20.
Additional location counts are 61/19/10. All 30 exits occurred above the hotspot bound.
Finite-window means require five final observations including any M cases. Missing means stay blank.
The Student 95% half-width uses four degrees of freedom. LDF divides the hotspot mean by the
uniform mean at the same configuration and rate. The rate ratio is averaged across runs.

At expected hotspot demand 0.96, the following five-seed packet latencies are in cycles.
The common checkpoint uses BookSim's sixth 1,000-cycle report before draining, including the same
warm-up protocol. It is a sensitivity check on the final observation window.

| Endpoints | Node | Mesh final | Torus final | Fat-Tree final | Mesh at 6000 | Torus at 6000 | Fat-Tree at 6000 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 64 | 0 | 30.33 | 40.95 | 17.21 | 30.36 | 40.07 | 16.10 |
| 64 | 3 | 29.31 | 40.93 | 16.70 | 29.45 | 37.50 | 16.39 |
| 64 | 27 | 96.34 | 55.36 | 18.23 | 66.51 | 48.34 | 17.60 |
| 256 | 0 | 54.26 | 61.45 | 16.43 | 54.03 | 59.73 | 16.05 |
| 256 | 7 | 51.34 | 65.87 | 15.64 | 51.18 | 62.88 | 15.63 |
| 256 | 119 | 79.10 | 65.26 | 17.20 | 69.40 | 63.54 | 17.93 |

Mesh has lower mean final latency than Torus at the corner and higher mean latency at the interior
for both sizes. The 256-endpoint interior contrast is smaller. Four of five paired seeds show
higher Mesh latency at node 119. Seed 505 goes in the other direction. Two Mesh runs at node 119
and one Torus run at node 0 reached the sample limit at this load. This comparison is descriptive,
specific to the tested topology and routing combinations and the synthetic hotspot placement.
It cannot establish steady-state capacity, causation or application speedup.

## Files and reproduction

- runs.csv lists each new run with the original configuration source, seed, metrics, status and raw files.
- comparison.csv has 120 matched five-seed cells from 64 and 256 endpoints, including uniform baselines.
- checkpoint6000.csv contains per-seed observations and their means at demand 0.96.
- configs and logs contain the exact inputs, console output and process exit codes. The archived
  BookSim build returns 255 on completion and 0 on threshold exit. The parser verifies the log as well.
- SHA256SUMS.txt covers this directory except this checksum list and Python caches.

From the repository root, use Python 3.10 or later. Verify the archived metrics with
~~~sh
python 07_scale_256/analyse.py --verify
~~~
To run an independent batch in a fresh directory on Linux or Windows with Ubuntu WSL,
ensure the archived Linux BookSim executable in the 06 sensitivity package has execute permission.
The runner checks its SHA-256 before launching. This batch ran on Windows via Ubuntu WSL.
The historical 64-endpoint binary used for all original runs cannot be reconstructed with certainty.
~~~sh
python 07_scale_256/run.py scale_repeat --jobs 6
python 07_scale_256/analyse.py scale_repeat
~~~
