#!/usr/bin/env bash
set -u
cd "$HOME/booksim2"
seeds=(101 202 303 404 505)

# Complete the two missing rates in the 64-endpoint Fat-Tree data.
ft_base="formal_fattree64_20260812"
for traffic in uniform hotspotmix; do
  for rate in 0.07 0.075; do
    for seed in "${seeds[@]}"; do
      name="fattree64_${traffic}_${rate}_seed${seed}"
      cfg="$ft_base/configs/${name}.conf"
      log="$ft_base/logs/${name}.txt"
      cp clean_mesh_torus_hotspot_runs/configs/mesh_uniform_0.02.conf "$cfg"
      sed -i "s/^topology = .*/topology = fattree;/; s/^routing_function = .*/routing_function = nca;/; s/^injection_rate = .*/injection_rate = ${rate};/; s/^traffic = .*/traffic = ${traffic};/" "$cfg"
      if [[ "$traffic" == hotspotmix ]]; then
        sed -i 's/^traffic = .*/traffic = hotspot_mix({0,20});/' "$cfg"
      fi
      ./src/booksim "$cfg" seed="$seed" > "$log" 2>&1
      echo "DONE $name"
    done
  done
done

echo REMAINING_RUNS_COMPLETE
