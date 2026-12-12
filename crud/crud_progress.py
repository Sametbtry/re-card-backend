from sqlalchemy import func
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from models import CardProgress, Flashcard, User
from schemas import ProgressBase

def get_progress(db: Session, user_id: int, card_id: int):
    return db.query(CardProgress).filter(CardProgress.user_id == user_id, CardProgress.card_id == card_id).first()

def get_due_cards_for_user(db: Session, user_id: int):
    return db.query(CardProgress).filter(
        CardProgress.user_id == user_id,
        CardProgress.next_review_date <= datetime.now(timezone.utc),
        CardProgress.status != "mastered"
    ).all()

def get_due_flashcards_for_user(db: Session, user_id: int):
    now = datetime.now(timezone.utc)
    
    query = db.query(Flashcard, CardProgress).outerjoin(
        CardProgress, (Flashcard.id == CardProgress.card_id) & (CardProgress.user_id == user_id)
    ).filter(
        Flashcard.creator_id == user_id
    ).filter(
        (CardProgress.id == None) | 
        ((CardProgress.next_review_date <= now) & (CardProgress.status != "mastered"))
    ).all()
    
    def sort_key(item):
        f, p = item
        is_overdue = p is not None and p.next_review_date is not None and p.next_review_date.date() < now.date()
        return is_overdue
        
    query.sort(key=sort_key, reverse=True)
    return [f for f, p in query]

def get_all_progress_for_user(db: Session, user_id: int):
    return db.query(CardProgress).filter(CardProgress.user_id == user_id).all()

def create_or_update_progress(db: Session, user_id: int, card_id: int, new_data: ProgressBase):
    progress = get_progress(db, user_id, card_id)
    new_data_dict = new_data.model_dump()
    if not progress:
        progress = CardProgress(user_id=user_id, card_id=card_id, **new_data_dict)
        db.add(progress)
    else:
        for key, value in new_data_dict.items():
            setattr(progress, key, value)
    db.commit()
    db.refresh(progress)
    return progress


def get_users_with_due_cards(db: Session) -> list[dict]:
    """
    Returns distinct users (with a valid email) who have at least one due card in
    card_progress (next_review_date <= now and status != 'mastered') OR at least
    one own flashcard that has never been studied yet (no card_progress record).
    """
    now = datetime.now(timezone.utc)

    due_progress_subq = (
        db.query(
            CardProgress.user_id.label("user_id"),
            CardProgress.card_id.label("card_id"),
        )
        .join(Flashcard, Flashcard.id == CardProgress.card_id)
        .filter(
            CardProgress.user_id.isnot(None),
            CardProgress.next_review_date <= now,
            CardProgress.status != "mastered",
        )
    )

    unstudied_new_subq = (
        db.query(
            Flashcard.creator_id.label("user_id"),
            Flashcard.id.label("card_id"),
        )
        .outerjoin(
            CardProgress,
            (CardProgress.card_id == Flashcard.id)
            & (CardProgress.user_id == Flashcard.creator_id),
        )
        .filter(
            Flashcard.creator_id.isnot(None),
            CardProgress.id.is_(None),
        )
    )

    due_union = due_progress_subq.union(unstudied_new_subq).subquery()

    rows = (
        db.query(
            User.id,
            User.username,
            User.email,
            func.count(due_union.c.card_id).label("due_count"),
        )
        .join(due_union, User.id == due_union.c.user_id)
        .filter(
            User.email.isnot(None),
            func.trim(User.email) != "",
        )
        .group_by(User.id, User.username, User.email)
        .order_by(User.id)
        .all()
    )

    return [
        {
            "user_id": row.id,
            "username": row.username,
            "email": row.email.strip(),
            "due_count": int(row.due_count),
        }
        for row in rows
    ]
