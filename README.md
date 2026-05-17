# AI Image Studio

A conversational image generation and editing studio. Generate an image from a
text prompt, then refine specific parts — click an object on the canvas (or
describe it), and the model only edits the masked region.

![split pane: chat on the left, canvas on the right](docs/screenshot.png)

## What's new in the v1 refactor

| Before | After |
|---|---|
| One god-endpoint (`/api/chat`) did intent + generate + segment + inpaint | Clean REST surface: `/api/{chat,generate,segment,inpaint,transform,upload}` |
| Images sent as base64 on every request | Server-side asset store; frontend only holds short IDs / URLs (`/assets/{id}.png`) |
| Everything letterboxed to 1024×1024 black squares | Native aspect ratio preserved end-to-end |
| LLM asked for an object, then re-asked for a click point | LLM returns a bounding box in one shot; SAM uses it as a box prompt |
| Inpainted image fully replaced the original (drift in untouched regions) | Result composited back with a feathered mask — unmasked pixels are byte-identical |
| Single-click segmentation only | Positive + negative point refinement, box draw, text-to-box, all in one canvas |
| No undo/redo | Linear timeline with ⌘Z / ⌘⇧Z; clicking a thumbnail jumps in history |
| `print("🔥 …")` everywhere | Proper Python logging with levels |

## Architecture

```
                           ┌───────────────┐
                           │   Browser     │
                           │ Next.js + React│
                           └───────┬───────┘
                                   │ JSON
                                   ▼
┌──────────────────────────────────────────────────────────────┐
│                       FastAPI                                │
│                                                              │
│  /api/chat ───► LLM service (Gemini 2.5 / Groq fallback)     │
│                 returns a Plan { intent, prompt, box, … }    │
│                                                              │
│  /api/generate ─► FLUX.1-schnell  (Hugging Face Inference)   │
│  /api/segment  ─► MobileSAM (local) — point/box/text prompts │
│  /api/inpaint  ─► SDXL Inpainting (fal.ai) + paste-back     │
│  /api/transform ─► SDXL img2img (fal.ai)                     │
│  /api/upload   ─► AssetStore                                 │
│  /assets/{id}.png ─► raw PNG bytes                           │
└──────────────────────────────────────────────────────────────┘
```

The orchestrator on the frontend (`lib/orchestrator.ts`) turns a chat plan
into model calls. For example:

```
user: "make the sun red"
  → /api/chat returns
      intent=edit_local, target_object="sun",
      target_box={x0:.65,y0:.05,x1:.95,y1:.35},
      prompt="a glowing red ball in the sky"
  → /api/segment with that box  → SAM mask
  → /api/inpaint with mask+prompt → new asset
  → pushAsset() → canvas + history strip update
```

If the user has already drawn a mask by clicking, the orchestrator uses that
instead of calling `/api/segment` — the user's hand-crafted selection always wins.

## Features

- **Chat-driven editing.** Type what you want; the LLM picks generate / local
  edit / global edit / chat and writes a detailed prompt.
- **Click-to-select.** Click any object → SAM mask. Shift-click to subtract a
  region. Right-click to undo the last point.
- **Box selection.** Switch to the box tool and drag a rectangle around a
  region; SAM segments inside it.
- **Text-to-region.** "Make the sun red" — Gemini locates the sun, SAM
  segments it, SDXL inpaints — all from one chat message.
- **Non-destructive timeline.** Every edit is a checkpoint; undo/redo and a
  thumbnail strip let you jump anywhere.
- **Native aspect ratio.** No more black-letterboxed outputs. Untouched pixels
  are preserved byte-for-byte (paste-back with feathered mask).
- **Drag & drop upload** straight onto the canvas.
- **Keyboard shortcuts.** ⌘Z undo, ⌘⇧Z redo, Esc clears selection.

## Tech stack

**Frontend** — Next.js 15 (App Router) · React 19 · TypeScript · Tailwind ·
Zustand · HTML Canvas.

**Backend** — FastAPI · Pillow · NumPy · Pydantic v2.

**AI services**

| Capability | Service | Notes |
|---|---|---|
| LLM (primary) | Gemini 2.5 Flash | multimodal — returns bounding boxes |
| LLM (fallback) | Groq Llama 3.3 70B | text-only |
| Text-to-image | Hugging Face FLUX.1-schnell | free inference |
| Segmentation | MobileSAM via Ultralytics | runs locally on CPU |
| Inpainting | fal.ai SDXL inpainting | ~$0.01/edit |
| Img2img | fal.ai fast-SDXL | for global edits |

All four API keys are optional; the system degrades gracefully (placeholder
images / fallback heuristics / circular masks) so you can develop without
keys.

## Setup

### Prerequisites
- Conda / Miniconda
- Node.js 18+

### Backend

The repo's working environment is the `image_studio` conda env:

```bash
conda activate image_studio
cd backend
cp .env.example .env       # then fill in any API keys you have
python run.py              # or: uvicorn app.main:app --reload --port 8000
```

If you need to recreate the env from scratch on another machine:

```bash
conda create -n image_studio python=3.12 -y
conda activate image_studio
pip install -r backend/requirements.txt
```

The first SAM call downloads `mobile_sam.pt` (~40 MB) into the backend
directory if it isn't already present.

