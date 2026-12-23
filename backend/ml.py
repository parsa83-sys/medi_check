"""Portable logistic inference from JSON, never executable model deserialization."""

import os, json, math
from pathlib import Path
from statistics import median


def features(value, previous, low, high):
    width = high - low
    if width <= 0:
        raise ValueError("Invalid interval")
    return [
        (value - low) / width,
        (value - previous) / width,
        abs(value - previous) / width,
    ]


def infer(result, history):
    snapshot = json.loads(result.rule_snapshot)
    if "low" not in snapshot or not history:
        return {
            "available": False,
            "reason": "A reference interval and previous comparable result are required.",
        }
    path = Path(os.getenv("ML_MODEL_PATH", "ml/demo-model.json"))
    if not path.exists():
        return {"available": False, "reason": "Train or configure an advisory model."}
    try:
        model = json.loads(path.read_text())
        x = features(
            float(result.value),
            float(history[-1].value),
            snapshot["low"],
            snapshot["high"],
        )
        if model["schema"] != 1 or len(model["coefficients"]) != 3:
            raise ValueError()
        z = model["intercept"] + sum(
            c * ((v - m) / s)
            for v, c, m, s in zip(
                x, model["coefficients"], model["mean"], model["scale"], strict=True
            )
        )
        score = 1 / (1 + math.exp(-max(-40, min(40, z))))
        return {
            "available": True,
            "score": round(score, 4),
            "review_suggested": score >= model["threshold"],
            "model": model["name"],
            "training_data": model["training_data"],
            "advisory_only": True,
            "previous_value": float(history[-1].value),
            "delta": round(float(result.value) - float(history[-1].value), 3),
        }
    except (ValueError, KeyError, TypeError, ZeroDivisionError):
        return {
            "available": False,
            "reason": "Model file is invalid. Configure a compatible trained model.",
        }
