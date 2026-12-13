from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from crud import crud_user
from database import get_db
from schemas import UserProfileStats, UserEmailUpdate, UserEmailResponse
from .auth import get_current_user

router = APIRouter()

@router.get("/me/stats", response_model=UserProfileStats, summary="Get user stats")
def get_my_profile(current_user = Depends(get_current_user)):

    # The "or []" was implemented to prevent model relationships from becoming none
    progress_list = current_user.progress or []
    total_cards_count = len(current_user.flashcards or [])
    studied_cards_count = sum(1 for p in progress_list if p.status != "mastered")
    learned_cards_count = sum(1 for p in progress_list if p.status == "mastered")

    return UserProfileStats(
        username = current_user.username,
        email = current_user.email,
        total_cards_count = total_cards_count,
        studied_cards_count = studied_cards_count,
        learned_cards_count = learned_cards_count
    )


@router.patch("/me/email", response_model=UserEmailResponse, summary="Update user email")
def update_my_email(
    payload: UserEmailUpdate,
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.email is not None:
        existing_user = crud_user.get_user_by_email(db, email=payload.email)
        if existing_user and existing_user.id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="email already exist",
            )

    updated_user = crud_user.update_user_email(db, current_user, payload.email)
    return UserEmailResponse.model_validate(updated_user)
