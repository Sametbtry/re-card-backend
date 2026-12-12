from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session
from models import Flashcard
from schemas import CardBase, CardUpdate

TRGM_SIMILARITY_THRESHOLD = 0.45


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def get_flashcard(db: Session, card_id: int):
    return db.query(Flashcard).filter(Flashcard.id == card_id).first()


def get_public_flashcards(db: Session, skip: int = 0, limit: int = 100):
    query = db.query(Flashcard).filter(Flashcard.is_public == True).order_by(Flashcard.id.desc())
    total = query.count()
    cards = query.offset(skip).limit(limit).all()
    return cards, total


def get_user_flashcards(
    db: Session,
    user_id: int,
    skip: int = 0,
    limit: int = 100,
    q: str | None = None,
):
    query = db.query(Flashcard).filter(Flashcard.creator_id == user_id)

    cleaned = (q or "").strip()
    if not cleaned:
        query = query.order_by(Flashcard.id.desc())
        total = query.count()
        cards = query.offset(skip).limit(limit).all()
        return cards, total

    escaped = _escape_like(cleaned)
    contains_pattern = f"%{escaped}%"
    prefix_pattern = f"{escaped}%"

    dialect_name = db.bind.dialect.name if db.bind is not None else ""

    if dialect_name == "postgresql":
        unaccent_q = func.unaccent(cleaned)
        unaccent_word = func.unaccent(Flashcard.word)
        unaccent_translation = func.unaccent(Flashcard.translation)
        unaccent_contains = func.unaccent(contains_pattern)
        unaccent_prefix = func.unaccent(prefix_pattern)

        word_sim = func.word_similarity(unaccent_q, unaccent_word)
        translation_sim = func.word_similarity(unaccent_q, unaccent_translation)

        ilike_filters = [
            Flashcard.word.ilike(contains_pattern, escape="\\"),
            Flashcard.translation.ilike(contains_pattern, escape="\\"),
            unaccent_word.ilike(unaccent_contains, escape="\\"),
            unaccent_translation.ilike(unaccent_contains, escape="\\"),
        ]

        if len(cleaned) >= 3:
            query = query.filter(
                or_(
                    *ilike_filters,
                    word_sim >= TRGM_SIMILARITY_THRESHOLD,
                    translation_sim >= TRGM_SIMILARITY_THRESHOLD,
                )
            )
        else:
            query = query.filter(or_(*ilike_filters))

        prefix_boost = case(
            (
                or_(
                    Flashcard.word.ilike(prefix_pattern, escape="\\"),
                    unaccent_word.ilike(unaccent_prefix, escape="\\"),
                ),
                2,
            ),
            (
                or_(
                    Flashcard.translation.ilike(prefix_pattern, escape="\\"),
                    unaccent_translation.ilike(unaccent_prefix, escape="\\"),
                ),
                1,
            ),
            else_=0,
        )
        best_similarity = func.greatest(word_sim, translation_sim)
        query = query.order_by(
            prefix_boost.desc(),
            best_similarity.desc(),
            Flashcard.id.desc(),
        )
    else:
        # Fallback for non-PostgreSQL backends (e.g. SQLite in unit tests)
        query = query.filter(
            or_(
                Flashcard.word.ilike(contains_pattern, escape="\\"),
                Flashcard.translation.ilike(contains_pattern, escape="\\"),
            )
        )
        prefix_boost = case(
            (Flashcard.word.ilike(prefix_pattern, escape="\\"), 2),
            (Flashcard.translation.ilike(prefix_pattern, escape="\\"), 1),
            else_=0,
        )
        query = query.order_by(prefix_boost.desc(), Flashcard.id.desc())

    total = query.count()
    cards = query.offset(skip).limit(limit).all()
    return cards, total

def create_flashcard(db: Session, flashcard: CardBase, user_id: int):
    db_flashcard = Flashcard(
        **flashcard.model_dump(),
        creator_id=user_id
    )
    db.add(db_flashcard)
    db.commit()
    db.refresh(db_flashcard)
    return db_flashcard

def update_flashcard(db: Session, db_flashcard: Flashcard, updates: CardUpdate):
    update_data = updates.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_flashcard, key, value)
    db.add(db_flashcard)
    db.commit()
    db.refresh(db_flashcard)
    return db_flashcard

def delete_flashcard(db: Session, db_flashcard: Flashcard):
    db.delete(db_flashcard)
    db.commit()
