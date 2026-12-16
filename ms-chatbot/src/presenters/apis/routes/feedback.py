from __future__ import annotations

from fastapi import APIRouter, Depends, status

from src.applications.dtos import SubmitFeedbackRequest
from src.applications.use_cases import SubmitFeedbackUseCase
from src.domains import UserContext
from src.presenters.apis.dependencies import get_current_user, get_submit_feedback_use_case
from src.presenters.apis.models import FeedbackRequestBody

router = APIRouter(prefix="/feedback", tags=["feedback"])


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def submit_feedback(
    payload: FeedbackRequestBody,
    user: UserContext = Depends(get_current_user),
    use_case: SubmitFeedbackUseCase = Depends(get_submit_feedback_use_case),
) -> None:
    await use_case.execute(
        SubmitFeedbackRequest(
            interaction_id=payload.interaction_id, user=user, rating=payload.rating, comment=payload.comment
        )
    )
