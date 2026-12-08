"""Nap du lieu goi y lan dau: neu bang movies trong, tu COPY tu seed/*.csv.gz (sinh boi pipeline offline).

Chay luc khoi dong tren Render bang chinh DATABASE_URL noi bo, nen khong can dan mat khau di dau.
Tat bang AUTO_SEED=0. Du lieu goc: MovieLens Latest Small (GroupLens), xem README de ghi nguon.
"""
import gzip
import os
from pathlib import Path

from app.database import engine

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_FILE = ROOT / "scripts" / "schema.sql"
SEED = ROOT / "seed"
COPY_MOVIES = ("COPY movies (movie_id, title, genres, average_rating, rating_count) "
               "FROM STDIN WITH (FORMAT CSV, HEADER TRUE)")
COPY_SIMS = ("COPY movie_similarities (movie_id, similar_movie_id, similarity, common_raters, rank) "
             "FROM STDIN WITH (FORMAT CSV, HEADER TRUE)")


def seed_if_empty() -> str:
    if os.getenv("AUTO_SEED", "1") == "0":
        return "disabled"
    conn = engine.raw_connection()
    try:
        cur = conn.cursor()
        cur.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
        conn.commit()
        cur.execute("SELECT count(*) FROM movies")
        if cur.fetchone()[0] > 0:
            return "already-loaded"
        for sql, name in ((COPY_MOVIES, "movies_ready.csv.gz"), (COPY_SIMS, "similarities_ready.csv.gz")):
            with cur.copy(sql) as copy, gzip.open(SEED / name, "rt", encoding="utf-8") as src:
                while chunk := src.read(1 << 20):
                    copy.write(chunk)
        cur.execute("ANALYZE movies")
        cur.execute("ANALYZE movie_similarities")
        conn.commit()
        return "seeded"
    finally:
        conn.close()
