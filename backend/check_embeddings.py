"""Encode the Phase 1 fixture offline and prepare a disposable pgvector check."""
import json
import math
import os
import resource
import sys
from pathlib import Path
from time import perf_counter

REVISION = "5617a9f61b028005a4858fdac845db406aefb181"
TEXTS = [
    "Crew members can download a PDF payslip from the payroll screen.",
    "The maintenance planner lists upcoming engine inspections.",
    "Where can I get my salary slip?",
]
OUTPUT = Path(__file__).resolve().parents[1] / "reports/private/embedding-check.sql"


def fixture_sql(vectors):
    if len(vectors) != 3:
        raise ValueError("Expected two passages and one query")
    literals = []
    for vector in vectors:
        values = [float(value) for value in vector]
        if len(values) != 1024 or not all(map(math.isfinite, values)) or not any(values):
            raise ValueError("Expected a finite, nonzero 1024-dimensional vector")
        literals.append(json.dumps(values, separators=(",", ":")))
    first, second, query = literals
    return f"""begin;
set local search_path = pg_catalog, extensions, public;
create temporary table pilot_retrieval (
    passage text primary key, embedding vector(1024) not null
) on commit drop;
insert into pg_temp.pilot_retrieval values ('A', '{first}'), ('B', '{second}');
with started as materialized (select clock_timestamp() as t),
ranked as materialized (
    select passage, embedding <=> '{query}'::vector(1024) as distance, started.t
    from pg_temp.pilot_retrieval cross join started
)
select array_agg(passage order by distance, passage) as ranked_ids,
       min(distance) filter (where passage = 'A') < min(distance) filter (where passage = 'B') as passed,
       extract(epoch from clock_timestamp() - min(t)) * 1000 as query_ms
from ranked;
commit;
"""


def main():
    from .app.settings import has_model_files

    if os.getenv("BGE_REVISION") != REVISION:
        raise SystemExit(f"Set BGE_REVISION to {REVISION}")
    cache = os.getenv("BGE_CACHE_DIR", "").strip()
    if not cache:
        raise SystemExit("Set BGE_CACHE_DIR to the parent of the revision folder")
    folder = Path(cache).expanduser() / REVISION
    if not has_model_files(folder):
        raise SystemExit("Model files missing for the pinned BGE revision")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as error:
        raise SystemExit("Install the optional embedding dependencies first") from error

    start = perf_counter()
    model = SentenceTransformer(str(folder), device="cpu", local_files_only=True, trust_remote_code=False)
    loaded = perf_counter()
    vectors = model.encode(TEXTS, normalize_embeddings=True, show_progress_bar=False)
    encoded = perf_counter()
    sql = fixture_sql(vectors)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(sql)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_mib = peak / (1024 ** 2 if sys.platform == "darwin" else 1024)
    print(f"BAAI/bge-m3 {REVISION} | 3 x 1024 finite, nonzero vectors")
    print(f"Load {loaded-start:.3f}s | encode {encoded-loaded:.3f}s | peak RSS {peak_mib:.1f} MiB")
    print("Run reports/private/embedding-check.sql in the development SQL Editor to verify ranking.")


if __name__ == "__main__":
    main()
