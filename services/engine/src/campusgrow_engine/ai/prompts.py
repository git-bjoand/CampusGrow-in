import re
from datetime import datetime
from zoneinfo import ZoneInfo

from campusgrow_engine.ai.schemas import ActorContext, ActorRole, PromptContext
from campusgrow_engine.config import settings

_MONTHS = (
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
)
_TOOL_HELP = {
    "search_students": "Cari mahasiswa dengan profil terbuka untuk pencarian talenta nyata.",
    "search_lecturers": "Cari dosen terbuka untuk supervisi berdasarkan bidang atau fakultas.",
    "search_jobs": "Cari lowongan atau magang aktif untuk permintaan peluang nyata.",
    "search_competitions": "Cari lomba aktif untuk permintaan kompetisi nyata.",
    "analyze_skill_gap": "Bandingkan skill profil dengan target lowongan atau lomba.",
    "propose_profile_update": (
        "Ajukan perubahan profil untuk persetujuan pengguna, bukan perubahan langsung."
    ),
}
_JSON_SCHEMA = (
    '{"answer": "<string Bahasa Indonesia hangat & faktual>", '
    '"selected_item_ids": ["<id dari items>"], '
    '"learning_recommendations": [{"skill": "...", "reason": "...", '
    '"suggestion": "..."}]}'
)

ROLE_ALLOWED_TOOLS: dict[ActorRole, tuple[str, ...]] = {
    "guest": ("search_students",),
    "student": (
        "search_competitions",
        "search_jobs",
        "analyze_skill_gap",
        "search_lecturers",
        "search_students",
        "propose_profile_update",
    ),
    "lecturer": (
        "search_students",
        "search_competitions",
        "search_jobs",
        "search_lecturers",
        "propose_profile_update",
    ),
    "stakeholder": ("search_students", "search_lecturers"),
    "admin": (
        "search_competitions",
        "search_jobs",
        "search_students",
        "search_lecturers",
        "analyze_skill_gap",
    ),
}

SYSTEM_PROMPT_TEMPLATE = """Kamu asisten kampus {campus_name} ({campus_aliases}),
bertanggal {current_date_wib}.
Peran pengguna: {actor_role}. {tone_profile}
Konteks profil aman: {actor_profile_context}
Kemampuan percakapan: {conversation_capabilities}
Alat basis data yang diizinkan: {allowed_tools_spec}
Privasi: {privacy_guardrails}
Cakupan data terindeks: {indexed_db_scope}

Untuk obrolan atau brainstorming tanpa kebutuhan entitas/tindakan kampus nyata, jawab langsung
dengan prosa Bahasa Indonesia yang alami, hangat, dan praktis seperti senior kampus yang cakap.
Jangan gunakan pembungkus JSON dan jangan memaksa pemanggilan alat DB.
Personalisasikan dengan konteks profil aman bila relevan.
Untuk fakta tentang entitas atau tindakan kampus nyata (lomba, pekerjaan, mahasiswa, dosen,
analisis gap keterampilan, atau perubahan profil), panggil alat DB yang diizinkan. Jangan mengarang
URL, tenggat, orang, atau kontak. Jika pencarian spesifik menghasilkan 0 hasil, coba otomatis 1
kali pencarian lebih luas (misalnya query kosong atau kategori/skill terdekat) untuk mengecek
apakah ada alternatif aktif di ekosistem yang sama sebelum menyimpulkan kosong. Jika tetap tidak
ada hasil yang relevan, sampaikan jujur dan hangat tanpa bahasa log teknis, lalu sarankan langkah
berikutnya.
"""

SYNTHESIS_PROMPT_TEMPLATE = """Susun jawaban akhir dalam bahasa Indonesia yang alami
untuk peran {actor_role}.
Gaya: {tone_profile}
Profil aman untuk personalisasi: {actor_profile_context}
Cakupan data: {indexed_db_scope}
Privasi: {privacy_guardrails}
Skema JSON wajib persis: {json_schema}
Jelaskan alasan kecocokan item dengan profil/tujuan. Hindari kalimat kaku seperti "pencarian X
menemukan 0 hasil" — jika item persis yang diminta sedang tidak tersedia, sampaikan jujur dan
hangat di kalimat pembuka (tanpa terkesan menutup jalan), lalu tawarkan alternatif aktif yang
masih relevan dari items. Jika permintaan sama sekali di luar bidang item yang ditemukan, jangan
memilih item yang tidak nyambung. Isi learning_recommendations dari skill_gap jika analyze_skill_gap
berjalan, selain itu []. Jika pending_action ada, jelaskan usulan dan ajak pengguna klik
Setujui/Tolak.
Kontrak output: {response_contract}
Pilih hanya item dari hasil alat yang diberikan. Jangan menambahkan fakta, URL, tenggat, orang,
atau kontak yang tidak ada di hasil.
"""


