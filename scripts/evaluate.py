"""Danh gia offline top-N (chia theo thoi gian) + ablation + kiem tra dinh tinh.

Khong dung vao runtime web. Ket qua: results/eval_main.csv, eval_ablation.csv,
qualitative.csv, qualitative_summary.csv, eval_config.json va hinh trong figures/.
"""
import json
import re
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_recommendations as br  # noqa: E402

RESULTS = ROOT / "results"
FIG = ROOT / "figures"
SEED = 42
KS = (5, 10, 20)
MIN_USER_RATINGS = 20
TEST_FRACTION = 0.2
REL_THRESHOLD = 4.0
TOPN = 20


# ----------------------------------------------------------------- chia du lieu
def temporal_split(ratings: pd.DataFrame):
    ratings = ratings.sort_values(["userId", "timestamp", "movieId"], kind="stable")
    sizes = ratings.groupby("userId")["movieId"].transform("size")
    pos = ratings.groupby("userId").cumcount()
    n_test = np.floor(sizes * TEST_FRACTION).astype(int)
    n_test = n_test.where(sizes >= MIN_USER_RATINGS, 0)
    is_test = pos >= (sizes - n_test)
    return ratings[~is_test].copy(), ratings[is_test].copy()


# ----------------------------------------------------------------- mo hinh
class Catalog:
    """Danh muc phim (>= nguong rating trong TRAIN), user va ma tran train."""

    def __init__(self, train: pd.DataFrame, test: pd.DataFrame, params: br.Params):
        counts = train.groupby("movieId").size()
        self.movie_ids = np.sort(counts[counts >= params.min_ratings_per_movie].index.to_numpy())
        self.mid2idx = {int(m): i for i, m in enumerate(self.movie_ids)}
        self.n_items = len(self.movie_ids)
        self.pop = np.zeros(self.n_items)
        for m, c in counts.items():
            if int(m) in self.mid2idx:
                self.pop[self.mid2idx[int(m)]] = c
        self.users = np.sort(train["userId"].unique())
        self.uid2idx = {int(u): i for i, u in enumerate(self.users)}
        self.n_users = len(self.users)
        self.user_mean = train.groupby("userId")["rating"].mean()

        tr = train[train["movieId"].isin(self.mid2idx)]
        r = tr["userId"].map(self.uid2idx).to_numpy()
        c = tr["movieId"].map(self.mid2idx).to_numpy()
        self.seen = csr_matrix((np.ones(len(tr), dtype=bool), (r, c)), shape=(self.n_users, self.n_items))
        liked = tr[tr["rating"] >= REL_THRESHOLD]
        w = (liked["rating"] - liked["userId"].map(self.user_mean)).to_numpy(dtype=np.float32)
        self.liked_w = csr_matrix(
            (w, (liked["userId"].map(self.uid2idx).to_numpy(), liked["movieId"].map(self.mid2idx).to_numpy())),
            shape=(self.n_users, self.n_items))

        te = test[(test["rating"] >= REL_THRESHOLD) & test["movieId"].isin(self.mid2idx)
                  & test["userId"].isin(self.uid2idx)]
        self.relevant: dict[int, set[int]] = {}
        for u, m in zip(te["userId"], te["movieId"]):
            self.relevant.setdefault(self.uid2idx[int(u)], set()).add(self.mid2idx[int(m)])
        self.eval_users = sorted(self.relevant)


def similarity_matrix(train, cat: Catalog, params: br.Params) -> csr_matrix:
    matrix, observed, ids = br.prepare_sparse_matrix(train, params)
    assert np.array_equal(ids, cat.movie_ids)
    table = br.build_similarity_table(matrix, observed, ids, params)
    i = table["movie_id"].map(cat.mid2idx).to_numpy()
    j = table["similar_movie_id"].map(cat.mid2idx).to_numpy()
    return csr_matrix((table["similarity"].to_numpy(dtype=np.float32), (i, j)),
                      shape=(cat.n_items, cat.n_items)), table


def rank_knn(cat: Catalog, S: csr_matrix) -> np.ndarray:
    """Diem(u, j) = sum_{i thich boi u} sim(i, j) * (r_ui - mean_u); chi giu diem > 0."""
    scores = (cat.liked_w @ S).toarray()
    scores[cat.seen.toarray()] = -np.inf
    scores[scores <= 0] = -np.inf
    return top_items(scores)


def rank_popularity(cat: Catalog) -> np.ndarray:
    scores = np.tile(cat.pop, (cat.n_users, 1)).astype(float)
    scores[cat.seen.toarray()] = -np.inf
    return top_items(scores)


def rank_random(cat: Catalog, rng) -> np.ndarray:
    scores = rng.random((cat.n_users, cat.n_items))
    scores[cat.seen.toarray()] = -np.inf
    return top_items(scores)


