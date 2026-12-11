#!/bin/zsh
# Parameter screening on one XL instance (30 min per run), 9 runs in parallel.
# Usage: zsh scripts/tune_xl.sh XL-n1094-k157 1800
ROOT=${0:A:h:h}; cd $ROOT
PY=/opt/miniconda3/envs/cvrp-env/bin/python
INST=${1:-XL-n1094-k157}; T=${2:-1800}
OUT=analise/xl/tuning; mkdir -p $OUT logs/xl/tuning
BASE="--dataset dataset/XL --file $INST.vrp --beta 4 --elitist --AG --no_fleet_limit --ite 100000000 --patience 100000000 --time_limit $T --trace --save_routes"
run() {  # name seed extra-args...
  local name=$1 seed=$2; shift 2
  $PY main.py ${=BASE} --seed $seed "$@" --output $OUT/${INST}_${name}_s$seed.csv > logs/xl/tuning/${INST}_${name}_s$seed.log 2>&1
}
for s in 2 3; do
  run base    $s --granular 30 --ants 10 &
  run g50     $s --granular 50 --ants 10 &
  run ants20  $s --granular 30 --ants 20 &
  run restart $s --granular 30 --ants 10 --restart 100 &
done
run warm 2 --granular 30 --ants 10 --init_routes auto &
wait
echo "$(date) tuning $INST done"
