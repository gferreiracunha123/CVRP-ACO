#!/bin/zsh
# One run of the hybrid method on an X instance: x_job.sh <instance> <seed> <outdir>
# Time limit: DIMACS rule T = 2.4 s per customer. Parameters follow the paper (Table params):
# instances up to 200 nodes use the A/B setting, larger ones the Li/LoggiBUD setting.
# X instances have no fixed fleet (k is the minimum number of routes), hence --no_fleet_limit.
INST=$1; SEED=$2; OUT=$3
ROOT=${0:A:h:h}
cd $ROOT
N=$(echo $INST | sed -E 's/X-n([0-9]+)-.*/\1/')
T=$(( (N - 1) * 24 / 10 ))
if (( N <= 200 )); then P=(--ants 20 --beta 2); else P=(--granular 30 --beta 4 --ants 10); fi
/opt/miniconda3/envs/cvrp-env/bin/python main.py --dataset dataset/Vrp-Set-X --file ${INST}.vrp $P \
  --ite 1000000 --patience 1000000 --time_limit $T --elitist --AG --no_fleet_limit --seed $SEED \
  --output $OUT/X_ours_seed_${SEED}_${INST}.csv > $OUT/logs/${INST}_s${SEED}.log 2>&1
