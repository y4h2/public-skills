#!/bin/bash
# UniRig one-shot setup on a Runpod "PyTorch 2.8.0 (CUDA 12.8)" pod. ~5 min.
# All fixes found in the 2026-11-26 run are folded in, so no debugging round is needed.
set -x
apt-get update -qq && apt-get install -y -qq git-lfs libegl1 libgles2 libglvnd0 libxrender1 libxi6 libxkbcommon0 libsm6 libgl1 >/dev/null 2>&1
mkdir -p /workspace && cd /workspace
export PATH=$HOME/.local/bin:$PATH
command -v uv || curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH=$HOME/.local/bin:$PATH
[ -d UniRig ] || git clone --depth 1 https://github.com/VAST-AI-Research/UniRig
cd UniRig && git lfs install && git lfs pull            # examples/*.glb are LFS pointers otherwise
uv venv --python 3.11 .venv                             # bpy 4.2 only ships cp311 wheels
source .venv/bin/activate
uv pip install torch==2.8.0 torchvision --index-url https://download.pytorch.org/whl/cu128
ABI=$(python -c "import torch;print(str(torch._C._GLIBCXX_USE_CXX11_ABI).upper())")
uv pip install "https://github.com/Dao-AILab/flash-attention/releases/download/v2.8.3/flash_attn-2.8.3+cu12torch2.8cxx11abi${ABI}-cp311-cp311-linux_x86_64.whl"
grep -v flash_attn requirements.txt > req2.txt && uv pip install -r req2.txt
uv pip install spconv-cu120 hf_transfer               # hf_transfer: pod sets HF_HUB_ENABLE_HF_TRANSFER=1
uv pip install torch_scatter torch_cluster -f https://data.pyg.org/whl/torch-2.8.0+cu128.html
uv pip install numpy==1.26.4
# a half-downloaded opt-350m config silently falls back to 12 heads -> "embed_dim must be divisible by num_heads"
rm -rf ${HF_HOME:-$HOME/.cache/huggingface}/hub/models--facebook--opt-350m
python -c "from transformers import AutoConfig;c=AutoConfig.from_pretrained('facebook/opt-350m');assert c.num_attention_heads==16;print('OPT_OK')"
python -c "import torch,flash_attn,spconv.pytorch,torch_scatter,torch_cluster,bpy;print('IMPORT_OK',torch.cuda.is_available(),bpy.app.version_string)"
echo SETUP_DONE
