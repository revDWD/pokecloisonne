> Research snapshot, 2026-11-30, compiled by a small model from web sources. Many items are marked unverified and some figures came from page summaries: confirm on the linked source before relying on any of it.

# Free ML options for artwork-to-outline helpers

Research date: 2026-11-30. Needs: (A) foreground/subject mask, (B) region or part labels (e.g. "eye", "flame", "caption text"). Constraints: free, CPU-only Windows PC today, later Cloudflare (static front end, Workers, maybe Containers).

Conventions: every fact has a source URL. Anything not confirmed on an official or primary page is marked **unverified**. Facts came from fetched page summaries, so exact wording was not checked line by line.

---

## 1. rembg (task A)

- **What:** Python library and CLI that wraps several salient-object models (U2-Net family, ISNet, BiRefNet, SAM ViT-B, bria-rmbg). Source: https://github.com/danielgatis/rembg
- **Code licence:** MIT (same page).
- **Model licences and sizes:**
  - u2net: code Apache-2.0 at https://github.com/xuebinqin/U-2-Net; weights licence not stated there; u2net.pth is 176.3 MB and u2netp.pth is 4.7 MB (same page).
  - isnet-general-use: code Apache-2.0 at https://github.com/xuebinqin/DIS; weights terms and size **unverified** (page says the weights are "for general use").
  - BiRefNet family: code MIT at https://github.com/ZhengPeng7/BiRefNet; weights licence not stated on that page; checkpoint sizes not stated; GPU latency A100 86.8 ms FP32, CPU not given (same page).
  - bria-rmbg (rembg default): RMBG-2.0 is CC BY-NC 4.0, and commercial use needs a paid agreement with BRIA (https://huggingface.co/briaai/RMBG-2.0). rembg's page gives about 1.02 GB for it and says it is slower than u2net (https://github.com/danielgatis/rembg).
- **Where it runs:** Local Python, CPU or GPU. rembg documents `pip install "rembg[cpu]"` on Python >=3.11, <3.14 (https://github.com/danielgatis/rembg).
- **CPU speed for one ~1000 px image:** **unverified.** rembg gives no CPU timing. It says BiRefNet is "usually slower on CPU" and that alpha matting is "much slower" (https://github.com/danielgatis/rembg).
- **Python call:** `from rembg import remove; output = remove(Image.open(...))` (https://github.com/danielgatis/rembg).
- **Hosted/free tier:** The page lists cloud APIs (withoutbg, atlascloud). Their free terms are **unverified**.
- **Commercial use:** The default model cannot be used commercially without a paid BRIA agreement. The weights of other bundled models need checking (see table above).

## 2. Segment Anything family (tasks A and B)

- **SAM 3 (Meta, latest family member):**
  - Code licence: "SAM License" (https://github.com/facebookresearch/sam3). Weights terms: the Hugging Face card says only "License: other" and the full text is behind a login (https://huggingface.co/facebook/sam3). Commercial terms **unverified**.
  - Size: 848M parameters (repo page); the HF card lists 0.9B.
  - Checkpoints: facebook/sam3 and facebook/sam3.1, gated, need access request and login. SAM 3.1 released 2026-03-27 (https://github.com/facebookresearch/sam3).
  - Prompts: text concepts as well as points or boxes; outputs masks, boxes, scores (https://huggingface.co/facebook/sam3).
  - Stated prerequisites: Python 3.12+, PyTorch 2.7+, "CUDA-compatible GPU with CUDA 12.6 or higher" (https://github.com/facebookresearch/sam3). **No CPU route documented; CPU speed unverified.**
- **SAM 2 / 2.1 (Meta):**
  - Code and checkpoints: Apache 2.0 (https://github.com/facebookresearch/sam2).
  - Checkpoints: tiny 38.9 M, small 46 M, base_plus 80.8 M, large 224.4 M; speeds given only as FPS on an A100 (same page). No CPU figures.
- **MobileSAM:**
  - Apache-2.0 (https://github.com/ChaoningZhang/MobileSAM).
  - About 9.66 M parameters, against 615 M for SAM (same page).
  - About 12 ms per image on GPU; "around 3s" on the author's Mac i5 CPU (same page).
  - Checkpoint file size: not stated.
  - Python: `SamPredictor(mobile_sam)`, `predictor.set_image(...)`, `predictor.predict(...)` (same page).
- **EfficientSAM:** code Apache-2.0; weights terms not stated; checkpoints efficient_sam_vits and efficient_sam_vitt; sizes and speed not stated (https://github.com/yformer/EfficientSAM).
- **FastSAM:**
  - Licence conflict: the repo sidebar says AGPL-3.0, while the README says the model is Apache-2.0 (https://github.com/CASIA-IVA-Lab/FastSAM). Treat as **unverified**.
  - 68M parameters; about 40 ms per run on an RTX 3090 (same page).
  - Text prompts need CLIP installed. A `DEVICE='cpu'` option appears in the usage example (same page); CPU timing unverified.
- **SlimSAM:** the GitHub page failed to fetch. The Hugging Face build Xenova/slimsam-77-uniform is listed as Apache-2.0 and accepts point prompts in Transformers.js; size not stated (https://huggingface.co/Xenova/slimsam-77-uniform). Original repo licence **unverified**.
- **Fit for the tasks:** SAM-style models produce masks from prompts and do not name parts. Text-prompted variants (SAM 3; FastSAM with CLIP) can take a word, but naming accuracy on artwork is **unverified**.

## 3. Running in the browser (tasks A and B)

- **Transformers.js:**
  - Runs models on ONNX Runtime. Default backend is WASM (CPU); WebGPU is opt-in with `device: 'webgpu'`; the page warns WebGPU is still experimental in many browsers (https://huggingface.co/docs/transformers.js/index).
  - Lists image segmentation and background removal as supported tasks. Mask generation is listed as not supported (same page).
  - Licence **unverified** (not in the portion read).
- **ONNX Runtime Web:**
  - Backends: WebAssembly (CPU), WebGPU, WebGL, WebNN (https://onnxruntime.ai/docs/tutorials/web/).
  - Licence and model-loading code were not on the page read; **unverified**.
- **Browser-ready background removal models:**
  - RMBG-1.4 (briaai): 44.1M parameters, CC non-commercial; commercial use needs a BRIA agreement (https://huggingface.co/briaai/RMBG-1.4).
  - rembg-webgpu npm package: weights about 40-50 MB, cached after first download; licence "RemBG Attribution License (MIT-Compatible)"; WASM fallback about 3-5x slower than WebGPU; M1 MacBook Pro timings 0.73 s at 1000x1000 with WebGPU (https://cdn.jsdelivr.net/npm/rembg-webgpu@0.2.1/README.md). The model itself is not named and its own licence is **unverified**. These are Apple-GPU numbers, not x86 CPU numbers.
- **MediaPipe Interactive Segmenter (Google):**
  - Given a point or brush, returns a foreground confidence mask (0.0-1.0) for the selected object; model "MagicTouch", 768x768 input, int8 (https://developers.google.com/edge/mediapipe/solutions/vision/interactive_segmenter).
  - Platforms: Python, Web/JavaScript, Android, iOS, Flutter (same page).
  - Model licence not stated; docs text is CC-BY 4.0 and code samples Apache-2.0 (same page). Model licence **unverified**.
  - No category labels per the page, so this is task A only.

## 4. Cloudflare Workers AI (tasks A and B, with limits)

- **Free allocation:** 10,000 Neurons per day, reset 00:00 UTC. Paid usage above that costs $0.011 per 1,000 Neurons on the Workers Paid plan (https://developers.cloudflare.com/workers-ai/platform/pricing/). The page was updated 2026-11-18 per the fetch.
- **Payment card on free tier:** The pricing page says Workers AI is in both Free and Paid plans. Whether signing up for the Free plan needs a card is **unverified**.
- **Vision models in the catalogue:**
  - Image-to-text: llava-1.5-7b-hf (beta) and moondream3.1-9B-A2B.
  - Classification: resnet-50.
  - Vision-capable LLMs: llama-3.2-11b-vision-instruct, llama-4-scout, mistral-small-3.1-24b, and others (https://developers.cloudflare.com/workers-ai/models/).
  - Per-model prices: resnet-50 $2.51 per M images; moondream3.1 $0.300 per M input tokens and $1.000 per M output tokens (https://developers.cloudflare.com/workers-ai/platform/pricing/).
  - The catalogue page lists **no** object-detection, segmentation or background-removal model (same catalogue page).
  - Licences of these models: not stated on the catalogue page; **unverified**.
- **Data use:** Cloudflare says it does not retain inputs or outputs after processing, except for stored features; it says Customer Content processed by Workers AI is not used to train models (https://developers.cloudflare.com/workers-ai/platform/data-usage/, updated 2026-10-16 per the fetch).
- **Worker limits:** Free plan: 10 ms CPU per request, 128 MB memory per isolate. Paid plan: default 30 s CPU, raisable to 5 min (https://developers.cloudflare.com/workers/platform/limits/). Inference: a CPU ONNX segmentation model cannot fit the free CPU budget. This is my inference from those limits, not a stated Cloudflare claim.
- **Containers:** Require Workers Paid ($5/month). Included per month: 375 vCPU-minutes, 25 GiB-hours memory, 200 GB-hours disk. Overage: $0.000020 per vCPU-second, $0.0000025 per GiB-second (https://developers.cloudflare.com/containers/pricing/, updated 2026-11-13 per the fetch).

## 5. Google Gemini API (tasks A and B, hosted)

- **Free tier:**
  - Free input and output tokens on several models, including Gemini 3.5 Flash-Lite, 3 Flash Preview, 2.5 Flash and 2.5 Pro (https://aistudio.google.com/docs/pricing; no date shown on the page).
  - Image-generation models are not free on that page.
  - General RPM/RPD/TPM limits: **not stated** on that page (only search and maps grounding quotas: 500 RPD and 5,000 per month). **Unverified** elsewhere.
  - Whether a billing account is needed: **not stated**.
- **Image output:** Yes. Bounding boxes as `box_2d` in [ymin, xmin, ymax, xmax], normalised to 0-1000. Segmentation masks as polygons of [x, y] normalised to 0-1000 (https://ai.google.dev/gemini-api/docs/image-understanding, last updated 2026-09-23). The page advises setting thinking to minimal for better results.
- **Data use (unpaid services):** Google uses submitted content and responses to improve its products and machine-learning technology. Human reviewers may read input and output; Google disconnects the data from the account first. Retention for unpaid prompts is not stated; for grounding it is 30 days (https://ai.google.dev/gemini-api/terms). The AI Studio pricing table marks most free models as used to improve products (https://aistudio.google.com/docs/pricing).
- **Local use:** No; images are uploaded.

## 6. Hugging Face Inference (free usage)

- **Free tier:** Free users get no included monthly credits and must buy credits to use Inference Providers. PRO gets $2 per month. There is no published free request quota (https://huggingface.co/docs/inference-providers/pricing).
- **Payment:** The page does not say a card is needed; buying credits implies one. **Unverified** as a stated requirement.
- **Hardware note:** The pricing page says the hf-inference provider "focuses mostly on CPU inference" as of July 2025, for small models (same page).
- **Vision/segmentation availability on free use:** **unverified**. The page gives no free image-task quota.
- **Data retention:** The overview page states none; the Security page was not read. **Unverified.**

## 7. Small open-weight vision-language models (task B, and task A via prompts)

- **Florence-2-base (Microsoft):** MIT; 0.2B parameters; F16 tensors; no download size stated (https://huggingface.co/microsoft/Florence-2-base). Tasks: caption-to-phrase grounding, object detection, region proposal, OCR with region. Referring-expression segmentation appears only in a benchmark (RefCOCO RES val mIoU 34.6), not as a documented task (same page).
- **Florence-2-large:** MIT; 0.77B parameters (https://huggingface.co/microsoft/Florence-2-large). Same task list, no segmentation task named. The GitHub repo fetch failed, so cite HF pages only.
- **Florence-2 CPU speed:** Roboflow benchmarked Florence-2-base on a 4-vCPU GCP Emerald Rapids instance (published 2024-11-19). Per-image timings appear only in charts, which were not readable, so no seconds figure is confirmed (https://roboflow.com/blog/deploy-florence-2-intel-emerald-rapids).
- **moondream2:** Apache-2.0; 2B parameters; `detect` and `point` methods; example uses CUDA or MPS; CPU support not stated; revision pinned 2025-06-21 (https://huggingface.co/vikhyatk/moondream2).
- **moondream3-preview:** Business Source License 1.1 with an additional use grant. Internal and most product use allowed; hosting it as an API for others or shipping a bundled paid SDK needs a separate agreement. 9B total, 2B active (MoE). Examples are GPU-only (https://huggingface.co/moondream/moondream3-preview). Cloudflare's moondream3.1 licence **unverified**.
- **SmolVLM-256M-Instruct:** Apache 2.0; card says 0.3B parameters; no file size; no grounding or box output listed (https://huggingface.co/HuggingFaceTB/SmolVLM-256M-Instruct).
- **PaliGemma-3b-mix-224:** licence "gemma" (Gemma Terms of Use, not read); card says weights are "for research purposes only"; 3B parameters; supports object detection and object segmentation prompts (https://huggingface.co/google/paligemma-3b-mix-224). Commercial terms **unverified**.
- **Llama 3.2 Community Licence (used by Cloudflare's llama-3.2-11b-vision):** a 700-million monthly-active-user clause requires a separate Meta grant (https://github.com/meta-llama/llama-models/blob/main/models/llama3_2/LICENSE). The page read showed no vision-specific EU restriction; the Acceptable Use Policy was not read.

## Comparison table

| Option | Task | Cost | Runs where | Privacy (free tier) | Integration effort | Main risk |
|---|---|---|---|---|---|---|
| rembg, u2net/u2netp | A | Free (MIT code; weights licence unclear) | Local Python, CPU | Local, nothing uploaded | Low (`remove(img)`) | Weights licence unverified; CPU speed unverified |
| rembg, bria-rmbg default | A | Non-commercial; paid BRIA agreement for commercial | Local Python | Local | Low | Licence blocks commercial use |
| BiRefNet (via rembg or HF) | A | Code MIT; weights unclear | Local, GPU-tuned | Local | Medium | CPU speed unknown; weights licence |
| SAM 3 / 3.1 | A and B (text prompts) | Free download after gated access; SAM License | Local with CUDA GPU documented | Local | Medium-high | No CPU path documented; commercial terms unverified |
| SAM 2 / 2.1 | A (prompted) | Apache 2.0 | Local (GPU timings only) | Local | Medium | No part names; CPU speed unverified |
| MobileSAM | A (prompted) | Apache 2.0 | Local CPU possible | Local | Medium | ~3 s on a laptop CPU (author's report); no part names |
| EfficientSAM / SlimSAM | A (prompted) | Apache 2.0 code; weights unclear | Local; SlimSAM also in browser | Local or browser | Medium | Sizes unknown |
| FastSAM | A and B (text needs CLIP) | Licence conflict (AGPL vs Apache) | Local | Local | Medium | Licence conflict |
| Transformers.js (WASM/WebGPU) | A | Free; library licence unverified | Browser | Nothing uploaded | Medium | WebGPU experimental; CPU timings unknown |
| ONNX Runtime Web | A | Free; licence unverified | Browser | Nothing uploaded | High | Needs own model conversion |
| rembg-webgpu package | A | Attribution licence (MIT-compatible) | Browser | Nothing uploaded | Low | Model licence unverified; M1 timings only |
| MediaPipe Interactive Segmenter | A | Model licence unstated | Browser, Python, mobile | Nothing uploaded in browser | Low-medium | No labels; licence unverified |
| Workers AI | B (LLM/VLM labels) | 10,000 Neurons/day free; $0.011 per 1k after | Cloudflare edge | Not used for training; no retention beyond processing | Low | No segmentation models; free CPU limit 10 ms |
| Cloudflare Containers | A or B (self-hosted model) | Workers Paid $5/month + usage | Cloudflare container | Your container | High | Overage pricing; Paid plan needed |
| Gemini API free tier | B (boxes and polygon masks) | Free models; no RPM stated | Google cloud | Used to improve products; human review possible | Low | Free-tier data use; limits unverified |
| HF Inference free | B (VLMs) | No free credits; buy credits or PRO | HF cloud | Not verified | Low | No free quota; retention unverified |
| Florence-2-base/large | B (boxes, phrases) | Free, MIT | Local CPU (unverified speed) | Local | Medium | No segmentation task documented |
| moondream2 | B (detect, point) | Free, Apache 2.0 | Local (GPU example) | Local | Medium | CPU support not stated |
| moondream3-preview | B | BSL 1.1; commercial limits | Local GPU | Local | Medium | Hosted-API use needs agreement |
| SmolVLM-256M | B (captions/VQA only) | Free, Apache 2.0 | Local or browser | Local | Medium | No grounding documented |
| PaliGemma-3b | B (detect, segment) | Gemma terms, research-only statement | Local | Local | Medium | Commercial terms unverified |

## What I could not verify

1. rembg CPU speed on a ~1000 px image; weights licence for u2net, isnet-general-use and BiRefNet checkpoints.
2. SAM 3 commercial terms (login-gated) and any CPU path; checkpoint sizes for SAM 3, MobileSAM, EfficientSAM, SlimSAM.
3. FastSAM licence (AGPL-3.0 sidebar vs Apache-2.0 README); SlimSAM and Florence-2 GitHub repos (fetch failed); Gemini pricing read via aistudio.google.com (ai.google.dev redirect blocked).
4. Transformers.js and ONNX Runtime Web licences, WASM bundle size, SAM-family browser model sizes, and the model inside rembg-webgpu.
5. Florence-2 CPU seconds per image (only charts); moondream2/3 CPU support; Cloudflare moondream3.1 licence.
6. Gemini free-tier RPM/RPD/TPM and whether billing is needed; whether Cloudflare sign-up needs a card.
7. Hugging Face free request quota for vision tasks and data retention (Security page not read).
8. Licences of Workers AI vision models other than Llama 3.2; PaliGemma commercial terms (Gemma terms not read).
9. Provider retention in practice beyond stated policies; no third-party audit checked.
10. Several facts came from small-model summaries of fetched pages, not raw text; re-check on the source before relying on exact figures.
