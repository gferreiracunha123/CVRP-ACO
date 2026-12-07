#!/bin/zsh
# XL rerun on the 5 most promising instances (ADR 0006): 4 new seeds x 3 h, then 3 h warm start from the best route.
ROOT=${0:A:h:h}; cd $ROOT
PY=/opt/miniconda3/envs/cvrp-env/bin/python
C="XL-n4535-k1134 XL-n7353-k1471 XL-n2727-k546 XL-n3484-k436 XL-n2354-k631"
$PY scripts/queue_xl.py --instances ${=C} --seeds 2 3 4 5 --tag rerun
$PY scripts/queue_xl.py --instances ${=C} --seeds 6 --tag warm --init_routes auto
