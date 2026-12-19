# Internal congestion in 64-endpoint BookSim2 networks

These 585 runs replay existing 64-endpoint cases with passive router, channel and endpoint counters. Count them as repeated measurements of existing cases. They add no independent seeds or workloads.

[Offline interactive tables and router maps in Chinese](congestion.html) · [Five-seed summaries](results/summary.csv) · [Individual measurements](results/runs.csv) · [Paired changes from endpoint 0 to 27](results/paired_27_minus_0.csv)

Download the HTML and open it locally. It has no external dependencies.

## Observations

All 450 application schedules at the configuration level reached full delivery, with the same application counters as their historical runs. Of 135 synthetic runs, 115 completed and 20 reached the original 500-cycle threshold. All threshold exits occurred at 0.080, across every Torus placement and Mesh at 27. All 585 reached the end of the common observation interval. The three calibration checks are additional.

**Mesh/dor, five-seed means.** The following rows use expected peak demand of 0.96 flits per cycle. Each arrow compares endpoint 0 with endpoint 27. Occupancy is the maximum of the time-averaged input occupancies per run, then averaged over seeds. The two occupancy columns consider different sets of inputs.

| Workload | Highest occupancy anywhere | Highest occupancy at target router | Extra wait per input departure (cycles) |
|---|---:|---:|---:|
| Single hotspot, rate 0.075 | 2.79% → 78.34% | 2.79% → 78.34% | 0.328 → 7.425 |
| HDFS, 5 clients | 23.80% → 22.84% | 3.50% → 3.47% | 7.497 → 8.327 |
| HDFS, 10 clients | 79.56% → 79.43% | 2.04% → 7.26% | 20.978 → 22.775 |
| Taxi, pickup | 20.96% → 90.04% | 2.70% → 90.04% | 1.026 → 7.306 |
| Taxi, drop-off | 43.06% → 97.42% | 2.70% → 87.16% | 2.512 → 8.308 |
| Taxi, pickup/drop-off pair | 99.75% → 99.84% | 48.91% → 97.28% | 155.533 → 160.418 |

For the synthetic case, extra waiting increased in all five Mesh pairs. At 27 the target router contained the busiest input in every seed and accounted for a mean 92.23% of total excess input cycles. The highest internal link utilization fell from 83.94% to 56.17%. This localizes the observed queue buildup, while the counters alone cannot separate ejection contention from arbitration and credit effects.

The pickup case also showed increased extra waiting in all five Mesh pairs. HDFS with five clients showed little change in target-router occupancy, even with similar peak demand. The pair workload had nearly full inputs in both placements. These data describe distinct spatial patterns. They do not establish that a single-destination ranking reversal generalizes to application traces.

## Design

| Workload | Conditions | Runs |
|---|---|---:|
| Synthetic single hotspot | 20% probability at one destination, nominal rates 0.060, 0.075 and 0.080 | 135 |
| HDFS v3 | 5 and 10 read clients, fixed and matched demand | 180 |
| NYC Taxi Spark shuffle | Pickup, drop-off and pickup/drop-off pair, fixed and matched demand | 270 |

Each condition crosses 3 placements (0, 3, 27), 3 configurations (Mesh/dor, Torus/min_adapt and Fat-Tree/nca) and 5 seeds (101, 202, 303, 404, 505). The first nine successful checks, one for each family and configuration, are included once. All runs use a single binary identified in [environment.json](environment.json). All use 64 endpoints, 16 VCs with 16 flit slots each per input, one-flit packets and the archived router parameters. The build starts from the archived BookSim2 source under 06 and applies the common application replay patch from 10, identical to the one under 08. [Build script](methods/build.py) and [instrumentation](methods/monitor.hpp) show the only extra hooks. No new random draws or changes to scheduling or route selection are introduced.

The original protocols remain distinct. The synthetic generator picks the named destination with probability 0.20 and otherwise samples the remaining 63 uniformly. It permits self-delivery. Five synthetic seed numbers allow paired analyses, but adaptive routing and traffic generation may consume the common random stream differently across configurations. For HDFS and Taxi, the matrices, placements and seeds reproduce all 150 original schedules byte for byte by SHA-256. Each scheduled sequence is identical across configurations at a given placement. In these configs the uniform traffic field is a placeholder overridden by APP_PLAN. Fixed load uses 0.075 packets per endpoint per cycle. Matched load uses `0.96 / (64 × peak destination share)`. This changes global traffic volume. The HDFS reader trades places with an idle endpoint. Taxi exchanges whole partition identities, including their sending roles. Applications supply read counts or shuffle byte weights after excluding self-traffic. Packet times are synthetic.