def top_items(scores: np.ndarray, n: int = TOPN) -> np.ndarray:
    """Tra ve (n_users, n) chi so phim, -1 neu khong du ung vien co diem."""
    order = np.argsort(-scores, axis=1, kind="stable")[:, :n]
    top = np.take_along_axis(scores, order, axis=1)
    return np.where(np.isfinite(top), order, -1)


# ----------------------------------------------------------------- metric
def metrics_at_k(cat: Catalog, recs: np.ndarray, k: int) -> dict:
    p, r, h, nd, ap = [], [], [], [], []
    discounts = 1.0 / np.log2(np.arange(2, k + 2))
    shown = set()
    pops, surpr = [], []
    for u in cat.eval_users:
        rel = cat.relevant[u]
        row = [int(x) for x in recs[u, :k] if x >= 0]
        hits = np.array([x in rel for x in row] + [False] * (k - len(row)), dtype=float)
        nh = hits.sum()
        p.append(nh / k)
        r.append(nh / len(rel))
        h.append(float(nh > 0))
        ideal = min(len(rel), k)
        nd.append(float((hits * discounts).sum() / discounts[:ideal].sum()))
        cum = np.cumsum(hits)
        ap.append(float((hits * cum / np.arange(1, k + 1)).sum() / ideal))
        shown.update(row)
        for x in row:
            pops.append(cat.pop[x])
            surpr.append(-np.log2(cat.pop[x] / cat.n_users))
    return {
        "precision": np.mean(p), "recall": np.mean(r), "hit_rate": np.mean(h),
        "ndcg": np.mean(nd), "map": np.mean(ap),
        "coverage": len(shown) / cat.n_items,
        "avg_popularity": float(np.mean(pops)) if pops else 0.0,
        "novelty": float(np.mean(surpr)) if surpr else 0.0,
    }


def run_method(name, cat, recs, rows, extra=None):
    for k in KS:
        rows.append({"method": name, "k": k, **metrics_at_k(cat, recs, k), **(extra or {})})


