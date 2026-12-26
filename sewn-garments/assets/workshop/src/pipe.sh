#!/bin/zsh
# pipe.sh <套名> <工作目录> <输出 glb>  （工作目录里已有 sewn_garment.blend 和贴图）
D=${0:A:h}; K=$1; W=$2; G=$3; B=/Applications/Blender.app/Contents/MacOS/Blender; PY=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13
if [[ -z $SKIP ]]; then
if [[ -z $SKIPSIM ]]; then
for a in "run 150 0.06" "walk 150 0.035" "idle 110 0"; do set -- ${=a}; $B -b $W/sewn_garment.blend --python $D/dump.py -- $1 $2 $3 $W > $W/$1.log 2>&1 & done; wait
grep -hE "^sim|Error|line [0-9]" $W/{run,walk,idle}.log
fi
[[ -f $W/sewn_rest.blend ]] && $B -b $W/sewn_rest.blend --python $D/trim_rest.py -- $W 2>&1 | grep -E 'trim_rest|Error'
$PY -I $D/prep.py $W || exit 1
[[ -f $W/bind_Coat.npz ]] && $B -t 6 -b --python $D/coat_in.py -- $W 2>&1 | grep -E '^.in|Error|line [0-9]'
export OPENBLAS_NUM_THREADS=3 VECLIB_MAXIMUM_THREADS=3
$PY -I -c "
import json,sys
n={'Shirt':48,'Skirt':80,'Pants':56,'Vest':32,'Trim':12,'Coat':120,'Lining':64,'Collar':40,'Button':18}
for g in [k for k,v in json.load(open(sys.argv[1]))['parts'].items() if not v.get('share')]: print(g,n.get(g,4))" $D/$K.json | while read g n; do $PY -I $D/ssdr.py $g $n $W & done; wait
fi
[[ -f $W/bind_Coat.npz ]] && { $PY -I $D/share.py $W || exit 1; }
$PY -I $D/build.py $G $W $D/$K.json
