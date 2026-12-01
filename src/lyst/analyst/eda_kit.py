# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""Exploration and labeling helpers for a fresh, messy, unlabeled table: pandas and NumPy only.

This module is deliberately self-contained (no Lyst imports, nothing outside the standard library, pandas and
NumPy): Lyst runs these functions on a dataset, and the Python it hands back with the answer embeds this same source,
so the script or notebook a person runs reproduces Lyst's numbers rather than an approximation of them.

Exploration
    ``profile(df)`` reads every column as a person would (numbers written as text with currency signs or thousands
    separators, dates in mixed formats, yes/no flags, placeholders such as "N/A" that mean missing) and reports each
    column's kind, how full it is, its values, the problems found and a cleaning plan. ``clean(df, plan)`` applies the
    plan and returns a new frame; it never drops outliers, it only flags them.

Labeling
    ``label_text(texts)`` clusters free text (TF-IDF, spherical k-means with k chosen by silhouette), names each
    cluster from its most distinctive words, turns those words into keyword labeling functions, combines their votes
    (weak supervision) and marks the rows a person should label by hand first. ``label_rows(df)`` does the same for a
    table without text: clusters on the numeric and low-cardinality columns, described by what sets each apart, with
    unusual rows flagged by a robust z-score. Both are seeded and deterministic.
