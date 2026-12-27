"""Pipeline model churn: preprocessing + model, dipakai di notebook dan dashboard."""

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.features import (CATEGORICAL_FEATURES, CHURN_WINDOW_DAYS, NUMERIC_FEATURES, build_features,
                          build_training_set)

RANDOM_STATE = 42
RISK_BINS = [0, 0.3, 0.6, 1.0]
RISK_LABELS = ["Rendah", "Sedang", "Tinggi"]


def make_model(kind="logreg"):
    if kind == "logreg":
        clf = LogisticRegression(max_iter=2000, class_weight="balanced", C=0.5)
        num = StandardScaler()
    elif kind == "random_forest":
        clf = RandomForestClassifier(n_estimators=400, min_samples_leaf=5, class_weight="balanced",
                                     random_state=RANDOM_STATE, n_jobs=-1)
        num = "passthrough"
    elif kind == "gradient_boosting":
        clf = HistGradientBoostingClassifier(max_depth=4, learning_rate=0.05, max_iter=300,
                                             class_weight="balanced", random_state=RANDOM_STATE)
        num = "passthrough"
    else:
        raise ValueError(f"model tidak dikenal: {kind}")

    pre = ColumnTransformer([
        ("num", num, NUMERIC_FEATURES),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL_FEATURES),
    ])
    return Pipeline([("pre", pre), ("clf", clf)])


def train_final_model(trx, users, kind="random_forest", cutoff="2025-09-30"):
    data = build_training_set(trx, users, cutoff)
    model = make_model(kind)
    model.fit(data[NUMERIC_FEATURES + CATEGORICAL_FEATURES], data.churn)
    return model


def score_users(model, trx, users, as_of="2025-12-31"):
    """Skor risiko churn untuk 90 hari ke depan, khusus user yang masih aktif per `as_of`."""
    feat = build_features(trx, users, as_of)
    aktif = feat[feat.recency < CHURN_WINDOW_DAYS].copy()
    aktif["churn_prob"] = model.predict_proba(aktif[NUMERIC_FEATURES + CATEGORICAL_FEATURES])[:, 1]
    aktif["risiko"] = pd.cut(aktif.churn_prob, RISK_BINS, labels=RISK_LABELS, include_lowest=True)
    return aktif.sort_values("churn_prob", ascending=False)
