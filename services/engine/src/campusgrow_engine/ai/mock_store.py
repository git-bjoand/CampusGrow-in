"""Synthetic local seed store. All records are fabricated test fixtures."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from campusgrow_engine.ai.retrieval import _profile_fields
from campusgrow_engine.ai.schemas import (
    ChatCompetitionItem,
    ChatJobItem,
    ChatLecturerItem,
    ChatStudentItem,
    PendingAction,
    StudentProfilePatch,
)


class MockSeedStore:
    def __init__(self):
        self.raw_students = [
            {
                "id": "stu-01",
                "name": "Alya Pratama",
                "study_program": "Informatika",
                "semester": 5,
                "skills": ["Python", "SQL", "machine learning"],
                "interests": ["data", "AI"],
                "nim": "DUMMY26001",
                "email": "alya@example.test",
                "open": True,
                "show": True,
                "wa": "+62000000001",
                "profile_items": [
                    {
                        "type": "project",
                        "title": "Analisis kualitas air",
                        "project_url": "https://example.test/portfolio/air",
                    }
                ],
            },
            {
                "id": "stu-02",
                "name": "Bima Saputra",
                "study_program": "Sistem Informasi",
                "semester": 6,
                "skills": ["SQL", "Figma", "product research"],
                "interests": ["produk", "UX"],
                "nim": "DUMMY26002",
                "email": "bima@example.test",
                "open": True,
                "show": False,
                "wa": "+62000000002",
                "profile_items": [],
            },
            {
                "id": "stu-03",
                "name": "Citra Wulandari",
                "study_program": "Manajemen",
                "semester": 4,
                "skills": ["Excel", "riset pasar"],
                "interests": ["wirausaha", "keuangan"],
                "nim": "DUMMY26003",
                "email": "citra@example.test",
                "open": True,
                "show": False,
                "wa": None,
                "profile_items": [],
            },
            {
                "id": "stu-04",
                "name": "Danu Firmansyah",
                "study_program": "Ilmu Komunikasi",
                "semester": 7,
                "skills": ["penulisan", "produksi konten"],
                "interests": ["media"],
                "nim": "DUMMY26004",
                "email": "danu@example.test",
                "open": True,
                "show": True,
                "wa": "+62000000004",
                "profile_items": [],
            },
            {
                "id": "stu-05",
                "name": "Eka Ramadhan",
                "study_program": "Hukum",
                "semester": 3,
                "skills": ["riset hukum"],
                "interests": ["kebijakan"],
                "nim": "DUMMY26005",
                "email": "eka@example.test",
                "open": False,
                "show": True,
                "wa": "+62000000005",
                "profile_items": [],
            },
            {
                "id": "stu-06",
                "name": "Farah Nabila",
                "study_program": "Teknik Industri",
                "semester": 2,
                "skills": ["Excel", "analisis proses"],
                "interests": ["logistik", "data"],
                "nim": "DUMMY26006",
                "email": "farah@example.test",
                "open": True,
                "show": False,
                "wa": None,
                "profile_items": [],
            },
        ]
        self.raw_lecturers = [
            {
                "id": "lec-01",
                "name": "Dr. Ratih",
                "faculty": "Fakultas Teknik",
                "expertise": ["AI", "machine learning"],
                "open": True,
            },
            {
                "id": "lec-02",
                "name": "Dr. Bagus",
                "faculty": "Fakultas Ekonomi dan Bisnis",
                "expertise": ["bisnis", "kewirausahaan"],
                "open": True,
            },
            {
                "id": "lec-03",
                "name": "Dr. Sari",
                "faculty": "Fakultas Teknik",
                "expertise": ["robotika"],
                "open": False,
            },
        ]
        self.raw_competitions = [
            {
                "id": "comp-01",
                "title": "Tantangan Inovasi Pertanian",
                "organizer": "IPB Demo",
                "summary": "Rancang solusi teknologi untuk pangan berkelanjutan.",
                "tags": ["teknologi", "inovasi", "pertanian"],
                "team": "team",
                "status": "published",
            },
            {
                "id": "comp-02",
                "title": "Lomba Karya Tulis Riset Pangan",
                "organizer": "Forum Riset Kampus",
                "summary": "Kompetisi riset dan karya tulis bidang pangan.",
                "tags": ["riset", "pangan", "kti"],
                "team": "both",
                "status": "published",
            },
            {
                "id": "comp-03",
                "title": "Kompetisi Desain Media Edukasi",
                "organizer": "Kreasi Nusantara",
                "summary": "Buat media edukasi untuk masyarakat.",
                "tags": ["desain", "media"],
                "team": "individual",
                "status": "published",
            },
            {
                "id": "comp-04",
                "title": "Lomba AI Internal Draft",
                "organizer": "Demo",
                "summary": "Belum dipublikasikan.",
                "tags": ["AI"],
                "team": "team",
                "status": "draft",
            },
        ]
        self.raw_jobs = [
            {
                "id": "job-01",
                "title": "Magang Data Analyst",
                "company": "Contoh Labs",
                "kind": "internship",
                "mode": "hybrid",
                "tags": ["Python", "SQL", "data"],
            },
            {
                "id": "job-02",
                "title": "Junior Product Associate",
                "company": "Simulasi Digital",
                "kind": "job",
                "mode": "remote",
                "tags": ["produk", "research"],
            },
            {
                "id": "job-03",
                "title": "Magang Agritech Operations",
                "company": "Tani Demo",
                "kind": "internship",
                "mode": "onsite",
                "tags": ["pertanian", "Excel", "operasi"],
            },
            {
                "id": "job-04",
                "title": "Software Engineer",
                "company": "Kreasi Data",
                "kind": "job",
                "mode": "hybrid",
                "tags": ["Python", "API", "machine learning"],
            },
        ]
        self.pending_actions: list[PendingAction] = []

    @staticmethod
    def _score(query: str, values: list[str]) -> int:
        terms = set(query.lower().split())
        return sum(1 for term in terms if any(term in str(value).lower() for value in values))

    def get_tags_for_targets(self, target_type, item_ids):
        rows = self.raw_jobs if target_type == "job" else self.raw_competitions
        return {row["id"]: list(row.get("tags", [])) for row in rows if row["id"] in item_ids}

    def search_students(
        self,
        query,
        *,
        query_vec=None,
        actor_role="student",
        limit=10,
        study_program=None,
        skills=None,
    ):
        rows = [
            r
            for r in self.raw_students
            if r["open"]
            and (not study_program or study_program.lower() in r["study_program"].lower())
            and (not skills or set(s.lower() for s in skills) & set(s.lower() for s in r["skills"]))
        ]
        rows.sort(
            key=lambda r: self._score(
                query, [r["name"], r["study_program"], *r["skills"], *r["interests"]]
            ),
            reverse=True,
        )
        result = []
        for r in rows[: min(max(limit, 1), 5 if actor_role == "guest" else 50)]:
            exp, links = _profile_fields(r["profile_items"])
            result.append(
                ChatStudentItem(
                    type="student",
                    id=r["id"],
                    name=r["name"],
                    study_program=r["study_program"],
                    semester=r["semester"],
                    skills=list(r["skills"]),
                    experiences=exp,
                    portfolio_links=links,
                    public_contact=r["wa"] if r["show"] else None,
                )
            )
        return result

    def search_lecturers(self, query, *, query_vec=None, limit=10, open_only=True):
        rows = [r for r in self.raw_lecturers if r["open"]]
        rows.sort(key=lambda r: self._score(query, [r["name"], *r["expertise"]]), reverse=True)
        return [
            ChatLecturerItem(
                type="lecturer",
                id=r["id"],
                name=r["name"],
                faculty=r["faculty"] or "Kampus",
                expertise=r["expertise"],
                open_to_supervision=True,
            )
            for r in rows[:limit]
        ]

    def search_jobs(self, query, *, query_vec=None, limit=10, kind=None, work_mode=None):
        rows = [
            r
            for r in self.raw_jobs
            if (not kind or r["kind"] == kind) and (not work_mode or r["mode"] == work_mode)
        ]
        rows.sort(
            key=lambda r: self._score(query, [r["title"], r["company"], *r["tags"]]), reverse=True
        )
        return [
            ChatJobItem(
                type="job",
                id=r["id"],
                title=r["title"],
                company=r["company"],
                kind=r["kind"],
                work_mode=r["mode"],
                platform_origin="Mock seed",
                duration_or_location="Indonesia",
                application_url="https://example.test/apply/" + r["id"],
            )
            for r in rows[:limit]
        ]

    def search_competitions(
        self, query, *, query_vec=None, limit=10, category=None, team_mode=None
    ):
        rows = [
            r
            for r in self.raw_competitions
            if r["status"] == "published" and (not team_mode or r["team"] == team_mode)
        ]
        rows.sort(key=lambda r: self._score(query, [r["title"], *r["tags"]]), reverse=True)
        modes = {"individual": "Individu", "team": "Tim", "both": "Individu / Tim"}
        now = datetime.now(UTC)
        return [
            ChatCompetitionItem(
                type="competition",
                id=r["id"],
                title=r["title"],
                organizer=r["organizer"],
                summary=r["summary"],
                deadline_at=(now + timedelta(days=20 + i)).isoformat(),
                deadline_label=(now + timedelta(days=20 + i)).strftime("%d %b %Y"),
                team_mode_label=modes[r["team"]],
                fee_text="Lihat detail",
                registration_url="https://example.test/register/" + r["id"],
            )
            for i, r in enumerate(rows[:limit])
        ]

    def create_pending_profile_action(self, user_id, title, summary, proposed_payload):
        payload = (
            proposed_payload
            if isinstance(proposed_payload, StudentProfilePatch)
            else StudentProfilePatch.model_validate(proposed_payload)
        )
        action = PendingAction(
            id=str(uuid4()),
            action_type="update_profile",
            title=title,
            summary=summary,
            proposed_payload=payload,
            status="pending",
        )
        self.pending_actions.append(action)
        return action

    def get_db_scope_summary(self):
        return "Mock seed: 3 lomba aktif, 4 lowongan, 5 mahasiswa terbuka, 2 dosen terbuka."
