# Struktur Folder, Daftar File & Contoh Kode Awal: CampusGrow-in

Dokumen acuan scaffold **V1 dengan Skema Alternatif Awal Rp0 (Zero-Cost First, Paid-Ready Later)**. PostgreSQL FTS adalah baseline tanpa biaya; `pgvector`, provider pencarian/LLM, embedding, dan gateway WA merupakan adapter yang dapat diaktifkan belakangan. Seed dan akun awal bersifat dummy lokal, bukan integrasi SIAKAD.

## 1. Pohon Direktori Monorepo Lengkap (Target Implementasi V1)

```text
CampusGrow-in/
├── pyproject.toml
├── .env.example
├── .gitignore
├── README.md
├── db/
│   ├── migrations/
│   │   ├── 001_init_v1.sql
│   │   └── 002_v2_talent_stakeholder.sql  # Rencana V2, belum dijalankan
│   └── seeds/
│       └── 001_seed_v1_dummy.sql
├── services/
│   └── engine/
│       ├── pyproject.toml
│       ├── config/
│       │   └── keywords.yaml
│       ├── src/campusgrow_engine/
│       │   ├── __init__.py
│       │   ├── config.py
│       │   ├── db.py
│       │   ├── cli.py
│       │   ├── utils/
│       │   │   ├── url_safety.py
│       │   │   ├── text_cleaner.py
│       │   │   └── pdf_meta_fallback.py
│       │   ├── embeddings/
│       │   │   └── client.py
│       │   ├── extractors/
│       │   │   ├── heuristic_meta.py
│       │   │   └── competition_llm.py
│       │   ├── crawlers/
│       │   │   ├── base.py
│       │   │   ├── jobs_karirhub.py
│       │   │   ├── jobs_public_feeds.py
│       │   │   ├── jobs_serper.py
│       │   │   ├── competitions_aggregators.py
│       │   │   ├── competitions_ddg.py
│       │   │   └── competitions_serper.py
│       │   └── notifications/
│       │       ├── renderer.py
│       │       └── sender.py
│       └── tests/
│           ├── test_url_safety.py
│           ├── test_extractor_parser.py
│           └── test_wa_renderer.py
├── apps/
│   ├── api/
│   │   ├── pyproject.toml
│   │   ├── src/campusgrow_api/
│   │   │   ├── __init__.py
│   │   │   ├── main.py
│   │   │   ├── config.py
│   │   │   ├── db.py
│   │   │   ├── deps.py
│   │   │   ├── schemas/
│   │   │   │   ├── auth.py
│   │   │   │   ├── profile.py
│   │   │   │   ├── opportunities.py
│   │   │   │   ├── chat.py
│   │   │   │   └── admin.py
│   │   │   ├── repositories/
│   │   │   │   ├── users.py
│   │   │   │   ├── jobs.py
│   │   │   │   ├── competitions.py
│   │   │   │   ├── broadcasts.py
│   │   │   │   └── sources.py
│   │   │   ├── services/
│   │   │   │   ├── hybrid_search.py
│   │   │   │   └── chat_service.py
│   │   │   └── routes/
│   │   │       ├── health.py
│   │   │       ├── auth.py
│   │   │       ├── profile.py
│   │   │       ├── jobs.py
│   │   │       ├── competitions.py
│   │   │       ├── chat.py
│   │   │       └── admin.py
│   │   └── tests/
│   │       ├── test_health.py
│   │       ├── test_feed_queries.py
│   │       ├── test_hybrid_search.py
│   │       └── test_chat_contract.py
│   └── web/
│       ├── package.json
│       ├── next.config.ts
│       ├── tsconfig.json
│       └── src/
│           ├── app/
│           │   ├── layout.tsx
│           │   ├── page.tsx
│           │   ├── login/page.tsx
│           │   ├── (student)/
│           │   │   ├── layout.tsx
│           │   │   ├── explore/page.tsx
│           │   │   ├── explore/jobs/[id]/page.tsx
│           │   │   ├── explore/competitions/[id]/page.tsx
│           │   │   ├── chat/page.tsx
│           │   │   └── profile/page.tsx
│           │   └── admin/
│           │       ├── layout.tsx
│           │       ├── competitions/page.tsx
│           │       ├── jobs/page.tsx
│           │       ├── broadcasts/page.tsx
│           │       └── sources/page.tsx
│           ├── components/
│           │   ├── opportunity-card.tsx
│           │   ├── filter-bar.tsx
│           │   ├── chat-panel.tsx
│           │   ├── tag-input.tsx
│           │   ├── broadcast-preview.tsx
│           │   └── dev-account-switcher.tsx
│           └── lib/
│               ├── api.ts
│               └── types.ts
└── docs/
    └── struktur-proyek.md
```

