# AI Image Studio

A conversational AI-powered image generation and editing tool with a split-pane "copilot" UI, automatic prompt enhancement, and interactive segmentation-based editing.

## Features

- **Conversational Interface**: Chat with an AI to brainstorm and refine your image ideas
- **Auto-Prompt Enhancement**: Simple prompts are automatically expanded into detailed, high-quality descriptions
- **Multimodal Understanding**: Gemini can "see" your images and provide context-aware suggestions
- **Text-to-Image Generation**: Create images from scratch using FLUX.1-schnell
- **Interactive Click-to-Select**: Click on any part of an image to select it using MobileSAM
- **Localized Inpainting**: Edit specific parts of an image while keeping the rest intact
- **Visual History**: Non-destructive editing with a thumbnail history strip

## Tech Stack

### Frontend
- **Next.js 15** with App Router
- **React 19**
- **Tailwind CSS** for styling
- **Zustand** for state management
- **HTML Canvas API** for image display and interaction

### Backend
- **FastAPI** (Python) for the REST API
- **Pillow** for image processing

### AI Models & Services

| Component | Service | Cost |
|-----------|---------|------|
| **LLM** (Primary) | Gemini 2.5 Flash | Free tier (20 req/min) |
| **LLM** (Fallback) | Groq + Llama 3.3 70B | Free |
| **Image Generation** | HuggingFace + FLUX.1-schnell | Free |
| **Segmentation** | Local MobileSAM | Free (runs locally) |
| **Inpainting** | fal.ai + SDXL Inpainting | ~$0.01/request |

## Project Structure

```
diffusion-project/
├── frontend/                 # Next.js frontend
│   ├── app/                  # App router pages
│   ├── components/           # React components
│   │   ├── ChatPane.tsx      # Left pane: chat interface
│   │   ├── CanvasPane.tsx    # Right pane: image canvas
│   │   └── MessageBubble.tsx # Chat message component
│   ├── store/                # Zustand state management
│   └── types/                # TypeScript types
│
├── backend/                  # FastAPI backend
│   ├── app/
│   │   ├── main.py           # FastAPI app entry point
│   │   ├── config.py         # Settings and configuration
│   │   ├── routers/          # API route handlers
│   │   │   └── chat.py       # Main chat endpoint
│   │   ├── services/         # Business logic
│   │   │   ├── llm_service.py        # Intent routing & prompt enhancement
│   │   │   ├── image_generation.py   # FLUX integration
│   │   │   ├── segmentation.py       # MobileSAM + Gemini object location
│   │   │   └── inpainting.py         # fal.ai SDXL inpainting
│   │   └── utils/
│   │       └── image_processing.py   # Image padding/cropping
│   └── requirements.txt
│
├── LICENSE                   # MIT License
└── README.md
```

## Getting Started

### Prerequisites

- Node.js 18+ and npm
- Python 3.10+
- ~3GB disk space for MobileSAM model

### API Keys Required

| Key | Where to Get | Purpose |
|-----|--------------|---------|
| `GEMINI_API_KEY` | [Google AI Studio](https://aistudio.google.com/app/apikey) | Primary LLM (multimodal) |
| `GROQ_API_KEY` | [Groq Console](https://console.groq.com/) | Fallback LLM |
| `HF_API_KEY` | [Hugging Face](https://huggingface.co/settings/tokens) | Image generation (free) |
| `FAL_KEY` | [fal.ai Dashboard](https://fal.ai/dashboard/keys) | Inpainting (~$0.01/edit) |

### Backend Setup

```bash
cd backend

# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env and add your API keys

# Run the server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Run the development server
npm run dev
```

Open `http://localhost:3000` in your browser.

## Usage

### Generate an Image
Type a description in the chat:
> "a blue bear chasing a leopard in the snow"

### Edit with Click-to-Select (Recommended)
1. Click on the object you want to edit (e.g., click on the bear)
2. You'll see a colored overlay showing what was selected
3. Describe the change: "make it green"

### Edit with Text Prompt
Type an edit request:
> "make the bear green"

Note: Text-based object location requires Gemini and may be less accurate than click-to-select.

## Known Limitations & TODOs

### Current Limitations
- **Object segmentation accuracy**: Text-based object location relies on Gemini vision API, which has rate limits on the free tier
- **Inpainting quality**: SDXL inpainting may not perfectly preserve surrounding context in all cases

### TODOs
- [ ] Improve object mask segmentation accuracy (consider Grounding DINO + SAM)
- [ ] Better testing with multiple objects in scene
- [ ] Improve prompt and edit fidelity
- [ ] Add support for more inpainting models (FLUX.1-Fill)
- [ ] Implement undo/redo functionality
- [ ] Add image download with original dimensions

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/api/chat` | POST | Main chat endpoint (intent routing, generation, editing) |
| `/api/segment` | POST | Generate mask from click coordinates |
| `/api/upload` | POST | Upload and preprocess an image |

## Environment Variables

### Backend (`backend/.env`)

```env
# Required for full functionality
GEMINI_API_KEY=your_gemini_key      # Primary LLM (multimodal)
GROQ_API_KEY=your_groq_key          # Fallback LLM
HF_API_KEY=your_huggingface_key     # Image generation
FAL_KEY=your_fal_key                # Inpainting

# Server config
HOST=0.0.0.0
PORT=8000
DEBUG=true

# Image processing
TARGET_IMAGE_SIZE=1024
PADDING_COLOR=black
```

### Frontend (`frontend/.env.local`)

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

## License

MIT License - see [LICENSE](LICENSE) for details.

## Acknowledgments

- [FLUX.1](https://github.com/black-forest-labs/flux) by Black Forest Labs
- [Segment Anything (SAM)](https://github.com/facebookresearch/segment-anything) by Meta AI
- [MobileSAM](https://github.com/ChaoningZhang/MobileSAM) for lightweight segmentation
- [Ultralytics](https://github.com/ultralytics/ultralytics) for SAM integration
- [fal.ai](https://fal.ai) for SDXL inpainting API
