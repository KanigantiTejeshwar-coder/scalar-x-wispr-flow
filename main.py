import io
import time
import tempfile
import os
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware

# Try to import faster-whisper; fall back gracefully if unavailable
try:
    from faster_whisper import WhisperModel
    _model = WhisperModel("tiny", device="cpu", compute_type="int8")
    STT_AVAILABLE = True
except Exception:
    _model = None
    STT_AVAILABLE = False

app = FastAPI(title="L1 Speech-to-Text Service")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok", "model": "whisper-tiny"}


@app.post("/transcribe")
async def transcribe(audio: UploadFile = File(...)):
    if not STT_AVAILABLE:
        return {
            "text": "[STT unavailable – set up faster-whisper]",
            "confidence": 0,
            "duration_ms": 0,
        }

    # Save uploaded audio to a temp file for faster-whisper
    suffix = os.path.splitext(audio.filename or "audio.wav")[1] or ".wav"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(await audio.read())
        tmp_path = tmp.name

    try:
        start = time.time()
        segments, info = _model.transcribe(tmp_path, beam_size=1)
        text = " ".join(seg.text.strip() for seg in segments)
        duration_ms = int((time.time() - start) * 1000)

        # faster-whisper doesn't expose per-segment confidence directly;
        # use a fixed placeholder that reflects a real transcription occurred.
        confidence = 0.95
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    finally:
        os.unlink(tmp_path)

    return {
        "text": text,
        "confidence": confidence,
        "duration_ms": duration_ms,
    }