"""

from __future__ import annotations

import math
import re
from collections import Counter

import numpy as np
import pandas as pd

SEED = 0
MISSING_TOKENS = {"", "na", "n/a", "n.a.", "nan", "null", "none", "nil", "-", "--", "?", "missing", "#n/a",
                  "not available", "undefined", "(blank)", "blank"}
TRUE_WORDS = {"true", "t", "yes", "y", "1"}
FALSE_WORDS = {"false", "f", "no", "n", "0"}
STOPWORDS = set("""a about above after again against all am an and any are as at be because been before being below
between both but by can could did do does doing down during each few for from further had has have having he her here
hers herself him himself his how i if in into is it its itself just let me more most my myself no nor not now of off on
once only or other our ours ourselves out over own same she should so some such than that the their theirs them
themselves then there these they this those through to too under until up very was we were what when where which while
who whom why will with would you your yours yourself yourselves also get got im ive dont cant wont didnt doesnt isnt
was wasnt one two us via per etc please thanks thank hi hello""".split())
_NUMBER = re.compile(r"^\(?\s*[-+]?\s*[$€£¥]?\s*[-+]?\d[\d,  ']*(\.\d+)?\s*(%|[kKmMbB])?\s*\)?$")
_TOKEN = re.compile(r"[a-z][a-z0-9']+")


# ------------------------------------------------------------------------------------------- reading values

def is_missing(v) -> bool:
    """A real null, an empty or blank string, or a placeholder that means missing ("N/A", "null", "-", "?")."""
    if v is None:
        return True
    if isinstance(v, float) and math.isnan(v):
        return True
    if v is pd.NaT:
        return True
    return isinstance(v, str) and v.strip().lower() in MISSING_TOKENS


def to_number(v):
    """``"$1,200.50"`` -> 1200.5, ``"(300)"`` -> -300, ``"12%"`` -> 0.12, ``"1.5k"`` -> 1500; None when not a number."""
    if isinstance(v, bool) or is_missing(v):
        return None
    if isinstance(v, (int, float, np.integer, np.floating)):
        return float(v)
    s = str(v).strip()
    if not _NUMBER.match(s):
        return None
    neg = s.startswith("(") and s.endswith(")")
    pct = "%" in s
    mult = {"k": 1e3, "m": 1e6, "b": 1e9}.get(s.rstrip(")").strip()[-1:].lower(), 1.0)
    s = re.sub(r"[()$€£¥%\s  'kKmMbB]", "", s).replace(",", "")
    try:
        n = float(s) * mult
    except ValueError:
        return None
    n = -n if neg else n
    return n / 100 if pct else n


def to_bool(v):
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if is_missing(v):
        return None
    s = str(v).strip().lower()
    return True if s in TRUE_WORDS else False if s in FALSE_WORDS else None


def norm_text(v) -> str:
    """How two spellings of one category compare: case, surrounding and repeated spaces, and _ or - as a space."""
    return re.sub(r"[\s_\-]+", " ", str(v).strip().lower())


def _parse_dates(values: pd.Series) -> pd.Series:
    as_text = values.astype(str).str.strip()
    out = pd.to_datetime(as_text, errors="coerce", format="ISO8601")
    rest = out.isna()
    if rest.any():  # anything not ISO: day-first or month-first, with or without a time
        out[rest] = pd.to_datetime(as_text[rest], errors="coerce", format="mixed")
    return out


def read_column(s: pd.Series) -> dict:
    """What a column holds, read the way a person would: its kind and its values parsed into that kind.

    Kinds: empty, constant, boolean, number, date, id, category, text."""
    present = s[~s.map(is_missing)]
    n = len(present)
    out = {"kind": "empty", "parsed": pd.Series([None] * len(s), index=s.index, dtype=object), "bad": []}
    if n == 0:
        return out
    if pd.api.types.is_bool_dtype(s):
        out.update(kind="boolean", parsed=s.map(lambda v: None if is_missing(v) else bool(v)))
    elif pd.api.types.is_numeric_dtype(s):
        out.update(kind="number", parsed=pd.to_numeric(s, errors="coerce").astype(float))
    elif pd.api.types.is_datetime64_any_dtype(s):
        out.update(kind="date", parsed=pd.to_datetime(s, errors="coerce"))
    else:
        text = present.astype(str).str.strip()
        nums = text.map(to_number)
        bools = text.map(to_bool)
        looks_date = text.str.contains(r"\d") & text.str.contains(r"[-/.: ]|[A-Za-z]{3}")
        dates = _parse_dates(text[looks_date]) if looks_date.mean() >= 0.8 else pd.Series(dtype="datetime64[ns]")
        lower = set(text.str.lower())
        if bools.notna().all() and len(lower) <= 4 and not (lower <= {"0", "1"} and len(nums.unique()) > 2):
            out.update(kind="boolean", parsed=s.map(to_bool))
        elif nums.notna().mean() >= 0.9:
            out.update(kind="number", parsed=s.map(to_number).astype(float))
            out["bad"] = list(text[nums.isna()])
        elif len(dates) and dates.notna().sum() >= 0.9 * n:
            parsed = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
            parsed[dates.index] = dates
            out.update(kind="date", parsed=parsed)
            out["bad"] = list(text[~text.index.isin(dates[dates.notna()].index)])
            shapes = text.str.replace(r"\d", "9", regex=True).str.replace(r"[A-Za-z]", "a", regex=True)
            out["formats"] = {str(text[shapes == f].iloc[0]): int(k) for f, k in shapes.value_counts().head(4).items()}
            slash = text[text.str.match(r"^\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}")]
            out["ambiguous"] = int(slash.str.extract(r"^(\d{1,2})[/.-](\d{1,2})").astype(int).le(12).all(axis=1).sum()) \
                if len(slash) else 0
        else:
            words = text.str.split().map(len)
            distinct = text.nunique()
            if words.mean() >= 4 or text.str.len().mean() >= 30:
                out["kind"] = "text"
            elif distinct >= 0.95 * n and n >= 20 and words.max() == 1:
                out["kind"] = "id"
            else:
                out["kind"] = "category"
            out["parsed"] = s.map(lambda v: None if is_missing(v) else str(v).strip())
    if out["kind"] == "number":
        vals = out["parsed"].dropna()
        name = str(s.name or "").lower()
        if len(vals) >= 20 and vals.nunique() == len(vals) and (vals % 1 == 0).all() and re.search(r"(^|_)(id|key|no|number|code)$|^id", name):
            out["kind"] = "id"
    if out["kind"] not in ("id", "text") and out["parsed"].dropna().astype(str).nunique() == 1:
        out["kind"] = "constant"
    return out


# --------------------------------------------------------------------------------------------- exploration

TOP_N_CAP = 10  # the audit's top-N is the most distinct values any column has, capped so an id column can't explode it


def audit(df: pd.DataFrame, top_cap: int = TOP_N_CAP) -> tuple[pd.DataFrame, str]:
    """A one-glance column audit: dtype, nulls, null %, distinct values, the first row's value and each column's most
    common values; with a "Shape | Exact Dupes" line. Nulls here are real nulls only (profile() also counts "N/A")."""
    unique = df.nunique()
    top_n = min(int(unique.max()), top_cap) if len(df.columns) and len(df) else 0
    table = pd.DataFrame({
        "dtype": df.dtypes,
        "nulls": df.isna().sum(),
        "null_pct": (df.isna().mean() * 100).round(1),
        "unique": unique,
        "sample": df.iloc[0] if len(df) else pd.Series(None, index=df.columns, dtype=object),
        f"top_{top_n}": pd.Series({
            name: col.value_counts().head(top_n).index.tolist()
            for name, col in df.items()
        }, dtype=object),
    })
    return table, f"Shape: {df.shape} | Exact Dupes: {df.duplicated().sum()}"


def outliers(x: pd.Series) -> dict:
    """Tukey's fences: beyond 1.5 IQR from the quartiles is unusual, beyond 3 IQR is extreme."""
    x = x.dropna().astype(float)
    if len(x) < 8:
        return {"unusual": 0, "extreme": 0, "low": None, "high": None}
    q1, q3 = np.percentile(x, [25, 75])
    iqr = q3 - q1
    if iqr == 0:
        return {"unusual": 0, "extreme": 0, "low": float(q1), "high": float(q3)}
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return {"unusual": int(((x < lo) | (x > hi)).sum()), "extreme": int(((x < q1 - 3 * iqr) | (x > q3 + 3 * iqr)).sum()),
            "low": float(lo), "high": float(hi)}


