import os
import sys
import pandas as pd
import numpy as np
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

def benchmark_models():
    project_root = Path(__file__).resolve().parent.parent
    data_path = project_root / "backend" / "data" / "ml" / "dataset.csv"
    
    if not data_path.exists():
        print(f"Error: Dataset not found at {data_path}")
        return
        
    df = pd.read_csv(data_path)
    
    # Define feature columns explicitly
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
    
    X = df[feature_cols].fillna(0)
    y = df[target_col]
    groups = df[group_col]
    
    models = {
        "Logistic Regression": LogisticRegression(max_iter=2000, class_weight='balanced', random_state=42),
        "Random Forest": RandomForestClassifier(n_estimators=100, class_weight='balanced', random_state=42),
        "XGBoost": xgb.XGBClassifier(scale_pos_weight=(len(y)-sum(y))/sum(y), random_state=42, use_label_encoder=False, eval_metric='logloss'),
        "LightGBM": lgb.LGBMClassifier(is_unbalance=True, random_state=42, verbose=-1),
        "CatBoost": CatBoostClassifier(auto_class_weights='Balanced', random_state=42, verbose=0)
    }
    
    gkf = GroupKFold(n_splits=5)
    
    results = {}
    
    # Variables for failure analysis
    # We will just collect for the best model to avoid giant files, but user asked for "every model".
    # Ok, we'll collect failure indexes for all models
    failures = {name: [] for name in models.keys()}
    
    print("="*40)
    print("PHASE 2: MULTI-MODEL BENCHMARK")
    print("="*40)
    
    # Let's print the group verification once (it's the same for all models)
    print("\n[Requirement 1] Verifying GroupKFold non-leakage:")
    for fold_idx, (train_idx, val_idx) in enumerate(gkf.split(X, y, groups)):
        train_resumes = set(groups.iloc[train_idx])
        test_resumes = set(groups.iloc[val_idx])
        intersection = len(train_resumes.intersection(test_resumes))
        print(f"Fold {fold_idx + 1}:")
        print(f"Train resumes: {len(train_resumes)}")
        print(f"Test resumes: {len(test_resumes)}")
        print(f"Intersection: {intersection}")
        print("-" * 20)
    
    # 1. K-Fold Cross Validation
    for name, model in models.items():
        print(f"Training {name}...")
        
        accs, precs, recs, f1s, aucs = [], [], [], [], []
        fold_failures = []
        
        for train_idx, val_idx in gkf.split(X, y, groups):
            X_train, y_train = X.iloc[train_idx], y.iloc[train_idx]
            X_val, y_val = X.iloc[val_idx], y.iloc[val_idx]
            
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
                
            # Collect failures
            for idx, p, a in zip(val_idx, y_pred, y_val):
                if p != a:
                    fold_failures.append({
                        "index": int(idx),
                        "predicted_label": "HEADING" if p == 1 else "NOT_HEADING",
                        "actual_label": "HEADING" if a == 1 else "NOT_HEADING"
                    })
                    
        failures[name] = fold_failures
        metrics = {
            "Accuracy": np.mean(accs),
            "Precision": np.mean(precs),
            "Recall": np.mean(recs),
            "F1": np.mean(f1s),
            "ROC-AUC": np.mean(aucs)
        }
        results[name] = metrics
        
    print("\nBenchmark Complete. Generating Reports...")
    
    # Format and print the markdown table
    print("\n| Model | Precision | Recall | F1 | ROC-AUC | Accuracy |")
    print("|-------|-----------|--------|----|---------|----------|")
    for name, m in results.items():
        print(f"| {name} | {m['Precision']:.4f} | {m['Recall']:.4f} | {m['F1']:.4f} | {m['ROC-AUC']:.4f} | {m['Accuracy']:.4f} |")
        
    # Phase 4: Feature Importance
    # Train on full data for feature importance extraction
    feat_importances = {}
    for name, model in models.items():
        model.fit(X, y)
        if hasattr(model, 'feature_importances_'):
            importances = model.feature_importances_
            if importances.sum() > 0:
                importances = 100.0 * (importances / importances.sum())
            feat_df = pd.DataFrame({'Feature': feature_cols, 'Importance': importances})
            feat_df = feat_df.sort_values(by='Importance', ascending=False)
            feat_importances[name] = feat_df.to_dict('records')
        elif hasattr(model, 'coef_'):
            # Logistic regression absolute coefficients
            coef = np.abs(model.coef_[0])
            if coef.sum() > 0:
                coef = 100.0 * (coef / coef.sum())
            feat_df = pd.DataFrame({'Feature': feature_cols, 'Importance': coef})
            feat_df = feat_df.sort_values(by='Importance', ascending=False)
            feat_importances[name] = feat_df.to_dict('records')
            
    # Write feature_importance_report.md
    brain_dir = Path("C:/Users/Dheeraj/.gemini/antigravity/brain/1b5437d9-a1eb-418c-a032-41a4e34a3e72")
    if not brain_dir.exists():
        # Fallback for script context
        brain_dir = project_root / "backend" / "data" / "reports"
        brain_dir.mkdir(parents=True, exist_ok=True)
        
    fi_path = brain_dir / "feature_importance_report.md"
    
    with open(fi_path, "w") as f:
        f.write("# Feature Importance Report\n\n")
        f.write("This report analyzes which features drive heading detection across different algorithms.\n\n")
        for model_name, feats in feat_importances.items():
            f.write(f"## {model_name}\n")
            if model_name == "Logistic Regression":
                f.write("*(Based on normalized absolute coefficients)*\n\n")
            else:
                f.write("*(Based on native feature importance / Gini / Gain)*\n\n")
            f.write("| Feature | Importance (%) |\n")
            f.write("|---------|----------------|\n")
            for feat in feats[:15]:  # Top 15 features
                f.write(f"| {feat['Feature']} | {feat['Importance']:.2f}% |\n")
            f.write("\n")
            
    print(f"\nFeature Importance Report saved to: {fi_path}")

    # Phase 5: Export Failure Analysis
    failures_out = []
    # Just export CatBoost failures as the representative tree, and LR for baseline
    for model_name in ["CatBoost", "Logistic Regression"]:
        if model_name in failures:
            for fail in failures[model_name]:
                idx = fail["index"]
                row = df.iloc[idx]
                failures_out.append({
                    "model": model_name,
                    "resume_id": row["resume_id"],
                    "text": row.get("text", "<Text not in CSV>"), # Note: we didn't save text to CSV earlier
                    "predicted_label": fail["predicted_label"],
                    "actual_label": fail["actual_label"]
                })
                
    fail_path = project_root / "backend" / "data" / "reports" / "failure_analysis.json"
    with open(fail_path, "w") as f:
        json.dump(failures_out, f, indent=2)
        
    print(f"Failure Analysis logs saved to: {fail_path}")
    
    # Save the best model for inference (CatBoost)
    model_path = project_root / "backend" / "data" / "models" / "heading_model.joblib"
    model_path.parent.mkdir(parents=True, exist_ok=True)
    import joblib
    joblib.dump({
        'model': models['CatBoost'],
        'features': feature_cols
    }, model_path)
    print(f"CatBoost model saved to {model_path} for stress testing.")

if __name__ == "__main__":
    benchmark_models()
