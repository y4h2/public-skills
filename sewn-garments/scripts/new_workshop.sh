#!/bin/zsh
# 开一个做衣服的工作目录，生成人体，把编辑器跑起来。zsh new_workshop.sh <新目录> <Xbot.glb> <MPFB 素材目录> [端口=18788]
set -e; S=${0:a:h:h}; D=${1:a}; P=${4:-18788}; PY=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13
[[ -n $1 && -f $2 && -d $3 ]] || { echo "用法：new_workshop.sh <新目录> <Xbot.glb> <MPFB 素材目录> [端口]"; exit 1; }
[[ -e $D ]] && { echo "$D 已经存在，换个名字，或者直接用它"; exit 1; }
[[ -x $PY ]] || { echo "找不到 Blender 5.2 自带的 Python：$PY"; exit 1; }
lsof -nP -iTCP:$P -sTCP:LISTEN >/dev/null && { echo "端口 $P 有人在用，换一个"; exit 1; }
mkdir -p ${D:h}; cp -R $S/assets/workshop $D; mkdir -p $D/web
zsh $D/src/people.sh $2 $3
N=sewn-$P; tmux new-session -d -s $N "exec $PY -I '$D/编辑器/server.py' $P"
for i in {1..20}; do curl -sf localhost:$P/state >/dev/null && break; sleep .5; done
curl -sf localhost:$P/state >/dev/null || { echo "编辑器没起来，看 tmux attach -t $N"; exit 1; }
echo "工作目录 $D"; echo "编辑器 http://127.0.0.1:$P/ （tmux：$N）"
