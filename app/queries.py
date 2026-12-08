from sqlalchemy import text

SEARCH_MOVIES = text("""
    SELECT movie_id, title, genres, average_rating, rating_count
    FROM movies
    WHERE LOWER(title) LIKE LOWER(:pattern)
    ORDER BY rating_count DESC, average_rating DESC
    LIMIT :limit
""")

GET_MOVIE = text("""
    SELECT movie_id, title, genres, average_rating, rating_count
    FROM movies
    WHERE movie_id = :movie_id
""")

GET_SIMILAR_MOVIES = text("""
    SELECT
        m.movie_id,
        m.title,
        m.genres,
        m.average_rating,
        m.rating_count,
        s.similarity,
        s.common_raters,
        s.rank
    FROM movie_similarities AS s
    JOIN movies AS m ON m.movie_id = s.similar_movie_id
    WHERE s.movie_id = :movie_id
    ORDER BY s.rank
    LIMIT :limit
""")

# --- Duyet phim (giao dien kieu web phim) ---------------------------------------------------
YEAR_EXPR = "NULLIF(substring(title from '\\((\\d{4})\\)\\s*$'), '')::int"
SORTS = {
    "popular": "rating_count DESC, average_rating DESC",
    "rating": "average_rating DESC, rating_count DESC",
    "newest": f"{YEAR_EXPR} DESC NULLS LAST, rating_count DESC",
}


def browse_sql(genre: bool, search: bool, sort: str) -> "text":
    where = ["rating_count >= :min_ratings"]
    if genre:
        where.append("('|' || genres || '|') LIKE :genre_pattern")
    if search:
        where.append("LOWER(title) LIKE LOWER(:pattern)")
    return text(f"""
        SELECT movie_id, title, genres, average_rating, rating_count, {YEAR_EXPR} AS year,
               COUNT(*) OVER () AS total
        FROM movies
        WHERE {' AND '.join(where)}
        ORDER BY {SORTS[sort]}
        LIMIT :limit OFFSET :offset
    """)


GENRE_COUNTS = text("""
    SELECT g AS genre, COUNT(*) AS n
    FROM movies, unnest(string_to_array(genres, '|')) AS g
    WHERE rating_count >= :min_ratings AND g <> '(no genres listed)'
    GROUP BY g ORDER BY n DESC
""")
