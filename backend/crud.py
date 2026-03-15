"""
crud.py — Database CRUD Operations for BGAI
============================================
All database read/write/delete operations are centralised here.
Functions use explicit type hints for readability and IDE support.

Author: Ujjwal Tiwari
Version: 3.0.0
"""

from datetime import datetime
from typing import List, Optional, Dict, Any

from sqlalchemy.orm import Session
from sqlalchemy import func

from . import models, schemas, auth


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

def get_user_by_email(db: Session, email: str) -> Optional[models.User]:
    """
    Retrieve a user from the database by their email address.

    Args:
        db (Session): The database session.
        email (str): The email address to look up.

    Returns:
        Optional[models.User]: The user object if found, else None.
    """
    return db.query(models.User).filter(models.User.email == email).first()


def get_user_by_id(db: Session, user_id: int) -> Optional[models.User]:
    """
    Retrieve a user from the database by their unique ID.

    Args:
        db (Session): The database session.
        user_id (int): The ID of the user to look up.

    Returns:
        Optional[models.User]: The user object if found, else None.
    """
    return db.query(models.User).filter(models.User.id == user_id).first()


def create_user(db: Session, user: schemas.UserCreate) -> models.User:
    """
    Create a new user in the database.

    Args:
        db (Session): The database session.
        user (schemas.UserCreate): The user creation data.

    Returns:
        models.User: The newly created user object.
    """
    hashed_pw = auth.get_password_hash(user.password)
    db_user = models.User(
        email=user.email,
        name=user.name,
        password=hashed_pw,
        company=user.company or "",
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


def update_user(db: Session, user_id: int, updates: schemas.UserUpdate) -> Optional[models.User]:
    """
    Update a user's profile information.

    Args:
        db (Session): The database session.
        user_id (int): The ID of the user to update.
        updates (schemas.UserUpdate): The data to update.

    Returns:
        Optional[models.User]: The updated user object if found, else None.
    """
    db_user = get_user_by_id(db, user_id)
    if not db_user:
        return None
    if updates.name is not None:
        db_user.name = updates.name
    if updates.company is not None:
        db_user.company = updates.company
    db_user.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(db_user)
    return db_user


def update_last_login(db: Session, user_id: int) -> None:
    """
    Update the last login timestamp for a user.

    Args:
        db (Session): The database session.
        user_id (int): The ID of the user.
    """
    db_user = get_user_by_id(db, user_id)
    if db_user:
        db_user.last_login = datetime.utcnow()
        db.commit()


def change_password(db: Session, user_id: int, new_password: str) -> bool:
    """
    Update a user's password.

    Args:
        db (Session): The database session.
        user_id (int): The ID of the user.
        new_password (str): The new plain text password.

    Returns:
        bool: True if password was changed, False if user not found.
    """
    db_user = get_user_by_id(db, user_id)
    if not db_user:
        return False
    db_user.password = auth.get_password_hash(new_password)
    db_user.updated_at = datetime.utcnow()
    db.commit()
    return True


# ---------------------------------------------------------------------------
# Business Data
# ---------------------------------------------------------------------------

def create_business_data(
    db: Session, data: schemas.BusinessDataCreate, user_id: int
) -> models.BusinessData:
    """
    Add a new business data record for a user.

    Args:
        db (Session): The database session.
        data (schemas.BusinessDataCreate): The data record to add.
        user_id (int): The ID of the owner user.

    Returns:
        models.BusinessData: The created data record.
    """
    db_data = models.BusinessData(
        data_type=data.data_type,
        data=data.data,
        description=data.description or "",
        user_id=user_id,
    )
    db.add(db_data)
    db.commit()
    db.refresh(db_data)
    return db_data


def get_business_data(db: Session, user_id: int) -> List[models.BusinessData]:
    """
    Retrieve all business data records for a specific user.

    Args:
        db (Session): The database session.
        user_id (int): The owner user ID.

    Returns:
        List[models.BusinessData]: A list of business data records.
    """
    return (
        db.query(models.BusinessData)
        .filter(models.BusinessData.user_id == user_id)
        .order_by(models.BusinessData.created_at.desc())
        .all()
    )


def get_business_data_by_type(
    db: Session, user_id: int, data_type: str
) -> List[models.BusinessData]:
    """
    Filter a user's business data by its type.

    Args:
        db (Session): The database session.
        user_id (int): The owner user ID.
        data_type (str): The type of data to filter by.

    Returns:
        List[models.BusinessData]: A list of filtered data records.
    """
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
    """
    Delete a specific business data record.

    Args:
        db (Session): The database session.
        record_id (int): The ID of the record to delete.
        user_id (int): The ID of the owner user (for security).

    Returns:
        bool: True if deleted, False if not found or unauthorized.
    """
    record = (
        db.query(models.BusinessData)
        .filter(models.BusinessData.id == record_id, models.BusinessData.user_id == user_id)
        .first()
    )
    if not record:
        return False
    db.delete(record)
    db.commit()
    return True


def delete_all_user_data(db: Session, user_id: int) -> int:
    """
    Delete all business records associated with a user.

    Args:
        db (Session): The database session.
        user_id (int): The user ID.

    Returns:
        int: The number of records deleted.
    """
    count = (
        db.query(models.BusinessData)
        .filter(models.BusinessData.user_id == user_id)
        .delete()
    )
    db.commit()
    return count


# ---------------------------------------------------------------------------
# Predictions
# ---------------------------------------------------------------------------

def create_prediction(
    db: Session,
    prediction: schemas.PredictionCreate,
    result: Dict[str, Any],
    user_id: int,
) -> models.Prediction:
    """
    Store an ML prediction result in the database.

    Args:
        db (Session): The database session.
        prediction (schemas.PredictionCreate): Input metadata.
        result (Dict[str, Any]): The output from the ML engine.
        user_id (int): The ID of the owner user.

    Returns:
        models.Prediction: The stored prediction object.
    """
    metrics = result.get("metrics", {})
    db_pred = models.Prediction(
        name=prediction.name,
        model_type=prediction.model_type,
        input_data=prediction.input_data,
        output_data=result,
        confidence=result.get("confidence"),
        accuracy_score=metrics.get("r2_score"),
        status="completed" if "error" not in result else "failed",
        user_id=user_id,
    )
    db.add(db_pred)
    db.commit()
    db.refresh(db_pred)
    return db_pred


def get_predictions(db: Session, user_id: int) -> List[models.Prediction]:
    """
    Retrieve all predictions for a user.

    Args:
        db (Session): The database session.
        user_id (int): The owner user ID.

    Returns:
        List[models.Prediction]: A list of predictions.
    """
    return (
        db.query(models.Prediction)
        .filter(models.Prediction.user_id == user_id)
        .order_by(models.Prediction.created_at.desc())
        .all()
    )


def get_predictions_filtered(
    db: Session, user_id: int, status: Optional[str] = None
) -> List[models.Prediction]:
    """
    Retrieve predictions filtered by status.

    Args:
        db (Session): The database session.
        user_id (int): The owner user ID.
        status (Optional[str]): Status to filter by ('completed', 'failed').

    Returns:
        List[models.Prediction]: A list of filtered predictions.
    """
    q = db.query(models.Prediction).filter(models.Prediction.user_id == user_id)
    if status:
        q = q.filter(models.Prediction.status == status)
    return q.order_by(models.Prediction.created_at.desc()).all()


def delete_prediction(db: Session, pred_id: int, user_id: int) -> bool:
    """
    Delete a specific prediction record.

    Args:
        db (Session): The database session.
        pred_id (int): The prediction ID.
        user_id (int): The owner user ID.

    Returns:
        bool: True if deleted, False otherwise.
    """
    record = (
        db.query(models.Prediction)
        .filter(models.Prediction.id == pred_id, models.Prediction.user_id == user_id)
        .first()
    )
    if not record:
        return False
    db.delete(record)
    db.commit()
    return True


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------

def create_feedback(db: Session, feedback: schemas.FeedbackCreate, user_id: int) -> models.Feedback:
    """
    Store user feedback in the database.

    Args:
        db (Session): The database session.
        feedback (schemas.FeedbackCreate): The feedback content.
        user_id (int): The submitting user ID.

    Returns:
        models.Feedback: The stored feedback record.
    """
    db_fb = models.Feedback(**feedback.model_dump(), user_id=user_id)
    db.add(db_fb)
    db.commit()
    db.refresh(db_fb)
    return db_fb


# ---------------------------------------------------------------------------
# Integrations
# ---------------------------------------------------------------------------

def get_integrations(db: Session, user_id: int) -> List[models.Integration]:
    """
    Retrieve all service integrations for a user.

    Args:
        db (Session): The database session.
        user_id (int): The owner user ID.

    Returns:
        List[models.Integration]: A list of integrations.
    """
    return (
        db.query(models.Integration)
        .filter(models.Integration.user_id == user_id)
        .order_by(models.Integration.created_at.desc())
        .all()
    )


def create_integration(
    db: Session, integration: schemas.IntegrationCreate, user_id: int
) -> models.Integration:
    """
    Add a new service integration for a user.

    Args:
        db (Session): The database session.
        integration (schemas.IntegrationCreate): Integration metadata.
        user_id (int): The owner user ID.

    Returns:
        models.Integration: The created integration record.
    """
    db_integ = models.Integration(**integration.model_dump(), user_id=user_id)
    db.add(db_integ)
    db.commit()
    db.refresh(db_integ)
    return db_integ


def toggle_integration(db: Session, integ_id: int, user_id: int) -> Optional[models.Integration]:
    """
    Toggle the active status of an integration.

    Args:
        db (Session): The database session.
        integ_id (int): The integration ID.
        user_id (int): The owner user ID.

    Returns:
        Optional[models.Integration]: The updated record, or None if not found.
    """
    record = (
        db.query(models.Integration)
        .filter(models.Integration.id == integ_id, models.Integration.user_id == user_id)
        .first()
    )
    if not record:
        return None
    record.is_active = not record.is_active
    record.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(record)
    return record


# ---------------------------------------------------------------------------
# Aggregated Stats (Dashboard KPIs)
# ---------------------------------------------------------------------------

def get_user_stats(db: Session, user_id: int) -> Dict[str, Any]:
    """
    Calculate and return aggregated KPIs for the user dashboard.
    Uses optimized database-side counting where possible.

    Args:
        db (Session): The database session.
        user_id (int): The user ID for whom to calculate stats.

    Returns:
        Dict[str, Any]: A dictionary of dashboard metrics.
    """
    # Use func.count() for efficiency instead of loading full object lists
    total_preds = db.query(func.count(models.Prediction.id)).filter(
        models.Prediction.user_id == user_id
    ).scalar() or 0

    total_records = db.query(func.count(models.BusinessData.id)).filter(
        models.BusinessData.user_id == user_id
    ).scalar() or 0

    active_integrations = db.query(func.count(models.Integration.id)).filter(
        models.Integration.user_id == user_id,
        models.Integration.is_active == True
    ).scalar() or 0

    avg_conf = db.query(func.avg(models.Prediction.confidence)).filter(
        models.Prediction.user_id == user_id,
        models.Prediction.confidence != None
    ).scalar() or 0.0

    completed_preds = db.query(func.count(models.Prediction.id)).filter(
        models.Prediction.user_id == user_id,
        models.Prediction.status == "completed"
    ).scalar() or 0

    failed_preds = total_preds - completed_preds

    return {
        "total_predictions":     total_preds,
        "total_data_records":    total_records,
        "active_integrations":   active_integrations,
        "avg_confidence":        round(float(avg_conf), 4),
        "completed_predictions": completed_preds,
        "failed_predictions":    failed_preds,
    }
