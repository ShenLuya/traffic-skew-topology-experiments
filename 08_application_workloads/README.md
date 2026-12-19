# NYC taxi trips · Spark shuffle and 64-endpoint BookSim2

[中文说明](#实验说明) · [Spark demand](spark/summary.csv) · [Simulation results](booksim64/summary.csv) · [Paired comparisons](booksim64/rankings.csv) · [Figure](booksim64/paired.png)

We measured how Spark partitioned 2,964,624 January 2024 yellow taxi records from
[NYC TLC](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page). We then used the
compressed shuffle bytes to model communication across 64 simulated endpoints.

| Stage | Files | What to read |
|---|---|---|
| 1. Measure shuffle | [spark/](spark/) | [Source and software versions](spark/provenance.json), scripts, [192 task counts](spark/task_bytes.csv), [three partitioning results](spark/summary.csv) |
| 2. Build network demand | [inputs/](inputs/) | For pickup, dropoff and pair, rows are sending partitions and columns are receiving partitions. Each 64 × 64 matrix stores expected records, received records or compressed bytes. |
| 3. Compare placements | [booksim64/](booksim64/) | [90 placements](booksim64/mappings.csv), [270 runs](booksim64/runs.csv), [configurations](booksim64/configs/), [logs](booksim64/logs/) and three additional controls |
| 4. Check results | [booksim64/paired.csv](booksim64/paired.csv) | Per-seed differences, [six comparisons](booksim64/rankings.csv) and [printable plot](booksim64/paired.pdf) |

## Findings

The three partition keys use the same trips. The busiest receiving share excludes local transfers
between colocated partitions. Each cell below counts paired seeds in which Mesh had lower mean packet
latency than Torus at node 0 and higher latency at node 27.

| Partition key | Peak byte share | Fixed rate | Matched peak demand |
|---|---:|---:|---:|
| Pickup zone | 8.218% | 0/5 | 1/5 |
| Drop-off zone | 6.340% | 0/5 | 2/5 |
| Pickup and drop-off | 2.964% | 0/5 | 0/5 |

None of the six five-seed means showed that reversal. At a fixed average rate of 0.075,
Torus had lower mean latency at both positions in all three workloads. Matching the peak
demand to 0.96 flits/cycle changes the total traffic. Mesh then had lower mean latency at
both positions. Some batches had large backlogs, particularly for the combined key.
The packet timings are synthetic. Latencies describe finite simulations.

## Verify from a clean checkout

From the repository root, use Python 3.12 with the standard library.

~~~sh
python -B 08_application_workloads/verify.py
~~~

This reads the published matrices, configuration files, logs and summary tables without
running Spark or BookSim. The two checksum lists cover the two stages separately.
To simulate from the published matrices, use a separate copy on Ubuntu with Python 3.12,
GNU make, g++ and the repository's archived BookSim source in folder 06. Install NumPy,
pandas and matplotlib for the analysis. These commands regenerate outputs in that copy.

~~~sh
cd 08_application_workloads/booksim64
python3 experiment.py
python3 analyse.py
~~~

The runner regenerates packet schedules from the byte matrices. The mappings table contains
the schedule hashes. Raw trips, build files, runtimes, temporary data and generated schedules
are omitted. To repeat the Spark measurement from the source data, see [spark/README.md](spark/README.md).

## 实验说明

三种分区方式共用一批订单。先读 [Spark 汇总](spark/summary.csv) 看数据集中在哪个分区，
再读 [BookSim2 结果](booksim64/README.md) 看位置变化对三种网络配置的影响。
每种分区键 × 两档负载 × 三个位置 × 三种网络配置 × 五个种子，共 270 次应用仿真，另有 3 次基准校验。

上车区、下车区和起终点组合的六组均值都没有重现合成单热点的排名反转。
即使最忙分区承担相同的预期流量，全网负载和其他分区的分布仍会变化。
应用矩阵来自单机 Spark 实测，数据包时序由模型生成，不能据此推断真实集群的传输延迟。
