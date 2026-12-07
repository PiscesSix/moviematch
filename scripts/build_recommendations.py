"""Pipeline ngoai tuyen: MovieLens -> movies_ready.csv + similarities_ready.csv.

Cac ham loi nhan tham so (nguong, K, tru trung binh, significance weighting)
de scripts/evaluate.py dung lai cho danh gia va ablation. Gia tri mac dinh
trung voi tai lieu huong dan.
"""
import json
import time
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.neighbors import NearestNeighbors

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RESULTS_DIR = ROOT / "results"
SOURCE_DIR = DATA_DIR / "ml-latest-small"

MOVIES_SOURCE = SOURCE_DIR / "movies.csv"
RATINGS_SOURCE = SOURCE_DIR / "ratings.csv"
MOVIES_OUTPUT = DATA_DIR / "movies_ready.csv"
SIMILARITIES_OUTPUT = DATA_DIR / "similarities_ready.csv"

MIN_RATINGS_PER_MOVIE = 10
MIN_COMMON_RATERS = 3
SIGNIFICANCE_THRESHOLD = 10
CANDIDATE_K = 60
FINAL_K = 20


@dataclass(frozen=True)
class Params:
    min_ratings_per_movie: int = MIN_RATINGS_PER_MOVIE
    min_common_raters: int = MIN_COMMON_RATERS
    significance_threshold: int = SIGNIFICANCE_THRESHOLD
    candidate_k: int = CANDIDATE_K
    final_k: int = FINAL_K
    center: bool = True          # tru trung binh user (adjusted cosine)
    significance: bool = True    # nhan trong so significance weighting

    def with_(self, **kw) -> "Params":
        return replace(self, **kw)


DEFAULT = Params()


def validate_inputs() -> None:
    missing = [
        str(path) for path in (MOVIES_SOURCE, RATINGS_SOURCE)
        if not path.exists()
    ]
    if missing:
        raise FileNotFoundError(
            "Thieu tep du lieu: " + ", ".join(missing)
        )


def load_data(with_timestamp: bool = False) -> tuple[pd.DataFrame, pd.DataFrame]:
    movies = pd.read_csv(
        MOVIES_SOURCE,
        usecols=["movieId", "title", "genres"],
        dtype={"movieId": "int32", "title": "string", "genres": "string"},
    )
    cols = ["userId", "movieId", "rating"] + (["timestamp"] if with_timestamp else [])
    dtypes = {"userId": "int32", "movieId": "int32", "rating": "float32"}
    if with_timestamp:
        dtypes["timestamp"] = "int64"
    ratings = pd.read_csv(RATINGS_SOURCE, usecols=cols, dtype=dtypes)
    return movies, ratings


def build_movie_table(
    movies: pd.DataFrame, ratings: pd.DataFrame
) -> pd.DataFrame:
    stats = (
        ratings.groupby("movieId", as_index=False)["rating"]
        .agg(average_rating="mean", rating_count="count")
    )
    result = movies.merge(stats, on="movieId", how="left")
    result["average_rating"] = result["average_rating"].fillna(0).round(4)
    result["rating_count"] = result["rating_count"].fillna(0).astype("int32")
    return result.rename(columns={"movieId": "movie_id"})


def prepare_sparse_matrix(ratings: pd.DataFrame, params: Params = DEFAULT):
    counts = ratings.groupby("movieId").size()
    valid_ids = counts[counts >= params.min_ratings_per_movie].index
    filtered = ratings[ratings["movieId"].isin(valid_ids)].copy()

    if params.center:
        user_means = filtered.groupby("userId")["rating"].transform("mean")
        filtered["centered"] = (filtered["rating"] - user_means).astype("float32")
    else:
        filtered["centered"] = filtered["rating"].astype("float32")

    movie_codes, movie_ids = pd.factorize(filtered["movieId"], sort=True)
    user_codes, _ = pd.factorize(filtered["userId"], sort=True)

    matrix = csr_matrix(
        (filtered["centered"].to_numpy(), (movie_codes, user_codes)),
        shape=(len(movie_ids), int(user_codes.max()) + 1),
        dtype=np.float32,
    )

    # Ma tran nhi phan de dem so nguoi cung danh gia hai phim.
    # int32 (khong phai int16 nhu tai lieu) de nhan ma tran khong tran so.
    observed = csr_matrix(
        (
            np.ones(len(filtered), dtype=np.int32),
            (movie_codes, user_codes),
        ),
        shape=matrix.shape,
        dtype=np.int32,
    )
    return matrix, observed, movie_ids.to_numpy(dtype=np.int32)


def _neighbors(matrix: csr_matrix, k: int):
    n_neighbors = min(k + 1, matrix.shape[0])
    model = NearestNeighbors(
        metric="cosine", algorithm="brute", n_neighbors=n_neighbors, n_jobs=-1,
    )
    model.fit(matrix)
    return model.kneighbors(matrix)