Topology, routing, path lengths and hardware resources differ together. Only Mesh has literal corners and edges. In the two-level Fat-Tree endpoints 0 and 3 share a leaf. Treat these as configuration comparisons. Five seeds give descriptive evidence, with no guarantee that signs generalize.

## Counting checks

Three independent one-packet controls send a single flit from endpoint 0 to 27 at cycle 4000 on an empty network. Mesh and Torus each record six internal link traversals and seven one-cycle input visits. Fat-Tree records two internal traversals and three one-cycle visits. All three record zero excess waiting, zero same-VC queueing and zero source wait. The [control logs](calibration/) are separate from the 585 study runs.

## Measurement definitions

All internal metrics use the identical half-open interval [3000, 6000) after warmup. This early window avoids variability in original stopping times. It can include transients and does not establish steady state. No draining cycles enter the internal counters. All means across seeds weight seeds equally, and columns ending in _sd are sample standard deviations. Fractions are stored on a 0 to 1 scale.

- [Directed channels](results/links.csv.gz) use the difference of BookSim flit activity counters before and after the window divided by 3000 cycles. Capacity is one flit per cycle. Injection and ejection channels are excluded. The 32 unused Mesh wraparound channels and corresponding inputs are retained with usable=0 and checked for zero activity. The denominators are 224, 256 and 128 directed links for Mesh, Torus and Fat-Tree.
- [Router inputs](results/inputs.csv.gz) record occupied slots after each step including idle cycles. Divide accumulated flit-cycles by 3000 × 256 for mean occupancy. max_mean_input_occupancy selects the busiest usable input by this mean. peak_input_occupancy selects a single-cycle maximum. hot_max_mean_occupancy restricts the first statistic to the router connected to the target. other_max_mean_occupancy excludes that router.
- For each input-buffer departure during the window, residence is removal cycle minus admission cycle. Under the archived non-speculative pipeline (zero routing delay, one cycle each for VC and switch allocation), the earliest removal is one cycle after admission. queue_excess subtracts this one-cycle minimum from residence. same_vc_wait counts time until the preceding flit leaves that same VC, floored at zero. other_stall is the residual and may include output contention, VC allocation retries and credit stalls. It does not identify their individual causes. hot_router_excess_share is the share of all excess input cycles at the target's router, across all traffic. Each run weights departures equally. Departures can include pre-window admissions and exclude flits still waiting at the end.
- [Endpoint counters](results/endpoints.csv.gz) separate injection by sender, injection by destination and actual reception. hot_received_per_cycle counts deliveries to the designated destination divided by 3000. hot_net_change is injections to this destination minus its deliveries within the window. This is a change in in-flight count, not total pending demand. Packets waiting at the source are excluded from injection counts.
- For packets delivered during the window, source_wait is injection time minus creation time and network_delay is arrival time minus injection time. delivery_latency is their sum. Long unfinished packets can bias this arrival-based sample downward. For full application measurements use APP_COUNTS, including drain, with creation in [3000, 12000). For synthetic runs use BookSim's historical adaptive measurement. archive_latency follows these distinct definitions and is blank at threshold exits. Never combine these historical latencies with delivery_latency as if their denominators matched.
- The verifier compares every original synthetic checkpoint for mean packet latency, injection and acceptance, together with stop status. Application runs must match the entire eight-field APP_COUNTS line, including issued, received, measured, latency sum, tail and finish cycle. The BookSim main routine returns 255 for completion and 0 for an unstable simulation. A threshold exit remains flagged even when early counters are usable.

## Verification and replay

Use Python 3.12. From this directory, the following checks raw logs, old results, configuration controls, compressed tables, checksums and the dashboard without a simulator build.

```bash
python3 -B methods/verify.py
```

For a fresh simulation on Linux, use a separate empty working directory. From this directory run the following with make, patch, GCC/G++ 13 and Python 3.12. The archived lexer and parser outputs are reused. Set WORKERS to suit CPU and memory. The full schedules and compiler output can be regenerated and are excluded from the publication directory.

```bash
export REPO="$(cd .. && pwd)"
M="$PWD/methods"
cd "$(mktemp -d)"
python3 -B "$M/build.py"
WORKERS=6 python3 -B "$M/run.py"
python3 -B "$M/calibrate.py"
python3 -B "$M/analyse.py"
python3 -B "$M/dashboard.py"
```

The run script stops on a plan hash mismatch or historical outcome mismatch. Logs include wall-clock timing, so fresh log hashes can vary. The build path and toolchain may also affect binary hashes. Use numerical checks for independent builds. Each log pairs with a configuration by relative name under logs/ and configs/. The first lines contain the executable and schedule hashes. LINK, INPUT and ENDPT records are the raw integer counters consumed by the analysis.
