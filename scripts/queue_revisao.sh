#!/bin/zsh
# Experiment queue for the paper revision (ADR 0005). Runs sequentially, 9 processes at a time.
ROOT=${0:A:h:h}; cd $ROOT
PY=/opt/miniconda3/envs/cvrp-env/bin/python
X="X-n101-k25 X-n125-k30 X-n148-k46 X-n176-k26 X-n200-k36 X-n223-k34 X-n247-k50 X-n270-k35 X-n298-k31 X-n322-k28 X-n351-k40 X-n393-k38 X-n449-k29 X-n502-k39 X-n561-k42 X-n627-k43 X-n701-k44 X-n801-k40 X-n895-k37 X-n1001-k43"
while pgrep -f "scripts/pyvrp_baseline.py --dataset dataset/Vrp-Set-A" > /dev/null; do sleep 60; done
echo "$(date) 1/4 ACO+TS 10 seeds"
mkdir -p analise/ab_10sementes_aco_ts
for s in {1..10}; do
  $PY main.py --dataset dataset/Vrp-Set-A dataset/Vrp-Set-B --elitist --no_eliminate --seed $s --workers 9 \
    --output analise/ab_10sementes_aco_ts/ACO_TS_seed_$s.csv > logs/aco_seed_$s.log 2>&1
done
echo "$(date) 2/4 X ours"
OUT=analise/x_amostra; mkdir -p $OUT/logs
for i in ${(Oa)=X}; do for s in {1..5}; do echo "$i $s $OUT"; done; done | xargs -n 3 -P 9 scripts/x_job.sh
echo "$(date) 3/4 X PyVRP"
$PY scripts/pyvrp_baseline.py --dataset dataset/Vrp-Set-X --file ${=X} --time_per_customer 2.4 --no_fleet_limit \
  --seeds 1 2 3 4 5 --workers 9 --output analise/pyvrp/X_pyvrp_dimacs.csv > logs/pyvrp_x.log 2>&1
echo "$(date) 4/4 Li + Loggi PyVRP 2 h"
$PY scripts/pyvrp_baseline.py --dataset dataset/Vrp-Set-Li dataset/Vrp-Set-D --file Li_ Loggi --time_limit 7200 --seeds 1 \
  --workers 9 --output analise/pyvrp/Li_Loggi_pyvrp_2h.csv > logs/pyvrp_li_loggi.log 2>&1
echo "$(date) DONE"
