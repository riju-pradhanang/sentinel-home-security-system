import os
import json
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score

# Load your system results (auto-logged during detection)
# Assume you saved system predictions in logs/predictions.json
# Example format:
# [
#   {"video": "stranger_detected.mp4", "stranger": True, "package_stolen": False},
#   {"video": "package_stolen.mp4", "stranger": False, "package_stolen": True}
# ]

ground_truths = {
    "normal_scenario.mp4": {"stranger": False, "package_stolen": False},
    "stranger_detected.mp4": {"stranger": True, "package_stolen": False},
    "package_stolen.mp4": {"stranger": False, "package_stolen": True}
}

# Load predictions from your system
with open("../logs/predictions.json", "r") as f:
    predictions = json.load(f)

# Convert to lists for metric calculation
y_true_stranger = []
y_pred_stranger = []
y_true_package = []
y_pred_package = []

for p in predictions:
    vid = p["video"]
    y_true_stranger.append(ground_truths[vid]["stranger"])
    y_pred_stranger.append(p["stranger"])
    y_true_package.append(ground_truths[vid]["package_stolen"])
    y_pred_package.append(p["package_stolen"])

# Calculate metrics
def print_metrics(name, y_true, y_pred):
    print(f"\n🔹 {name} Detection Metrics:")
    print(f"Accuracy:  {accuracy_score(y_true, y_pred):.2f}")
    print(f"Precision: {precision_score(y_true, y_pred):.2f}")
    print(f"Recall:    {recall_score(y_true, y_pred):.2f}")
    print(f"F1-score:  {f1_score(y_true, y_pred):.2f}")

print_metrics("Stranger", y_true_stranger, y_pred_stranger)
print_metrics("Package Theft", y_true_package, y_pred_package)
