"""Create an interpretable recruitment shortlist from fictional data."""
from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import argparse

from feed_ingestion import FeedError, read_candidate_feed

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
REPORT_DIR = ROOT / "reports"
MIN_MINUTES = 600
SEED = 2025

# Fictional, generic profile for a two-way central midfielder.
WEIGHTS = {
    "progressive_passes_p90": 0.25,
    "key_passes_p90": 0.15,
    "successful_dribbles_p90": 0.10,
    "tackles_p90": 0.18,
    "interceptions_p90": 0.14,
    "ball_recoveries_p90": 0.18,
}
COUNT_METRICS = [name.removesuffix("_p90") for name in WEIGHTS]


def validate_candidate_data(df: pd.DataFrame) -> None:
    """Check required columns and basic domain constraints before scoring."""
    required = {"player", "minutes", *COUNT_METRICS}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(sorted(missing))}")
    if df["player"].isna().any() or df["player"].duplicated().any():
        raise ValueError("Player labels must be present and unique")
    numeric = df[["minutes", *COUNT_METRICS]].apply(pd.to_numeric, errors="coerce")
    if numeric.isna().any().any() or not np.isfinite(numeric.to_numpy()).all():
        raise ValueError("Minutes and event counts must be finite numeric values")
    if (numeric < 0).any().any():
        raise ValueError("Minutes and event counts cannot be negative")


def add_per90_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy with count metrics expressed per 90 minutes."""
    validate_candidate_data(df)
    result = df.copy()
    for column in ["minutes", *COUNT_METRICS]:
        result[column] = pd.to_numeric(result[column], errors="raise")
    denominator = result["minutes"].replace(0, np.nan)
    for count_metric in COUNT_METRICS:
        result[f"{count_metric}_p90"] = result[count_metric] / denominator * 90
    return result


def make_synthetic_data(n: int = 80, seed: int = SEED) -> pd.DataFrame:
    """Generate reproducible fictional season aggregates; no real players/data."""
    rng = np.random.default_rng(seed)
    minutes = rng.integers(180, 3001, size=n)
    latent = rng.normal(0, 1, size=n)
    rates = {
        "progressive_passes": np.clip(rng.normal(5.2 + 0.8*latent, 1.8, n), 0.2, None),
        "key_passes": np.clip(rng.normal(0.75 + 0.18*latent, 0.35, n), 0.02, None),
        "successful_dribbles": np.clip(rng.normal(0.9 + 0.15*latent, 0.45, n), 0.02, None),
        "tackles": np.clip(rng.normal(2.1 - 0.12*latent, 0.7, n), 0.05, None),
        "interceptions": np.clip(rng.normal(1.15 - 0.08*latent, 0.42, n), 0.02, None),
        "ball_recoveries": np.clip(rng.normal(5.0 - 0.10*latent, 1.5, n), 0.1, None),
    }
    df = pd.DataFrame({"player": [f"Fictional Player {i:03d}" for i in range(1, n+1)], "minutes": minutes})
    for metric, rate in rates.items():
        # Counts are integer-like season aggregates; derive per-90 rates downstream.
        df[metric] = rng.poisson(rate * minutes / 90)
    return df


def score_candidates(df: pd.DataFrame) -> pd.DataFrame:
    eligible = add_per90_metrics(df)
    eligible = eligible.loc[eligible["minutes"] >= MIN_MINUTES].copy()
    if eligible.empty:
        raise ValueError(f"No candidates meet the {MIN_MINUTES}-minute threshold")
    features = list(WEIGHTS)
    z = (eligible[features] - eligible[features].mean()) / eligible[features].std(ddof=0).replace(0, 1)
    z = z.clip(-2.5, 2.5)
    eligible["score"] = sum(z[col] * weight for col, weight in WEIGHTS.items())
    eligible["rank"] = eligible["score"].rank(method="first", ascending=False).astype(int)
    return eligible.sort_values("rank").reset_index(drop=True)


def plot_shortlist(ranked: pd.DataFrame, output: Path, top_n: int = 10) -> None:
    top = ranked.head(top_n).sort_values("score")
    fig, ax = plt.subplots(figsize=(9, 5.5))
    ax.barh(top["player"], top["score"], color="#2b6f77")
    ax.set(title="Two-way midfield profile | synthetic demo", xlabel="Weighted standardized score", ylabel="")
    ax.axvline(0, color="#555555", linewidth=0.8)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.grid(axis="x", alpha=0.2)
    fig.text(0.01, 0.01, "All names and statistics are synthetic. Score is illustrative, not a validated valuation.", fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=160, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Rank a local candidate feed or run the synthetic demo.")
    parser.add_argument("--input", type=Path, help="Local CSV, JSON, or XML candidate feed; omit for synthetic demo")
    parser.add_argument("--batch-size", type=int, default=500, help="Number of parsed feed records per processing batch")
    args = parser.parse_args()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    if args.input:
        source = read_candidate_feed(args.input, batch_size=args.batch_size)
    else:
        source = make_synthetic_data()
    validate_candidate_data(source)
    ranked = score_candidates(source)
    source.to_csv(DATA_DIR / "candidate_input.csv", index=False)
    ranked.to_csv(DATA_DIR / "shortlist.csv", index=False)
    plot_shortlist(ranked, REPORT_DIR / "shortlist.png")
    print(f"Input records: {len(source)}")
    print(f"Eligible candidates: {len(ranked)}")
    print(ranked[["rank", "player", "minutes", "score"]].head(10).to_string(index=False))


if __name__ == "__main__":
    try:
        main()
    except (FeedError, ValueError) as exc:
        raise SystemExit(f"Input error: {exc}") from exc
