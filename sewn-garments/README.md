# sewn-garments

A Claude Code skill for making clothes for 3D characters the way real clothes are made: draw flat pattern pieces, sew the edges together, let the cloth hang on a body. It runs Blender in the background and exports a GLB with idle, walk and run that plays in three.js.

![six patterns](assets/six-patterns.gif)

What's inside:

- a browser editor for a coat, a top and trousers: sliders, live pattern view, version history, a check that counts points poking through the cloth
- command line recipes for the two skirts (knife pleats, mamianqun) and three trouser cuts
- a script that lets Codex paint artwork straight onto the coat's flat pieces, so a new design needs no new sewing or simulation
- pattern making notes and a table of "it looks wrong like this → change that"

The instructions in [SKILL.md](SKILL.md) and the editor are in Chinese. Claude Code reads them fine, and you can talk to it in English.

## Setup

Tested on macOS with Blender 5.2 only. The Blender path is hard-coded to `/Applications/Blender.app`.

1. Install Blender 5.2, ffmpeg and tmux.
2. In Blender, go to Preferences → Get Extensions and install MPFB (tested with 2.0.17).
3. Download and unzip the [MakeHuman system assets](https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html). The core assets are CC0.
4. Download [Xbot.glb](https://github.com/mrdoob/three.js/blob/dev/examples/models/gltf/Xbot.glb) from the three.js examples. The motion comes from it.

```bash
git clone https://github.com/y4h2/public-skills.git
cp -R public-skills/sewn-garments ~/.claude/skills/
zsh ~/.claude/skills/sewn-garments/scripts/new_workshop.sh ~/my-clothes <Xbot.glb> <unzipped assets folder>
```

The last command builds the two bodies and starts the editor at http://127.0.0.1:18788/. A new workshop has no versions yet, so run one full build first.

No bodies or motion files are included. Xbot and its motion come from Mixamo: check Mixamo's terms before you share the generated bodies or finished GLBs.

## Known limits

- The motion is baked. A new animation needs a new simulation.
- The editor only has the male body. The skirts run from the command line.
- The A-line coat (164 cm hem) clips slightly while running.
- The screenshot and video scripts in `src/qa` use the `ego-browser` CLI. Making clothes doesn't need them.

## Credits

- [TY (@dycwjb5992363)](https://x.com/dycwjb5992363), whose cloth posts started this. Modelling the pleats instead of painting them on comes from one of them.
- [FormFabric](https://github.com/nodemode-dev/formfabric) (Apache-2.0): matching points on both sides of a seam, and the fabric table behind the stiffness targets. No code was copied.
- [GarmentCode](https://github.com/maria-korosteleva/GarmentCode) (MIT): the first real patterns I sewed. `gc_pattern.py` reads its JSON files.
- [MPFB / MakeHuman](https://static.makehumancommunity.org/mpfb.html) for the bodies, [three.js](https://github.com/mrdoob/three.js) (MIT, bundled in the editor) for playback.
- Pattern making sources are listed at the end of [references/pattern-notes.md](references/pattern-notes.md).
