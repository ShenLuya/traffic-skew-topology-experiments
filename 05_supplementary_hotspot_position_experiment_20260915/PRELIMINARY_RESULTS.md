# Five-seed hotspot-position results

## Scope

This study keeps the completed main experiment unchanged and adds hotspot nodes 3
and 27. It uses Mesh, Torus, and Fat-Tree with 64 endpoints, rates 0.06, 0.075, and
0.08, and seeds 101, 202, 303, 404, and 505. Node-0 means below use the same five
archived seeds for a matched comparison.

## Mean packet latency (cycles)

| Topology | Rate | Node 0 baseline | Node 3 | Node 27 |
|---|---:|---:|---:|---:|
| Mesh | 0.060 | 28.78 | 27.64 | 26.66 |
| Mesh | 0.075 | 30.33 | 29.31 | 96.34 |
| Mesh | 0.080 | 64.06 | 63.89 | Threshold exit (5/5) |
| Torus | 0.060 | 26.89 | 26.88 | 26.78 |
| Torus | 0.075 | 40.95 | 40.93 | 55.36 |
| Torus | 0.080 | Threshold exit (5/5) | Threshold exit (5/5) | Threshold exit (5/5) |
| Fat-Tree | 0.060 | 13.43 | 13.43 | 13.43 |
| Fat-Tree | 0.075 | 17.21 | 16.70 | 18.23 |
| Fat-Tree | 0.080 | 79.02 | 84.60 | 77.93 |

## Conclusions

1. At rate 0.06, hotspot identity has little effect in all three topologies. The
   largest difference from node 0 is about 7.4%, observed for Mesh node 27.
2. Physical hotspot position matters near saturation in Mesh. At rate 0.075, the
   interior node 27 has 3.18 times the corner node-0 latency. At rate 0.08, all
   five node-27 runs reach the congestion threshold while nodes 0 and 3 retain
   final statistics.
3. Torus endpoints are topologically symmetric. Its node-number differences
   should be treated as finite-sample variation, not a physical edge-versus-center
   effect. All tested hotspot identities reach the congestion threshold at 0.08.
4. Fat-Tree terminals are also symmetric under this configuration. It retains
   final statistics for every tested hotspot identity through rate 0.08. The
   intervals near saturation are wide, so small differences must not be ranked.
5. The original node-0 main experiment remains useful, but it represents one
   hotspot placement. The five-seed study shows that topology conclusions near
   saturation should explicitly discuss placement sensitivity.

## Suggested manuscript wording

As a matched sensitivity analysis, we relocated the 20% hotspot from node 0 to
nodes 3 and 27 while preserving the 64-endpoint configuration and all other
BookSim parameters. At low offered load (0.06 flits/node/cycle), mean latency
changed only slightly across hotspot identities. Near saturation, Mesh showed a
clear physical placement effect: at a load of 0.075, the interior node-27 case
reached 96.34 cycles, compared with 30.33 cycles for corner node 0, and at 0.08
all five node-27 runs exceeded the simulation's 500-cycle congestion threshold.
Torus reached the same threshold at 0.08 for all three hotspot identities,
whereas Fat-Tree retained final statistics through 0.08. Because Torus and
Fat-Tree endpoints are topologically symmetric, their differences across node
identifiers are interpreted as finite-sample variation rather than
edge-versus-center effects. The five-seed results therefore identify hotspot
placement as an important Mesh sensitivity variable near saturation while
confirming the broader three-topology saturation trends.

## Optional future work

- Consider one extra rate around the Mesh node-27 transition (between 0.075 and
  0.08) only if a more precise saturation boundary is needed.
- Report congestion-threshold exits as outcomes, not as missing observations.
- Keep the source and executable hashes with the final data archive.
