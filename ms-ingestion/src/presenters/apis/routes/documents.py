"""Document status for uploaders, and the review actions for reviewers."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status

from src.applications.dtos import DeleteDocumentRequest, GetDocumentRequest, ReviewRequest
from src.applications.use_cases import (
    ApproveVersionUseCase,
    DeleteDocumentUseCase,
    GetDocumentUseCase,
    RejectVersionUseCase,
)
from src.domains import Caller
from src.presenters.apis.dependencies import (
    get_approve_version_use_case,
    get_delete_document_use_case,
    get_get_document_use_case,
    get_reject_version_use_case,
    require_member,
    require_reviewer,
)
from src.presenters.apis.models import DocumentResponseBody, DocumentVersionBody, RejectRequestBody

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("/{document_id}", response_model=DocumentResponseBody)
def get_document(
    document_id: str,
    caller: Caller = Depends(require_member),
    use_case: GetDocumentUseCase = Depends(get_get_document_use_case),
) -> DocumentResponseBody:
    view = use_case.execute(GetDocumentRequest(document_id=document_id, tenant=caller.tenant))
    return DocumentResponseBody(
        document_id=view.document_id,
        versions=[
            DocumentVersionBody(
                version=v.version,
                filename=v.filename,
                status=v.status.value,
                title=v.metadata.title,
                access_groups=list(v.metadata.access_groups),
                failure_reason=v.failure_reason,
            )
            for v in view.versions
        ],
    )


@router.post("/{document_id}/versions/{version}/approve", status_code=status.HTTP_204_NO_CONTENT)
def approve_version(
    document_id: str,
    version: str,
    caller: Caller = Depends(require_reviewer),
    use_case: ApproveVersionUseCase = Depends(get_approve_version_use_case),
) -> None:
    use_case.execute(
        ReviewRequest(document_id=document_id, version=version, tenant=caller.tenant, reviewer=caller.user_id)
    )


@router.post("/{document_id}/versions/{version}/reject", status_code=status.HTTP_204_NO_CONTENT)
def reject_version(
    document_id: str,
    version: str,
    payload: RejectRequestBody,
    caller: Caller = Depends(require_reviewer),
    use_case: RejectVersionUseCase = Depends(get_reject_version_use_case),
) -> None:
    use_case.execute(
        ReviewRequest(
            document_id=document_id,
            version=version,
            tenant=caller.tenant,
            reviewer=caller.user_id,
            reason=payload.reason,
        )
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str,
    caller: Caller = Depends(require_reviewer),
    use_case: DeleteDocumentUseCase = Depends(get_delete_document_use_case),
) -> None:
    use_case.execute(DeleteDocumentRequest(document_id=document_id, tenant=caller.tenant, requested_by=caller.user_id))
