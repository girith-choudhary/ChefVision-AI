import base64
from typing import Any

import httpx
from fastapi import HTTPException, UploadFile, status

from app.core.config import settings
from app.services.llm.decision.schemas import ImageDecision

MAX_IMAGES = 16
MAX_IMAGE_BYTES = 4 * 1024 * 1024
MAX_TOTAL_IMAGE_BYTES = 8 * 1024 * 1024
SUPPORTED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


def _decision_value(answers: dict[str, Any], question: str, key: str) -> float:
    answer = answers.get(question, {})
    value = answer.get(key, 0) if isinstance(answer, dict) else 0
    return float(value)


def error_message(response: httpx.Response) -> str:
    try:
        detail = response.json().get("detail", {})
        if isinstance(detail, dict):
            return str(detail.get("message") or detail.get("error_type") or "SubQ request failed")
        return str(detail)
    except ValueError:
        return "SubQ request failed"


async def classify_images(files: list[UploadFile]) -> ImageDecision:
    if not files:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "At least one image is required")
    if len(files) > MAX_IMAGES:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"SubQ accepts at most {MAX_IMAGES} images per request",
        )
    if not settings.subq_api_key:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "SubQ API key is not configured")

    images: list[dict[str, str]] = []
    total_image_bytes = 0
    for file in files:
        content_type = file.content_type or ""
        if content_type not in SUPPORTED_IMAGE_TYPES:
            raise HTTPException(
                status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                "Only JPEG, PNG, and WebP images are supported",
            )

        content = await file.read()
        if not content:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Image is empty")
        if len(content) > MAX_IMAGE_BYTES:
            raise HTTPException(
                status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                "Each image must be 4 MiB or smaller",
            )
        total_image_bytes += len(content)
        if total_image_bytes > MAX_TOTAL_IMAGE_BYTES:
            raise HTTPException(
                status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                "The total decoded image size must be 8 MiB or smaller",
            )

        images.append(
            {
                "mediaType": content_type,
                "base64": base64.b64encode(content).decode("ascii"),
            }
        )

    payload = {
        "model": settings.subq_decision_model,
        "state": "A restaurant worker attached one or more images to an assistant chat.",
        "images": images,
        "questions": {
            "is_food_image": {
                "type": "noul",
                "instructions": "Does the image contain food, drink, ingredients, or restaurant inventory?",
                "criteria": {
                    "true": "Food, drink, ingredients, packaging, inventory, or restaurant equipment is visible",
                    "false": "The image is unrelated to restaurant operations",
                },
            },
            "workflow": {
                "type": "choice",
                "instructions": "Which ChefVision workflow should process this image?",
                "criteria": {
                    "inventory": "Ingredients, stock, deliveries, shelves, or storage areas",
                    "invoice": "Receipts, invoices, purchase records, or vendor documents",
                    "menu": "Finished dishes, menus, recipes, or food presentation",
                    "equipment": "Kitchen appliances, thermometers, scales, or maintenance issues",
                    "unknown": "None of the other workflows clearly applies",
                },
            },
        },
    }
    headers = {
        "Authorization": f"Bearer {settings.subq_api_key}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                f"{settings.subq_base_url}/systemone",
                headers=headers,
                json=payload,
            )
    except httpx.RequestError as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            "Could not reach the SubQ decision model",
        ) from exc

    if response.status_code in {status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN}:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "SubQ rejected the configured API key")
    if response.is_error:
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, error_message(response))

    try:
        body: dict[str, Any] = response.json()
        answers = body["answers"]
    except (ValueError, KeyError) as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            "SubQ returned an invalid decision response",
        ) from exc

    workflow_answer = answers.get("workflow", {})
    return ImageDecision(
        model=str(body.get("model", settings.subq_decision_model)),
        workflow=str(
            workflow_answer.get("choice", "unknown")
            if isinstance(workflow_answer, dict)
            else "unknown"
        ),
        workflow_confidence=_decision_value(answers, "workflow", "confidence"),
        is_food_image=_decision_value(answers, "is_food_image", "noul"),
        answers=answers,
    )
