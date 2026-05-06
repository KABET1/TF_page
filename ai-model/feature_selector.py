"""Shared FeatureSelector — imported by both 3_train_model.py and api.py."""
from sklearn.base import BaseEstimator, TransformerMixin

class FeatureSelector(BaseEstimator, TransformerMixin):
    def __init__(self, cols):
        self.cols = cols
    def fit(self, X, y=None):
        return self
    def transform(self, X):
        import pandas as pd
        if isinstance(X, pd.DataFrame):
            return X[self.cols].fillna(0).values
        return X
