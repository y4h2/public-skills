#!/bin/bash
# 改原图 + 出分束图（用 Codex CLI 自带的出图工具，走 ChatGPT 订阅）。换别的出图工具时照抄下面两段英文提示词。
#   scripts/refs.sh 目录 "fringe 4-5 pointed clumps, each side 5-6 large leaf-shaped clumps, back 8-10 large clumps in 3 tiers"
# 目录里先放好 Front.png Right.png Left.png Back.png（1024x1024，同一比例）。产物在 目录/simple/ 和 目录/ids/
set -u; D=$(cd "$1" && pwd); N=$2; mkdir -p "$D/simple" "$D/ids"
KEEP="Keep the exact same 1024x1024 canvas, camera, head position, scale and pixel alignment. White background, no text."
SIMPLE="Redraw ONLY the hair as a simplified modelling reference for a 3D artist. Merge the many thin strands into a few LARGE clean clumps ($N). Flat cel shading: one flat base colour plus one single darker shadow tone placed only where one clump overlaps another. Remove all gloss, highlights, gradients, strand lines and streaks inside clumps. Keep the hairstyle, silhouette, hair colour, hair accessories and face. $KEEP"
IDS="Turn the hair into a clean flat colour ID map for a 3D modeller. Each LARGE hair clump, including its own darker shadow strip, becomes ONE region filled with one single flat saturated solid colour; shadow strips are NOT separate regions. No gradients, no shading. Thin black outline around each clump; neighbouring clumps have clearly different colours. Follow clump boundaries, tips and overlaps exactly. Colour families by layer: fringe in reds and oranges, side clumps in greens, top clumps growing from the parting in blues and cyans, lower back and nape clumps in purples and magentas. Skin and face stay as pale line art. $KEEP"
gen() { local out=$1 text=$2; shift 2; local imgs=(); for f in "$@"; do imgs+=(-i "$f"); done
  codex exec --sandbox workspace-write --skip-git-repo-check -C "$(dirname "$out")" "${imgs[@]}" -- "$text Use your built-in image tool. Save the result to $out. Do not do anything else." >"${out%.png}.log" 2>&1 </dev/null
  [ -f "$out" ] && echo "$out" || echo "失败：$out，看 ${out%.png}.log" >&2; }
gen "$D/simple/Front.png" "The attached image is the edit target. $SIMPLE" "$D/Front.png"
[ -f "$D/simple/Front.png" ] || exit 1
for v in Right Left Back; do gen "$D/simple/$v.png" "The FIRST attached image is the edit target. The SECOND is the already simplified front view of the same character: match its clump size, colours and flat style, and make the clumps agree with it. $SIMPLE" "$D/$v.png" "$D/simple/Front.png" & done; wait
for v in Front Right Left Back; do [ -f "$D/simple/$v.png" ] && gen "$D/ids/$v.png" "The attached image is the edit target. $IDS" "$D/simple/$v.png" & done; wait
