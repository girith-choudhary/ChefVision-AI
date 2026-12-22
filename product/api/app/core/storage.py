import asyncio
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException, status

from app.core.config import settings


def _client() -> Any:
    if not (
        settings.aws_access_key_id
        and settings.aws_secret_access_key
        and settings.aws_endpoint_url_s3
    ):
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Object storage is not configured",
        )
    return boto3.client(
        "s3",
        endpoint_url=settings.aws_endpoint_url_s3.rstrip("/"),
        region_name=settings.aws_region or None,
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
        ),
    )


def _put_object(key: str, data: bytes, content_type: str) -> None:
    try:
        _client().put_object(
            Bucket=settings.object_storage_bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
        )
    except (BotoCoreError, ClientError) as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "Object storage upload failed"
        ) from exc


def _get_object(key: str) -> bytes:
    try:
        response = _client().get_object(
            Bucket=settings.object_storage_bucket,
            Key=key,
        )
        return response["Body"].read()
    except ClientError as exc:
        code = str(exc.response.get("Error", {}).get("Code", ""))
        if code in {"NoSuchKey", "404", "NotFound"}:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Uploaded file not found") from exc
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "Object storage download failed"
        ) from exc
    except BotoCoreError as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "Object storage download failed"
        ) from exc


def _delete_object(key: str) -> None:
    try:
        _client().delete_object(
            Bucket=settings.object_storage_bucket,
            Key=key,
        )
    except (BotoCoreError, ClientError) as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "Object storage delete failed"
        ) from exc


def presigned_url(key: str) -> str:
    try:
        return _client().generate_presigned_url(
            "get_object",
            Params={"Bucket": settings.object_storage_bucket, "Key": key},
            ExpiresIn=settings.document_url_ttl_seconds,
        )
    except (BotoCoreError, ClientError) as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "Could not sign document URL"
        ) from exc


async def upload_document(key: str, data: bytes, content_type: str) -> str:
    await asyncio.to_thread(_put_object, key, data, content_type)
    return presigned_url(key)


async def download_document(key: str) -> bytes:
    return await asyncio.to_thread(_get_object, key)


async def delete_document(key: str) -> None:
    await asyncio.to_thread(_delete_object, key)
