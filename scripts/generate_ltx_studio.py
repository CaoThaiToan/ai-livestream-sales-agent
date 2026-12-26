"""Generate motion references only. No generated pixels are shown in Studio."""
import argparse

import torch

from scripts.generate_ltx_gestures import BUILD
from scripts.generate_ltx_single_arm import render_group

WORK = BUILD / "v6" / "takes"
CACHE = WORK / "prompts.safetensors"
PREFIX = "A live television presenter in a one-shoulder gold dress speaks to the audience in a red studio. "
SUFFIX = " She faces the camera again. Her hands stay at rest. Natural real-time motion, static camera, no cuts."
# One continuous take per cue. Only relative 3D head rotations leave the build folder.
PROMPTS = {
    "bow": "She smiles warmly in gratitude and bows her head down once, then lifts her chin again.",
    "nod": "She nods once in agreement, lowering her chin briefly and raising it again.",
    "double_nod": "She nods her head twice, two small affirmative beats while speaking.",
    "welcome_nod": "Smiling with recognition she lifts her chin in greeting and then dips her head.",
    "listen": "She tips her head to her right shoulder and listens attentively to a question.",
    "inquire": "With a curious expression she inclines her head toward her left shoulder as she asks a question.",
    "read": "She briefly glances down to her right to read the next comment and looks back up.",
    "check": "She turns her head slightly to her left and glances down to check some information.",
    "explain": "She speaks slowly, tipping her head to one side and gently raising her chin to emphasize her point.",
    "compare": "She turns her head from one side to the other as she explains two choices.",
    "present": "She turns her head a little to her right, looks back at us and nods gently.",
    "invite": "She looks to the left, tilts her head and gives an encouraging smile as she turns back.",
}
RECIPES = tuple((name, name, seed, 384, 65, None) for name, seed in zip(
    PROMPTS, (31, 7, 42, 123, 15, 82, 19, 37, 28, 17, 23, 59), strict=True
))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--encode", action="store_true", help="Build T5 embeddings and exit")
    args = parser.parse_args()
    WORK.mkdir(exist_ok=True, parents=True)
    torch.set_num_threads(3)
    if args.encode:
        from scripts.encode_ltx_prompts import encode
        encode(PROMPTS, PREFIX, SUFFIX, CACHE)
        return
    render_group(RECIPES, output=WORK, cache=CACHE)


if __name__ == "__main__":
    main()