## 2. Tabel Kegunaan Tiap File Kunci

**Wajib V1 (Rp0)** berarti bagian inti untuk pilot lokal tanpa provider berbayar. **Adapter Opsional (Berbayar)** adalah titik integrasi yang boleh tetap nonaktif; tidak menjadikan biaya syarat menjalankan baseline.

### `db/`

| File | Kegunaan | Status |
|---|---|---|
| `migrations/001_init_v1.sql` | Tabel V1, constraint, indeks FTS dan ekstensi `vector` bila dipilih. Ikuti schema sebagai sumber kebenaran. | Wajib V1 (Rp0), kolom vector opsional |
| `migrations/002_v2_talent_stakeholder.sql` | Ekstensi dosen, discovery, opt-in, dan audit. Jangan jalankan pada pilot V1. | Adapter/fitur V2, bukan V1 |
| `seeds/001_seed_v1_dummy.sql` | Prodi, akun dummy, mahasiswa dummy, serta sumber gratis aktif dan adapter berbayar nonaktif. | Wajib V1 (Rp0) |

### `services/engine/`

| File | Kegunaan | Status |
|---|---|---|
| `pyproject.toml` | Dependensi, metadata paket engine, dan tooling Python. | Wajib V1 (Rp0) |
| `config/keywords.yaml` | Query loker, sumber publik, keyword lomba, dan pengecualian hasil. | Wajib V1 (Rp0) |
| `src/campusgrow_engine/{__init__.py,config.py,db.py,cli.py}` | Paket, konfigurasi environment, pool/akses DB, dan runner idempoten dengan advisory lock. | Wajib V1 (Rp0) |
| `utils/url_safety.py` | Canonical URL, pembatas redirect/ukuran, dan mitigasi SSRF. | Wajib V1 (Rp0) |
| `utils/text_cleaner.py` | Bersihkan teks sumber sebagai data, bukan instruksi. | Wajib V1 (Rp0) |
| `utils/pdf_meta_fallback.py` | Fallback metadata/teks PDF tipis dengan batas halaman. | Wajib V1 (Rp0) |
| `embeddings/client.py` | Embedding hanya saat diaktifkan dan hash konten berubah. | Adapter Opsional (Berbayar); Ollama/CPU lokal dapat gratis |
| `extractors/heuristic_meta.py` | Metadata JSON-LD/OpenGraph sebelum LLM. | Wajib V1 (Rp0) |
| `extractors/competition_llm.py` | Ekstraksi lomba terstruktur; confidence/bukti menentukan draft atau publish. | Wajib V1 (Rp0) dengan Ollama/free-tier; provider berbayar opsional |
| `crawlers/base.py` | Kontrak crawler, fetch aman, dan batas request. | Wajib V1 (Rp0) |
| `crawlers/jobs_karirhub.py` | Data lowongan dari JSON publik Karirhub. | Wajib V1 (Rp0) |
| `crawlers/jobs_public_feeds.py` | RSS/WP-JSON/JSON-LD publik. | Wajib V1 (Rp0) |
| `crawlers/jobs_serper.py` | Google Jobs/Search API untuk cakupan komersial. | Adapter Opsional (Berbayar), nonaktif awal |
| `crawlers/competitions_aggregators.py` | Agregator lomba dan sumber publik. | Wajib V1 (Rp0) |
| `crawlers/competitions_ddg.py` | Discovery keyword lewat `ddg_free`, dengan jeda dan cache. | Wajib V1 (Rp0) |
| `crawlers/competitions_serper.py` | Search API berbayar sebagai provider alternatif. | Adapter Opsional (Berbayar), nonaktif awal |
| `notifications/renderer.py` | Render pesan dari data lomba, sembunyikan field opsional kosong. | Wajib V1 (Rp0) |
| `notifications/sender.py` | Mode manual/share link; adapter Telegram atau gateway. | Wajib V1 (Rp0) untuk manual; gateway berbayar opsional |
| `tests/*.py` | Uji SSRF, parser ekstraktor, dan kontrak render WA. | Wajib V1 (Rp0) |

