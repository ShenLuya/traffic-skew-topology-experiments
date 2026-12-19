# HDFS v3 read patterns on 64 simulated endpoints

## Finding

The effect of moving the busiest reader depends on the workload and load.
At 10 clients and fixed rate, Mesh/dor has higher mean delay than Torus/min_adapt
at endpoint 0 and lower delay at endpoint 27. Four of five paired seeds have
this ordering. The differences are small. This direction is opposite to the
synthetic single-destination example. At 5 clients and matched demand the
two means cross in the original direction, but **zero** paired seeds reproduce
that crossing. Seed-level differences vary substantially in magnitude. The
mean crossing alone is weak evidence. No condition reproduced the original
direction in any paired seed. These are exploratory comparisons.

Mean packet delay in cycles over five seeds, displayed as Mesh / Torus / Fat-Tree.
The right columns count paired reversals between 0 and 27 for Mesh versus Torus.
Original means Mesh is faster at 0 and slower at 27. Reverse means the converse.

| Clients | Load | Position 0 | Position 27 | Original | Reverse |
|---:|---|---|---|---:|---:|
| 5 | Fixed | 228.83 / 353.34 / 160.51 | 214.72 / 250.58 / 122.88 | 0/5 | 0/5 |
| 5 | Matched | 132.91 / 153.20 / 38.16 | 127.47 / 120.34 / 31.79 | 0/5 | 0/5 |
| 10 | Fixed | 28.61 / 27.56 / 13.73 | 27.21 / 27.56 / 13.70 | 0/5 | 4/5 |
| 10 | Matched | 466.27 / 308.30 / 47.11 | 464.66 / 308.23 / 34.30 | 0/5 | 1/5 |

See summary.csv for position 3, sample standard deviations and drain fractions.
paired.csv lists differences for every seed. Fat-Tree/nca has the lowest
mean in these four conditions at both tabulated positions. This is a
configuration comparison. It does not isolate topology from routing or cost.

## Data and inference limits

[Loghub HDFS v3 TraceBench](https://github.com/logpai/loghub/tree/master/HDFS)
records instrumented operations. Use the [Zenodo archive](https://zenodo.org/records/8196385/files/HDFS_v3_TraceBench.zip?download=1)
with MD5 c69999ff28933d2b163170d26c2faf64. Cite Zhou et al., TraceBench:
An Open Data Set for Trace-oriented Monitoring, CloudCom 2014, and Zhu et al.,
Loghub: A Large Collection of System Log Datasets for AI-driven Log Analytics,
ISSRE 2023. The raw archive and host identifiers are excluded.

We use the two normal NM_CL_r cases with multiple clients that fit 64 slots
alongside 50 DataNodes. Each success in blockSeekTo identifies the selected
server, block and requesting client. Payload direction goes from server to
client. Check counts by task and server against sendBlock and by task and
client against successful receive operations. Among 2,041 and 4,125 reads,
1,944 and 3,907 sends respectively also identify the block. The others say
only "send a block" and are checked by task and server counts. Exclude whole
tasks containing a failed checksumOk event (one and two tasks respectively).

| Clients | Retained reads | Busiest reader | Active endpoints | Idle slots |
|---:|---:|---:|---:|---:|
| 5 | 2,023 | 427 (21.11%) | 55 | 9 |
| 10 | 4,091 | 448 (10.95%) | 60 | 4 |

These shares arise from several similarly busy readers. They do not
reproduce a single hotspot with uniform background. reads5.csv and
reads10.csv count reads, in source rows and destination columns. Hosts
are indexed by sorted address within role, then padded with idle slots.
Read counts supply relative weights. Each simulated packet is one flit.
Block lengths, per-packet timing and actual network performance are unknown.
This is an application-derived traffic model, not measured packet replay.

## Simulation and checks

Fixed uses an average offered rate of 0.075 across all 64 slots. Expected
busiest demand is 1.0131 for 5 clients (above ejection capacity) and 0.5256
for 10. Matched uses 0.96 / (64 x busiest share), approximately 0.071066
and 0.136975. This matches the busiest destination, changing aggregate load.
Several other destinations may also be busy. Interpret all results as finite
batches, especially when substantial traffic drains after generation stops.

Source probabilities are proportional to row totals, with independent
Bernoulli arrivals and destinations sampled from row weights. Seed 101,
202, 303, 404 or 505 determines arrivals and an independently initialized
background placement. Within each seed only the busiest client swaps with
idle slots at 0, 3 or 27. Other active hosts remain fixed. Mesh geometry
applies only to Mesh. The same logical packets and times are shared across
these placements and three configurations. Seed and background effects
are not separately estimated. The 60 plans supply 180 simulations.

Traffic starts at cycle 0. Delay includes source waiting for packets scheduled
in [3000,12000). Stop generation and drain to completion. The APP_PLAN
environment variable activates trafficmanager.diff in BookSim2, overriding
the uniform placeholder in configs. Use APP_COUNTS in the logs. It reports
scheduled, issued, received, received before stop, measured, sum of measured
delays, measured packets received during drain and end cycle. All 12,353,319
scheduled packets across the 180 runs arrived. The archived build returns
255 on success. Control runs also reproduce the 64-endpoint 20% hotspot
reference at rate 0.075 and seed 101 on each configuration.

## Reproduction

From this directory, Python 3.12 can check archived results without BookSim.
Schedules are regenerated in a temporary directory and checked against
mappings.csv. The raw archive is needed only for optional re-extraction.

~~~sh
python -B analyse.py --verify
python -B verify_plans.py
~~~

For a fresh run, work in a copy of the repository under Ubuntu with
Python 3.12, GNU make, patch and g++. The second command builds from
the 06 archive, runs controls and then replaces the copied simulation
outputs. For an independent rerun, regenerate any checksum manifest.

~~~sh
python3 extract.py /path/to/HDFS_v3_TraceBench.zip
python3 experiment.py
python3 analyse.py
~~~

