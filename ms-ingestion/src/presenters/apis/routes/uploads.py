"""Step one for the user: ask for an upload, then POST the file straight to S3 (it never passes through here)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status

from src.applications.dtos import CreateUploadRequest
from src.applications.use_cases import CreateUploadUseCase
from src.domains import Caller, DocumentMetadata
from src.presenters.apis.dependencies import get_create_upload_use_case, require_uploader
from src.presenters.apis.models import CreateUploadRequestBody, CreateUploadResponseBody

router = APIRouter(prefix="/uploads", tags=["uploads"])


@router.post("", status_code=status.HTTP_201_CREATED, response_model=CreateUploadResponseBody)
def create_upload(
    payload: CreateUploadRequestBody,
    caller: Caller = Depends(require_uploader),
    use_case: CreateUploadUseCase = Depends(get_create_upload_use_case),
) -> CreateUploadResponseBody:
    # TODO: check the caller may grant these access groups.
    result = use_case.execute(
        CreateUploadRequest(
            filename=payload.filename,
            metadata=DocumentMetadata(
                title=payload.title,
                tenant=caller.tenant,
                access_groups=tuple(payload.access_groups),
                owner=caller.user_id,
                language=payload.language,
                valid_from=payload.valid_from.isoformat() if payload.valid_from else None,
                valid_to=payload.valid_to.isoformat() if payload.valid_to else None,
            ),
            uploaded_by=caller.user_id,
            document_id=payload.document_id,
        )
    )
    return CreateUploadResponseBody(
        upload_id=result.upload_id,
        document_id=result.document_id,
        upload_url=result.upload_url,
        upload_fields=result.upload_fields,
        expires_in=result.expires_in,
    )
