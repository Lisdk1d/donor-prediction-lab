"""Build a standalone browser demo using the published RPDLomax coefficients."""
import csv
import json
from pathlib import Path
from statistics import mean, median, stdev

ROOT = Path(__file__).resolve().parent
CSV = ROOT / "data" / "transfusion.csv"


def probability(values, model):
    standardized = [(x - item["mean"]) / item["sd"] for x, item in zip(values, model["profiles"])]
    eta = model["intercept"] + sum(beta * z for beta, z in zip(model["coefficients"], standardized))
    tail = 1 - 1 / (2 * (1 - eta)) if eta <= 0 else 1 / (2 * (1 + eta))
    return 1 - tail ** model["lambda"]


def read_rows():
    with CSV.open(encoding="utf-8-sig", newline="") as source:
        records = csv.reader(source)
        next(records)
        return [(r, f, t, y) for r, f, _, t, y in (tuple(map(int, row)) for row in records)]


def project_model():
    model = json.loads((ROOT / "published_model.json").read_text(encoding="utf-8-sig"))
    rows = read_rows()
    model["profiles"] = [
        {"min": min(col), "max": max(col), "median": median(col), "mean": mean(col), "sd": stdev(col)}
        for col in zip(*(row[:-1] for row in rows))
    ]
    model["row_count"] = len(rows)
    model["positive_count"] = sum(row[-1] for row in rows)
    model["threshold"] = 0.5
    model["examples"] = [
        {"values": [2, 50, 98], "actual": 1},
        {"values": [11, 3, 23], "actual": 0},
    ]
    return model


def main():
    model = project_model()
    config = json.dumps(model, ensure_ascii=False, separators=(",", ":"))
    template = (ROOT / "app.template.html").read_text(encoding="utf-8-sig")
    (ROOT / "index.html").write_text(template.replace("__TRAINED_MODEL__", config), encoding="utf-8")
    print("Built index.html using the published RPDLomax model.")
    for record in model["examples"]:
        print(record["values"], f'{probability(record["values"], model):.6%}')


if __name__ == "__main__":
    main()