### `apps/api/`

| File | Kegunaan | Status |
|---|---|---|
| `pyproject.toml` | Dependensi API dan workspace dependency engine. | Wajib V1 (Rp0) |
| `src/campusgrow_api/{__init__.py,main.py,config.py,db.py,deps.py}` | App/lifespan, konfigurasi, DB, dan dependency auth/role. | Wajib V1 (Rp0) |
| `schemas/*.py` | Kontrak validasi request/response auth, profil, peluang, chat, dan admin. | Wajib V1 (Rp0) |
| `repositories/{users,jobs,competitions,broadcasts,sources}.py` | Query SQL terparameterisasi ke schema bersama. | Wajib V1 (Rp0) |
| `services/hybrid_search.py` | FTS baseline; FTS + cosine exact saat embedding tersedia. | Wajib V1 (Rp0) untuk FTS; vector opsional |
| `services/chat_service.py` | Chat read-only, intent/fungsi allowlist, hasil selalu dari DB. | Wajib V1 (Rp0) dengan template/Ollama; API LLM berbayar opsional |
| `routes/health.py` | Pemeriksaan API dan DB. | Wajib V1 (Rp0) |
| `routes/auth.py`, `profile.py` | Session dan profil mandiri dengan field akademik read-only. | Wajib V1 (Rp0) |
| `routes/jobs.py`, `competitions.py` | Feed/filter SQL peluang aktif. | Wajib V1 (Rp0) |
| `routes/chat.py` | Endpoint chat V1 dengan pencarian yang diizinkan. | Wajib V1 (Rp0) |
| `routes/admin.py` | Kurasi peluang, ekstraksi Quick-Paste, broadcast, dan status sumber. | Wajib V1 (Rp0) |
| `tests/*.py` | Uji health, query feed, retrieval, dan kontrak chat. | Wajib V1 (Rp0) |

### `apps/web/`

| File | Kegunaan | Status |
|---|---|---|
| `package.json`, `tsconfig.json` | Dependensi dan konfigurasi TypeScript Next.js. | Wajib V1 (Rp0) |
| `next.config.ts` | Proxy same-origin ke API internal. | Wajib V1 (Rp0) |
| `src/app/layout.tsx`, `page.tsx`, `login/page.tsx` | Shell, halaman awal, dan login. | Wajib V1 (Rp0) |
| `src/app/(student)/**` | Feed/detail peluang, chat, dan profil mahasiswa. | Wajib V1 (Rp0) |
| `src/app/admin/**` | Panel CDC untuk peluang, broadcast, dan sumber crawler. | Wajib V1 (Rp0) |
| `src/components/*.tsx` | Komponen peluang, filter, chat, tag, broadcast, serta switcher akun dev. | Wajib V1 (Rp0); switcher hanya development |
| `src/lib/api.ts`, `types.ts` | Client API dan tipe kontrak UI. | Wajib V1 (Rp0) |

## 3. Contoh Awal Isi File Fondasi (Skeleton Acuan Implementasi)

Contoh di bawah adalah isi acuan, bukan file kode yang dibuat di luar dokumen ini. Versi paket dapat diselaraskan saat scaffold dan lockfile disiapkan.

### (a) Root `pyproject.toml`

```toml
[tool.uv.workspace]
members = ["apps/api", "services/engine"]

[tool.ruff]
line-length = 100
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B"]

[tool.pytest.ini_options]
testpaths = ["apps/api/tests", "services/engine/tests"]
addopts = "-ra"
```

### (b) `services/engine/pyproject.toml`

```toml
[project]
name = "campusgrow-engine"
version = "0.1.0"
description = "Crawler dan worker CampusGrow-in"
requires-python = ">=3.12,<3.13"
dependencies = [
  "httpx>=0.27",
  "loguru>=0.7",
  "openai>=1.40",
  "pypdf>=4.0",
  "psycopg[binary,pool]>=3.2",
  "pgvector>=0.3",
  "pydantic>=2.8",
  "pyyaml>=6.0",
  "trafilatura>=1.12",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/campusgrow_engine"]
```

