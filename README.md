# Smart Camera

Industrial machine vision app with camera capture, ROI tools, and image classification using Keras 3 with the JAX backend.

## Requirements

- Python 3.11+ (3.12/3.13 recommended on Windows)
- Windows PowerShell (commands below assume Windows)

## Setup (uv)

Create the venv and install runtime deps:

```powershell
uv sync
```

Install ML (training + inference) deps:

```powershell
uv sync --extra ml
```

Run the app:

```powershell
.venv\Scripts\python src/main.py
```

## Training + Deployment

- Training saves to native Keras format: `models/{program_id}.keras`
- Auto inference loads `models/{program_id}.keras`
- Keras backend is set via env var: `KERAS_BACKEND=jax`
