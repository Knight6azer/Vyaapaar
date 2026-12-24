"""
crud.py — Database CRUD Operations for BGAI
============================================
Account-scoped SQLAlchemy data access helpers with rollback safety.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from . import auth, models, schemas


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _commit(db: Session, refresh_obj: Any = None) -> None:
    try:
        db.commit()
        if refresh_obj is not None:
            db.refresh(refresh_obj)
    except SQLAlchemyError:
        db.rollback()
        raise


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

def get_user_by_email(db: Session, email: str) -> Optional[models.User]:
    """Retrieve a user by email address (case-insensitive, trimmed)."""
    normalized = (email or "").strip().lower()
    if not normalized:
        return None
    return db.query(models.User).filter(func.lower(models.User.email) == normalized).first()


def get_user_by_id(db: Session, user_id: int) -> Optional[models.User]:
    """Retrieve a user by their unique ID."""
    return db.query(models.User).filter(models.User.id == user_id).first()


def create_user(db: Session, user: schemas.UserCreate) -> models.User:
    """Create a new user with a hashed password and normalized email."""
    hashed_pw = auth.get_password_hash(user.password)
    db_user = models.User(
        email=str(user.email).strip().lower(),
        name=user.name.strip(),
        password=hashed_pw,
        company=(user.company or "").strip(),
    )
    db.add(db_user)
    _commit(db, db_user)
    return db_user


def update_user(db: Session, user_id: int, updates: schemas.UserUpdate) -> Optional[models.User]:
    """Update a user's mutable profile fields (never role or email_verified)."""
    db_user = get_user_by_id(db, user_id)
    if not db_user:
        return None
    if updates.name is not None:
        db_user.name = updates.name.strip()
    if updates.company is not None:
        db_user.company = updates.company.strip()
    db_user.updated_at = _utcnow()
    _commit(db, db_user)
    return db_user


def update_last_login(db: Session, user_id: int) -> None:
    """Stamp the user's last_login timestamp in UTC."""
    db_user = get_user_by_id(db, user_id)
    if db_user:
        db_user.last_login = _utcnow()
        _commit(db)


def change_password(db: Session, user_id: int, new_password: str) -> bool:
    """Replace a user's password hash."""
    db_user = get_user_by_id(db, user_id)
    if not db_user:
        return False
    db_user.password = auth.get_password_hash(new_password)
    db_user.updated_at = _utcnow()
    _commit(db)
    return True


# ---------------------------------------------------------------------------
# Business Data
# ---------------------------------------------------------------------------

def create_business_data(
    db: Session, data: schemas.BusinessDataCreate, user_id: int
) -> models.BusinessData:
    """Add a new account-scoped business data record."""
    db_data = models.BusinessData(
        data_type=data.data_type.strip(),
        data=data.data,
        description=(data.description or "").strip(),
        user_id=user_id,
    )
    db.add(db_data)
    _commit(db, db_data)
    return db_data


def get_business_data(db: Session, user_id: int) -> List[models.BusinessData]:
    """Retrieve all business data records belonging to user_id."""
    return (
        db.query(models.BusinessData)
        .filter(models.BusinessData.user_id == user_id)
        .order_by(models.BusinessData.created_at.desc())
        .all()
    )


def get_business_data_by_id(
    db: Session, record_id: int, user_id: int
) -> Optional[models.BusinessData]:
    """Retrieve a single business record owned by user_id."""
    return (
        db.query(models.BusinessData)
        .filter(models.BusinessData.id == record_id, models.BusinessData.user_id == user_id)
        .first()
    )


def get_business_data_by_type(
    db: Session, user_id: int, data_type: str
) -> List[models.BusinessData]:
    """Filter a user's business data records by data_type."""
    return (
        db.query(models.BusinessData)
        .filter(
            models.BusinessData.user_id == user_id,
            models.BusinessData.data_type == data_type,
        )
        .order_by(models.BusinessData.created_at.desc())
        .all()
    )


def delete_business_data(db: Session, record_id: int, user_id: int) -> bool:
    """Delete a specific business data record owned by user_id."""
    record = get_business_data_by_id(db, record_id, user_id)
    if not record:
        return False
    db.delete(record)
    _commit(db)
    return True


def delete_all_user_data(db: Session, user_id: int) -> int:
    """Delete all business_data rows associated with user_id."""
    try:
        count = (
            db.query(models.BusinessData)
            .filter(models.BusinessData.user_id == user_id)
            .delete(synchronize_session=False)
        )
        db.commit()
        return count
    except SQLAlchemyError:
        db.rollback()
        raise


# ---------------------------------------------------------------------------
# Predictions
# ---------------------------------------------------------------------------

def create_prediction(
    db: Session,
    prediction: schemas.PredictionCreate,
    result: Dict[str, Any],
    user_id: int,
) -> models.Prediction:
    """Store an ML prediction run and its outputs for user_id."""
    metrics = result.get("metrics") or {}
    db_pred = models.Prediction(
        name=(prediction.name or "Unnamed Prediction").strip(),
        model_type=prediction.model_type,
        input_data=prediction.input_data,
        output_data=result,
        confidence=result.get("confidence"),
        accuracy_score=metrics.get("r2_score"),
        status="completed" if "error" not in result else "failed",
        user_id=user_id,
    )
    db.add(db_pred)
    _commit(db, db_pred)
    return db_pred


