# app/llm.py

import os
import json
import re
import time
import base64
import requests
from io import BytesIO
from PIL import Image

from dotenv import load_dotenv

load_dotenv()
# -------------------------------------------------
# Gemini REST configuration (v1, stable)
# -------------------------------------------------
GEMINI_API_KEY = os.getenv("GOOGLE_API_KEY")

GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1/models/"
    "gemini-2.5-flash:generateContent"
)
#print('key:', GEMINI_API_KEY[:8])
# -------------------------------------------------
# STRONG system prompt (JSON enforced)
# -------------------------------------------------
SYSTEM_PROMPT = """
You are a document extraction engine.

TASK:
Extract a HANDWRITTEN ATTENDANCE SHEET from ONE image.

TABLE STRUCTURE (ALWAYS THE SAME):
Column 1 → FULL NAME
Column 2 → DESIGNATION
Column 3 → AGENCY

CRITICAL RULES:
- FULL NAME has 2–4 words and must NEVER be split
- Read columns strictly LEFT → RIGHT
- Do NOT guess spelling
- If unreadable, return null
- Preserve row order

OUTPUT RULES (MANDATORY):
- Output ONLY valid JSON
- Do NOT include explanations
- Do NOT include markdown
- Do NOT include any text before or after JSON
- The FIRST character MUST be "{"
- The LAST character MUST be "}"

JSON SCHEMA:
{
  "document_type": "ATTENDANCE_SHEET",
  "entries": [
    {
      "name": string | null,
      "designation": string | null,
      "agency": string | null
    }
  ]
}
"""

# -------------------------------------------------
# Image preprocessing
# -------------------------------------------------
def preprocess_image(image_bytes: bytes) -> bytes:
    img = Image.open(BytesIO(image_bytes)).convert("RGB")

    max_width = 1200  # smaller = faster upload
    if img.width > max_width:
        ratio = max_width / img.width
        img = img.resize((max_width, int(img.height * ratio)))

    buf = BytesIO()
    img.save(buf, format="JPEG", quality=85, optimize=True)
    return buf.getvalue()


# -------------------------------------------------
# Robust JSON extraction (production-safe)
# -------------------------------------------------
def extract_json_strict(text: str) -> dict:
    text = text.strip()

    # Fast path: pure JSON
    if text.startswith("{") and text.endswith("}"):
        return json.loads(text)

    # Fallback: extract first JSON block
    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        raise ValueError(f"No JSON found in model output:\n{text}")

    return json.loads(match.group())

# -------------------------------------------------
# Main LLM runner with retry
# -------------------------------------------------
def run_llm(image_bytes: bytes, retries: int = 3) -> dict:
    processed = preprocess_image(image_bytes)
    image_b64 = base64.b64encode(processed).decode()

    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": SYSTEM_PROMPT},
                    {"text": "Extract the attendance table from this image."},
                    {
                        "inline_data": {
                            "mime_type": "image/png",
                            "data": image_b64,
                        }
                    },
                ],
            }
        ],
        "generationConfig": {
            "temperature": 0.0,
            "maxOutputTokens": 2048,
        },
    }

    for attempt in range(retries):
        response = requests.post(
            f"{GEMINI_URL}?key={GEMINI_API_KEY}",
            json=payload,
            timeout=30,
        )

        if response.status_code == 200:
            text = response.json()["candidates"][0]["content"]["parts"][0]["text"]
            return extract_json_strict(text)

        if attempt == retries - 1:
            raise RuntimeError(response.text)

        time.sleep(0.5)

    # 🔒 Static-analysis guarantee (should never happen)
    raise RuntimeError("LLM request failed unexpectedly")
