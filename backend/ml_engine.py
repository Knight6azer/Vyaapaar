"""
ml_engine.py — BGAI Machine Learning Engine
============================================
Handles training, evaluation, and forecasting for all supported model types.
Implements proper train/test split, cross-validation, and real performance metrics.

Author: Ujjwal Tiwari
Version: 3.0.0
"""

import pandas as pd
import numpy as np
from typing import Dict, Any, List, Tuple, Optional

from sklearn.linear_model import LinearRegression, Ridge
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


# ---------------------------------------------------------------------------
# Internal Helpers
# ---------------------------------------------------------------------------

def _prepare_dataframe(input_data: Dict[str, Any]) -> Tuple[pd.DataFrame, str]:
    """
    Parse the input dictionary and return a cleaned DataFrame plus
    the name of the detected numeric target column.

    Args:
        input_data (Dict[str, Any]): Must contain a "values" key with a list of dicts.

    Returns:
        Tuple[pd.DataFrame, str]: A tuple of the DataFrame and the target column name.

    Raises:
        ValueError: If the input format is invalid or the dataset is empty.
    """
    if not input_data or "values" not in input_data:
        raise ValueError("Invalid input format. Expected {'values': [...]}")

    df = pd.DataFrame(input_data["values"])
    if df.empty:
        raise ValueError("Dataset is empty — please provide at least 3 records.")

    # Add index-based feature for time-series-like prediction
    df["_idx"] = range(len(df))

    # Identify numeric columns and select the first non-index one as target
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    target_col = next((c for c in numeric_cols if c != "_idx"), None)
    
    if not target_col:
        raise ValueError("No numeric target column found in the dataset.")

    return df, target_col


def _confidence_interval(predictions: np.ndarray, residuals: np.ndarray, z: float = 1.96) -> List[Dict[str, Any]]:
    """
    Calculate forecast steps with ±95% confidence intervals based on residual standard deviation.

    Args:
        predictions (np.ndarray): The predicted values for future steps.
        residuals (np.ndarray): The error residuals from the test set.
        z (float): The z-score for the confidence interval (default 1.96 for 95%).

    Returns:
        List[Dict[str, Any]]: A list of forecast step dictionaries.
    """
    std = residuals.std() if len(residuals) > 1 else abs(predictions.mean() * 0.05)
    result = []
    for i, val in enumerate(predictions, start=1):
        result.append({
            "step": i,
            "value": round(float(val), 2),
            "lower": round(float(val - z * std), 2),
            "upper": round(float(val + z * std), 2),
        })
    return result


# ---------------------------------------------------------------------------
# Public Prediction API
# ---------------------------------------------------------------------------

def train_and_predict(model_type: str, input_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Train an ML model and generate a future forecast with performance metrics.

    Args:
        model_type (str): Selected model ("Linear Regression", "Polynomial Regression", etc.).
        input_data (Dict[str, Any]): The training dataset.

    Returns:
        Dict[str, Any]: A result dictionary containing metrics, forecast, and status.
    """
    try:
        df, target_col = _prepare_dataframe(input_data)

        X = df[["_idx"]].values
        y = df[target_col].values

        # Perform train/test split (80/20) if enough data exists
        if len(df) < 4:
            X_train, X_test, y_train, y_test = X, X, y, y
        else:
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=0.2, random_state=42
            )

        # Build training pipeline
        scaler = StandardScaler()
        feature_importances: Dict[str, float] = {}

        if "Polynomial" in model_type:
            pipeline = Pipeline([
                ("poly", PolynomialFeatures(degree=2, include_bias=False)),
                ("scaler", scaler),
                ("model", Ridge(alpha=1.0)),
            ])
        elif "Random Forest" in model_type:
            pipeline = Pipeline([
                ("scaler", scaler),
                ("model", RandomForestRegressor(
                    n_estimators=200, max_depth=6, random_state=42, n_jobs=-1
                )),
            ])
        elif "Gradient Boosting" in model_type:
            pipeline = Pipeline([
                ("scaler", scaler),
                ("model", GradientBoostingRegressor(
                    n_estimators=150, learning_rate=0.1, max_depth=4, random_state=42
                )),
            ])
        else:
            # Default: Linear Regression
            pipeline = Pipeline([
                ("scaler", scaler),
                ("model", LinearRegression()),
            ])

        # Train and evaluate
        pipeline.fit(X_train, y_train)
        y_pred_test = pipeline.predict(X_test)
        residuals = y_test - y_pred_test

        r2 = r2_score(y_test, y_pred_test)
        mae = mean_absolute_error(y_test, y_pred_test)
        rmse = float(np.sqrt(mean_squared_error(y_test, y_pred_test)))

        # Cross-validation for ensemble models
        cv_score: Optional[float] = None
        if ("Random Forest" in model_type or "Gradient Boosting" in model_type) and len(df) >= 5:
            cv_scores = cross_val_score(pipeline, X, y, cv=min(5, len(df)), scoring="r2")
            cv_score = round(float(cv_scores.mean()), 4)

        # Extract feature importances if available
        model_step = pipeline.named_steps.get("model")
        if hasattr(model_step, "feature_importances_"):
            feature_importances = {"_idx": round(float(model_step.feature_importances_[0]), 4)}

        # Generate 5-step forecast
        last_idx = int(df["_idx"].max())
        future_X = np.array([[last_idx + i] for i in range(1, 6)])
        future_preds = pipeline.predict(future_X)
        forecast = _confidence_interval(future_preds, residuals)

        # Confidence score based on R2 (capped between 0.5 and 0.99)
        confidence = min(0.99, max(0.5, round(float(r2) if r2 > 0 else 0.5, 4)))

        return {
            "model_type": model_type,
            "target_column": target_col,
            "training_samples": int(len(X_train)),
            "test_samples": int(len(X_test)),
            "metrics": {
                "r2_score": round(float(r2), 4),
                "mae": round(float(mae), 4),
                "rmse": round(float(rmse), 4),
                "cv_r2_mean": cv_score,
            },
            "forecast": forecast,
            "confidence": confidence,
            "feature_importances": feature_importances,
        }

    except ValueError as ve:
        return {"error": str(ve)}
    except Exception as exc:
        return {"error": f"ML Engine Error: {str(exc)}"}