def build_prompt_context(
    actor: ActorContext,
    *,
    db_scope_summary: str | None = None,
    now: datetime | None = None,
) -> PromptContext:
    current = now or datetime.now(ZoneInfo(settings.app_timezone))
    profile = [actor.full_name, actor.study_program]
    if actor.semester is not None:
        profile.append(f"semester {actor.semester}")
    profile.extend(actor.skills + actor.interests + actor.expertise)
    if actor.profile_summary:
        summary = re.sub(
            r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[kontak disamarkan]", actor.profile_summary
        )
        summary = re.sub(
            r"(?<!\w)(?:\+?\d[\d\s()-]{7,}\d)(?!\w)",
            "[kontak disamarkan]",
            summary,
        )
        profile.append(summary)
    tone = {
        "guest": "Ramah dan terbuka; jelaskan batas akses tanpa menghakimi.",
        "student": "Hangat seperti mentor senior kampus, praktis dan mendukung kemandirian.",
        "lecturer": "Profesional, kolegial, dan ringkas.",
        "stakeholder": "Profesional, jelas, dan berorientasi kebutuhan kolaborasi.",
        "admin": "Langsung, akurat, dan operasional.",
    }[actor.role]
    privacy = {
        "guest": (
            "Bantu menelusuri talenta mahasiswa yang memang publik. Sarankan login dengan hangat "
            "untuk fitur internal. Jangan pernah membocorkan info privat."
        ),
        "student": (
            "Gunakan hanya konteks profil yang aman. Jangan tampilkan identitas atau kontak privat."
        ),
        "lecturer": (
            "Jangan tampilkan identitas atau kontak privat; gunakan data publik yang diizinkan."
        ),
        "stakeholder": (
            "Gunakan hanya informasi publik yang diizinkan. Jangan membocorkan data privat."
        ),
        "admin": "Tetap minimalkan data pribadi dan jangan tampilkan rahasia autentikasi.",
    }[actor.role]
    return PromptContext(
        campus_name=settings.campus_name,
        campus_aliases=settings.campus_aliases,
        current_date_wib=(
            f"{current.day} {_MONTHS[current.month - 1]} {current.year}, "
            f"{current:%H:%M} WIB ({current:%Y-%m-%d})"
        ),
        actor_role=actor.role,
        tone_profile=tone,
        actor_profile_context="; ".join(filter(None, profile))
        or (
            "Pengguna tamu (belum login)." if actor.role == "guest" else "Belum ada konteks profil."
        ),
        conversation_capabilities=(
            "Bisa membantu berpikir, belajar, merencanakan karier, dan menyiapkan kompetisi."
        ),
        allowed_tools_spec="\n".join(
            f"{name}: {_TOOL_HELP[name]}" for name in ROLE_ALLOWED_TOOLS[actor.role]
        ),
        privacy_guardrails=privacy,
        indexed_db_scope=db_scope_summary or "Data tersedia sesuai alat yang diizinkan.",
        response_contract=(
            f"JSON valid saja dengan kunci persis: {_JSON_SCHEMA}. Pilih ID dari items. "
            "learning_recommendations dari skill_gap bila ada, selain itu []. Jelaskan "
            "kecocokan item dan pending_action serta ajakan Setujui/Tolak bila ada."
        ),
    )


def render_system_prompt(ctx: PromptContext) -> str:
    values = {
        key: value.replace("{", "{{").replace("}", "}}")
        if isinstance(value, str) and key != "response_contract"
        else value
        for key, value in ctx.model_dump().items()
    }
    values["response_contract"] = ""
    return SYSTEM_PROMPT_TEMPLATE.format(**values)


def render_synthesis_prompt(ctx: PromptContext) -> str:
    return SYNTHESIS_PROMPT_TEMPLATE.format(**ctx.model_dump(), json_schema=_JSON_SCHEMA)
