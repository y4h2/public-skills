#!/bin/zsh
# 生成男女两个人体。在工作目录里跑：zsh src/people.sh <Xbot.glb> <MPFB 素材目录>
# Xbot.glb 从 three.js 仓库拿（examples/models/gltf/Xbot.glb）；素材目录见 SKILL.md「第一次用」。输出 people/ 和 编辑器/data/m_sim.glb
set -e; [[ -f $1 && -d $2 ]] || { echo "用法：people.sh <Xbot.glb> <MPFB 素材目录>"; exit 1; }
X=${1:a}; A=${2:a}; S=${0:a:h}; R=${S:h}; H=$R/工作/人体; mkdir -p $H $R/people; B=/Applications/Blender.app/Contents/MacOS/Blender; PY=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13
OUT_DIR=$H MPFB_ASSETS=$A $B -b --python $S/build_human.py > $H/build.log 2>&1 || true
[[ -f $H/h_f.blend && -f $H/h_m.blend ]] || { echo "人体没建成："; grep -vE "^$|^Blender|^Info" $H/build.log | tail -5; exit 1; }
for k in f=1.80 m=1.85; do $B -b $H/h_${k%%=*}.blend --python $S/make_human.py -- $X $H/${k%%=*} ${k##*=} > $H/${k%%=*}.log 2>&1 & done; wait
for f in f_sim f_show m_sim m_show; do [[ -f $H/$f.glb ]] || { echo "$f 没生成，看 $H/${f%%_*}.log"; exit 1; }; done
$PY -I $S/fixmat.py $H/f_show.glb $H/m_show.glb > $H/fix.log; cp $H/{f,m}_{sim,show}.glb $R/people/; cp $H/m_sim.glb $R/编辑器/data/; echo "人体好了：people/"
