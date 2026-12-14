"""Serializable blend of already fitted log-revenue regressors."""
import numpy as np

class LogPredictionBlend:
    def __init__(self, estimators, weights, feature_columns):
        self.estimators = list(estimators)
        self.weights = np.asarray(weights, dtype=float)
        if len(self.estimators) != len(self.weights) or not np.isclose(self.weights.sum(), 1):
            raise ValueError("Blend weights must match estimators and sum to one.")
        self.feature_names_ = list(feature_columns)

    def predict(self, X):
        return sum(w * np.asarray(m.predict(X[self.feature_names_]), dtype=float)
                   for w, m in zip(self.weights, self.estimators))