### (b) `apps/api/pyproject.toml`

```toml
[project]
name = "campusgrow-api"
version = "0.1.0"
description = "API internal CampusGrow-in"
requires-python = ">=3.12,<3.13"
dependencies = [
  "campusgrow-engine>=0.1.0",
  "fastapi>=0.115",
  "psycopg[binary,pool]>=3.2",
  "pgvector>=0.3",
  "pydantic-settings>=2.5",
  "uvicorn[standard]>=0.30",
]

[tool.uv.sources]
campusgrow-engine = { workspace = true }

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/campusgrow_api"]
```

### (c) `services/engine/config/keywords.yaml`

```yaml
jobs_queries:
  - "magang mahasiswa indonesia"
  - "internship indonesia"
  - "fresh graduate indonesia"
  - "entry level indonesia"
  - "data analyst intern indonesia"
  - "software engineer intern indonesia"
  - "marketing intern indonesia"

public_feeds:
  - slug: karirhub
    kind: json_api
    url: "https://karirhub.kemnaker.go.id/"
    enabled: true
  - slug: cdc-rss
    kind: rss
    url: "https://cdc.example.ac.id/feed"
    enabled: false # Ganti dengan feed CDC yang telah diverifikasi.
  - slug: public-jsonld
    kind: jsonld
    enabled: true

competition_negative_terms:
  - "-pemenang"
  - '-"juara 1"'
  - '-"selamat kepada"'
  - '-"khusus siswa"'
  - '-"khusus SMA"'
  - '-"khusus SMP"'

competition_keyword_groups:
  umum_nasional:
    - '"lomba mahasiswa" pendaftaran nasional'
    - '"kompetisi mahasiswa" nasional "open registration"'
  teknologi_it_data:
    - '(hackathon OR "CTF" OR "data science competition") mahasiswa pendaftaran'
    - '"competitive programming" mahasiswa lomba'
  bisnis_ekonomi:
    - '("business plan competition" OR "business case competition") mahasiswa'
  riset_lkti_esai:
    - '("LKTI nasional" OR "essay competition" OR "call for paper") mahasiswa'
  desain_media_debat:
    - '("lomba UI/UX" OR "poster competition" OR "debat mahasiswa") nasional'
  sains_teknik_hukum:
    - '("kompetisi robotika" OR "moot court" OR "engineering competition") mahasiswa'
  dork_panitia:
    - '(site:linktr.ee OR site:s.id OR filetype:pdf) (guidebook OR juknis) "lomba mahasiswa"'
```

### (d) `services/engine/src/campusgrow_engine/db.py`

```python
from collections.abc import Iterator
from contextlib import contextmanager
import os

from pgvector.psycopg import register_vector
from psycopg import Connection
from psycopg_pool import ConnectionPool


DB_LOCK_TIMEOUT_MS = int(os.getenv("DB_LOCK_TIMEOUT_MS", "5000"))
DB_STATEMENT_TIMEOUT_MS = int(os.getenv("DB_STATEMENT_TIMEOUT_MS", "30000"))


def _configure_connection(conn: Connection) -> None:
    # Aman bila ekstensi vector belum dipasang pada mode FTS Rp0.
    try:
        register_vector(conn)
    except Exception as exc:
        if "vector" not in str(exc).lower():
            raise


def open_pool(database_url: str) -> ConnectionPool:
    return ConnectionPool(
        conninfo=database_url,
        min_size=1,
        max_size=5,
        kwargs={"autocommit": False},
        configure=_configure_connection,
        open=True,
    )


@contextmanager
def transaction(pool: ConnectionPool) -> Iterator[Connection]:
    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SELECT set_config('lock_timeout', %s, true)", (f"{DB_LOCK_TIMEOUT_MS}ms",))
            conn.execute(
                "SELECT set_config('statement_timeout', %s, true)",
                (f"{DB_STATEMENT_TIMEOUT_MS}ms",),
            )
            yield conn


def pg_try_advisory_lock(conn: Connection, lock_key: int) -> bool:
    row = conn.execute("SELECT pg_try_advisory_lock(%s)", (lock_key,)).fetchone()
    return bool(row[0])
```

