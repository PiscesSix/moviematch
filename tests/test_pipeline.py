import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_recommendations as br  # noqa: E402

pytestmark = pytest.mark.skipif(
    not br.RATINGS_SOURCE.exists(), reason="Chua tai MovieLens vao data/"
)


def test_cooccurrence_matches_legacy_counting():
    """Cach dem common bang observed @ observed.T phai cho ket qua giong het cach cu."""
    movies, ratings = br.load_data()
    # tap con: 120 user dau de test nhanh
    sub = ratings[ratings["userId"] <= 120]
    params = br.Params(min_ratings_per_movie=5, candidate_k=30)
    matrix, observed, ids = br.prepare_sparse_matrix(sub, params)
    new = br.build_similarity_table(matrix, observed, ids, params)
    old = br.build_similarity_table_legacy(matrix, observed, ids, params)
    pd.testing.assert_frame_equal(new.reset_index(drop=True), old.reset_index(drop=True))
    assert len(new) > 0


def test_output_invariants():
    movies, ratings = br.load_data()
    sub = ratings[ratings["userId"] <= 200]
    matrix, observed, ids = br.prepare_sparse_matrix(sub, br.Params(min_ratings_per_movie=5))
    t = br.build_similarity_table(matrix, observed, ids, br.Params(min_ratings_per_movie=5))
    assert (t["movie_id"] != t["similar_movie_id"]).all()
    assert t["similarity"].between(-1, 1).all()
    assert (t["rank"] >= 1).all() and (t.groupby("movie_id")["rank"].max() <= br.FINAL_K).all()
    assert (t["common_raters"] >= br.MIN_COMMON_RATERS).all()