def _variants(values: pd.Series) -> list[dict]:
    """Spellings of one category that differ only by case, spaces, _ or -: {"canonical", "spellings": {..: n}}."""
    counts = values.value_counts()
    groups: dict = {}
    for v, k in counts.items():
        groups.setdefault(norm_text(v), {})[v] = int(k)
    return [{"canonical": max(sp, key=sp.get), "spellings": sp} for sp in groups.values() if len(sp) > 1]


def cramers_v(a: pd.Series, b: pd.Series) -> float | None:
    t = pd.crosstab(a, b)
    if t.shape[0] < 2 or t.shape[1] < 2:
        return None
    n = t.values.sum()
    expected = np.outer(t.sum(1), t.sum(0)) / n
    chi2 = float(((t.values - expected) ** 2 / expected).sum())
    return math.sqrt(chi2 / (n * (min(t.shape) - 1)))


def profile(df: pd.DataFrame, max_categories: int = 30) -> dict:
    """Every column read and checked, the duplicate rows, the strongest relationships, and a cleaning plan."""
    cols, issues, parsed = [], [], {}
    plan = {"strip": [], "missing": [], "numbers": [], "dates": [], "booleans": [], "spellings": {},
            "drop_columns": [], "drop_duplicates": False}
    for name in df.columns:
        s = df[name]
        r = read_column(s)
        kind, p = r["kind"], r["parsed"]
        parsed[name] = (kind, p)
        missing = int(s.map(is_missing).sum())
        blank = int(s.map(lambda v: v is None or (isinstance(v, float) and math.isnan(v)) or v is pd.NaT
                          or (isinstance(v, str) and not v.strip())).sum())
        placeholders = missing - blank
        present = p.dropna()
        c = {"column": name, "kind": kind, "stored_as": str(s.dtype), "missing": missing,
             "missing_share": missing / len(s) if len(s) else 0.0, "distinct": int(present.astype(str).nunique()),
             "top": [[str(v), int(k)] for v, k in present.astype(str).value_counts().head(5).items()]}
        if s.dtype == object:
            text = s[~s.map(is_missing)].astype(str)
            padded = int((text != text.str.strip()).sum())
            if padded:
                issues.append({"column": name, "issue": "extra spaces", "rows": padded,
                               "detail": f"{padded:,} values start or end with spaces",
                               "fix": "strip surrounding spaces"})
                plan["strip"].append(name)
        if placeholders and kind != "empty":
            shown = sorted({str(v).strip() for v in s if isinstance(v, str) and is_missing(v)})[:4]
            issues.append({"column": name, "issue": "missing written as text", "rows": placeholders,
                           "detail": f"{placeholders:,} cells say {', '.join(repr(x) for x in shown)} for missing",
                           "fix": "read them as missing"})
            plan["missing"].append(name)
        if kind == "empty":
            issues.append({"column": name, "issue": "empty column", "rows": len(s), "detail": "no values at all",
                           "fix": "drop the column"})
            plan["drop_columns"].append(name)
        elif kind == "constant":
            issues.append({"column": name, "issue": "one value only", "rows": len(s),
                           "detail": f"every filled cell is {c['top'][0][0]!r}", "fix": "drop the column"})
            plan["drop_columns"].append(name)
        if kind in ("number", "date", "boolean") and not pd.api.types.is_numeric_dtype(s) \
                and not pd.api.types.is_datetime64_any_dtype(s) and not pd.api.types.is_bool_dtype(s):
            plan[{"number": "numbers", "date": "dates", "boolean": "booleans"}[kind]].append(name)
            if len(r.get("formats") or {}) > 1:
                issues.append({"column": name, "issue": "dates in several formats", "rows": len(present),
                               "detail": f"stored as text in {len(r['formats'])} formats, e.g. "
                               + ", ".join(repr(x) for x in r["formats"])
                               + (f"; {r['ambiguous']:,} could be day-first or month-first (read month-first)"
                                  if r.get("ambiguous") else ""),
                               "fix": "convert to dates; confirm the day/month order with the source"
                               if r.get("ambiguous") else "convert to dates"})
            else:
                issues.append({"column": name, "issue": f"{kind}s stored as text", "rows": len(present),
                               "detail": f"stored as text; read as {kind}s" + (
                                   f" ({len(r['bad']):,} cell{'s' if len(r['bad']) != 1 else ''} could not be read, e.g. "
                                   f"{', '.join(repr(x) for x in r['bad'][:3])})" if r["bad"] else ""),
                               "fix": f"convert to {kind}s" + ("; unreadable cells become missing" if r["bad"] else "")})
        if missing and kind not in ("empty",) and c["missing_share"] >= 0.05:
            issues.append({"column": name, "issue": "missing values", "rows": missing,
                           "detail": f"{c['missing_share']:.0%} of rows have no value", "fix": "decide: fill, keep or drop"})
        if kind == "number":
            x = present.astype(float)
            o = outliers(x)
            c.update(min=float(x.min()), median=float(x.median()), mean=float(x.mean()), max=float(x.max()),
                     std=float(x.std()) if len(x) > 1 else 0.0, skew=float(x.skew()) if len(x) > 2 else 0.0,
                     negative=int((x < 0).sum()), unusual=o["unusual"], extreme=o["extreme"],
                     fence_low=o["low"], fence_high=o["high"])
            if o["extreme"]:
                issues.append({"column": name, "issue": "extreme values", "rows": o["extreme"],
                               "detail": f"{o['extreme']:,} beyond 3 IQR (normal range {o['low']:,.4g} to {o['high']:,.4g})",
                               "fix": "check them; keep if real (clean() never drops them)"})
        elif kind == "date":
            d = present
            c.update(first=str(d.min())[:19], last=str(d.max())[:19])
            odd = int(((d.dt.year < 1900) | (d.dt.year > 2100)).sum())
            if odd:
                issues.append({"column": name, "issue": "implausible dates", "rows": odd,
                               "detail": f"{odd:,} dates before 1900 or after 2100", "fix": "check the source"})
        elif kind in ("category", "boolean"):
            var = _variants(present.astype(str)) if kind == "category" else []
            if var:
                rows = sum(sum(v["spellings"].values()) - max(v["spellings"].values()) for v in var)
                shown = "; ".join(" / ".join(repr(k) for k in v["spellings"]) for v in var[:3])
                issues.append({"column": name, "issue": "same value spelled differently", "rows": int(rows),
                               "detail": f"{len(var)} value{'s' if len(var) != 1 else ''} with several spellings: {shown}",
                               "fix": "use one spelling for each"})
                plan["spellings"][name] = {k: v["canonical"] for v in var for k in v["spellings"] if k != v["canonical"]}
            c["variants"] = len(var)
        elif kind == "text":
            words = present.astype(str).str.split().map(len)
            c.update(mean_words=float(words.mean()), mean_chars=float(present.astype(str).str.len().mean()))
        cols.append(c)
    dup = int(df.duplicated().sum())
    if dup:
        issues.append({"column": "(all)", "issue": "duplicate rows", "rows": dup,
                       "detail": f"{dup:,} rows repeat an earlier row exactly", "fix": "drop the repeats"})
        plan["drop_duplicates"] = True
    keyed = pd.DataFrame({n: (p.map(norm_text) if k in ("category", "text", "id") else p.astype(str))
                          for n, (k, p) in parsed.items() if k not in ("empty", "constant")})
    near = int(keyed.duplicated().sum()) - dup if len(keyed.columns) else 0
    if near > 0:
        issues.append({"column": "(all)", "issue": "near-duplicate rows", "rows": near,
                       "detail": f"{near:,} more rows repeat another once case, spaces and formats are ignored",
                       "fix": "drop after cleaning"})
    rel = relationships(parsed, max_categories)
    issues.sort(key=lambda i: -i["rows"])
    return {"rows": len(df), "columns": cols, "issues": issues, "duplicates": dup, "near_duplicates": max(near, 0),
            "relationships": rel, "plan": plan}


