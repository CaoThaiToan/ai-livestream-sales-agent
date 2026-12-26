"""Rebuild the five motion candidates used by pack_ltx_single_arm, offline."""

import argparse
import gc

import av
from PIL import Image
import torch
from safetensors.torch import load_file

from scripts.generate_ltx_gestures import BUILD, pipeline, render_clip, video_frame
from scripts.pack_ltx_gestures import SOURCE
from scripts.pack_ltx_single_arm import WORK

CACHE = WORK / "prompts.safetensors"
PREFIX = 'A continuous live action shot of a woman in a gold dress speaking in a television studio. Her left hand remains stationary on her hip. '
SUFFIX = ' Her fingers stay together. Clear focus on the hand, natural motion, detailed skin texture. Fixed camera, no zoom.'
PROMPTS = {
    "hello": "She slowly raises only her right forearm on the left side of the image, bending her elbow. She holds her right hand next to her head palm facing the camera to wave hello.",
    "quote": "She bends her right elbow and raises her open right hand to her side at chest height, palm facing up, her four fingers pointing to the left edge of the screen, presenting an item on her palm.",
    "one": "She bends her right elbow and raises her right hand to her shoulder with the index finger pointing straight up and the other fingers curled in a fist. She holds up one finger while speaking.",
    "heart": "She slowly lifts her right hand and gently places her flat right hand against the upper part of her chest just below her necklace, fingers neatly joined together.",
    "yes": "Smiling, she lifts her right fist and gives a single thumbs up with her right hand at shoulder height. She holds her thumb up.",
    "describe": "Her right forearm bends upwards. She slowly lifts her right hand in front of her shoulder, palm facing sideways, fingers straight and together, as if explaining an important point.",
    "offer": "She slowly raises her right hand up to the level of her belly button with the palm facing up. Her fingertips reach across her waist towards her left elbow in an elegant presenting gesture.",
    "why": "The woman raises her right hand beside her waist, showing an empty palm facing upward in a questioning gesture, elbow tucked close to her side.",
}

# First generate the target poses. Then condition a second pass on two
# inspected frames of each pose for a slower, more consistent arm lift.
# Format: clip, prompt, seed, width, frame count, pose references or None.
DIRECT = (
    ("g3", "hello", 15, 480, 57, None),
    ("s1", "yes", 17, 480, 57, None),
    ("p3", "why", 23, 480, 57, None),
)
CONDITIONED = (
    ("heart", "heart", 19, 576, 49, {}),
    ("give2", "why", 123, 480, 49, {}),
    ("hiCleanB", "hello", 7, 480, 49, {40: ("g3", 41), 48: ("g3", 51)}),
    ("okClean", "yes", 42, 480, 49, {32: ("s1", 30), 48: ("s1", 44)}),
    ("pinch", "describe", 15, 480, 49, {32: ("p3", 45), 48: ("p3", 51)}),
    ("single", "one", 23, 480, 49, {32: ("give2", 24), 48: ("give2", 32)}),
    ("below", "heart", 16, 480, 49, {32: ("heart", 42), 48: ("heart", 41)}),
)


def render_group(recipes, *, output=WORK, cache=CACHE):
    model = None
    for name, action, seed, width, count, refs in recipes:
        path = output / (name + ".mp4")
        if path.exists():
            with av.open(str(path)) as video:
                stream = video.streams.video[0]
                if (stream.width, stream.height, stream.frames) != (width, width * 4 // 3, count):
                    raise ValueError(f"Check incomplete take {path}")
            print("Cached", path.name)
            continue
        if model is None:
            model = pipeline(BUILD / "ltx", refs is not None)
            prompts = load_file(str(cache), device="cuda")
        source = Image.open(SOURCE / "00000000.png").convert("RGB")
        inputs = dict(image=source, num_frames=count)
        if refs is not None:
            images = [source] + [video_frame(output, *ref) for ref in refs.values()]
            inputs.update(image=images, video=[None] * len(images), strength=[1.0] * len(images),
                          frame_index=[0, *refs], image_cond_noise_scale=0.0)
        if width == 576:
            model.vae.enable_tiling(tile_sample_min_height=384, tile_sample_min_width=320,
                                    tile_sample_stride_height=320, tile_sample_stride_width=256)
        else:
            model.vae.enable_tiling(tile_sample_min_height=640, tile_sample_min_width=480)
        render_clip(model, prompts, action, seed, width, inputs, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--encode", action="store_true", help="Create the local T5 prompt cache and exit")
    args = parser.parse_args()
    WORK.mkdir(exist_ok=True, parents=True)
    torch.set_num_threads(3)
    if args.encode:
        from scripts.encode_ltx_prompts import encode

        encode(PROMPTS, PREFIX, SUFFIX, CACHE)
        return
    render_group(DIRECT)
    gc.collect()
    if torch.cuda.is_initialized():
        torch.cuda.empty_cache()
    render_group(CONDITIONED)


if __name__ == "__main__":
    main()
