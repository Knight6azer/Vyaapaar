"""
ml_engine.py — BGAI Machine Learning Engine
============================================
Univariate, order-based regression forecasting with:
- Explicit or validated target column selection (never accidentally picking _idx or month)
- Strict input validation (empty, malformed, null, infinite, duplicate columns, row caps)
- Chronological train/test holdout evaluation (no random shuffling / future leakage)
- TimeSeriesSplit cross-validation with pipeline-scoped preprocessing
- Naïve last-observed-value baseline comparison
- Honest regression metrics (R² including negative values, MAE, RMSE)
- Heuristic residual-std uncertainty bands clearly labelled as non-calibrated
- Reproducibility metadata and measured latency
"""

import logging
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler

logger = logging.getLogger("bgai.ml_engine")

RANDOM_SEED = 42
MIN_OBSERVATIONS = 5
MAX_INPUT_ROWS = 10_000
FORECAST_STEPS = 5
PREFERRED_TARGET_NAMES = ("value", "target", "y", "sales", "revenue")
SUPPORTED_MODELS = (
    "Linear Regression",
    "Polynomial Regression",
    "Random Forest",
    "Gradient Boosting",
)


def _safe_round(value: Any, digits: int = 4) -> Optional[float]:
    """Convert numeric value to rounded float, returning None if non-finite."""
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(num):
        return None
    return round(num, digits)


def list_numeric_columns(records: List[Dict[str, Any]]) -> List[str]:
    """Return numeric column names present in a list of record dicts, excluding _idx."""
    if not records or not isinstance(records, list):
        return []
    df = pd.DataFrame(records)
    return [
        c for c in df.select_dtypes(include=[np.number]).columns.tolist()
        if c != "_idx"
    ]


def _resolve_target_column(df: pd.DataFrame, explicit_target: Optional[str]) -> str:
    """Resolve and validate the numeric target column."""
    if explicit_target is not None:
        target = explicit_target.strip()
        if not target:
            raise ValueError("Target column name cannot be empty.")
        if target == "_idx":
            raise ValueError("'_idx' is an internal index feature and cannot be used as target.")
        if target not in df.columns:
            raise ValueError(
                f"Target column {target!r} not found. Available columns: {list(df.columns)}"
            )
        if not pd.api.types.is_numeric_dtype(df[target]):
            raise ValueError(f"Target column {target!r} must be numeric.")
        return target

    numeric_cols = [
        c for c in df.select_dtypes(include=[np.number]).columns.tolist()
        if c != "_idx"
    ]
    if not numeric_cols:
        raise ValueError("No numeric target column found in the dataset.")

    lower_map = {str(c).lower(): c for c in numeric_cols}
    for candidate in PREFERRED_TARGET_NAMES:
        if candidate in lower_map:
            return lower_map[candidate]

    if len(numeric_cols) == 1:
        return numeric_cols[0]

    raise ValueError(
        "Multiple numeric columns detected; please specify 'target_column' explicitly. "
        f"Numeric columns available: {numeric_cols}"
    )


def _prepare_dataframe(
    input_data: Dict[str, Any], target_col: Optional[str] = None
) -> Tuple[pd.DataFrame, str]:
    """Validate input payload and construct a clean ordered DataFrame."""
    if not isinstance(input_data, dict) or "values" not in input_data:
        raise ValueError("Invalid input format. Expected {'values': [...]}.")

    records = input_data["values"]
    if not isinstance(records, list) or len(records) == 0:
        raise ValueError(
            f"Dataset is empty — please provide at least {MIN_OBSERVATIONS} observations."
        )

    if len(records) > MAX_INPUT_ROWS:
        raise ValueError(
            f"Dataset exceeds maximum allowed size of {MAX_INPUT_ROWS:,} rows."
        )

    if not all(isinstance(row, dict) for row in records):
        raise ValueError("Every entry in 'values' must be a JSON object/dictionary.")

    # Detect duplicate column names if caller passed raw header list or case conflicts
    df = pd.DataFrame(records)
    if df.columns.duplicated().any():
        raise ValueError("Dataset contains duplicate column names.")

    if len(df) < MIN_OBSERVATIONS:
        raise ValueError(
            f"At least {MIN_OBSERVATIONS} valid observations are required for "
            "chronological holdout evaluation (received "
            f"{len(df)})."
        )

    chosen_target = target_col
    if chosen_target is None and input_data.get("target_column") is not None:
        chosen_target = str(input_data["target_column"])

    resolved_target = _resolve_target_column(df, chosen_target)

    # Strictly validate target values: no missing, non-numeric, or infinite entries
    y_series = pd.to_numeric(df[resolved_target], errors="coerce")
    if y_series.isna().any():
        raise ValueError(
            f"Target column {resolved_target!r} contains missing or non-numeric values."
        )
    y_values = y_series.to_numpy(dtype=float)
    if not np.isfinite(y_values).all():
        raise ValueError(
            f"Target column {resolved_target!r} contains infinite values."
        )

    clean_df = pd.DataFrame({
        "_idx": np.arange(len(df), dtype=float),
        resolved_target: y_values,
    })
    return clean_df, resolved_target


