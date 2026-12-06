from fastapi import APIRouter, File, UploadFile

from app.services.assistant.ai_tool import ai_tool
from app.services.llm.decision import service

router = APIRouter(tags=["llm-decision"])


@router.post("/images/classify")
@ai_tool(
    description=(
        "Classify attached restaurant images and choose the matching "
        "inventory, invoice, menu, or equipment workflow. Files must be base64 data URLs."
    ),
    name="classify_images",
)
async def classify_images(
    files: list[UploadFile] = File(...),
) -> service.ImageDecision:
    return await service.classify_images(files)