def relationships(parsed: dict, max_categories: int = 30) -> list[dict]:
    """Numeric pairs with |Pearson r| >= 0.7 and category pairs with Cramér's V >= 0.5, strongest first."""
    out = []
    nums = {n: p.astype(float) for n, (k, p) in parsed.items() if k == "number"}
    names = list(nums)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            both = pd.concat([nums[a], nums[b]], axis=1).dropna()
            if len(both) >= 10 and both.iloc[:, 0].std() > 0 and both.iloc[:, 1].std() > 0:
                r = float(np.corrcoef(both.iloc[:, 0], both.iloc[:, 1])[0, 1])
                if abs(r) >= 0.7:
                    out.append({"a": a, "b": b, "measure": "correlation", "value": round(r, 4), "rows": len(both)})
    cats = {n: p.map(lambda v: None if v is None else norm_text(v)) for n, (k, p) in parsed.items()
            if k in ("category", "boolean") and 2 <= p.dropna().astype(str).nunique() <= max_categories}
    names = list(cats)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            both = pd.concat([cats[a], cats[b]], axis=1).dropna()
            if len(both) >= 20:
                v = cramers_v(both.iloc[:, 0].astype(str), both.iloc[:, 1].astype(str))
                if v is not None and v >= 0.5:
                    out.append({"a": a, "b": b, "measure": "Cramér's V", "value": round(v, 4), "rows": len(both)})
    return sorted(out, key=lambda r: -abs(r["value"]))


