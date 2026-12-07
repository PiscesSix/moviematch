"""Phan tich du lieu MovieLens: results/eda.json + figures/*.pdf (tieng Viet)."""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_recommendations as br  # noqa: E402

FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.alpha": .25,
    "figure.dpi": 120,
})
C = "#5b4bdb"


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIG / f"{name}.pdf")
    plt.close(fig)


def main():
    movies, ratings = br.load_data(with_timestamp=True)
    out = {}

    # 1. phan phoi diem
    dist = ratings["rating"].value_counts().sort_index()
    out["rating_distribution"] = {str(k): int(v) for k, v in dist.items()}
    out["rating_mean"] = float(ratings["rating"].mean())
    out["rating_median"] = float(ratings["rating"].median())
    fig, ax = plt.subplots(figsize=(6, 3.6))
    ax.bar(dist.index.astype(str), dist.values, color=C)
    ax.set_xlabel("Điểm đánh giá"); ax.set_ylabel("Số lượt đánh giá")
    save(fig, "eda_rating_dist")

    # 2. so rating moi phim
    per_movie = ratings.groupby("movieId").size().sort_values(ascending=False)
    out["movies_rated"] = int(len(per_movie))
    out["movie_count_quantiles"] = {str(q): float(per_movie.quantile(q)) for q in (.25, .5, .75, .9, .99)}
    out["movies_ge_min"] = int((per_movie >= br.MIN_RATINGS_PER_MOVIE).sum())
    out["movies_lt_min"] = int((per_movie < br.MIN_RATINGS_PER_MOVIE).sum())
    out["ratings_share_of_kept_movies"] = float(per_movie[per_movie >= br.MIN_RATINGS_PER_MOVIE].sum() / per_movie.sum())
    out["max_ratings_one_movie"] = int(per_movie.iloc[0])
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    axes[0].plot(np.arange(1, len(per_movie) + 1), per_movie.values, color=C)
    axes[0].set_yscale("log"); axes[0].set_xlabel("Hạng của phim (theo số đánh giá)")
    axes[0].set_ylabel("Số đánh giá (log)")
    axes[0].axhline(br.MIN_RATINGS_PER_MOVIE, color="#d1453b", ls="--",
                    label=f"ngưỡng = {br.MIN_RATINGS_PER_MOVIE}")
    axes[0].legend()
    axes[1].hist(per_movie.values, bins=np.logspace(0, np.log10(per_movie.max() + 1), 40), color=C)
    axes[1].set_xscale("log"); axes[1].set_xlabel("Số đánh giá mỗi phim (log)")
    axes[1].set_ylabel("Số phim")
    axes[1].axvline(br.MIN_RATINGS_PER_MOVIE, color="#d1453b", ls="--")
    save(fig, "eda_movie_longtail")

    # 3. so rating moi user
    per_user = ratings.groupby("userId").size()
    out["users"] = int(len(per_user))
    out["user_count_quantiles"] = {str(q): float(per_user.quantile(q)) for q in (0, .25, .5, .75, .9, 1)}
    out["users_ge_20"] = int((per_user >= 20).sum())
    fig, ax = plt.subplots(figsize=(6, 3.6))
    ax.hist(per_user.values, bins=np.logspace(np.log10(per_user.min()), np.log10(per_user.max() + 1), 35), color=C)
    ax.set_xscale("log"); ax.set_xlabel("Số đánh giá mỗi người dùng (log)"); ax.set_ylabel("Số người dùng")
    save(fig, "eda_user_activity")

    # 4. the loai
    exploded = movies.assign(genre=movies["genres"].str.split("|")).explode("genre")
    gc = exploded[exploded["genre"] != "(no genres listed)"]["genre"].value_counts()
    out["genre_counts_top15"] = {k: int(v) for k, v in gc.head(15).items()}
    out["movies_no_genre"] = int((movies["genres"] == "(no genres listed)").sum())
    top = gc.head(15)[::-1]
    fig, ax = plt.subplots(figsize=(6, 4.6))
    ax.barh(top.index, top.values, color=C); ax.set_xlabel("Số phim")
    save(fig, "eda_genres")

    # 5. do thua + thoi gian
    n_u, n_m = ratings["userId"].nunique(), ratings["movieId"].nunique()
    out["density_full"] = float(len(ratings) / (n_u * n_m))
    out["ratings"] = int(len(ratings))
    out["time_span"] = [pd.to_datetime(ratings["timestamp"].min(), unit="s").strftime("%Y-%m-%d"),
                        pd.to_datetime(ratings["timestamp"].max(), unit="s").strftime("%Y-%m-%d")]

    # 6. phan phoi common_raters va similarity cua bang ket qua
    sim_path = br.SIMILARITIES_OUTPUT
    if sim_path.exists():
        sim = pd.read_csv(sim_path)
        out["similarity_rows"] = int(len(sim))
        out["common_raters_quantiles"] = {str(q): float(sim["common_raters"].quantile(q)) for q in (0, .25, .5, .75, .9, 1)}
        out["similarity_quantiles"] = {str(q): float(sim["similarity"].quantile(q)) for q in (0, .25, .5, .75, .9, 1)}
        out["share_common_lt_10"] = float((sim["common_raters"] < br.SIGNIFICANCE_THRESHOLD).mean())
        fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
        axes[0].hist(sim["common_raters"], bins=np.logspace(0, np.log10(sim["common_raters"].max() + 1), 40), color=C)
        axes[0].set_xscale("log"); axes[0].set_xlabel("Số người đánh giá chung (log)"); axes[0].set_ylabel("Số cặp phim")
        axes[0].axvline(br.SIGNIFICANCE_THRESHOLD, color="#d1453b", ls="--", label=f"N = {br.SIGNIFICANCE_THRESHOLD}")
        axes[0].legend()
        axes[1].hist(sim["similarity"], bins=40, color=C)
        axes[1].set_xlabel("Độ tương đồng sau significance weighting"); axes[1].set_ylabel("Số cặp phim")
        save(fig, "eda_similarity")

    (ROOT / "results" / "eda.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print("EDA ok:", len(out), "muc")


if __name__ == "__main__":
    main()