def _build_pipeline(model_type: str) -> Tuple[str, Pipeline, Dict[str, Any]]:
    """Return canonical model name, unfitted scikit-learn pipeline, and parameters."""
    if not isinstance(model_type, str) or not model_type.strip():
        raise ValueError("model_type must be a non-empty string.")

    canonical = model_type.strip()
    if canonical == "Linear Regression":
        params: Dict[str, Any] = {"scaler": "StandardScaler", "model": "LinearRegression"}
        pipe = Pipeline([
            ("scaler", StandardScaler()),
            ("model", LinearRegression()),
        ])
        return canonical, pipe, params

    if canonical == "Polynomial Regression":
        params = {
            "poly_degree": 2,
            "scaler": "StandardScaler",
            "model": "Ridge",
            "alpha": 1.0,
        }
        pipe = Pipeline([
            ("poly", PolynomialFeatures(degree=2, include_bias=False)),
            ("scaler", StandardScaler()),
            ("model", Ridge(alpha=1.0)),
        ])
        return canonical, pipe, params

    if canonical == "Random Forest":
        params = {
            "scaler": "StandardScaler",
            "model": "RandomForestRegressor",
            "n_estimators": 200,
            "max_depth": 6,
            "random_state": RANDOM_SEED,
        }
        pipe = Pipeline([
            ("scaler", StandardScaler()),
            (
                "model",
                RandomForestRegressor(
                    n_estimators=200, max_depth=6, random_state=RANDOM_SEED, n_jobs=1
                ),
            ),
        ])
        return canonical, pipe, params

    if canonical == "Gradient Boosting":
        params = {
            "scaler": "StandardScaler",
            "model": "GradientBoostingRegressor",
            "n_estimators": 150,
            "learning_rate": 0.1,
            "max_depth": 4,
            "random_state": RANDOM_SEED,
        }
        pipe = Pipeline([
            ("scaler", StandardScaler()),
            (
                "model",
                GradientBoostingRegressor(
                    n_estimators=150,
                    learning_rate=0.1,
                    max_depth=4,
                    random_state=RANDOM_SEED,
                ),
            ),
        ])
        return canonical, pipe, params

    raise ValueError(
        f"Unsupported model_type {model_type!r}. Choose one of: {', '.join(SUPPORTED_MODELS)}."
    )


def _heuristic_uncertainty_band(
    predictions: np.ndarray, residuals: np.ndarray, z: float = 1.96
) -> List[Dict[str, Any]]:
    """
    Build heuristic forecast bands (±z * holdout residual std).

    These are NOT calibrated statistical prediction intervals.
    """
    if len(residuals) > 1:
        std = float(np.std(residuals, ddof=1))
    elif len(residuals) == 1:
        std = float(abs(residuals[0]))
    else:
        std = 0.0

    result = []
    for step, val in enumerate(predictions, start=1):
        v = float(val)
        result.append({
            "step": step,
            "value": round(v, 2),
            "lower": round(v - z * std, 2),
            "upper": round(v + z * std, 2),
        })
    return result


