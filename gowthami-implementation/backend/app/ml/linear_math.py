# backend/app/ml/linear_math.py   (owner: Gowthami)
"""Linear regression two ways, to show the mathematics is understood.

Model:        y ≈ X β,  with a column of ones in X for the intercept.
Least squares minimises  J(β) = ||y - Xβ||²  (sum of squared residuals).

1. Normal equation (closed form). Setting ∂J/∂β = -2 Xᵀ(y - Xβ) = 0 gives
        XᵀX β = Xᵀ y        so        β = (XᵀX)⁻¹ Xᵀ y.
   We solve the linear system with numpy.linalg.solve instead of forming the inverse, which
   is more accurate and cheaper.

2. Gradient descent (iterative). The gradient is ∇J(β) = -2 Xᵀ(y - Xβ)/n for the mean form.
   Repeating  β ← β - η ∇J(β)  moves towards the same minimum when η is small enough.
   Features are standardised first so that one learning rate suits every coefficient.

`verify_against_sklearn` checks that both agree with sklearn's LinearRegression.
"""
from __future__ import annotations

import numpy as np


def add_intercept(X: np.ndarray) -> np.ndarray:
    """Prepend a column of ones."""
    X = np.asarray(X, dtype=float)
    if X.ndim != 2:
        raise ValueError("X must be 2-dimensional")
    return np.hstack([np.ones((X.shape[0], 1)), X])


def normal_equation(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    """β solving XᵀX β = Xᵀy. X must already contain the intercept column."""
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float).reshape(-1)
    if X.shape[0] != y.shape[0]:
        raise ValueError("X and y have different numbers of rows")
    if np.linalg.matrix_rank(X) < X.shape[1]:
        raise ValueError("X is rank deficient: remove redundant columns")
    return np.linalg.solve(X.T @ X, X.T @ y)


def gradient_descent(X: np.ndarray, y: np.ndarray, learning_rate: float = 0.1,
                     iterations: int = 5000) -> np.ndarray:
    """β by batch gradient descent on the mean squared error. X must include the intercept."""
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float).reshape(-1)
    n = X.shape[0]
    beta = np.zeros(X.shape[1])
    for _ in range(iterations):
        grad = (2.0 / n) * (X.T @ (X @ beta - y))
        beta -= learning_rate * grad
    return beta


def standardise(X: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Zero mean, unit variance per column (constant columns are left at scale 1)."""
    X = np.asarray(X, dtype=float)
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd = np.where(sd == 0, 1.0, sd)
    return (X - mu) / sd, mu, sd


def verify_against_sklearn(X: np.ndarray, y: np.ndarray) -> dict:
    """Coefficients from the normal equation, gradient descent and sklearn, and the largest gap.

    Gradient descent runs on standardised features; its coefficients are converted back to the
    original scale before comparing.
    """
    from sklearn.linear_model import LinearRegression

    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float).reshape(-1)
    ne = normal_equation(add_intercept(X), y)
    Z, mu, sd = standardise(X)
    gd_z = gradient_descent(add_intercept(Z), y, learning_rate=0.1, iterations=20000)
    # Undo the standardisation: y = b0 + Σ b_j (x_j - mu_j)/sd_j
    slopes = gd_z[1:] / sd
    intercept = gd_z[0] - float(np.sum(gd_z[1:] * mu / sd))
    gd = np.concatenate([[intercept], slopes])
    lr = LinearRegression().fit(X, y)
    sk = np.concatenate([[lr.intercept_], lr.coef_])
    return {
        "normal_equation": ne,
        "gradient_descent": gd,
        "sklearn": sk,
        "max_abs_diff_ne_vs_sklearn": float(np.max(np.abs(ne - sk))),
        "max_abs_diff_gd_vs_sklearn": float(np.max(np.abs(gd - sk))),
    }
