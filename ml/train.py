"""Train an advisory classifier with patient-disjoint held-out evaluation."""

import argparse, csv, json
from pathlib import Path
import numpy as np
from sklearn.model_selection import GroupShuffleSplit
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_score, recall_score, f1_score, roc_auc_score

p = argparse.ArgumentParser()
p.add_argument("--csv", required=True)
p.add_argument("--output", default="ml/model.json")
p.add_argument("--data-description", required=True)
args = p.parse_args()
rows = list(csv.DictReader(open(args.csv, encoding="utf-8")))
if len(rows) < 40:
    raise SystemExit("At least 40 labeled rows are required.")
X = []
y = []
groups = []
for r in rows:
    v, prev, lo, hi = map(
        float,
        (r["value"], r["previous_value"], r["reference_low"], r["reference_high"]),
    )
    if hi <= lo or not all(np.isfinite([v, prev, lo, hi])):
        raise SystemExit("Invalid numeric row.")
    X.append([(v - lo) / (hi - lo), (v - prev) / (hi - lo), abs(v - prev) / (hi - lo)])
    y.append(int(r["label"]))
    groups.append(r["patient_group"])
if set(y) != {0, 1}:
    raise SystemExit("Labels must include both 0 and 1.")
X = np.asarray(X)
y = np.asarray(y)
train, test = next(
    GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=42).split(X, y, groups)
)
if len(set(y[train])) < 2 or len(set(y[test])) < 2:
    raise SystemExit(
        "Both splits need both classes. Add more diverse labeled patient groups."
    )
scaler = StandardScaler().fit(X[train])
model = LogisticRegression(class_weight="balanced", random_state=42, max_iter=1000).fit(
    scaler.transform(X[train]), y[train]
)
scores = model.predict_proba(scaler.transform(X[test]))[:, 1]
pred = (scores >= 0.5).astype(int)
metrics = dict(
    precision=precision_score(y[test], pred, zero_division=0),
    recall=recall_score(y[test], pred, zero_division=0),
    f1=f1_score(y[test], pred, zero_division=0),
    roc_auc=roc_auc_score(y[test], scores),
    train_rows=len(train),
    test_rows=len(test),
    split="Patient-disjoint, seed 42, 25% held out",
)
out = dict(
    schema=1,
    name="MediCheck trend review logistic v1",
    training_data=args.data_description,
    threshold=0.5,
    coefficients=model.coef_[0].tolist(),
    intercept=float(model.intercept_[0]),
    mean=scaler.mean_.tolist(),
    scale=scaler.scale_.tolist(),
    metrics=metrics,
)
Path(args.output).write_text(json.dumps(out, indent=2))
print(json.dumps(metrics, indent=2))