def get_predictions(db: Session, user_id: int) -> List[models.Prediction]:
    """Retrieve all predictions belonging to user_id."""
    return (
        db.query(models.Prediction)
        .filter(models.Prediction.user_id == user_id)
        .order_by(models.Prediction.created_at.desc())
        .all()
    )


def get_prediction_by_id(
    db: Session, pred_id: int, user_id: int
) -> Optional[models.Prediction]:
    """Retrieve a single prediction record owned by user_id."""
    return (
        db.query(models.Prediction)
        .filter(models.Prediction.id == pred_id, models.Prediction.user_id == user_id)
        .first()
    )


def get_predictions_filtered(
    db: Session, user_id: int, status: Optional[str] = None
) -> List[models.Prediction]:
    """Retrieve predictions owned by user_id, optionally filtered by status."""
    query = db.query(models.Prediction).filter(models.Prediction.user_id == user_id)
    if status:
        query = query.filter(models.Prediction.status == status)
    return query.order_by(models.Prediction.created_at.desc()).all()


def delete_prediction(db: Session, pred_id: int, user_id: int) -> bool:
    """Delete a specific prediction owned by user_id."""
    record = get_prediction_by_id(db, pred_id, user_id)
    if not record:
        return False
    db.delete(record)
    _commit(db)
    return True


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------

def create_feedback(db: Session, feedback: schemas.FeedbackCreate, user_id: int) -> models.Feedback:
    """Store user feedback associated with user_id."""
    db_fb = models.Feedback(**feedback.model_dump(), user_id=user_id)
    db.add(db_fb)
    _commit(db, db_fb)
    return db_fb


# ---------------------------------------------------------------------------
# Integrations (local metadata)
# ---------------------------------------------------------------------------

def get_integrations(db: Session, user_id: int) -> List[models.Integration]:
    """Retrieve all integration metadata records owned by user_id."""
    return (
        db.query(models.Integration)
        .filter(models.Integration.user_id == user_id)
        .order_by(models.Integration.created_at.desc())
        .all()
    )


def create_integration(
    db: Session, integration: schemas.IntegrationCreate, user_id: int
) -> models.Integration:
    """Add a local integration metadata record for user_id."""
    db_integ = models.Integration(**integration.model_dump(), user_id=user_id)
    db.add(db_integ)
    _commit(db, db_integ)
    return db_integ


def toggle_integration(db: Session, integ_id: int, user_id: int) -> Optional[models.Integration]:
    """Toggle the active flag of an integration metadata record owned by user_id."""
    record = (
        db.query(models.Integration)
        .filter(models.Integration.id == integ_id, models.Integration.user_id == user_id)
        .first()
    )
    if not record:
        return None
    record.is_active = not record.is_active
    record.updated_at = _utcnow()
    _commit(db, record)
    return record


# ---------------------------------------------------------------------------
# Aggregated Stats (Dashboard KPIs)
# ---------------------------------------------------------------------------

def get_user_stats(db: Session, user_id: int) -> Dict[str, Any]:
    """Return database-aggregated KPIs for a single user."""
    total_preds = (
        db.query(func.count(models.Prediction.id))
        .filter(models.Prediction.user_id == user_id)
        .scalar()
        or 0
    )

    total_records = (
        db.query(func.count(models.BusinessData.id))
        .filter(models.BusinessData.user_id == user_id)
        .scalar()
        or 0
    )

    active_integrations = (
        db.query(func.count(models.Integration.id))
        .filter(
            models.Integration.user_id == user_id,
            models.Integration.is_active.is_(True),
        )
        .scalar()
        or 0
    )

    avg_r2_raw = (
        db.query(func.avg(models.Prediction.accuracy_score))
        .filter(
            models.Prediction.user_id == user_id,
            models.Prediction.accuracy_score.isnot(None),
        )
        .scalar()
    )
    avg_r2 = round(float(avg_r2_raw), 4) if avg_r2_raw is not None else None

    avg_conf_raw = (
        db.query(func.avg(models.Prediction.confidence))
        .filter(
            models.Prediction.user_id == user_id,
            models.Prediction.confidence.isnot(None),
        )
        .scalar()
    )
    avg_conf = round(float(avg_conf_raw), 4) if avg_conf_raw is not None else None

    completed_preds = (
        db.query(func.count(models.Prediction.id))
        .filter(
            models.Prediction.user_id == user_id,
            models.Prediction.status == "completed",
        )
        .scalar()
        or 0
    )

    return {
        "total_predictions": total_preds,
        "total_data_records": total_records,
        "active_integrations": active_integrations,
        "avg_r2_score": avg_r2,
        "avg_confidence": avg_conf,
        "completed_predictions": completed_preds,
        "failed_predictions": total_preds - completed_preds,
    }
