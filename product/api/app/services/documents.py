import asyncio
import base64
from io import BytesIO
from pathlib import Path
from typing import Any

import httpx
from fastapi import HTTPException, UploadFile, status
from pydantic import BaseModel

from app.core.config import settings
from app.services.llm.decision.service import error_message


MAX_IMAGE_BYTES = 4 * 1024 * 1024
MAX_TOTAL_IMAGE_BYTES = 8 * 1024 * 1024
SUPPORTED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


def _httpx_error_message(response: httpx.Response) -> str:
    try:
        detail = response.json().get("detail", {})
        if isinstance(detail, dict):
            return str(detail.get("message") or detail.get("error_type") or detail)
        return str(detail)
    except ValueError:
        return response.text[:500] or "SubQ request failed"


class DocumentParseResult(BaseModel):
    filename: str
    content_type: str | None
    size_bytes: int
    text: str
    job_id: str | None
    result: dict[str, Any]


def _extension(filename: str | None, content_type: str | None) -> str | None:
    extension = Path(filename or "").suffix.lower().lstrip(".")
    if extension:
        return extension
    if content_type:
        subtype = content_type.split("/")[-1].split(";")[0]
        if subtype and subtype != "octet-stream":
            return subtype
    return None


def _parsed_text(result: Any) -> str:
    parsed = result.result
    if getattr(parsed, "type", None) == "full":
        return "\n".join(chunk.content for chunk in parsed.chunks)
    return ""


def parse_document(
    content: bytes,
    *,
    filename: str | None = None,
    content_type: str | None = None,
) -> DocumentParseResult:
    """Parse any supported Reducto document and return its full extraction result."""
    if not settings.reducto_api_key:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Reducto API key is not configured")
    if not content:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Document is empty")

    from reducto import Reducto

    client = Reducto(api_key=settings.reducto_api_key)
    try:
        uploaded = client.upload(
            extension=_extension(filename, content_type),
            file=(filename or "document", BytesIO(content), content_type or "application/octet-stream"),
        )
        parsed = client.parse.run(
            input={"file_id": uploaded.file_id},
            settings={"model": settings.reducto_model},
        )
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Reducto document parsing failed") from exc

    return DocumentParseResult(
        filename=filename or "document",
        content_type=content_type,
        size_bytes=len(content),
        text=_parsed_text(parsed),
        job_id=parsed.job_id,
        result=parsed.model_dump(mode="json"),
    )


async def parse_document_async(content: bytes, *, filename: str | None = None, content_type: str | None = None) -> DocumentParseResult:
    return await asyncio.to_thread(
        parse_document,
        content,
        filename=filename,
        content_type=content_type,
    )


def parse_document_url(
    url: str,
    *,
    filename: str | None = None,
    content_type: str | None = None,
    size_bytes: int = 0,
) -> DocumentParseResult:
    """Parse a document that is already stored at a signed object-storage URL."""
    if not settings.reducto_api_key:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Reducto API key is not configured")
    if not url:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Document URL is empty")

    from reducto import Reducto

    client = Reducto(api_key=settings.reducto_api_key)
    try:
        parsed = client.parse.run(
            input=url,
            settings={"model": settings.reducto_model},
        )
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Reducto document parsing failed") from exc

    return DocumentParseResult(
        filename=filename or "document",
        content_type=content_type,
        size_bytes=size_bytes,
        text=_parsed_text(parsed),
        job_id=parsed.job_id,
        result=parsed.model_dump(mode="json"),
    )


async def parse_document_url_async(
    url: str,
    *,
    filename: str | None = None,
    content_type: str | None = None,
    size_bytes: int = 0,
) -> DocumentParseResult:
    return await asyncio.to_thread(
        parse_document_url,
        url,
        filename=filename,
        content_type=content_type,
        size_bytes=size_bytes,
    )


async def classify_document_text(text: str, *, filename: str | None = None) -> dict[str, Any]:
    if not settings.subq_api_key:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "SubQ API key is not configured")

    state = "Filename: " + (filename or "unknown") + "\n\n" + text
    state = state[: settings.document_classification_text_limit]
    payload = {
        "model": settings.subq_decision_model,
        "state": state,
        "questions": {
            "destination": {
                "type": "choice",
                "instructions": "Which ChefVision workflow should process this document?",
                "criteria": {
                    "invoice": "Vendor invoices, receipts, statements, or bills",
                    "purchase_order": "Purchase orders, order confirmations, or vendor orders",
                    "accounting": "Accounting documents that are not specifically invoices or purchase orders",
                    "inspection": "Inspections, audits, equipment checks, or maintenance reports",
                    "checklist": "Operational checklists, count sheets, or opening/closing tasks",
                    "asis": "General reference material that should remain unchanged",
                },
            },
        },
    }

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                f"{settings.subq_base_url}/systemone",
                headers={
                    "Authorization": f"Bearer {settings.subq_api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            response.raise_for_status()
            body = response.json()
    except (httpx.RequestError, httpx.HTTPStatusError) as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "SubQ document classification failed") from exc

    try:
        answer = body["answers"]["destination"]
        return {
            "model": body.get("model", settings.subq_decision_model),
            "destination": answer.get("choice", "asis"),
            "confidence": float(answer.get("confidence", 0)),
            "answers": body.get("answers", {}),
        }
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "SubQ returned an invalid document classification") from exc


async def classify_image_bytes(content: bytes, content_type: str | None) -> dict[str, Any]:
    if not settings.subq_api_key:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "SubQ API key is not configured")
    if content_type not in SUPPORTED_IMAGE_TYPES:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "SubQ supports JPEG, PNG, and WebP images")
    if len(content) > MAX_IMAGE_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Image exceeds SubQ's 4 MiB limit")

    payload = {
        "model": settings.subq_decision_model,
        "state": "A restaurant worker uploaded a file for ChefVision to process.",
        "images": [{"mediaType": content_type, "base64": base64.b64encode(content).decode("ascii")}],
        "questions": {
            "destination": {
                "type": "choice",
                "instructions": "Which ChefVision workflow should process this image?",
                "criteria": {
                    "invoice": "Receipts, invoices, bills, or vendor purchase records",
                    "purchase_order": "Purchase orders or vendor order forms",
                    "accounting": "Other accounting documents",
                    "inspection": "Inspections, audits, or maintenance checks",
                    "checklist": "Operational checklists or count sheets",
                    "asis": "General reference material",
                },
            },
        },
    }
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                f"{settings.subq_base_url}/systemone",
                headers={"Authorization": f"Bearer {settings.subq_api_key}", "Content-Type": "application/json"},
                json=payload,
            )
            if response.is_error:
                raise HTTPException(status.HTTP_502_BAD_GATEWAY, _httpx_error_message(response))
            response.raise_for_status()
            body = response.json()
    except httpx.RequestError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not reach the SubQ decision model") from exc

    try:
        answer = body["answers"]["destination"]
        return {
            "model": body.get("model", settings.subq_decision_model),
            "destination": answer.get("choice", "asis"),
            "confidence": float(answer.get("confidence", 0)),
            "answers": body.get("answers", {}),
        }
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "SubQ returned an invalid image classification") from exc
