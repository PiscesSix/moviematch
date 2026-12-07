"""Ghi thong tin moi truong chay thuc nghiem va dung luong DB vao results/."""
import json
import os
import platform
import sys
from importlib.metadata import version
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def cpu_name() -> str:
    for line in Path("/proc/cpuinfo").read_text().splitlines():
        if line.startswith("model name"):
            return line.split(":", 1)[1].strip()
    return platform.processor()


def ram_gb() -> float:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemTotal"):
            return round(int(line.split()[1]) / 1024 / 1024, 1)
    return 0.0


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    env = {
        "os": platform.platform(),
        "cpu": cpu_name(),
        "cpu_threads": os.cpu_count(),
        "ram_gb": ram_gb(),
        "python": sys.version.split()[0],
        "packages": {p: version(p) for p in (
            "fastapi", "uvicorn", "SQLAlchemy", "psycopg", "Jinja2", "pandas",
            "numpy", "scipy", "scikit-learn")},
    }
    (RESULTS / "env.json").write_text(json.dumps(env, indent=2, ensure_ascii=False))

    url = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/moviematch")
    url = url.replace("postgresql+psycopg://", "postgresql://", 1)
    with psycopg.connect(url) as conn, conn.cursor() as cur:
        cur.execute("SELECT pg_size_pretty(pg_database_size(current_database())), version()")
        size, ver = cur.fetchone()
        cur.execute("""SELECT relname, pg_size_pretty(pg_total_relation_size(relid)),
                              pg_total_relation_size(relid)
                       FROM pg_catalog.pg_statio_user_tables
                       ORDER BY pg_total_relation_size(relid) DESC""")
        tables = [{"table": r[0], "size": r[1], "bytes": r[2]} for r in cur.fetchall()]
        counts = {}
        for t in ("movies", "movie_similarities"):
            cur.execute(f"SELECT COUNT(*) FROM {t}")
            counts[t] = cur.fetchone()[0]
        cur.execute("SELECT COUNT(DISTINCT movie_id) FROM movie_similarities")
        with_rec = cur.fetchone()[0]
    (RESULTS / "db_stats.json").write_text(json.dumps({
        "database_size": size, "postgres_version": ver.split(",")[0],
        "tables": tables, "row_counts": counts, "movies_with_recommendation": with_rec,
    }, indent=2, ensure_ascii=False))
    print("ok", size, counts)


if __name__ == "__main__":
    main()
