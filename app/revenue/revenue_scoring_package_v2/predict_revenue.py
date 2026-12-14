"""Score new-film metadata with the exact fitted blend from the EDA notebook."""
from __future__ import annotations
from pathlib import Path
import argparse
import hashlib
import json
import sys
import numpy as np
import pandas as pd
try:
    from .features import RevenueFeatureBuilder
    from . import blend_support
except ImportError:
    from features import RevenueFeatureBuilder
    import blend_support


def _register_blend_module():
    """Resolve the notebook's top-level pickle module without replacing conflicts."""
    existing = sys.modules.get('blend_support')
    if existing is not None and existing is not blend_support:
        origin = getattr(existing, '__file__', None)
        expected = Path(blend_support.__file__).read_bytes()
        if origin is None or not Path(origin).is_file():
            raise RuntimeError('A different blend_support module is loaded. Use a fresh Python session.')
        if hashlib.sha256(Path(origin).read_bytes()).digest() != hashlib.sha256(expected).digest():
            raise RuntimeError('A conflicting blend_support module is loaded. Use a fresh Python session.')
    elif existing is None:
        sys.modules['blend_support'] = blend_support


def _id_keys(values):
    def key(value):
        if pd.isna(value):
            return None
        text = str(value).strip()
        try:
            numeric = float(text)
            if np.isfinite(numeric) and numeric.is_integer():
                return str(int(numeric))
        except (ValueError, OverflowError):
            pass
        return text
    return values.map(key)


class RevenuePredictor:
    def __init__(self, bundle, reference_films):
        self.model = bundle['model']
        self.feature_columns = list(bundle['feature_columns'])
        self.metadata = dict(bundle['metadata'])
        self.builder = RevenueFeatureBuilder(reference_films, self.metadata, self.feature_columns)
        self.reference_ids = set(_id_keys(self.builder.reference['Movie ID']))
        if hasattr(self.model, 'feature_names_') and list(self.model.feature_names_) != self.feature_columns:
            raise ValueError('Model feature names/order differ from the feature bundle.')

    @classmethod
    def from_files(cls, model_path, reference_csv):
        import joblib
        _register_blend_module()
        bundle = joblib.load(Path(model_path))
        predictor = cls(bundle, pd.read_csv(reference_csv, low_memory=False))
        predictor.package_dir = Path(model_path).resolve().parent
        return predictor

    @classmethod
    def from_package(cls, package_dir=None):
        root = Path(package_dir) if package_dir is not None else Path(__file__).resolve().parent
        return cls.from_files(root/'selected_model.joblib', root/'reference_films.csv')

    def build_features(self, films):
        if 'Movie ID' not in films:
            raise ValueError('Missing candidate column: Movie ID')
        keys = _id_keys(films['Movie ID'])
        if keys.isna().any() or keys.eq('').any() or keys.duplicated().any():
            raise ValueError('Candidate IDs must be nonempty and unique after normalization.')
        if keys.isin(self.reference_ids).any():
            raise ValueError('A candidate already occurs in the frozen training reference.')
        return self.builder.transform(films)

    def predict(self, films):
        X = self.build_features(films)
        if films.empty:
            p = np.empty(0, dtype=float)
        else:
            p = np.asarray(self.model.predict(X[self.feature_columns]), dtype=float)
        if p.shape != (len(films),) or not np.isfinite(p).all() or (p > 700).any():
            raise ValueError('Invalid model predictions.')
        result = films.copy()
        result['pred_log_revenue'] = p
        output_name = ('predicted_box_office_2025_usd'
            if self.metadata.get('target_mode','box_office') == 'box_office'
            else 'predicted_revenue_proxy_2025_usd')
        result[output_name] = np.maximum(0,np.expm1(p))
        result['revenue_model'] = self.metadata['primary_selected_on_validation']
        result['history_cutoff_year'] = self.metadata['development_end']
        return result

    def verify_saved_predictions(self, package_dir=None, atol=1e-9):
        root = (Path(package_dir) if package_dir is not None
                else getattr(self, 'package_dir', Path(__file__).resolve().parent))
        candidates = pd.read_csv(root/'test_candidate_metadata.csv',low_memory=False)
        expected = pd.read_csv(root/'test_predictions.csv',low_memory=False)
        expected = expected.loc[expected['Model'].eq(self.metadata['primary_selected_on_validation'])].copy()
        if expected.empty:
            raise ValueError('No saved selected-model predictions.')
        actual = self.predict(candidates)
        actual = pd.DataFrame({'key':_id_keys(actual['Movie ID']), 'rebuilt_log':actual['pred_log_revenue']})
        expected['key'] = _id_keys(expected['Movie ID'])
        joined = expected.merge(actual,on='key',how='outer',validate='one_to_one',indicator=True)
        if not joined['_merge'].eq('both').all():
            raise AssertionError('Candidate cohort differs from the saved test predictions.')
        np.testing.assert_allclose(joined['rebuilt_log'],joined['pred_log'],rtol=0,atol=atol)
        return dict(status='PASS',films_checked=len(joined),features=len(self.feature_columns),
            max_absolute_log_difference=float(np.max(np.abs(joined['rebuilt_log']-joined['pred_log']))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package',type=Path,default=Path(__file__).resolve().parent)
    parser.add_argument('--input',type=Path)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--verify',action='store_true')
    args = parser.parse_args()
    predictor = RevenuePredictor.from_package(args.package)
    if args.verify:
        print(json.dumps(predictor.verify_saved_predictions(args.package),indent=2))
    if args.input:
        if args.output is None:
            parser.error('--output is required when --input is supplied')
        result = predictor.predict(pd.read_csv(args.input,low_memory=False))
        args.output.parent.mkdir(parents=True,exist_ok=True)
        result.to_csv(args.output,index=False)
        print(f'Scored {len(result):,} films; saved {args.output}')
    elif not args.verify:
        parser.error('Supply --verify, or --input and --output')


if __name__ == '__main__':
    main()
