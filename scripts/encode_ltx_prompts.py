"""Build the gesture prompt cache using a local float8 T5 encoder, one block at a time."""

from pathlib import Path

import sentencepiece as sp
import torch
from safetensors.torch import load_file, save_file
from transformers import T5Config, T5EncoderModel

FOLDER = Path(__file__).resolve().parents[1] / ".week9-build" / "ltx"

prompts = {
    "rest": "The woman slowly lowers both arms down by her sides, taking her left hand off her hip. She stands quietly with both arms down straight beside her body, looking at the camera.",
    "fold": "The presenter clasps her hands together low at her belly button. Her fingers interlock below her waist, her elbows are tucked in close to her body. She stands very still.",
    "offer": "As she speaks, she bends one elbow slightly, and gestures towards the viewer with the palm facing the ceiling. Her fingers extend horizontally, close together. Her palm is held flat like a small tray just below her chest.",
    "describe": "She is talking and making small conversational gestures with both hands at waist height. Her hands meet in front of her stomach, then move outwards slightly as if describing the size of a box.",
    "palm": "She keeps one hand on her hip while turning her other hand palm upwards in front of her belly, softly bending the elbow and slowly presenting her palm as if offering a gift. Her relaxed fingers point sideways.",
    "low": "The woman talks and slowly points down at the bottom of the frame with her right index finger, her wrist bent downwards at the level of her stomach. Her elbow stays close to her side.",
    "wait": "She removes her left hand from her hip, drops her elbows to her sides. She clasps her hands together in front of her hips, standing quietly like a news anchor.",
    "idle": "She takes her hand off her hip, gracefully brings her two hands together in front of her waist and holds her hands folded there, relaxed and still.",
    "price": "She raises her left forearm, opening an empty hand palm up in a graceful presenting gesture at waist level to her side, as if showing a price. Her other arm stays lowered.",
    "stock": "She lifts her hand off her hip and gently places her flat hand over her heart in a reassuring gesture, below the necklace, keeping her other arm down.",
    "product": "She lifts both hands in front of her waist to explain the size of a small item. Her two open hands face each other and spread apart a little as she presents.",
    "greet": "She raises one hand to the side of her shoulder and waves hello once to the camera, smiling warmly.",
    "explain": "She gracefully lifts the arm on the left side of the video, extends her open palm at the waist to present something and holds it out while the other hand stays on her hip.",
    "calm": "She lowers her arm and gently clasps her hands loosely in front of her body. She holds her hands together at her abdomen and smiles, welcoming the audience.",
    "point": "She points down towards her waist with her index finger and smiles confidently. The other arm remains by her side.",
    "listen": "The woman relaxes both her arms naturally by her sides, takes a breath and shifts her weight slightly. She is calm and listening.",
}
prefix = (
    "A static medium shot of an elegant smiling female presenter in a gold dress in a red TV studio. "
)
suffix = " Her face is turned to the viewer, her head and shoulders stay still. The camera is fixed, the background is stationary. Natural movement."


def stage_once(module):
    # Only one forward pass. Discard each block after its last use.
    def before(layer, inputs):
        layer.to(device="cuda", dtype=torch.bfloat16)

    def after(layer, inputs, output):
        layer.to_empty(device="meta")

    module.register_forward_pre_hook(before)
    module.register_forward_hook(after)


@torch.inference_mode()
def encode(prompts, prefix, suffix, output):
    tokenizer = sp.SentencePieceProcessor(model_file=str(FOLDER / "tokenizer/spiece.model"))
    rows = [tokenizer.encode(prefix + action + suffix) + [1] for action in prompts.values()]
    if max(map(len, rows)) > 128:
        raise ValueError("LTX prompts must fit 128 tokens")
    ids = torch.tensor([row + [0] * (128 - len(row)) for row in rows], device="cuda")
    with torch.device("meta"):
        model = T5EncoderModel(T5Config.from_pretrained(FOLDER / "text_encoder"))
    model.load_state_dict(load_file(str(FOLDER / "t5.safetensors")), assign=True)
    model.eval()
    encoder = model.encoder
    for module in (encoder.embed_tokens, *encoder.block, encoder.final_layer_norm):
        stage_once(module)
    embeds = model(ids)[0]
    if not torch.isfinite(embeds).all():
        raise ValueError("Non-finite T5 embeddings")
    out = {k: v[None].contiguous().cpu() for k, v in zip(prompts, embeds)}
    out.update({k + "_mask": v[None].bool().cpu() for k, v in zip(prompts, ids)})
    save_file(out, str(output))


def main():
    encode(prompts, prefix, suffix, FOLDER / "all_prompts.safetensors")


if __name__ == "__main__":
    main()