def clean(df: pd.DataFrame, plan: dict) -> pd.DataFrame:
    """Apply a cleaning plan from ``profile``. Returns a new frame; outliers are kept (flag them, don't drop them)."""
    out = df.copy()
    for c in plan.get("strip", []):
        out[c] = out[c].map(lambda v: v.strip() if isinstance(v, str) else v)
    for c in set(plan.get("missing", [])) | set(plan.get("numbers", [])) | set(plan.get("dates", [])):
        out[c] = out[c].map(lambda v: None if is_missing(v) else v)
    for c, spell in plan.get("spellings", {}).items():
        out[c] = out[c].map(lambda v, m=spell: m.get(v, m.get(v.strip(), v)) if isinstance(v, str) else v)
    for c in plan.get("numbers", []):
        out[c] = out[c].map(to_number).astype(float)
    for c in plan.get("dates", []):
        out[c] = _parse_dates(out[c].where(out[c].notna(), ""))
    for c in plan.get("booleans", []):
        out[c] = out[c].map(to_bool).astype("boolean")
    out = out.drop(columns=[c for c in plan.get("drop_columns", []) if c in out])
    if plan.get("drop_duplicates"):
        out = out.drop_duplicates().reset_index(drop=True)
    return out


# -------------------------------------------------------------------------------------- labeling: clustering

def tokens(text) -> list[str]:
    return [t for t in _TOKEN.findall(str(text).lower()) if t not in STOPWORDS and len(t) > 2]


def tfidf(texts: list, min_df: int = 2, max_features: int = 1500, vocab: list | None = None):
    """Sublinear TF-IDF rows, L2-normalised. Returns (matrix, vocabulary, idf)."""
    docs = [tokens(t) for t in texts]
    if vocab is None:
        df_counts = Counter(t for d in docs for t in set(d))
        keep = [t for t, k in df_counts.items() if k >= min_df and k <= 0.6 * len(docs)]
        keep.sort(key=lambda t: (-df_counts[t], t))
        vocab = sorted(keep[:max_features])
        idf = np.array([math.log((1 + len(docs)) / (1 + df_counts[t])) + 1 for t in vocab])
    else:
        idf = None
    index = {t: i for i, t in enumerate(vocab)}
    X = np.zeros((len(docs), len(vocab)), dtype=np.float64)
    for r, d in enumerate(docs):
        for t, k in Counter(d).items():
            j = index.get(t)
            if j is not None:
                X[r, j] = 1 + math.log(k)
    if idf is not None:
        X *= idf
    norms = np.linalg.norm(X, axis=1, keepdims=True)
    X = np.divide(X, norms, out=np.zeros_like(X), where=norms > 0)
    return X, vocab, idf


def kmeans(X: np.ndarray, k: int, seed: int = SEED, n_init: int = 4, iters: int = 100):
    """k-means with k-means++ starts; the best of ``n_init`` runs. Returns (centers, labels, inertia)."""
    rng = np.random.default_rng(seed)
    best = None
    sq = (X ** 2).sum(1)
    for _ in range(n_init):
        centers = [X[rng.integers(len(X))]]
        for _ in range(1, k):
            d = np.min(sq[:, None] - 2 * X @ np.array(centers).T + (np.array(centers) ** 2).sum(1)[None, :], axis=1)
            d = np.clip(d, 0, None)
            p = d / d.sum() if d.sum() > 0 else np.full(len(X), 1 / len(X))
            centers.append(X[rng.choice(len(X), p=p)])
        C = np.array(centers)
        labels = np.zeros(len(X), dtype=int)
        for it in range(iters):
            dist = sq[:, None] - 2 * X @ C.T + (C ** 2).sum(1)[None, :]
            new = dist.argmin(1)
            if it and (new == labels).all():
                break
            labels = new
            for j in range(k):
                members = X[labels == j]
                C[j] = members.mean(0) if len(members) else X[rng.integers(len(X))]
        inertia = float(np.clip(sq - 2 * (X * C[labels]).sum(1) + (C[labels] ** 2).sum(1), 0, None).sum())
        if best is None or inertia < best[2]:
            best = (C.copy(), labels.copy(), inertia)
    return best


