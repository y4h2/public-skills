# 裙装 / 裤装套装（命令行，不走编辑器）。zsh src/outfits.sh <sew|sim|pipe> <套…>：nA 国风马面裙 nB 学院百褶裙 nC 街头直筒男 nT 收腿女 nW 阔腿女。裤装先分别做 nC1 nC2 / nT1 nT2 / nW2（nW1=nT1），再 pipe nC / nT / nW
# 顺序：sew nB → sim nB → pipe nB，成品在 web/nB.glb，中间文件在 工作/
D=${0:a:h}; R=${D:h}; ART=$R/art; P=$R/people; W=${W:-$R/工作}; mkdir -p $W $R/web; B=/Applications/Blender.app/Contents/MacOS/Blender; PY=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13
F="waist=0.15 hem=1.08 lift=0.12 top=1.535 shoulder_slope=15 sp_x=0.18 arm_depth=0.22 ua_x=0.262 hem_x=0.25 bust_dart=0.015 cap_h=0.11 cuff_ratio=1.0 res=640"
FT="waist=0.13 hem=1.06 lift=0.12 top=1.535 shoulder_slope=15 sp_x=0.18 arm_depth=0.22 ua_x=0.262 hem_x=0.25 bust_dart=0.015 cap_h=0.11 cuff_ratio=1.0 res=640"
M="waist=0.13 hem=1.12 lift=0.12 top=1.605 shoulder_slope=20 sp_x=0.215 arm_depth=0.235 ua_x=0.292 hem_x=0.28 bust_dart=0.008 cap_h=0.11 cuff_ratio=1.0 res=640"
typeset -A O; O=(
nB "glb=f $F neck_front=0.075 neck_back=0.012 shirt_collar=1 belt=1 tie=1 panel_deg=0 pleats=11 pleat_d=0.021 neck_w=0.068 rings=24 pin_top=0.09 sash=0.036 sash_out=0.006 pad_w=0.2771 pad_d=0.1861 skirt_len=0.54 flare=9 hip_ease=0.045 stitch=0.11 sleeve_len=0.1835 cuff_w=0.17 skirt_bend=6 skirt_mass=0.35 wb=1 belt_h=0.027 back_dart=0.16 front_dart=0.06"
nC1 "glb=m $M hem=1.07 waist=0.09 neck_front=0.07 neck_back=0.012 collar=0.016 vest=1 panel_deg=0 pleats=11 pleat_d=0.018 skirt_mass=0.5 neck_w=0.076 skirt_len=0.60 flare=24 rings=22 pin_top=0.09 sash=0.045 sash_out=0 pad_w=0.2861 pad_d=0.201 sleeve_len=0.198 wb=1 band_off=0.0100 back_dart=0.10 front_dart=0.04"
nC2 "glb=m pattern=draft:straight waist=0.09 sash=0.045 wb=1 band_off=0.0100"
nA "glb=f $F vneck=1 neck_front=0.14 neck_w=0.072 rings=28 pin_top=0.10 sash_out=0.006 pad_w=0.2771 pad_d=0.1861 sash=0.0448 skirt_len=0.68 flare=19 hip_ease=0.04 door=0.235 panel_deg=45 sleeve_len=0.294 cuff_w=0.19 skirt_bend=22 skirt_mass=0.25 wb=1 band_off=0.0135 back_dart=0.16 front_dart=0.06 yoke=0.09"
nT1 "glb=f $FT neck_front=0.07 neck_back=0.012 collar=0.016 vest=1 panel_deg=0 pleats=11 pleat_d=0.018 skirt_mass=0.5 neck_w=0.068 skirt_len=0.60 flare=24 rings=22 pin_top=0.09 sash=0.042 sash_out=0 pad_w=0.2878 pad_d=0.1878 sleeve_len=0.184 hem=1.07 waist=0.09 wb=1 band_off=0.0100 back_dart=0.14 front_dart=0.05"
nT2 "glb=f pattern=draft:tapered waist=0.09 sash=0.042 wb=1 band_off=0.0100"
nW2 "glb=f pattern=draft:wide waist=0.09 sash=0.042 wb=1 band_off=0.0100"); X2="skirt=0 leg_apose=8 settle=60 waist_shrink=0.15 pants_hem=0.10 cuff3d=0.05 pin_top=0.06 shirt_bend=4 shirt_mass=0.4 col_out=0.003 cinch=0 res=640"
sewn(){ local k=$1; mkdir -p $W/$k; local o=(${=O[$k]}); [[ $k = *2 ]] && o+=(${=X2}); o=("${o[@]/#glb=f/glb=$P/f_sim.glb}"); o=("${o[@]/#glb=m/glb=$P/m_sim.glb}"); $B -b --python $D/look.py -- $o out=$W/$k "${@:2}" > $W/$k/log$3.txt 2>&1; grep -hE "\[waist|Error|line [0-9]|尺寸表|量身|Assert" $W/$k/log$3.txt | sed "s/^/$k /"; }
sims(){ local k=$1; for a in "run 150 0.06" "walk 150 0.035" "idle 110 0"; do set -- ${=a}; $B -b $W/$k/sewn_garment.blend --python $D/dump.py -- $1 $2 $3 $W/$k > $W/$k/$1.log 2>&1 & done; wait; grep -hE "Error|line [0-9]" $W/$k/{run,walk,idle}.log | sed "s/^/$k /"; }
st=$1; shift
case $st in
rest) for k in $@; do sewn $k stage=1 & done; wait;;
sew) for k in $@; do (sewn $k stage=1; sewn $k render=0 2) & done; wait;;
sew2) for k in $@; do sewn $k render=0 2 & done; wait;;
sim) for k in $@; do sims $k; done;;
pipe) for k in $@; do ( mkdir -p $W/$k; [[ $k = ?W ]] && ln -sfn $W/${k[1]}T1 $W/${k[1]}W1; case $k in ?A) t=tex_A; r=$k;; hB) t=tex_B; r=hB;; nB) t=tex_B; r=nB;; *) t=tex_C; r=${k}2;; esac
 $B -b $W/$r/sewn_rest.blend --python $D/$t.py -- $W/$k $ART > $W/$k/tex.log 2>&1; grep -E "Error|line [0-9]" $W/$k/tex.log
 if [[ $r = *2 ]]; then $PY -I $D/merge_C.py $W/$k || exit; cp $W/${k}1/trim_rest.npz $W/$k/ 2>/dev/null; fi
 export WB=0; [[ $k = n* ]] && export WB=1; SKIPSIM=1 zsh $D/pipe.sh $k $W/$k $D/../web/$k.glb > $W/$k/pipe.log 2>&1; grep -E "Error|line [0-9]|GLB|碎褶|assert" $W/$k/pipe.log | sed "s/^/$k /" ) & done; wait;;
esac
