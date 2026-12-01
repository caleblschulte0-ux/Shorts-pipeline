"""Paint one storybook scene on a CPU runner: SDXL base + ByteDance SDXL-Lightning 4-step UNet (both openrail++),
portrait 832x1472, N variants. argv: scene_key out_dir n"""
import json, sys, time, torch
from pathlib import Path
from diffusers import StableDiffusionXLPipeline, UNet2DConditionModel, EulerDiscreteScheduler
from huggingface_hub import hf_hub_download
from safetensors.torch import load_file
torch.set_num_threads(4)
d = json.load(open(Path(__file__).with_name("scenes_sdxl.json"))); k = sys.argv[1]; out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True); n = int(sys.argv[3])
base = "stabilityai/stable-diffusion-xl-base-1.0"
unet = UNet2DConditionModel.from_config(base, subfolder="unet")
unet.load_state_dict(load_file(hf_hub_download("ByteDance/SDXL-Lightning", "sdxl_lightning_4step_unet.safetensors")))
pipe = StableDiffusionXLPipeline.from_pretrained(base, unet=unet, torch_dtype=torch.float32, variant="fp16" if False else None, use_safetensors=True)
pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
sc = d["images"][k]; prompt = sc["p"].replace("{maya}", d["maya"]) + ", " + d["style"]
for i in range(n):
    t = time.time(); g = torch.Generator().manual_seed(sc.get("seed", 100) + i)
    im = pipe(prompt=prompt, num_inference_steps=4, guidance_scale=0, width=832, height=1472, generator=g).images[0]
    im.save(out / f"{k}_v{i}.png"); print(k, i, round(time.time() - t), "s", flush=True)
