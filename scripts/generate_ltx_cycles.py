"""Render the selected Studio LTX cycles from cached poses, in dependency order."""

import argparse

import av
from PIL import Image
from safetensors.torch import load_file
import torch

from scripts.generate_ltx_gestures import BUILD, ROOT, pipeline, render_clip, video_frame

WORK = BUILD / "v2"
CACHE = WORK / "prompts.safetensors"
PREFIX = 'Locked-off waist-up footage of a female television presenter in a sparkling peach one-shoulder gown. '
SUFFIX = ' Her hands are empty. She faces the camera, her shoulders relaxed. Realistic, fluid, expressive gestures. Static camera, no zoom.'
PROMPTS = {
    "question": "While speaking she separates her hands and bends both elbows, turning both palms face up at her sides in a questioning shrug, then brings her hands together again.",
    "show": "She opens her hands and spreads them apart in front of her chest as if demonstrating the dimensions of a box, her open palms facing each other. She gestures rhythmically as she explains.",
    "thumb": "She lifts her right hand, making a clear thumbs up sign at shoulder height. She smiles and gives a reassuring nod then lowers her hand.",
    "sales": "She moves her right arm out from her waist towards the camera with palm upwards and fingers together, as if presenting a prize, then sweeps her hand to the side.",
    "welcome": "She raises her right hand to the side of her head, palm facing forward. She waves her hand side to side in a friendly greeting, then lowers her arm.",
    "check": "She raises one index finger straight up at shoulder level making an important point. She then lowers her hand.",
    "listen": "She lifts her left hand next to her left ear, cup-shaped fingers behind her ear, leaning slightly forward as she listens.",
    "invite": "She raises her left arm and opens her left palm out to the side at chest height as if presenting a special offer, then lowers her hand.",
    "thanks": "The woman brings her right palm flat over her heart in a warm gesture of appreciation, gives a slight nod and returns her hands to her waist.",
    "relax": "She takes a deep breath, shifts her weight, adjusts the position of her hands and then gently clasps them back in front of her waist.",
}

# A reference is a clip name and a zero-based frame number. Output keyframes
# are multiples of eight for the temporal compression of the LTX VAE.
REST = ("ask2", 62)
ANCHORS = {
    "ask2": ("question", 42, 384, 65, {0: None}),
    "show2": ("show", 42, 384, 65, {0: None}),
    "shapes": ("show", 123, 480, 73, {0: REST}),
    "hips": ("invite", 7, 480, 73, {0: REST}),
}
# Prompt, seed, final frame, and intermediate hand positions.
CYCLES = {
    "calmer": ("relax", 42, 96, {}),
    "wave": ("welcome", 42, 80, {24: ("greet-42", 24), 40: ("greet-42", 41), 56: ("greet-42", 26)}),
    "assure": ("thanks", 42, 80, {24: ("product-7-54-fold-42", 42), 48: ("product-7-54-fold-42", 60)}),
    "point": ("show", 32, 80, {24: ("shapes", 50), 48: ("shapes", 60)}),
    "question": ("question", 17, 80, {24: ("hips", 40), 40: ("hips", 48), 56: ("hips", 43)}),
    "explain": ("show", 7, 80, {24: ("show2", 44), 48: ("product-7-54-idle-42", 62)}),
    "unfold": ("sales", 21, 72, {24: ("hips", 36), 40: ("hips", 42)}),
    "quote": ("invite", 91, 80, {32: ("shapes", 39), 48: ("shapes", 38)}),
}


def reference(pose):
    if pose is None:
        return Image.open(ROOT / "data/avatars/wav2lip256_avatar1/full_imgs/00000000.png").convert("RGB")
    name, index = pose
    return video_frame(WORK if name in ANCHORS else BUILD / "studio-poses", name, index)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--encode", action="store_true", help="Build the separate T5 prompt cache and exit")
    args = parser.parse_args()
    WORK.mkdir(exist_ok=True, parents=True)
    torch.set_num_threads(3)
    if args.encode:
        from scripts.encode_ltx_prompts import encode

        encode(PROMPTS, PREFIX, SUFFIX, CACHE)
        return

    recipes = dict(ANCHORS)
    for take, (action, seed, end, middle) in CYCLES.items():
        recipes[take] = (action, seed, 480, end + 1, {0: REST, **middle, end: REST})

    pipe = None
    for take, (action, seed, width, count, poses) in recipes.items():
        path = WORK / (take + ".mp4")
        if path.is_file():
            with av.open(str(path)) as video:
                stream = video.streams.video[0]
                if (stream.frames, stream.width, stream.height) != (count, width, width * 4 // 3):
                    raise ValueError(f"Review cached clip {path}")
            print("Cached", path.name)
            continue
        if pipe is None:
            pipe = pipeline(BUILD / "ltx", True)
            prompts = load_file(str(CACHE), device="cuda")
        # The original lower resolution anchors used a tiled VAE decoder.
        if width == 384:
            pipe.vae.enable_tiling(tile_sample_min_height=384, tile_sample_min_width=320,
                                   tile_sample_stride_height=320, tile_sample_stride_width=256)
        else:
            pipe.vae.enable_tiling(tile_sample_min_height=640, tile_sample_min_width=480)
        inputs = dict(
            image=[reference(pose) for pose in poses.values()],
            video=[None] * len(poses),
            strength=[1.0] * len(poses),
            frame_index=list(poses),
            num_frames=count,
            image_cond_noise_scale=0.0,
        )
        render_clip(pipe, prompts, action, seed, width, inputs, path)


if __name__ == "__main__":
    main()
