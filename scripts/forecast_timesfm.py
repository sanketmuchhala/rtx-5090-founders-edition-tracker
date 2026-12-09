#!/usr/bin/env python3
"""Forecast daily recorded public online FE-at-MSRP sightings using TimesFM 2.5 and a weekday baseline."""
import argparse
import csv
import datetime as dt
import json
import math
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from api.app import _v1_prob, _v3_prob, _wilson_ci

DATA = ROOT / "data"
HORIZON = 30
MODEL = "google/timesfm-2.5-200m-pytorch"


def rows(name):
    with (DATA / name).open(newline="") as stream:
        return list(csv.DictReader(stream))


def observed_series(through):
    daily = rows("rtx-5090-fe-daily-availability.csv")
    # Public online sightings. Exclude invitation enrollment and event-only sales.
    dates = {dt.date.fromisoformat(row["date"]) for row in daily if row["bestbuy_in_stock"] == "1"}
    dates.update(dt.date.fromisoformat(row["in_stock_at"][:10]) for row in rows("stock-windows.csv"))
    dates.update(dt.date.fromisoformat(row["date"]) for row in rows("rtx-5090-fe-restocks.csv")
                 if row["event_type"] in ("launch", "restock"))
    start = dt.date.fromisoformat(daily[0]["date"])
    return [(day, int(day in dates)) for i in range((through-start).days+1)
            for day in [start + dt.timedelta(days=i)]]


def predict_baseline(prior, horizon):
    # Every horizon uses only data available at the forecast origin.
    return [_v3_prob(prior[-1][0] + dt.timedelta(days=i+1), prior) for i in range(horizon)]


def infer(contexts):
    import numpy as np
    import timesfm
    import torch
    torch.set_num_threads(2)
    model = timesfm.TimesFM_2p5_200M_torch.from_pretrained(MODEL, torch_compile=False)
    model.compile(timesfm.ForecastConfig(max_context=512, max_horizon=64, per_core_batch_size=1,
                                         infer_is_positive=True))
    inputs = [np.asarray([flag for _, flag in series[-512:]], dtype=np.float32) for series in contexts]
    point, _ = model.forecast(horizon=HORIZON, inputs=inputs)
    if point.shape != (len(inputs), HORIZON) or not np.isfinite(point).all():
        raise ValueError("TimesFM returned an incomplete or nonfinite forecast")
    return np.clip(point, 0, 1).tolist()


def evaluate(series, origins, predictions):
    errors = {key: [] for key in predictions}
    actual = []
    for i, origin in enumerate(origins):
        outcomes = [flag for _, flag in series[origin:origin+HORIZON]]
        actual.extend(outcomes)
        for key, pred in predictions.items():
            errors[key].extend((p-y)**2 for p,y in zip(pred[i], outcomes, strict=True))
    return {"from": series[origins[0]][0].isoformat(), "through": series[-1][0].isoformat(),
            "folds": len(origins), "horizon_days": HORIZON, "days": len(actual), "event_days": sum(actual),
            "mean_squared_error": {key: round(sum(e)/len(e), 6) for key,e in errors.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backtest", action="store_true", help="evaluate without writing forecast files")
    parser.add_argument("--no-timesfm", action="store_true", help="diagnose the baseline without publishing")
    args = parser.parse_args()
    now = dt.datetime.now(dt.timezone.utc)
    through = now.astimezone(ZoneInfo("America/Denver")).date() - dt.timedelta(days=1)
    series = observed_series(through)
    origins = list(range(len(series)-540, len(series), HORIZON))
    if origins[0] < 90:
        raise ValueError("at least 630 daily labels required for evaluation")
    contexts = [series[:i] for i in origins] + [series]
    baseline = [predict_baseline(s, HORIZON) for s in contexts]
    models = {"weekday": baseline, "always_zero": [[0.0]*HORIZON for _ in contexts]}
    if not args.no_timesfm:
        models["timesfm"] = infer(contexts)
    scores = evaluate(series, origins, models)
    print(json.dumps(scores, indent=2))
    if args.backtest or args.no_timesfm:
        return
    generated = now.isoformat()
    out = []
    for i, (base, point) in enumerate(zip(baseline[-1], models["timesfm"][-1], strict=True)):
        day = through + dt.timedelta(days=i+1)
        sample = [v for d,v in series[-90:] if d.weekday() == day.weekday()]
        lo, hi = _wilson_ci(sum(sample), len(sample))
        out.append(dict(date=day.isoformat(), weekday=day.strftime("%A"), v3_daily_prob=round(base, 6),
                        ci_low_95=lo, ci_high_95=hi, timesfm_daily_prob=round(point, 6),
                        baseline_daily_prob=round(_v1_prob(day, series), 6), model="forecast-v3+timesfm-2.5-200m-pytorch",
                        timesfm_error="", generated_at=generated, trained_through=through.isoformat()))
    with (DATA / "timesfm-forecast.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(out[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(out)
    meta = {"model": MODEL, "generated_at": generated, "trained_through": through.isoformat(),
            "target": "A recorded US public online Founders Edition MSRP sighting during the day",
            "series_days": len(series), "event_days": sum(v for _,v in series), "evaluation": scores}
    (DATA / "forecast-run.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    main()