def silhouette(X: np.ndarray, labels: np.ndarray, sample: int = 1500, seed: int = SEED) -> float | None:
    """Mean silhouette on a seeded sample: near 1 is well separated, near 0 is overlapping groups."""
    if len(set(labels)) < 2:
        return None
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(X), size=min(sample, len(X)), replace=False)
    Xs, ls = X[idx], labels[idx]
    sq = (Xs ** 2).sum(1)
    D = np.sqrt(np.clip(sq[:, None] - 2 * Xs @ Xs.T + sq[None, :], 0, None))
    scores = []
    for i in range(len(Xs)):
        same = ls == ls[i]
        if same.sum() < 2:
            scores.append(0.0)
            continue
        a = D[i, same].sum() / (same.sum() - 1)
        b = min(D[i, ls == c].mean() for c in set(ls) if c != ls[i])
        scores.append((b - a) / max(a, b) if max(a, b) > 0 else 0.0)
    return float(np.mean(scores))


def choose_k(X: np.ndarray, ks=range(2, 9), seed: int = SEED) -> tuple[int, dict]:
    """The k with the best silhouette (the smaller k on a near tie, within 0.005)."""
    scores = {}
    for k in ks:
        if k >= len(X):
            break
        _, labels, _ = kmeans(X, k, seed)
        scores[k] = silhouette(X, labels, seed=seed) or -1.0
    if not scores:
        return 1, {}
    top = max(scores.values())
    return min(k for k, s in scores.items() if s >= top - 0.005), scores