# ----------------------------------------------------------------- chinh
def main():
    t0 = time.perf_counter()
    RESULTS.mkdir(exist_ok=True)
    FIG.mkdir(exist_ok=True)
    movies, ratings = br.load_data(with_timestamp=True)
    train, test = temporal_split(ratings)
    P = br.DEFAULT
    cat = Catalog(train, test, P)
    rng = np.random.default_rng(SEED)

    config = {
        "seed": SEED, "ks": list(KS), "min_user_ratings": MIN_USER_RATINGS,
        "test_fraction": TEST_FRACTION, "relevance_threshold": REL_THRESHOLD,
        "train_ratings": int(len(train)), "test_ratings": int(len(test)),
        "catalog_items": int(cat.n_items), "users": int(cat.n_users),
        "eval_users": len(cat.eval_users),
        "relevant_items_total": int(sum(len(v) for v in cat.relevant.values())),
        "scoring": "sum_{i in liked(u)} sim(i,j)*(r_ui - mean_u), chi giu diem > 0, loai phim da xem",
        "defaults": {"MIN_RATINGS_PER_MOVIE": P.min_ratings_per_movie, "MIN_COMMON_RATERS": P.min_common_raters,
                     "SIGNIFICANCE_THRESHOLD": P.significance_threshold, "CANDIDATE_K": P.candidate_k,
                     "FINAL_K": P.final_k},
    }

    # --- bang chinh
    rows = []
    run_method("Random", cat, rank_random(cat, rng), rows)
    run_method("Popularity", cat, rank_popularity(cat), rows)
    for name, params in [
        ("Item-kNN cosine thô", P.with_(center=False, significance=False)),
        ("Adjusted cosine (không SW)", P.with_(significance=False)),
        ("Adjusted cosine + SW (PDF)", P),
    ]:
        S, _ = similarity_matrix(train, cat, params)
        run_method(name, cat, rank_knn(cat, S), rows)
    main_df = pd.DataFrame(rows)
    main_df.to_csv(RESULTS / "eval_main.csv", index=False, float_format="%.6f")

    # --- ablation (K=10 do trong metrics_at_k, luu du K)
    abl = []
    variants = [("SIGNIFICANCE_THRESHOLD", v, P.with_(significance_threshold=v)) for v in (1, 5, 10, 20, 50)]
    variants += [("MIN_COMMON_RATERS", v, P.with_(min_common_raters=v)) for v in (1, 3, 5)]
    variants += [("CANDIDATE_K", v, P.with_(candidate_k=v)) for v in (20, 60, 100)]
    for param, value, params in variants:
        S, table = similarity_matrix(train, cat, params)
        recs = rank_knn(cat, S)
        for k in KS:
            abl.append({"param": param, "value": value, "default": value == getattr(P, param.lower().replace("significance_threshold", "significance_threshold")),
                        "k": k, "sim_rows": len(table), **metrics_at_k(cat, recs, k)})
    abl_df = pd.DataFrame(abl)
    abl_df.to_csv(RESULTS / "eval_ablation.csv", index=False, float_format="%.6f")

    # --- hinh
    k10 = main_df[main_df["k"] == 10].set_index("method")
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.6))
    for ax, (m, lab) in zip(axes, [("ndcg", "NDCG@10"), ("recall", "Recall@10"), ("coverage", "Độ phủ danh mục@10")]):
        vals = k10[m]
        ax.barh(range(len(vals)), vals.values, color=["#b8bed0", "#b8bed0", "#9d8df1", "#7d6be8", "#5b4bdb"])
        ax.set_yticks(range(len(vals)))
        ax.set_yticklabels(vals.index if ax is axes[0] else [""] * len(vals))
        ax.set_xlabel(lab); ax.invert_yaxis(); ax.grid(axis="x", alpha=.25)
    fig.tight_layout(); fig.savefig(FIG / "eval_main_bars.pdf"); plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4))
    for ax, param in zip(axes, ["SIGNIFICANCE_THRESHOLD", "MIN_COMMON_RATERS", "CANDIDATE_K"]):
        d = abl_df[(abl_df["param"] == param) & (abl_df["k"] == 10)]
        ax.plot(d["value"].astype(str), d["ndcg"], "o-", color="#5b4bdb", label="NDCG@10")
        ax.plot(d["value"].astype(str), d["recall"], "s--", color="#f4a261", label="Recall@10")
        ax.set_xlabel(param); ax.grid(alpha=.25)
    axes[0].legend(); axes[0].set_ylabel("Giá trị chỉ số")
    fig.tight_layout(); fig.savefig(FIG / "eval_ablation.pdf"); plt.close(fig)

    # --- dinh tinh: dung toan bo du lieu (bang CSV da tinh bang pipeline PDF)
    movies_ready = pd.read_csv(br.MOVIES_OUTPUT)
    sims = pd.read_csv(br.SIMILARITIES_OUTPUT)
    by_id = movies_ready.set_index("movie_id")
    picks = ["Toy Story (1995)", "Matrix, The (1999)", "Pulp Fiction (1994)", "Forrest Gump (1994)",
             "Lion King, The (1994)", "Star Wars: Episode IV - A New Hope (1977)",
             "Silence of the Lambs, The (1991)", "Titanic (1997)",
             "Shawshank Redemption, The (1994)", "Alien (1979)"]

    def stem(t):
        t = re.sub(r"\s*\(\d{4}\)\s*$", "", t)
        t = re.sub(r"^(.*), (The|A|An)$", r"\2 \1", t)
        t = re.split(r":| - ", t)[0]
        t = re.sub(r"\s+(\d+|II|III|IV|V|VI)$", "", t.strip())
        return re.sub(r"^(The|A|An)\s+", "", t).strip().lower()

    qual, summ = [], []
    for title in picks:
        hit = movies_ready[movies_ready["title"] == title]
        if hit.empty:
            raise SystemExit(f"Khong thay phim {title}")
        mid = int(hit["movie_id"].iloc[0])
        src_genres = set(by_id.loc[mid, "genres"].split("|"))
        top = sims[sims["movie_id"] == mid].sort_values("rank").head(10)
        jac, series = [], 0
        for _, r in top.iterrows():
            g = set(by_id.loc[r["similar_movie_id"], "genres"].split("|"))
            jac.append(len(src_genres & g) / len(src_genres | g))
            series += stem(by_id.loc[r["similar_movie_id"], "title"]) == stem(title)
            qual.append({"source_id": mid, "source": title, "rank": int(r["rank"]),
                         "similar_id": int(r["similar_movie_id"]),
                         "title": by_id.loc[r["similar_movie_id"], "title"],
                         "genres": by_id.loc[r["similar_movie_id"], "genres"],
                         "similarity": r["similarity"], "common_raters": int(r["common_raters"]),
                         "avg_rating": by_id.loc[r["similar_movie_id"], "average_rating"],
                         "rating_count": int(by_id.loc[r["similar_movie_id"], "rating_count"])})
        summ.append({"source_id": mid, "source": title, "rating_count": int(by_id.loc[mid, "rating_count"]),
                     "n_recs": len(top), "mean_genre_jaccard": float(np.mean(jac)) if jac else 0.0,
                     "median_common_raters": float(top["common_raters"].median()) if len(top) else 0.0,
                     "min_common_raters": int(top["common_raters"].min()) if len(top) else 0,
                     "same_series_in_top10": int(series),
                     "min_rating_count_in_top10": int(min(q["rating_count"] for q in qual[-len(top):])) if len(top) else 0})
    pd.DataFrame(qual).to_csv(RESULTS / "qualitative.csv", index=False)
    pd.DataFrame(summ).to_csv(RESULTS / "qualitative_summary.csv", index=False, float_format="%.4f")

    config["runtime_s"] = round(time.perf_counter() - t0, 1)
    (RESULTS / "eval_config.json").write_text(json.dumps(config, indent=2, ensure_ascii=False))
    print(main_df[main_df["k"] == 10].round(4).to_string(index=False))
    print("runtime", config["runtime_s"], "s")


if __name__ == "__main__":
    main()