> **OpenCV note.** `ultralytics` pulls in OpenCV transitively, and the
> default `opencv-python` build wants X11 system libs (`libgthread`, etc.)
> that aren't on most servers. `requirements.txt` pins
> `opencv-python-headless` instead. If you've previously installed the
> non-headless build into this env, swap it:
>
> ```bash
> pip uninstall -y opencv-python
> pip install --force-reinstall --no-deps opencv-python-headless
> ```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:3000>.

### Running the backend on a remote machine

The frontend always talks to `NEXT_PUBLIC_API_URL` (defaults to
`http://localhost:8000`). The simplest setup is to run the **frontend on your
laptop** and **forward the backend port** from the remote box so the URL stays
`localhost:8000`:

```bash
# from your laptop — leave this running in a separate terminal
ssh -N -L 8000:127.0.0.1:8000 you@remote-host
```

Then on `remote-host`:

```bash
conda activate image_studio
cd backend
python run.py
```

`-L 8000:127.0.0.1:8000` means: traffic to `localhost:8000` on your laptop is
tunneled to `127.0.0.1:8000` on the remote. Because the backend binds to
`0.0.0.0` by default (see `.env`), you could also reach it directly at
`http://remote-host:8000`, but the SSH tunnel is safer (no public exposure of
your API keys behind the inpaint endpoint) and avoids firewall hassle.

If your remote box already has something on port 8000, pick a different one:

```bash
# remote
PORT=8765 python run.py
# laptop
ssh -N -L 8000:127.0.0.1:8765 you@remote-host
```

The laptop still sees the API at `localhost:8000`, so no frontend config
change is needed.

If you'd rather run the **frontend on the remote** too, forward both:

```bash
ssh -N -L 3000:127.0.0.1:3000 -L 8000:127.0.0.1:8000 you@remote-host
```

…then `npm run dev` on the remote and open <http://localhost:3000> on your
laptop.

## API reference

| Method | Path | Body | Returns |
|---|---|---|---|
| `GET` | `/health` | — | `{status}` |
| `GET` | `/assets/{id}.png` | — | PNG bytes |
| `POST` | `/api/upload` | `{image: dataURL}` | `AssetRef` |
| `POST` | `/api/upload/file` | multipart | `AssetRef` |
| `POST` | `/api/generate` | `{prompt, negative_prompt?, width?, height?}` | `AssetRef` |
| `POST` | `/api/segment` | `{asset_id, points?, box?, target?}` | `{mask, overlay, bounds, ...}` |
| `POST` | `/api/inpaint` | `{asset_id, mask, prompt, negative_prompt?}` | `AssetRef` |
| `POST` | `/api/transform` | `{asset_id, prompt, strength?, ...}` | `AssetRef` |
| `POST` | `/api/chat` | `{message, asset_id?, history?}` | `Plan` |

`AssetRef = {id, url, width, height}`. `Plan` is the LLM's structured plan
(`{intent, message, prompt, target_object, target_box, negative_prompt}`).

Interactive docs at <http://localhost:8000/docs>.

## Project layout

```
backend/
├── app/
│   ├── main.py              # FastAPI app + lifespan
│   ├── config.py            # Settings via pydantic-settings
│   ├── logging_setup.py     # logging config
│   ├── storage.py           # AssetStore (disk-backed)
│   ├── routers/
│   │   ├── assets.py        # /assets/* + upload
│   │   ├── chat.py          # planner endpoint
│   │   ├── generate.py
│   │   ├── segment.py
│   │   └── edit.py          # inpaint + transform
│   ├── services/
│   │   ├── llm.py           # Plan + Gemini/Groq
│   │   ├── generation.py    # FLUX
│   │   ├── segmentation.py  # SAM point/box/text-to-box
│   │   └── editing.py       # SDXL inpaint + img2img + paste-back
│   └── utils/
│       ├── images.py        # preserve-aspect resizing, composite
│       └── masks.py         # encode/decode/bounds/colored overlay
├── run.py
└── requirements.txt

frontend/
├── app/
│   ├── layout.tsx
│   ├── page.tsx             # split-pane shell
│   └── globals.css
├── components/
│   ├── Canvas.tsx           # zoom/pan + selection
│   ├── CanvasToolbar.tsx    # tools + undo/redo + download
│   ├── CanvasHints.tsx      # contextual banners
│   ├── CanvasPane.tsx       # wraps the three above
│   ├── ChatPane.tsx
│   ├── HistoryStrip.tsx
│   └── MessageBubble.tsx
├── lib/
│   ├── api.ts               # typed fetch wrappers
│   ├── orchestrator.ts      # chat plan → model calls
│   ├── canvas-view.ts       # affine view math
│   └── utils.ts
├── store/
│   └── useStore.ts          # Zustand: messages + history + selection
└── types/
    └── index.ts             # shared types
```

## License

MIT — see [LICENSE](LICENSE).

## Acknowledgments

- [FLUX.1](https://github.com/black-forest-labs/flux) by Black Forest Labs
- [Segment Anything](https://github.com/facebookresearch/segment-anything) by Meta AI
- [MobileSAM](https://github.com/ChaoningZhang/MobileSAM) for the lightweight weights
- [Ultralytics](https://github.com/ultralytics/ultralytics) for SAM bindings
- [fal.ai](https://fal.ai) for fast SDXL inference
