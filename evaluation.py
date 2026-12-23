"""主线离线评估入口。

用法：
  python evaluation.py calibration predictions.csv
  python evaluation.py strategies [user_scores_min.csv]
"""
from pathlib import Path
import json
import sys
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss

ROOT = Path(__file__).resolve().parent


def ece(y, p, bins=10):
    edges = np.linspace(0, 1, bins + 1)
    return float(sum(
        ((p >= lo) & (p < (hi if hi < 1 else hi + 1e-12))).mean()
        * abs(y[(p >= lo) & (p < (hi if hi < 1 else hi + 1e-12))].mean()
             - p[(p >= lo) & (p < (hi if hi < 1 else hi + 1e-12))].mean())
        for lo, hi in zip(edges[:-1], edges[1:])
        if ((p >= lo) & (p < (hi if hi < 1 else hi + 1e-12))).any()
    ))


def probability_metrics(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, int)
    return {
        "n": int(len(y)),
        "event_rate": float(y.mean()),
        "brier": float(brier_score_loss(y, p)),
        "logloss": float(log_loss(y, p, labels=[0, 1])),
        "ece10": ece(y, p),
    }


def topk(y, p, frac=.10):
    k = max(1, int(len(y) * frac))
    idx = np.argsort(-p, kind="stable")[:k]
    return {
        "k": k,
        "hits": int(y[idx].sum()),
        "recall_at_10": float(y[idx].sum() / max(1, y.sum())),
        "lift_at_10": float(y[idx].mean() / max(y.mean(), 1e-12)),
    }


def calibration(path):
    df = pd.read_csv(path, parse_dates=["date"]).sort_values("date")
    required = {"date", "y", "prob"} - set(df.columns)
    if required:
        raise ValueError(f"missing columns: {sorted(required)}")
    dates = sorted(df.date.dt.date.unique())
    if len(dates) < 3:
        raise ValueError("need at least 3 distinct dates")
    a, b = max(1, len(dates) // 2), max(2, int(len(dates) * .75))
    cal = df[df.date.dt.date.isin(dates[a:b])]
    test = df[df.date.dt.date.isin(dates[b:])]
    ycal, ytest = cal.y.to_numpy(int), test.y.to_numpy(int)
    pcal, ptest = cal.prob.to_numpy(float), test.prob.to_numpy(float)
    platt = LogisticRegression(max_iter=1000).fit(pcal.reshape(-1, 1), ycal)
    isotonic = IsotonicRegression(out_of_bounds="clip").fit(pcal, ycal)
    results = {
        "raw": {**probability_metrics(ytest, ptest), **topk(ytest, ptest)},
        "platt": {**probability_metrics(ytest, platt.predict_proba(ptest.reshape(-1, 1))[:, 1]),
                  **topk(ytest, platt.predict_proba(ptest.reshape(-1, 1))[:, 1])},
        "isotonic": {**probability_metrics(ytest, isotonic.predict(ptest)),
                     **topk(ytest, isotonic.predict(ptest))},
    }
    out = ROOT / "out" / "evaluation"
    out.mkdir(parents=True, exist_ok=True)
    (out / "calibration.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    return results


def strategies(path):
    df = pd.read_csv(path, parse_dates=["date"])
    df["risk_value"] = df.prob * df.value
    df["risk_cost"] = df.prob / df.cost
    df["value_cost"] = df.prob * df.value / df.cost
    rows = []
    for name, col in [("risk", "prob"), ("risk_value", "risk_value"),
                      ("risk_cost", "risk_cost"), ("risk_value_cost", "value_cost"),
                      ("random", None)]:
        hits = total = events = 0
        for _, group in df.groupby("date"):
            k = max(1, len(group) // 10)
            selected = (group.sample(frac=1, random_state=42) if col is None
                        else group.sort_values(col, ascending=False, kind="stable")).head(k)
            hits += int(selected.y.sum())
            total += len(selected)
            events += int(group.y.sum())
        rows.append({"strategy": name, "k": total, "hits": hits, "events": events,
                     "recall": hits / max(events, 1), "precision": hits / max(total, 1)})
    out = ROOT / "out" / "evaluation"
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(out / "strategies.csv", index=False)
    return rows


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in {"calibration", "strategies"}:
        raise SystemExit("usage: python evaluation.py calibration predictions.csv | strategies [user_scores_min.csv]")
    if sys.argv[1] == "calibration":
        calibration(Path(sys.argv[2]))
    else:
        strategies(Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "out/phase57_cloud/user_scores_min.csv")
