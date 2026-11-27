#!/bin/bash
# usage: rig.sh NAME URL_OR_PATH [NAME2 URL2 ...]   -> /workspace/UniRig/results/NAME_rigged.glb
# Batch every model into ONE pod session. A URL (e.g. Tripo export link) is downloaded on the pod,
# which is far faster than pushing files through Runpod's proxy SSH.
set -x
export TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1 PYOPENGL_PLATFORM=egl
cd /workspace/UniRig && source .venv/bin/activate && mkdir -p results inputs
while [ $# -ge 2 ]; do
  N=$1; IN=$2; shift 2
  case "$IN" in http*) curl -sfL "$IN" -o inputs/$N.glb; IN=inputs/$N.glb;; esac
  bash launch/inference/generate_skeleton.sh --input "$IN" --output results/${N}_skeleton.fbx
  bash launch/inference/generate_skin.sh --input results/${N}_skeleton.fbx --output results/${N}_skin.fbx
  bash launch/inference/merge.sh --source results/${N}_skin.fbx --target "$IN" --output results/${N}_rigged.glb
  ls -la results/${N}_rigged.glb && echo RIG_DONE_$N
done
echo ALL_DONE
