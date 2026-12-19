# Spark shuffle measurements

The source is the [January 2024 NYC TLC yellow taxi file](https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet).
Only pickup and drop-off zone IDs are used. Each input row goes to source partition
(row number modulo 64, starting at zero). Destination keys are pickup zone, drop-off zone
or 1000 × pickup + drop-off. Integer keys are partitioned modulo 64. Multiple zones can
share a destination. Spark 3.5.5 ran locally with three concurrent tasks and LZ4 compression.

[summary.csv](summary.csv) reports peak shares with and without local transfers.
[task_bytes.csv](task_bytes.csv) lists source task totals. In [../inputs/](../inputs/),
the suffixes records, received and bytes denote expected counts, actual Spark counts
and compressed shuffle block lengths. Only the byte matrices drive BookSim2.

## Optional measurement from raw trips

Use a fresh copy with Windows Python 3.12, NumPy, PyArrow and Ubuntu on WSL.
From 08_application_workloads, save the linked file as sources/yellow_tripdata_2024-01.parquet.
The scripts use the hashes and download links in [provenance.json](provenance.json).
Setup fetches the pinned Spark and JDK packages into runtime. Run the following from
08_application_workloads, keeping that directory as the working directory.

~~~sh
python spark/prepare.py
python spark/setup.py
python spark/launch.py
python spark/audit.py
python spark/report.py
~~~

The audit checks 12,288 matrix entries and 192 Spark task totals. The final command
prints the measured shares and refreshes the input checksum list for a new run.
Keep the original archive for comparison. Downstream simulations are a separate step.
