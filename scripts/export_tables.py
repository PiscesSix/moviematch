"""Chuyen results/*.csv|json thanh bang va macro LaTeX trong report/generated/.

Bao cao chi \\input cac file nay, khong go tay so lieu.
"""
import json
import unicodedata
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
OUT = ROOT / "report" / "generated"
OUT.mkdir(parents=True, exist_ok=True)

WORD = {1: "One", 3: "Three", 5: "Five", 10: "Ten", 20: "Twenty", 50: "Fifty", 60: "Sixty", 100: "Hundred"}
METHODS = {"Random": "Random", "Popularity": "Popularity", "Item-kNN cosine thô": "Raw",
           "Adjusted cosine (không SW)": "AdjNoSW", "Adjusted cosine + SW (PDF)": "AdjSW"}
METRIC_WORD = {"precision": "Precision", "recall": "Recall", "hit_rate": "Hit", "ndcg": "Ndcg", "map": "Map",
               "coverage": "Coverage", "avg_popularity": "Pop", "novelty": "Novelty"}
K_WORD = {5: "Five", 10: "Ten", 20: "Twenty"}


def ascii_tex(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    rep = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
           "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return "".join(rep.get(c, c) for c in s)


def vi(x, d=2) -> str:
    """So thap phan kieu Viet (dau phay), nhom nghin bang \\,"""
    if x is None or (isinstance(x, float) and x != x):
        return "--"
    s = f"{x:,.{d}f}"
    return s.replace(",", "\\,").replace(".", "{,}") if d else s.replace(",", "\\,")


def pct(x, d=1) -> str:
    return vi(100 * x, d) + r"\%"


def write(name, text):
    (OUT / name).write_text(text, encoding="utf-8")


macros: list[str] = []


def M(name, value):
    macros.append(f"\\newcommand{{\\{name}}}{{{value}}}")


def main():
    ps = json.loads((RES / "pipeline_stats.json").read_text())
    eda = json.loads((RES / "eda.json").read_text())
    env = json.loads((RES / "env.json").read_text())
    db = json.loads((RES / "db_stats.json").read_text())
    cfg = json.loads((RES / "eval_config.json").read_text())
    main_df = pd.read_csv(RES / "eval_main.csv")
    abl = pd.read_csv(RES / "eval_ablation.csv")
    qs = pd.read_csv(RES / "qualitative_summary.csv")
    qual = pd.read_csv(RES / "qualitative.csv")

    # ---- macro so lieu
    M("nMoviesSrc", vi(ps["movies_source"], 0)); M("nMoviesRated", vi(ps["movies_with_ratings"], 0))
    M("nMoviesKept", vi(ps["movies_after_filter"], 0)); M("nUsers", vi(ps["users"], 0))
    M("nRatings", vi(ps["ratings"], 0)); M("nNnz", vi(ps["matrix_nnz"], 0))
    M("nSimRows", vi(ps["similarity_rows"], 0)); M("nMoviesWithRec", vi(ps["movies_with_recommendation"], 0))
    M("matrixDensity", pct(ps["matrix_density"], 2)); M("fullDensity", pct(eda["density_full"], 2))
    M("nMoviesLtMin", vi(eda["movies_lt_min"], 0)); M("shareKeptRatings", pct(eda["ratings_share_of_kept_movies"], 1))
    M("shareLtMinMovies", pct(eda["movies_lt_min"] / eda["movies_rated"], 1))
    M("ratingMean", vi(eda["rating_mean"], 2)); M("maxRatingsMovie", vi(eda["max_ratings_one_movie"], 0))
    M("medianMovieRatings", vi(eda["movie_count_quantiles"]["0.5"], 0))
    M("medianUserRatings", vi(eda["user_count_quantiles"]["0.5"], 1)); M("maxUserRatings", vi(eda["user_count_quantiles"]["1"], 0))
    M("minUserRatings", vi(eda["user_count_quantiles"]["0"], 0))
    M("timeStart", eda["time_span"][0]); M("timeEnd", eda["time_span"][1])
    M("shareCommonLtTen", pct(eda["share_common_lt_10"], 1))
    M("medianCommon", vi(eda["common_raters_quantiles"]["0.5"], 0))
    M("dbSize", ascii_tex(db["database_size"])); M("pgVersion", ascii_tex(db["postgres_version"]))
    for t in db["tables"]:
        M("dbSize" + {"movies": "Movies", "movie_similarities": "Sim"}[t["table"]], ascii_tex(t["size"]))
    M("cpuName", ascii_tex(env["cpu"])); M("cpuThreads", str(env["cpu_threads"])); M("ramGb", vi(env["ram_gb"], 1))
    M("pyVersion", env["python"]); M("osName", ascii_tex(env["os"]))
    for k, v in ps["timings_s"].items():
        M("time" + "".join(w.capitalize() for w in k.replace("_s", "").split("_")), vi(v, 2))
    M("timeTotal", vi(sum(ps["timings_s"].values()), 2))
    M("trainRatings", vi(cfg["train_ratings"], 0)); M("testRatings", vi(cfg["test_ratings"], 0))
    M("catalogItems", vi(cfg["catalog_items"], 0)); M("evalUsers", vi(cfg["eval_users"], 0))
    M("relevantTotal", vi(cfg["relevant_items_total"], 0)); M("evalRuntime", vi(cfg["runtime_s"], 1))
    for _, r in main_df.iterrows():
        for col, w in METRIC_WORD.items():
            d = 1 if col == "avg_popularity" else (2 if col == "novelty" else 4)
            M(f"ev{w}{METHODS[r['method']]}{K_WORD[int(r['k'])]}", vi(r[col], d))
    for _, r in abl.iterrows():
        p = {"SIGNIFICANCE_THRESHOLD": "Sig", "MIN_COMMON_RATERS": "Min", "CANDIDATE_K": "Cand"}[r["param"]]
        for col in ("ndcg", "recall", "coverage", "precision"):
            M(f"abl{p}{WORD[int(r['value'])]}{METRIC_WORD[col]}{K_WORD[int(r['k'])]}", vi(r[col], 4))
        M(f"abl{p}{WORD[int(r['value'])]}Rows", vi(r["sim_rows"], 0))
    write("macros.tex", "% Sinh tu dong boi scripts/export_tables.py -- khong sua tay\n" + "\n".join(macros) + "\n")

    # ---- bang chinh K=10
    best = {c: main_df[main_df.k == 10][c].max() for c in ("precision", "recall", "hit_rate", "ndcg", "map")}
    lines = [r"\begin{tabular}{lrrrrrrr}", r"\toprule",
             r"Phương pháp & P@10 & R@10 & HR@10 & NDCG@10 & MAP@10 & Độ phủ & Độ phổ biến TB \\", r"\midrule"]
    for _, r in main_df[main_df.k == 10].iterrows():
        cells = []
        for c in ("precision", "recall", "hit_rate", "ndcg", "map"):
            v = vi(r[c], 4)
            cells.append(rf"\textbf{{{v}}}" if abs(r[c] - best[c]) < 1e-12 else v)
        name = ascii_tex(r["method"]).replace("SW", "SW") if False else r["method"]
        name = name.replace("PDF", "cấu hình PDF").replace("(không SW)", "(không SW)")
        row = f"{name} & " + " & ".join(cells) + f" & {pct(r['coverage'], 1)} & {vi(r['avg_popularity'], 1)} \\\\"
        lines.append(row.replace("&  &", "& &"))
    lines += [r"\bottomrule", r"\end{tabular}"]
    write("tab_eval_main.tex", "\n".join(lines).replace("%", r"\%").replace(r"\\%", r"\%") + "\n")

    # ---- NDCG/Recall theo K
    lines = [r"\begin{tabular}{lrrrrrr}", r"\toprule",
             r"Phương pháp & \multicolumn{3}{c}{NDCG@K} & \multicolumn{3}{c}{Recall@K} \\",
             r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}", r" & $K=5$ & $K=10$ & $K=20$ & $K=5$ & $K=10$ & $K=20$ \\", r"\midrule"]
    for m in METHODS:
        d = main_df[main_df.method == m].set_index("k")
        lines.append(m.replace("PDF", "cấu hình PDF") + " & " + " & ".join(
            [vi(d.loc[k, "ndcg"], 4) for k in (5, 10, 20)] + [vi(d.loc[k, "recall"], 4) for k in (5, 10, 20)]) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write("tab_eval_k.tex", "\n".join(lines) + "\n")

    # ---- ablation (K=10)
    a = abl[abl.k == 10]
    lines = [r"\begin{tabular}{llrrrrrr}", r"\toprule",
             r"Tham số & Giá trị & Số dòng & P@10 & R@10 & NDCG@10 & MAP@10 & Độ phủ \\", r"\midrule"]
    for param in ("SIGNIFICANCE_THRESHOLD", "MIN_COMMON_RATERS", "CANDIDATE_K"):
        sub = a[a.param == param]
        for i, (_, r) in enumerate(sub.iterrows()):
            head = ascii_tex(param) if i == 0 else ""
            val = rf"\textbf{{{int(r['value'])}}}" if r["default"] else str(int(r["value"]))
            lines.append(f"{head} & {val} & {vi(r['sim_rows'], 0)} & {vi(r['precision'], 4)} & {vi(r['recall'], 4)} & "
                         f"{vi(r['ndcg'], 4)} & {vi(r['map'], 4)} & {pct(r['coverage'], 1)} \\\\")
        lines.append(r"\midrule")
    lines[-1] = r"\bottomrule"
    lines.append(r"\end{tabular}")
    write("tab_ablation.tex", "\n".join(lines) + "\n")

    # ---- pipeline
    tm = ps["timings_s"]
    rows = [("Đọc dữ liệu (pandas)", tm["doc_du_lieu_s"]), ("Xây bảng phim", tm["bang_phim_s"]),
            ("Lọc, trừ trung bình, ma trận thưa", tm["ma_tran_thua_s"]),
            ("kNN + đếm đồng xuất hiện + significance weighting", tm["tinh_tuong_dong_s"]), ("Ghi hai file CSV", tm["ghi_csv_s"])]
    lines = [r"\begin{tabular}{lr}", r"\toprule", r"Bước & Thời gian (giây) \\", r"\midrule"]
    lines += [f"{n} & {vi(v, 2)} \\\\" for n, v in rows]
    lines += [r"\midrule", rf"Tổng & {vi(sum(tm.values()), 2)} \\", r"\bottomrule", r"\end{tabular}"]
    write("tab_pipeline_time.tex", "\n".join(lines) + "\n")

    lines = [r"\begin{tabular}{lr}", r"\toprule", r"Đại lượng & Giá trị \\", r"\midrule",
             rf"Số phim trong \code{{movies.csv}} & {vi(ps['movies_source'], 0)} \\",
             rf"Số phim có ít nhất một đánh giá & {vi(ps['movies_with_ratings'], 0)} \\",
             rf"Số phim sau khi lọc ($\geq 10$ đánh giá) & {vi(ps['movies_after_filter'], 0)} \\",
             rf"Số người dùng & {vi(ps['users'], 0)} \\", rf"Số đánh giá & {vi(ps['ratings'], 0)} \\",
             rf"Kích thước ma trận phim $\times$ người dùng & {ps['matrix_rows']} $\times$ {ps['matrix_cols']} \\",
             rf"Số phần tử khác 0 (nnz) & {vi(ps['matrix_nnz'], 0)} \\",
             rf"Độ thưa (mật độ) của ma trận & {pct(ps['matrix_density'], 2)} \\",
             rf"Số dòng \code{{similarities\_ready.csv}} & {vi(ps['similarity_rows'], 0)} \\",
             rf"Số phim có ít nhất một gợi ý & {vi(ps['movies_with_recommendation'], 0)} \\", r"\bottomrule", r"\end{tabular}"]
    write("tab_pipeline_stats.tex", "\n".join(lines) + "\n")

    lines = [r"\begin{tabular}{ll}", r"\toprule", r"Thành phần & Giá trị \\", r"\midrule",
             rf"Hệ điều hành & {ascii_tex(env['os'])} \\", rf"CPU & {ascii_tex(env['cpu'])} ({env['cpu_threads']} luồng) \\",
             rf"RAM & {vi(env['ram_gb'], 1)} GB \\", rf"Python & {env['python']} \\"]
    lines += [f"{ascii_tex(p)} & {v} \\\\" for p, v in env["packages"].items()]
    lines += [rf"PostgreSQL & {ascii_tex(db['postgres_version'])} \\", r"\bottomrule", r"\end{tabular}"]
    write("tab_env.tex", "\n".join(lines) + "\n")

    lines = [r"\begin{tabular}{lr}", r"\toprule", r"Bảng & Dung lượng \\", r"\midrule"]
    lines += [f"\\code{{{ascii_tex(t['table'])}}} & {ascii_tex(t['size'])} \\\\" for t in db["tables"]]
    lines += [r"\midrule", rf"Toàn bộ cơ sở dữ liệu & {ascii_tex(db['database_size'])} \\", r"\bottomrule", r"\end{tabular}"]
    write("tab_db_size.tex", "\n".join(lines) + "\n")

    # ---- the loai
    lines = [r"\begin{tabular}{lr}", r"\toprule", r"Thể loại & Số phim \\", r"\midrule"]
    lines += [f"{ascii_tex(k)} & {vi(v, 0)} \\\\" for k, v in eda["genre_counts_top15"].items()]
    lines += [r"\bottomrule", r"\end{tabular}"]
    write("tab_genres.tex", "\n".join(lines) + "\n")
    lines = [r"\begin{tabular}{lr}", r"\toprule", r"Điểm & Số lượt \\", r"\midrule"]
    lines += [f"{vi(float(k), 1)} & {vi(v, 0)} \\\\" for k, v in eda["rating_distribution"].items()]
    lines += [r"\bottomrule", r"\end{tabular}"]
    write("tab_rating_dist.tex", "\n".join(lines) + "\n")

    # ---- dinh tinh
    lines = [r"\begin{tabular}{p{4.6cm}rrrrrr}", r"\toprule",
             r"Phim nguồn & Số đánh giá & Jaccard thể loại TB & Chung (trung vị) & Chung (nhỏ nhất) & Cùng series & Phim ít dữ liệu nhất \\", r"\midrule"]
    for _, r in qs.iterrows():
        lines.append(f"{ascii_tex(r['source'])} & {int(r['rating_count'])} & {vi(r['mean_genre_jaccard'], 2)} & "
                     f"{vi(r['median_common_raters'], 1)} & {int(r['min_common_raters'])} & {int(r['same_series_in_top10'])} & "
                     f"{int(r['min_rating_count_in_top10'])} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write("tab_qual_summary.tex", "\n".join(lines) + "\n")

    def top_table(source, n):
        sub = qual[qual.source == source].head(n)
        out = [r"\begin{tabular}{rp{6.4cm}p{4.2cm}rr}", r"\toprule",
               r"\# & Phim gợi ý & Thể loại & Tương đồng & Chung \\", r"\midrule"]
        for _, r in sub.iterrows():
            g = ascii_tex(r["genres"].replace("|", " / "))
            out.append(f"{int(r['rank'])} & {ascii_tex(r['title'])} & {{\\small {g}}} & {vi(r['similarity'], 3)} & {int(r['common_raters'])} \\\\")
        out += [r"\bottomrule", r"\end{tabular}"]
        return "\n".join(out)

    sel = {"toystory": "Toy Story (1995)", "matrix": "Matrix, The (1999)", "titanic": "Titanic (1997)"}
    for key, src in sel.items():
        write(f"tab_qual_{key}.tex", top_table(src, 5) + "\n")
    full = []
    for src in qual["source"].unique():
        full.append(rf"\subsection*{{{ascii_tex(src)}}}" + "\n" + top_table(src, 10) + "\n\\vspace{6pt}\n")
    write("qual_full.tex", "\n".join(full))

    # ---- metric/thu tu hang
    print("export ok:", len(macros), "macros")


if __name__ == "__main__":
    main()