def _time_series_cv_r2(model_type: str, X: np.ndarray, y: np.ndarray) -> Optional[float]:
    """Compute mean TimeSeriesSplit R² when enough samples exist for multi-sample folds."""
    n = len(X)
    if n < 10:
        return None

    n_splits = min(5, max(2, (n - 4) // 2))
    tscv = TimeSeriesSplit(n_splits=n_splits, test_size=max(2, n // (n_splits + 2)))
    scores: List[float] = []

    for train_idx, test_idx in tscv.split(X):
        if len(train_idx) < 3 or len(test_idx) < 2:
            continue
        _, fold_pipe, _ = _build_pipeline(model_type)
        fold_pipe.fit(X[train_idx], y[train_idx])
        fold_pred = fold_pipe.predict(X[test_idx])
        fold_r2 = r2_score(y[test_idx], fold_pred)
        if np.isfinite(fold_r2):
            scores.append(float(fold_r2))

    if not scores:
        return None
    return _safe_round(np.mean(scores), 4)


def train_and_predict(
    model_type: str,
    input_data: Dict[str, Any],
    target_col: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Validate data, evaluate using chronological holdout + naïve baseline,
    refit on the full series, and return a 5-step forecast with honest metadata.
    """
    started = time.perf_counter()
    try:
        canonical_model, eval_pipeline, model_params = _build_pipeline(model_type)
        df, resolved_target = _prepare_dataframe(input_data, target_col=target_col)

        X = df[["_idx"]].to_numpy(dtype=float)
        y = df[resolved_target].to_numpy(dtype=float)
        n = len(df)

        # Chronological holdout split — never shuffles future observations into training
        n_test = max(2, int(round(n * 0.2)))
        if n - n_test < 3:
            n_test = n - 3
        split_idx = n - n_test

        X_train, X_test = X[:split_idx], X[split_idx:]
        y_train, y_test = y[:split_idx], y[split_idx:]

        eval_pipeline.fit(X_train, y_train)
        y_pred_test = eval_pipeline.predict(X_test)
        residuals = y_test - y_pred_test

        # Do not clamp negative R² — negative values indicate worse fit than mean baseline
        is_constant_test = bool(np.allclose(y_test, y_test[0]))
        r2_val: Optional[float] = (
            None if is_constant_test and not np.allclose(y_pred_test, y_test)
            else _safe_round(r2_score(y_test, y_pred_test), 4)
        )
        mae_val = _safe_round(mean_absolute_error(y_test, y_pred_test), 4)
        rmse_val = _safe_round(np.sqrt(mean_squared_error(y_test, y_pred_test)), 4)

        # Naïve persistence baseline (last observed training value)
        y_baseline = np.full(len(y_test), y_train[-1], dtype=float)
        baseline_mae = _safe_round(mean_absolute_error(y_test, y_baseline), 4)
        baseline_rmse = _safe_round(np.sqrt(mean_squared_error(y_test, y_baseline)), 4)
        baseline_r2 = (
            None if is_constant_test and not np.allclose(y_baseline, y_test)
            else _safe_round(r2_score(y_test, y_baseline), 4)
        )

        cv_r2_mean = _time_series_cv_r2(canonical_model, X, y)

        # Refit on full ordered series to anchor the 5-step forecast at the latest point
        _, forecast_pipeline, _ = _build_pipeline(canonical_model)
        forecast_pipeline.fit(X, y)

        last_idx = float(X[-1, 0])
        future_X = np.array([[last_idx + i] for i in range(1, FORECAST_STEPS + 1)], dtype=float)
        future_preds = forecast_pipeline.predict(future_X)
        forecast = _heuristic_uncertainty_band(future_preds, residuals)

        feature_importances: Dict[str, float] = {}
        model_step = forecast_pipeline.named_steps.get("model")
        if hasattr(model_step, "feature_importances_"):
            feature_importances = {
                "_idx": round(float(model_step.feature_importances_[0]), 4)
            }

        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)

        return {
            "model_type": canonical_model,
            "target_column": resolved_target,
            "feature_columns": ["_idx"],
            "split_method": "chronological_holdout",
            "training_samples": int(len(X_train)),
            "test_samples": int(len(X_test)),
            "forecast_fit_samples": int(n),
            "random_seed": RANDOM_SEED,
            "model_parameters": model_params,
            "sklearn_version": sklearn.__version__,
            "inference_latency_ms": latency_ms,
            "uncertainty_method": "heuristic_residual_std_1.96sigma_not_calibrated_pi",
            "metrics": {
                "r2_score": r2_val,
                "mae": mae_val,
                "rmse": rmse_val,
                "cv_r2_mean": cv_r2_mean,
                "baseline_name": "naive_last_observed_value",
                "baseline_mae": baseline_mae,
                "baseline_rmse": baseline_rmse,
                "baseline_r2": baseline_r2,
            },
            "forecast": forecast,
            # Confidence intentionally omitted (None) rather than fabricating a probability from R²
            "confidence": None,
            "feature_importances": feature_importances,
        }

    except ValueError as ve:
        return {"error": str(ve)}
    except Exception:
        logger.exception("Unexpected error during ML training/prediction")
        return {"error": "Unexpected error while running the ML engine."}
