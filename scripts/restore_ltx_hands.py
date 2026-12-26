"""Restore individual LTX exposures offline before compositing in KOL Studio."""
from pathlib import Path
import argparse
import hashlib

import av
import cv2
import numpy as np
import torch

from scripts.pack_ltx_single_arm import load_take, SOURCE, ROOT

BUILD = ROOT / ".week9-build"
WORK = BUILD / "v7"
# Raw LTX take, last exposure and restoration window in the original 576x768.
TAKES = {
    "gather": ("v7/compose8", 32, (0, 336, 576, 768)),
    "waist": ("v4/restB", 29, (0, 336, 576, 768)),
    "sweep": ("v5/side1", 32, (0, 336, 352, 768)),
    "release": ("v5/lap2", 28, (272, 336, 576, 768)),
    "ease": ("v5/behind", 18, (0, 336, 288, 768)),
    "heart": ("v4/heartA", 32, (0, 336, 448, 768)),
    "wave": ("v4/raiseA", 35, (288, 80, 576, 768)),
    "hello": ("v4/welcomeB", 34, (0, 80, 256, 768)),
    "count": ("v7/choice2", 30, (0, 112, 256, 768)),
    "thumb": ("v3/side2", 32, (0, 112, 256, 768)),
    "point": ("v3/single", 35, (0, 112, 256, 768)),
    "offer": ("v7/compose6", 25, (0, 336, 576, 768)),
}


def load_model(checkpoint):
    from spandrel_extra_arches.architectures.Restormer.__arch.restormer_arch import Restormer

    with checkpoint.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != "194e38fb5b607c9dc5a5b3e08e65b2e79ee2bf0ef5048e0612f6b2ff2f79da31":
            raise ValueError("Expected the original Restormer motion_deblurring.pth")
    model = Restormer()
    model.load_state_dict(torch.load(checkpoint, map_location="cpu", weights_only=True)["params"])
    return model.eval().half().cuda()


@torch.inference_mode()
def restore(model, frame, window):
    x, y, x2, y2 = window
    roi = frame[y:y2, x:x2]
    rgb = torch.from_numpy(cv2.cvtColor(roi, cv2.COLOR_BGR2RGB))
    tensor = rgb.permute(2, 0, 1).unsqueeze(0).cuda().half() / 255
    result = model(tensor).float()
    if not torch.isfinite(result).all():
        raise ValueError("Non-finite restored exposure")
    recovered = (result[0].permute(1, 2, 0) * 255).round().clamp(0, 255).byte().cpu().numpy()
    # Keep the original chroma and low frequencies. Limit ringing on the
    # high-contrast boundary between a moving finger and the red backdrop.
    luma = cv2.cvtColor(recovered, cv2.COLOR_RGB2GRAY).astype(np.float32)
    delta = luma - cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    detail = luma - cv2.GaussianBlur(luma, (0, 0), 1.35)
    boost = .88 * (delta - cv2.GaussianBlur(delta, (0, 0), 5)) + .44 * detail
    roi[:] = np.rint(roi + boost.clip(-36, 36)[..., None]).clip(0, 255).astype(np.uint8)
    return frame


def write_video(path, frames):
    temp = path.with_name("." + path.name)
    with av.open(str(temp), "w") as out:
        stream = out.add_stream("libx264rgb", rate=25)
        stream.width, stream.height, stream.pix_fmt = 576, 768, "bgr24"
        stream.options = {"preset": "fast", "crf": "9", "threads": "3"}
        for pixels in frames:
            out.mux(stream.encode(av.VideoFrame.from_ndarray(pixels, format="bgr24")))
        out.mux(stream.encode())
    temp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=WORK / "restored")
    parser.add_argument("--checkpoint", type=Path, default=WORK / "motion_deblurring.pth")
    parser.add_argument("actions", nargs="*")
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    cv2.setNumThreads(2)
    torch.set_num_threads(2)
    model = load_model(args.checkpoint)
    source = cv2.imread(str(SOURCE / '00000000.png'))
    for name in args.actions or TAKES:
        take, last, window = TAKES[name]
        if take.startswith("v7/"):
            # These LTX takes use native-resolution windows. Place them at
            # the original origin without resampling or stretching the body.
            with av.open(str(BUILD / (take + ".mp4"))) as stream:
                frames = []
                for video_frame in stream.decode(video=0):
                    frame = source.copy()
                    pixels = video_frame.to_ndarray(format="bgr24")
                    height, width = pixels.shape[:2]
                    frame[-height:, :width] = pixels
                    frames.append(frame)
                    if len(frames) == last + 1:
                        break
        else:
            frames = load_take(take, last, source, folder=BUILD)
        print(name, take, len(frames), flush=True)
        if len(frames) != last + 1:
            raise ValueError(f"Incomplete take: {take}")
        # Undo load_take's roundtrip offset before RGB encoding.
        corrected = (cv2.subtract(f, (2., 1., 2.)) for f in frames)
        write_video(args.output / (name + ".mp4"), (restore(model, f, window) for f in corrected))


if __name__ == "__main__":
    main()