def _margins(X: np.ndarray, C: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Nearest cluster, and how clearly: 1 - nearest distance / second-nearest distance (0 = on the boundary)."""
    dist = np.sqrt(np.clip((X ** 2).sum(1)[:, None] - 2 * X @ C.T + (C ** 2).sum(1)[None, :], 0, None))
    order = np.sort(dist, axis=1)
    margin = 1 - order[:, 0] / np.where(order[:, 1] > 0, order[:, 1], 1) if C.shape[0] > 1 else np.ones(len(X))
    return dist.argmin(1), margin


def _cosine_margins(X: np.ndarray, C: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """For text: the topic a row shares most words with (cosine to each center), and how clearly: the best similarity
    minus the second best (0 = no shared words, or a tie)."""
    norms = np.linalg.norm(C, axis=1, keepdims=True)
    S = X @ np.divide(C, norms, out=np.zeros_like(C), where=norms > 0).T
    order = np.sort(S, axis=1)
    margin = order[:, -1] - order[:, -2] if C.shape[0] > 1 else order[:, -1]
    return S.argmax(1), margin


# --------------------------------------------------------------------- labeling: weak supervision on text

def keyword_lfs(X: np.ndarray, labels: np.ndarray, vocab: list, names: list, per_label: int = 4) -> dict:
    """One labeling function per cluster: the words much more common inside it than outside it."""
    lfs = {}
    for j, name in enumerate(names):
        inside, outside = X[labels == j], X[labels != j]
        if not len(inside):
            continue
        rate_in = (inside > 0).mean(0)
        rate_out = (outside > 0).mean(0) if len(outside) else np.zeros(len(vocab))
        lift = rate_in - rate_out
        picks = [vocab[i] for i in np.argsort(-lift) if rate_in[i] >= 0.1 and rate_in[i] >= 2 * rate_out[i]][:per_label]
        if picks:
            lfs[name] = picks
    return lfs


def apply_lfs(texts: list, lfs: dict) -> pd.DataFrame:
    """Each labeling function's vote per row: its label when any of its keywords appears, else None (abstain)."""
    toks = [set(tokens(t)) for t in texts]
    return pd.DataFrame({f"lf_{name}": pd.Series([name if toks_i & set(words) else None for toks_i in toks], dtype=object)
                         for name, words in lfs.items()})


def lf_summary(votes: pd.DataFrame) -> pd.DataFrame:
    """Coverage (rows it labels), overlap (rows another function also labels) and conflict (rows another function
    labels differently), as shares of all rows: the usual way to judge labeling functions before trusting them."""
    rows = []
    fired = votes.notna()
    for c in votes.columns:
        others = fired.drop(columns=c)
        other_labels = votes.drop(columns=c)
        overlap = fired[c] & others.any(axis=1)
        conflict = fired[c] & (others & other_labels.ne(votes[c], axis=0)).any(axis=1)
        rows.append({"function": c, "coverage": float(fired[c].mean()), "overlap": float(overlap.mean()),
                     "conflict": float(conflict.mean())})
    return pd.DataFrame(rows)


def majority_vote(votes: pd.DataFrame) -> pd.DataFrame:
    """The label most functions vote for, its share of the votes, and whether the votes were tied or split."""
    out = []
    for _, r in votes.iterrows():
        c = Counter(v for v in r if isinstance(v, str))
        if not c:
            out.append((None, 0.0, False))
            continue
        (top, k), *rest = c.most_common()
        tied = bool(rest) and rest[0][1] == k
        out.append((None if tied else top, k / sum(c.values()), bool(rest)))
    return pd.DataFrame(out, columns=["vote", "vote_share", "conflict"], index=votes.index)


def label_text(texts: pd.Series, k: int | None = None, seed: int = SEED, fit_rows: int = 4000,
               seed_per_label: int = 5) -> dict:
    """Suggest a label set for free text and a weak label for every row.

    1. TF-IDF on the words (stopwords and words in more than 60% of rows dropped).
    2. k-means on a seeded sample of up to ``fit_rows`` rows, k by silhouette unless given; every row then goes to its
       closest topic (cosine), with a margin saying how clearly.
    3. Each cluster is named from its most distinctive words, and those words become a keyword labeling function.
    4. The functions vote; the majority is the weak label. Where none fires, the cluster is the label.
    5. Rows to label by hand first: the ones the functions disagree on or the cluster barely holds, then a seed set of
       the most typical rows of each label to confirm the schema."""
    texts = texts.fillna("").astype(str).reset_index(drop=True)
    rng = np.random.default_rng(seed)
    fit = np.sort(rng.choice(len(texts), size=min(fit_rows, len(texts)), replace=False))
    Xf, vocab, idf = tfidf(texts.iloc[fit].tolist())
    if not vocab:
        raise ValueError("the text has too few repeated words to group")
    k_scores = {}
    if k is None:
        k, k_scores = choose_k(Xf, seed=seed)
    C, fit_labels, _ = kmeans(Xf, k, seed)
    sil = silhouette(Xf, fit_labels, seed=seed)
    X, _, _ = tfidf(texts.tolist(), vocab=vocab)
    X *= idf
    norms = np.linalg.norm(X, axis=1, keepdims=True)
    X = np.divide(X, norms, out=np.zeros_like(X), where=norms > 0)
    cluster, margin = _cosine_margins(X, C)
    names, groups = [], []
    for j in range(k):
        inside = X[cluster == j]
        lift = (inside.mean(0) if len(inside) else np.zeros(len(vocab))) - X.mean(0)
        words = [vocab[i] for i in np.argsort(-lift)[:6] if lift[i] > 0]
        name = " / ".join(words[:3]) or f"group {j + 1}"
        while name in names:
            name += "'"
        names.append(name)
        members = np.where(cluster == j)[0]
        typical = members[np.argsort(-margin[members])][:3]
        groups.append({"label": name, "rows": int(len(members)), "share": float(len(members) / len(texts)),
                       "words": words, "examples": [texts.iloc[i][:160] for i in typical],
                       "cohesion": float(margin[members].mean()) if len(members) else 0.0})
    lfs = keyword_lfs(X, cluster, vocab, names)
    votes = apply_lfs(texts.tolist(), lfs)
    mv = majority_vote(votes) if len(votes.columns) else pd.DataFrame(
        {"vote": [None] * len(texts), "vote_share": 0.0, "conflict": False})
    rows = pd.DataFrame({"cluster": [names[c] for c in cluster], "margin": margin.round(4)})
    rows = pd.concat([rows, mv], axis=1)
    rows["label"] = rows["vote"].where(rows["vote"].notna(), rows["cluster"])
    rows["source"] = np.where(rows["vote"].notna(), "keywords", "cluster")
    review = rows["conflict"] | (rows["vote"].notna() & (rows["vote"] != rows["cluster"])) | (rows["margin"] < 0.05)
    rows["confidence"] = np.where(review, "review", np.where(rows["source"] == "keywords", "high", "medium"))
    queue = rows.index[review].to_numpy()
    queue = queue[np.argsort(rows.loc[queue, "margin"].to_numpy(), kind="stable")]
    seed_set = []
    for j in range(k):
        members = np.where(cluster == j)[0]
        seed_set += list(members[np.argsort(-margin[members], kind="stable")][:seed_per_label])
    return {"k": k, "k_scores": k_scores, "silhouette": sil, "groups": groups, "lfs": lfs,
            "lf_summary": lf_summary(votes) if len(votes.columns) else pd.DataFrame(), "rows": rows,
            "review": [int(i) for i in queue], "seed": [int(i) for i in seed_set], "vocabulary": len(vocab),
            "fit_rows": len(fit)}


# --------------------------------------------------------------------- labeling: tables without text

def features(df: pd.DataFrame, max_levels: int = 12) -> tuple[pd.DataFrame, list[str]]:
    """Numeric columns (read from text when needed; median-filled, standardised) and one-hot low-cardinality
    categories, scaled so a many-level category does not outweigh a number. Returns (matrix, numeric names)."""
    parts, numeric = [], []
    for name in df.columns:
        r = read_column(df[name])
        if r["kind"] == "number":
            x = r["parsed"].astype(float)
            if x.notna().sum() < 2 or x.std() == 0:
                continue
            parts.append(((x.fillna(x.median()) - x.mean()) / x.std()).rename(name))
            numeric.append(name)
        elif r["kind"] in ("category", "boolean"):
            v = r["parsed"].map(lambda t: None if t is None else norm_text(t))
            levels = v.dropna().unique()
            if 2 <= len(levels) <= max_levels:
                dummies = pd.get_dummies(v, prefix=name, prefix_sep="=").astype(float)
                parts.append(dummies / math.sqrt(len(levels) - 1))
    if not parts:
        raise ValueError("no numeric or low-cardinality columns to group on")
    return pd.concat(parts, axis=1), numeric


def robust_z(x: pd.Series) -> pd.Series:
    med = x.median()
    mad = (x - med).abs().median() * 1.4826
    return (x - med) / mad if mad > 0 else pd.Series(0.0, index=x.index)


def label_rows(df: pd.DataFrame, k: int | None = None, seed: int = SEED, fit_rows: int = 4000,
               seed_per_label: int = 5) -> dict:
    """Suggest segments for a table without text: k-means on ``features``, each segment named by what sets it apart
    ("high amount, low tenure"), rows with a robust z-score above 3.5 on any number flagged as unusual."""
    F, numeric = features(df.reset_index(drop=True))
    X = F.to_numpy()
    rng = np.random.default_rng(seed)
    fit = np.sort(rng.choice(len(X), size=min(fit_rows, len(X)), replace=False))
    k_scores = {}
    if k is None:
        k, k_scores = choose_k(X[fit], seed=seed)
    C, fit_labels, _ = kmeans(X[fit], k, seed)
    sil = silhouette(X[fit], fit_labels, seed=seed)
    cluster, margin = _margins(X, C)
    names, groups = [], []
    for j in range(k):
        members = np.where(cluster == j)[0]
        mean = F.iloc[members].mean() if len(members) else F.iloc[:0].mean()
        traits = []
        for col, v in mean.sort_values(key=lambda s: -s.abs()).items():
            if col in numeric and abs(v) >= 0.5:
                traits.append(f"{'high' if v > 0 else 'low'} {col}")
            elif col not in numeric and v * math.sqrt(max(F.filter(like=col.split('=')[0] + '=').shape[1] - 1, 1)) >= 0.6:
                traits.append(col)
            if len(traits) == 2:
                break
        name = ", ".join(traits) or "typical"
        while name in names:
            name += "'"
        names.append(name)
        typical = members[np.argsort(-margin[members], kind="stable")][:3]
        groups.append({"label": name, "rows": int(len(members)), "share": float(len(members) / len(X)),
                       "words": traits, "examples": [int(i) for i in typical],
                       "cohesion": float(margin[members].mean()) if len(members) else 0.0})
    z = pd.DataFrame({c: robust_z(read_column(df[c])["parsed"].astype(float).reset_index(drop=True)) for c in numeric})
    unusual = (z.abs().fillna(0) > 3.5).any(axis=1) if len(z.columns) else pd.Series(False, index=range(len(X)))
    why = z.abs().fillna(0).idxmax(axis=1).where(unusual) if len(z.columns) else pd.Series(None, index=range(len(X)))
    rows = pd.DataFrame({"cluster": [names[c] for c in cluster], "margin": margin.round(4),
                         "unusual": unusual.to_numpy(), "unusual_in": why.to_numpy()})
    rows["label"] = np.where(rows["unusual"], "unusual", rows["cluster"])
    review = rows["unusual"] | (rows["margin"] < 0.05)
    rows["confidence"] = np.where(review, "review", "medium")
    queue = rows.index[review].to_numpy()
    queue = queue[np.argsort(rows.loc[queue, "margin"].to_numpy(), kind="stable")]
    seed_set = []
    for j in range(k):
        members = np.where(cluster == j)[0]
        seed_set += list(members[np.argsort(-margin[members], kind="stable")][:seed_per_label])
    return {"k": k, "k_scores": k_scores, "silhouette": sil, "groups": groups, "features": list(F.columns),
            "numeric": numeric, "rows": rows, "review": [int(i) for i in queue], "seed": [int(i) for i in seed_set],
            "unusual": int(unusual.sum()), "fit_rows": len(fit)}