### (e) `apps/api/src/campusgrow_api/services/hybrid_search.py`

```python
from collections.abc import Sequence

from psycopg import Connection
from psycopg.rows import dict_row


def search_competitions(
    conn: Connection,
    query: str,
    query_embedding: Sequence[float] | None = None,
    limit: int = 20,
) -> list[dict[str, object]]:
    if query_embedding is None:
        sql = """
            SELECT id, title, content,
                   ts_rank_cd(search_tsv, websearch_to_tsquery('simple', %s)) AS score
            FROM competitions
            WHERE status = 'published'
              AND campus_eligible
              AND (opens_at IS NULL OR opens_at <= now())
              AND deadline_at > now()
              AND search_tsv @@ websearch_to_tsquery('simple', %s)
            ORDER BY score DESC, deadline_at ASC
            LIMIT %s
        """
        with conn.cursor(row_factory=dict_row) as cur:
            rows = cur.execute(sql, (query, query, limit)).fetchall()
    else:
        sql = """
            SELECT id, title, content,
                   ts_rank_cd(search_tsv, websearch_to_tsquery('simple', %s)) AS fts_score,
                   CASE WHEN embedding IS NULL THEN 0.0
                        ELSE 1.0 - (embedding <=> %s::vector) END AS cosine_score
            FROM competitions
            WHERE status = 'published'
              AND campus_eligible
              AND (opens_at IS NULL OR opens_at <= now())
              AND deadline_at > now()
            ORDER BY (0.5 * ts_rank_cd(search_tsv, websearch_to_tsquery('simple', %s))
                      + 0.5 * CASE WHEN embedding IS NULL THEN 0.0
                                   ELSE 1.0 - (embedding <=> %s::vector) END) DESC,
                     deadline_at ASC
            LIMIT %s
        """
        vector = list(query_embedding)
        with conn.cursor(row_factory=dict_row) as cur:
            rows = cur.execute(sql, (query, vector, query, vector, limit)).fetchall()

    return [dict(row) for row in rows]
```

Saat embedding tidak tersedia, cabang pertama hanya menyaring dengan `search_tsv @@ websearch_to_tsquery('simple', %s)`. Cabang hybrid memakai FTS dan cosine `<=>`; tipe/ukuran embedding harus sama dengan schema.

### (f) `apps/api/src/campusgrow_api/main.py`

```python
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI

from campusgrow_api.config import settings
from campusgrow_api.db import open_pool
from campusgrow_api.routes import admin, auth, chat, competitions, health, jobs, profile


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    pool = open_pool(settings.database_url)
    app.state.db_pool = pool
    try:
        yield
    finally:
        pool.close()


app = FastAPI(title="CampusGrow-in API", lifespan=lifespan)

for router in (health.router, auth.router, profile.router, jobs.router,
               competitions.router, chat.router, admin.router):
    app.include_router(router, prefix="/api/v1")
```

### (g) `apps/web/next.config.ts`

```typescript
import type { NextConfig } from "next";

const apiOrigin = process.env.INTERNAL_API_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  async rewrites() {
    return [
      {
        source: "/api/v1/:path*",
        destination: `${apiOrigin}/api/v1/:path*`,
      },
    ];
  },
};

export default nextConfig;
```

## Catatan Implementasi

- Migrasi V1 harus mencerminkan `docs/database-schema.md`; schema bersama tetap satu sumber kebenaran. Migrasi V2 disimpan sebagai rencana dan tidak dijalankan dalam pilot.
- Crawler menghormati sumber publik, rate limit, `robots.txt`, batas redirect/ukuran, dan tidak melewati login, CAPTCHA, atau anti-bot. Cache `crawl_seen_urls` sebelum fetch/LLM.
- Lomba yang belum memenuhi keyakinan/syarat publikasi disimpan sebagai `draft`; AI Chat hanya menjalankan fungsi baca yang diizinkan dan kartu respons berasal dari DB.
- Broadcast default `manual`; pengiriman bot tidak membaca pesan grup. Timeout pengiriman yang hasilnya ambigu tidak di-retry otomatis.
- `pgvector` opsional perlu dipasang bila memilih embedding. Bila tidak, `EMBEDDING_ENABLED=false` dan FTS PostgreSQL menjadi jalur pencarian V1.
