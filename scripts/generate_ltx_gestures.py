"""Generate local LTX 0.9.6 distilled body motion candidates using cached T5 embeddings."""

import argparse
from pathlib import Path

import av
import numpy as np
import torch
from diffusers import (
    AutoencoderKLLTXVideo,
    FlowMatchEulerDiscreteScheduler,
    LTXImageToVideoPipeline,
    LTXVideoTransformer3DModel,
    LTXConditionPipeline,
)
from PIL import Image
from safetensors.torch import load_file

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / ".week9-build"


class DistilledScheduler(FlowMatchEulerDiscreteScheduler):
    def set_timesteps(self, num_inference_steps=None, device=None, sigmas=None, **kwargs):
        # The I2V pipeline supplies uniform sigmas. This checkpoint needs the
        # eight-step LinearQuadratic schedule (threshold_noise=0.025).
        levels = [1 - i * 0.025 / 4 - 0.95 * (max(i - 4, 0) / 4) ** 2 for i in range(8)]
        super().set_timesteps(device=device, sigmas=levels)


class KeyframeScheduler(DistilledScheduler):
    def set_timesteps(self, num_inference_steps=None, device=None, timesteps=None, **kwargs):
        super().set_timesteps(device=device)

    def step(self, model_output, timestep, sample, per_token_timesteps=None, **kwargs):
        # Diffusers 0.43 LTXConditionPipeline negates velocity for its
        # per-token Euler update. The stochastic update expects normal velocity.
        # All keyframes are hard conditions, restored by the pipeline.
        return super().step(-model_output, timestep, sample, **kwargs)


def pipeline(folder, keyframes):
    def component(cls, name):
        return cls.from_single_file(
            str(folder / "ltx.safetensors"),
            config=str(folder),
            subfolder=name,
            torch_dtype=torch.bfloat16,
            local_files_only=True,
        )

    transformer = component(LTXVideoTransformer3DModel, "transformer")
    vae = component(AutoencoderKLLTXVideo, "vae")
    vae.use_framewise_decoding = True
    vae.enable_tiling(tile_sample_min_height=640, tile_sample_min_width=480)
    cls = LTXConditionPipeline if keyframes else LTXImageToVideoPipeline
    scheduler = KeyframeScheduler if keyframes else DistilledScheduler
    pipe = cls(
        transformer=transformer,
        vae=vae,
        tokenizer=None,
        text_encoder=None,
        scheduler=scheduler(stochastic_sampling=True),
    )
    pipe.enable_model_cpu_offload()
    return pipe


def write_clip(path, frames):
    with av.open(str(path), "w") as output:
        stream = output.add_stream("libx264", rate=25)
        stream.height, stream.width = frames[0].shape[:2]
        stream.pix_fmt = "yuv420p"
        stream.options = {"crf": "14", "preset": "fast"}
        for frame in frames:
            output.mux(stream.encode(av.VideoFrame.from_ndarray(frame, format="rgb24")))
        output.mux(stream.encode())


TARGETS = {
    "stock": ("product-7-54-fold-42", 54),
    "greet": ("greet-42", 29),
    "price": ("explain-42", 72),
    "offer": ("explain-42", 63),
    "describe": ("product-7-54-idle-42", 44),
    "product": ("product-7-54-idle-42", 68),
    "listen": ("product-7-54-rest-42", 70),
}


def video_frame(folder, name, index):
    with av.open(str(folder / f"{name}.mp4")) as video:
        return next(f.to_image() for i, f in enumerate(video.decode(video=0)) if i == index)


def render_clip(pipe, prompts, action, seed, width, inputs, path):
    print("Rendering", path)
    torch.manual_seed(seed)
    frames = pipe(
        **inputs,
        prompt_embeds=prompts[action],
        prompt_attention_mask=prompts[action + "_mask"],
        num_inference_steps=8,
        guidance_scale=1.0,
        height=width * 4 // 3,
        width=width,
        frame_rate=25,
        decode_timestep=0.05,
        decode_noise_scale=0.025,
        output_type="np",
    ).frames[0]
    if not np.isfinite(frames).all():
        raise ValueError("LTX returned non-finite frames")
    temp = path.with_name("." + path.name)
    write_clip(temp, np.rint(frames * 255).astype(np.uint8))
    temp.replace(path)
    print("Saved", path, "peak MiB", torch.cuda.max_memory_allocated() // 2**20)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("actions", nargs="+")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--width", type=int, choices=(384, 480), default=480)
    parser.add_argument("--embeddings", default="all_prompts.safetensors")
    parser.add_argument("--model-dir", type=Path, default=BUILD / "ltx")
    parser.add_argument("--output", type=Path, default=BUILD / "studio-poses")
    parser.add_argument("--from-clip", help="Start from another candidate in the output directory")
    parser.add_argument("--frame", type=int, default=0)
    parser.add_argument(
        "--keyframes",
        action="store_true",
        help="Generate gestures between the common rest pose and curated LTX targets",
    )
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    image = Image.open(ROOT / "data/avatars/wav2lip256_avatar1/full_imgs/00000000.png").convert("RGB")
    if args.keyframes:
        image = video_frame(args.output, "product-7-54-wait-42", 70)
    elif args.from_clip:
        image = video_frame(args.output, args.from_clip, args.frame)
    prompts = load_file(str(args.model_dir / args.embeddings), device="cuda")
    pipe = pipeline(args.model_dir, args.keyframes)
    for action in args.actions:
        prefix = f"{args.from_clip}-{args.frame}-" if args.from_clip else ""
        inputs = dict(image=image, num_frames=73)
        if args.keyframes:
            prefix = "pair-"
            target = video_frame(args.output, *TARGETS[action])
            inputs = dict(
                image=[image, target],
                video=[None, None],
                strength=[1.0, 1.0],
                frame_index=[0, 40],
                num_frames=41,
                image_cond_noise_scale=0.0,
            )
        path = args.output / f"{prefix}{action}-{args.seed}.mp4"
        render_clip(pipe, prompts, action, args.seed, args.width, inputs, path)


if __name__ == "__main__":
    main()
