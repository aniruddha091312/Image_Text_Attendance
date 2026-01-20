# app/main.py

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime, timezone, timedelta
from io import BytesIO
from PIL import Image
from dotenv import load_dotenv

load_dotenv()

from app.llm import run_llm
from app.validators import validate_result

app = FastAPI(title="Attendance Image → JSON")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/upload-image")
async def upload_image(
    tbtFormId: str = Form(...),
    file: UploadFile = File(...),
):
    try:
        image_bytes = await file.read()

        # Validate image
        Image.open(BytesIO(image_bytes)).convert("RGB")

        extracted = run_llm(image_bytes)
        validate_result(extracted)

        ist = timezone(timedelta(hours=5, minutes=30))

        return {
            "tbtFormId": tbtFormId,
            "filename": file.filename,
            "extracted_at": datetime.now(ist).isoformat(),
            "status": "completed",
            "data": extracted,
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
