"""Synthetic mechanics demonstration; labels have no clinical validation."""

import csv, random

r = random.Random(42)
with open("ml/synthetic-training.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(
        [
            "patient_group",
            "value",
            "previous_value",
            "reference_low",
            "reference_high",
            "label",
        ]
    )
    for p in range(120):
        for j in range(5):
            previous = r.uniform(3.5, 5)
            value = previous + r.gauss(0, 1.1)
            label = int(abs(value - previous) > 1.3 or value < 2.8 or value > 6.2)
            if r.random() < 0.05:
                label = 1 - label
            w.writerow([f"synthetic-{p}", value, previous, 3.5, 5, label])