def build_similarity_table(
    matrix: csr_matrix,
    observed: csr_matrix,
    movie_ids: np.ndarray,
    params: Params = DEFAULT,
) -> pd.DataFrame:
    distances, neighbor_indices = _neighbors(matrix, params.candidate_k)

    # Ma tran dong xuat hien: co[i, j] = so user danh gia ca i va j.
    # Tinh mot lan thay vi nhan tung cap trong vong lap.
    co = (observed @ observed.T).tocsr()

    rows: list[dict] = []
    for source_index, source_movie_id in enumerate(movie_ids):
        co_row = co.getrow(source_index).toarray().ravel()
        candidates: list[tuple[int, float, int]] = []

        for distance, target_index in zip(
            distances[source_index], neighbor_indices[source_index]
        ):
            target_movie_id = int(movie_ids[target_index])
            if target_movie_id == int(source_movie_id):
                continue

            common = int(co_row[target_index])
            if common < params.min_common_raters:
                continue

            raw_similarity = 1.0 - float(distance)
            if not np.isfinite(raw_similarity) or raw_similarity <= 0:
                continue

            weight = (
                min(common / params.significance_threshold, 1.0)
                if params.significance else 1.0
            )
            final_similarity = raw_similarity * weight
            candidates.append((target_movie_id, final_similarity, common))

        candidates.sort(key=lambda item: (item[1], item[2]), reverse=True)

        for rank, (target_movie_id, similarity, common) in enumerate(
            candidates[:params.final_k], start=1
        ):
            rows.append(
                {
                    "movie_id": int(source_movie_id),
                    "similar_movie_id": target_movie_id,
                    "similarity": round(similarity, 6),
                    "common_raters": common,
                    "rank": rank,
                }
            )

    return pd.DataFrame(
        rows,
        columns=["movie_id", "similar_movie_id", "similarity", "common_raters", "rank"],
    )


def build_similarity_table_legacy(matrix, observed, movie_ids, params: Params = DEFAULT):
    """Cach dem `common` cu cua tai lieu (multiply + sum trong vong lap).

    Chi dung de kiem thu tuong duong (tests/test_pipeline.py); cham hon nhieu.
    """
    distances, neighbor_indices = _neighbors(matrix, params.candidate_k)
    rows = []
    for source_index, source_movie_id in enumerate(movie_ids):
        candidates = []
        for distance, target_index in zip(
            distances[source_index], neighbor_indices[source_index]
        ):
            target_movie_id = int(movie_ids[target_index])
            if target_movie_id == int(source_movie_id):
                continue
            common = int(observed[source_index].multiply(observed[target_index]).sum())
            if common < params.min_common_raters:
                continue
            raw_similarity = 1.0 - float(distance)
            if not np.isfinite(raw_similarity) or raw_similarity <= 0:
                continue
            weight = (min(common / params.significance_threshold, 1.0)
                      if params.significance else 1.0)
            candidates.append((target_movie_id, raw_similarity * weight, common))
        candidates.sort(key=lambda item: (item[1], item[2]), reverse=True)
        for rank, (t, s, c) in enumerate(candidates[:params.final_k], start=1):
            rows.append({"movie_id": int(source_movie_id), "similar_movie_id": t,
                         "similarity": round(s, 6), "common_raters": c, "rank": rank})
    return pd.DataFrame(
        rows,
        columns=["movie_id", "similar_movie_id", "similarity", "common_raters", "rank"],
    )


def main() -> None:
    validate_inputs()
    timings: dict[str, float] = {}

    t = time.perf_counter()
    movies, ratings = load_data()
    timings["doc_du_lieu_s"] = time.perf_counter() - t

    t = time.perf_counter()
    movie_table = build_movie_table(movies, ratings)
    timings["bang_phim_s"] = time.perf_counter() - t

    t = time.perf_counter()
    matrix, observed, model_movie_ids = prepare_sparse_matrix(ratings)
    timings["ma_tran_thua_s"] = time.perf_counter() - t

    t = time.perf_counter()
    similarity_table = build_similarity_table(matrix, observed, model_movie_ids)
    timings["tinh_tuong_dong_s"] = time.perf_counter() - t

    t = time.perf_counter()
    movie_table.to_csv(MOVIES_OUTPUT, index=False)
    similarity_table.to_csv(SIMILARITIES_OUTPUT, index=False)
    timings["ghi_csv_s"] = time.perf_counter() - t

    print(f"Movies: {len(movie_table):,} -> {MOVIES_OUTPUT}")
    print(f"Similarities: {len(similarity_table):,} -> {SIMILARITIES_OUTPUT}")
    print(f"Sparse matrix: {matrix.shape}, nonzero={matrix.nnz:,}")

    n_items, n_users = matrix.shape
    stats = {
        "movies_source": int(len(movies)),
        "movies_after_filter": int(n_items),
        "movies_with_ratings": int((movie_table["rating_count"] > 0).sum()),
        "users": int(ratings["userId"].nunique()),
        "ratings": int(len(ratings)),
        "matrix_rows": int(n_items),
        "matrix_cols": int(n_users),
        "matrix_nnz": int(matrix.nnz),
        "matrix_density": float(matrix.nnz / (n_items * n_users)),
        "similarity_rows": int(len(similarity_table)),
        "movies_with_recommendation": int(similarity_table["movie_id"].nunique()),
        "params": {
            "MIN_RATINGS_PER_MOVIE": MIN_RATINGS_PER_MOVIE,
            "MIN_COMMON_RATERS": MIN_COMMON_RATERS,
            "SIGNIFICANCE_THRESHOLD": SIGNIFICANCE_THRESHOLD,
            "CANDIDATE_K": CANDIDATE_K,
            "FINAL_K": FINAL_K,
        },
        "timings_s": {k: round(v, 3) for k, v in timings.items()},
    }
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / "pipeline_stats.json").write_text(
        json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
