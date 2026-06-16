import os
import sys
import pandas as pd
import numpy as np
import joblib
import json
from pathlib import Path
from sklearn.model_selection import GroupKFold
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
import xgboost as xgb
import lightgbm as lgb
from catboost import CatBoostClassifier

# Fix python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def train_and_evaluate():
    project_root = Path(__file__).resolve().parent.parent
    data_path = project_root / "backend" / "data" / "ml" / "dataset.csv"
    
    if not data_path.exists():
        print(f"Error: Dataset not found at {data_path}")
        return
        
    df = pd.read_csv(data_path)
    print(f"Loaded dataset: {df.shape}")
    
    # Define feature columns
    feature_cols = [
        'font_size', 'font_size_percentile', 'is_bold', 'is_italic', 'caps_ratio',
        'word_count', 'line_count', 'char_count', 'contains_colon', 'contains_date', 'contains_bullet',
        'x0', 'y0', 'width', 'height', 'gap_above', 'gap_below',
        'prev_font_size', 'prev_word_count', 'prev_block_has_bullet',
        'next_font_size', 'next_word_count', 'next_line_count', 'next_gap', 'next_block_has_bullet',
        'font_size_change', 'indent_change', 'alignment_change'
    ]
    
    target_col = 'is_heading'
    group_col = 'resume_id'
    
    X = df[feature_cols]
    y = df[target_col]
    groups = df[group_col]
    
    print(f"Target distribution: \n{y.value_counts(normalize=True)}")
    
    models = {
        "LogisticRegression": LogisticRegression(max_iter=1000, class_weight='balanced', random_state=42),
        "RandomForest": RandomForestClassifier(n_estimators=100, class_weight='balanced', random_state=42),
        "XGBoost": xgb.XGBClassifier(scale_pos_weight=(len(y)-sum(y))/sum(y), random_state=42, use_label_encoder=False, eval_metric='logloss'),
        "LightGBM": lgb.LGBMClassifier(is_unbalance=True, random_state=42, verbose=-1),
        "CatBoost": CatBoostClassifier(auto_class_weights='Balanced', random_state=42, verbose=0)
    }
    
    gkf = GroupKFold(n_splits=5)
    
    results = {}
    best_model_name = None
    best_f1 = -1
    
    # 1. K-Fold Cross Validation
    for name, model in models.items():
        print(f"\nEvaluating {name}...")
        
        accs, precs, recs, f1s, aucs = [], [], [], [], []
        
        for train_idx, val_idx in gkf.split(X, y, groups):
            X_train, y_train = X.iloc[train_idx], y.iloc[train_idx]
            X_val, y_val = X.iloc[val_idx], y.iloc[val_idx]
            
            # Fill NaNs if any (Logistic Regression requires it)
            X_train = X_train.fillna(0)
            X_val = X_val.fillna(0)
            
            model.fit(X_train, y_train)
            y_pred = model.predict(X_val)
            y_prob = model.predict_proba(X_val)[:, 1] if hasattr(model, "predict_proba") else y_pred
            
            accs.append(accuracy_score(y_val, y_pred))
            precs.append(precision_score(y_val, y_pred, zero_division=0))
            recs.append(recall_score(y_val, y_pred, zero_division=0))
            f1s.append(f1_score(y_val, y_pred, zero_division=0))
            try:
                aucs.append(roc_auc_score(y_val, y_prob))
            except ValueError:
                aucs.append(0.5)
                
        metrics = {
            "Accuracy": np.mean(accs),
            "Precision": np.mean(precs),
            "Recall": np.mean(recs),
            "F1": np.mean(f1s),
            "ROC_AUC": np.mean(aucs)
        }
        results[name] = metrics
        
        print(f"Metrics -> F1: {metrics['F1']:.4f} | Prec: {metrics['Precision']:.4f} | Rec: {metrics['Recall']:.4f} | AUC: {metrics['ROC_AUC']:.4f}")
        
        if metrics["F1"] > best_f1:
            best_f1 = metrics["F1"]
            best_model_name = name
            
    print(f"\nWinner: {best_model_name} with F1-Score {best_f1:.4f}")
    
    # 2. Train Best Model on ALL Data and Save
    print(f"\nTraining best model ({best_model_name}) on full dataset...")
    best_model = models[best_model_name]
    X_full = X.fillna(0)
    best_model.fit(X_full, y)
    
    models_dir = project_root / "backend" / "data" / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    
    model_path = models_dir / "heading_model.joblib"
    joblib.dump({
        'model': best_model,
        'features': feature_cols,
        'model_name': best_model_name,
        'metrics': results[best_model_name]
    }, model_path)
    
    print(f"Saved best model to {model_path}")
    
    # 3. Generate Feature Importance for all Tree Models
    reports_dir = project_root / "backend" / "data" / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    
    feat_importances = {}
    for name, model in models.items():
        if hasattr(model, 'feature_importances_'):
            # Fit on full data just to get importance easily
            if name != best_model_name:
                model.fit(X_full, y)
            
            importances = model.feature_importances_
            # Normalize to percentages
            importances = 100.0 * (importances / importances.sum())
            feat_df = pd.DataFrame({'Feature': feature_cols, 'Importance': importances})
            feat_df = feat_df.sort_values(by='Importance', ascending=False)
            feat_importances[name] = feat_df.to_dict('records')
            
    with open(reports_dir / "metrics_report.json", "w") as f:
        json.dump({
            "metrics": results,
            "feature_importances": feat_importances
        }, f, indent=2)
        
    print(f"Saved evaluation reports to {reports_dir / 'metrics_report.json'}")

if __name__ == "__main__":
    train_and_evaluate()
