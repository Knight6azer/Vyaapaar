"""
main.py — FastAPI Service for BGAI
==================================
Standalone REST API sharing backend models, CRUD, auth, and ML engine.
"""

import logging
import os
from typing import List

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import text
from sqlalchemy.orm import Session

from . import auth, crud, database, ml_engine, models, schemas

logger = logging.getLogger("bgai.api")

MAX_REQUEST_BYTES = 2 * 1024 * 1024  # 2 MB cap

# Create Database Tables safely on startup
models.Base.metadata.create_all(bind=database.engine)

app = FastAPI(title="BGAI Predictive Analytics API", version="3.1.0")


def _load_cors_origins() -> List[str]:
    raw = os.getenv("BGAI_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


app.add_middleware(
    CORSMiddleware,
    allow_origins=_load_cors_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def limit_request_size(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > MAX_REQUEST_BYTES:
                return JSONResponse(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    content={"detail": "Request payload exceeds maximum allowed size."},
                )
        except ValueError:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"detail": "Invalid Content-Length header."},
            )
    return await call_next(request)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, _exc: Exception):
    logger.exception("Unhandled API exception")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error."},
    )


@app.get("/")
def read_root():
    return {"message": "Welcome to BGAI Predictive Analytics API", "version": "3.1.0"}


@app.get("/health")
def health_check(db: Session = Depends(database.get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except Exception:
        logger.exception("Database health check failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        )


# ---------------------------------------------------------------------------
# Auth Routes
# ---------------------------------------------------------------------------

@app.post("/token", response_model=schemas.Token)
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(database.get_db),
):
    user = crud.get_user_by_email(db, form_data.username)
    if not user or not auth.verify_password(form_data.password, user.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    crud.update_last_login(db, user.id)
    access_token = auth.create_access_token(data={"sub": user.email})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": user.id,
        "name": user.name,
    }


@app.post("/register", response_model=schemas.User, status_code=status.HTTP_201_CREATED)
def register_user(user: schemas.UserCreate, db: Session = Depends(database.get_db)):
    valid, message = auth.validate_password_strength(user.password)
    if not valid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)

    existing = crud.get_user_by_email(db, email=user.email)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered"
        )
    return crud.create_user(db=db, user=user)


@app.get("/stats", response_model=schemas.DashboardSummary)
def read_stats(
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return crud.get_user_stats(db, user_id=current_user.id)


# ---------------------------------------------------------------------------
# Business Data Routes
# ---------------------------------------------------------------------------

@app.post("/business-data", response_model=schemas.BusinessData, status_code=status.HTTP_201_CREATED)
def create_business_data_entry(
    data: schemas.BusinessDataCreate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return crud.create_business_data(db=db, data=data, user_id=current_user.id)


@app.get("/business-data", response_model=List[schemas.BusinessData])
def read_business_data(
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return crud.get_business_data(db=db, user_id=current_user.id)


@app.delete("/business-data/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_business_data(
    record_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    deleted = crud.delete_business_data(db=db, record_id=record_id, user_id=current_user.id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")


# ---------------------------------------------------------------------------
# Prediction Routes
# ---------------------------------------------------------------------------

@app.post("/predictions", response_model=schemas.Prediction, status_code=status.HTTP_201_CREATED)
def create_prediction(
    prediction: schemas.PredictionCreate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    result = ml_engine.train_and_predict(
        prediction.model_type,
        prediction.input_data,
        target_col=prediction.target_column,
    )
    return crud.create_prediction(
        db=db, prediction=prediction, result=result, user_id=current_user.id
    )


@app.get("/predictions", response_model=List[schemas.Prediction])
def read_predictions(
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return crud.get_predictions(db=db, user_id=current_user.id)


@app.delete("/predictions/{pred_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_prediction(
    pred_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    deleted = crud.delete_prediction(db=db, pred_id=pred_id, user_id=current_user.id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prediction not found")


# ---------------------------------------------------------------------------
# Feedback Routes
# ---------------------------------------------------------------------------

@app.post("/feedback", response_model=schemas.Feedback, status_code=status.HTTP_201_CREATED)
def create_user_feedback(
    feedback: schemas.FeedbackCreate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return crud.create_feedback(db=db, feedback=feedback, user_id=current_user.id)


# ---------------------------------------------------------------------------
# Integration Metadata Routes (local metadata, not live OAuth sync)
# ---------------------------------------------------------------------------

@app.get("/integrations", response_model=List[schemas.Integration])
def read_integrations(
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return crud.get_integrations(db=db, user_id=current_user.id)


@app.post("/integrations", response_model=schemas.Integration, status_code=status.HTTP_201_CREATED)
def add_integration(
    integration: schemas.IntegrationCreate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return crud.create_integration(db=db, integration=integration, user_id=current_user.id)


@app.patch("/integrations/{integ_id}/toggle", response_model=schemas.Integration)
def toggle_integration_state(
    integ_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    updated = crud.toggle_integration(db=db, integ_id=integ_id, user_id=current_user.id)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Integration not found")
    return updated
