import type {
  AuthUser,
  ChatItem,
  ChatRequest,
  ChatResponse,
  CompetitionRecord,
  JobRecord,
  LecturerProfile,
  LoginRequest,
  StudentProfile,
  StudentProfilePatch,
  UserRole,
} from "./types";
import { DEMO_USERS, INITIAL_OPT_IN_LECTURERS, INITIAL_OPT_IN_STUDENTS } from "./mock-data";

/**
 * Toggle mode integrasi API:
 * - Default: "mock" (data ringan in-memory sesuai seed & Figma, fokus frontend-first).
 * - Set NEXT_PUBLIC_API_MODE=live untuk memanggil endpoint FastAPI same-origin (/api/v1/*)
 *   yang otomatis di-proxy lewat next.config.ts rewrites ke INTERNAL_API_URL.
 */
export const API_MODE: "mock" | "live" =
  process.env.NEXT_PUBLIC_API_MODE === "live" ? "live" : "mock";

async function liveRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api/v1${path}`, {
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!res.ok) {
    let message = "Terjadi kesalahan saat menghubungi API.";
    try {
      const body = (await res.json()) as { error?: { message?: string } };
      if (body?.error?.message) message = body.error.message;
    } catch {
      // fallback default message
    }
    throw new Error(message);
  }

  return (await res.json()) as T;
}

export interface MockStoreSnapshot {
  user: AuthUser;
  studentProfile: StudentProfile;
  lecturerProfile: LecturerProfile;
  competitions: CompetitionRecord[];
  jobs: JobRecord[];
}

/**
 * Mesin respons chat mock deterministik berbasis 6 tool resmi docs/api.md:
 * search_competitions, search_jobs, analyze_skill_gap, search_lecturers,
 * search_students, dan propose_profile_update (HITL #2).
 */
export function generateMockChatResponse(
  message: string,
  snapshot: MockStoreSnapshot,
): ChatResponse {
  const q = message.toLowerCase();
  const role: UserRole = snapshot.user.role;
  const publishedComps = snapshot.competitions.filter((c) => c.status === "published");
  const publishedJobs = snapshot.jobs.filter((j) => j.status === "published");

  const isTalentSearch =
    q.includes("mahasiswa") ||
    q.includes("rekan") ||
    q.includes("kandidat") ||
    q.includes("talenta") ||
    q.includes("butuh") ||
    q.includes("carikan");

  // 1. HITL #2: Profile or privacy update intent (hindari bentrok dengan pencarian talenta publik)
  if (
    !isTalentSearch &&
    (q.includes("public") ||
      q.includes("publik") ||
      q.includes("private") ||
      q.includes("privat") ||
      q.includes("visibilitas") ||
      q.includes("privasi") ||
      q.includes("tambah skill") ||
      q.includes("tambahkan skill") ||
      q.includes("ubah profil") ||
      q.includes("profil saya"))
  ) {
    if (role === "guest") {
      return {
        answer:
          "Saat ini kamu menggunakan akun Guest. Untuk menyimpan profil atau mengatur privasi (Private/Public), silakan masuk terlebih dahulu melalui halaman Login.",
        steps: [
          {
            step: 1,
            tool: "propose_profile_update",
            summary: "Memeriksa sesi pengguna: akun Guest bersifat baca-saja (tidak memiliki profil kampus).",
          },
        ],
        items: [],
        learning_recommendations: [],
      };
    }

    if (role === "student") {
      const wantsPrivate = q.includes("private") || q.includes("privat") || q.includes("tutup");
      const wantsPublic =
        !wantsPrivate && (q.includes("public") || q.includes("publik") || q.includes("buka"));

      if (wantsPublic || wantsPrivate) {
        const targetPublic = wantsPublic;
        return {
          answer: "Konfirmasi dulu ya sebelum visibilitas profilmu diubah:",
          steps: [
            {
              step: 1,
              tool: "propose_profile_update",
              summary: `Menyiapkan usulan perubahan open_to_discovery = ${String(targetPublic)} (HITL #2).`,
            },
          ],
          items: [],
          learning_recommendations: [],
          pending_action: {
            id: `act-${Date.now()}`,
            action_type: "update_profile",
            title: targetPublic
              ? "Ubah visibilitas profil ke Public?"
              : "Kembalikan visibilitas profil ke Private?",
            summary: targetPublic
              ? "Dosen dan mitra kampus dapat menemukan profilmu setelah disetujui."
              : "Profilmu akan disembunyikan dari pencarian dosen, rekan, dan mitra.",
            proposed_payload: { open_to_discovery: targetPublic },
            status: "pending",
          },
        };
      }

      const newSkillMatch = message.match(/skill\s+([A-Za-z0-9.+# -]{2,28})/i);
      const skillName = newSkillMatch?.[1]?.trim() || "RAG Evaluation";
      const nextSkills = Array.from(new Set([...snapshot.studentProfile.skills, skillName]));

      return {
        answer: "Saya siapkan usulan pembaruan keahlian profilmu. Mohon konfirmasi terlebih dahulu:",
        steps: [
          {
            step: 1,
            tool: "propose_profile_update",
            summary: `Membuat agent_pending_actions untuk menambahkan "${skillName}" ke skills.`,
          },
        ],
        items: [],
        learning_recommendations: [],
        pending_action: {
          id: `act-${Date.now()}`,
          action_type: "update_profile",
          title: `Tambahkan "${skillName}" ke keahlian profil?`,
          summary: "Perubahan hanya ditulis ke profil setelah kamu menekan Setujui.",
          proposed_payload: { skills: nextSkills },
          status: "pending",
        },
      };
    }
  }

  // 2. Stakeholder or Lecturer or Student searching for opt-in students (private-by-default enforced)
  if (
    role === "stakeholder" ||
    q.includes("mahasiswa") ||
    q.includes("rekan") ||
    q.includes("tim") ||
    q.includes("kandidat") ||
    q.includes("talenta")
  ) {
    const publicStudents: ChatItem[] = INITIAL_OPT_IN_STUDENTS.filter((s) =>
      s.id === snapshot.studentProfile.user_id
        ? snapshot.studentProfile.open_to_discovery
        : s.open_to_discovery,
    ).map((s) => ({
      type: "student",
      id: s.id,
      name: s.name,
      study_program: s.study_program,
      semester: s.semester,
      skills: s.id === snapshot.studentProfile.user_id ? snapshot.studentProfile.skills : s.skills,
      experiences:
        s.id === snapshot.studentProfile.user_id
          ? snapshot.studentProfile.experiences
          : s.experiences,
      portfolio_links: s.portfolio_links,
      public_contact: s.public_contact,
    }));

    return {
      answer:
        publicStudents.length > 0
          ? `Ditemukan ${publicStudents.length} mahasiswa yang membuka profil secara publik (open_to_discovery = true). Profil Private tidak pernah ditampilkan:`
          : "Belum ada kandidat mahasiswa yang membuka profil publik sesuai kriteria tersebut.",
      steps: [
        {
          step: 1,
          tool: "search_students",
          summary:
            "Memeriksa izin role & menyaring mahasiswa dengan open_to_discovery = true saja.",
        },
      ],
      items: publicStudents,
      learning_recommendations: [],
    };
  }

  // 3. Searching for open-to-supervision lecturers
  if (q.includes("dosen") || q.includes("pembimbing") || q.includes("supervisi") || q.includes("nlp")) {
    const openLecturers: ChatItem[] = INITIAL_OPT_IN_LECTURERS.filter((l) =>
      l.id === snapshot.lecturerProfile.user_id
        ? snapshot.lecturerProfile.open_to_supervision
        : l.open_to_supervision,
    ).map((l) => ({
      type: "lecturer",
      id: l.id,
      name: l.name,
      faculty: l.faculty,
      expertise:
        l.id === snapshot.lecturerProfile.user_id
          ? snapshot.lecturerProfile.expertise
          : l.expertise,
      experiences: l.experiences,
      public_contact: l.public_contact,
      open_to_supervision: true,
    }));

    return {
      answer:
        openLecturers.length > 0
          ? "Berikut dosen yang aktif membuka pembimbingan (open_to_supervision = true):"
          : "Saat ini belum ada dosen yang mengaktifkan ketersediaan membimbing untuk topik tersebut.",
      steps: [
        {
          step: 1,
          tool: "search_lecturers",
          summary: "Mencari dosen dengan open_to_supervision = true dan bidang keahlian relevan.",
        },
      ],
      items: openLecturers,
      learning_recommendations: [],
    };
  }

  // 4. Skill-gap analysis
  if (
    q.includes("kurang") ||
    q.includes("gap") ||
    q.includes("belajar") ||
    q.includes("siap") ||
    q.includes("persiapan")
  ) {
    const topItems: ChatItem[] = [
      ...publishedComps.slice(0, 1).map(
        (c): ChatItem => ({
          type: "competition",
          id: c.id,
          title: c.title,
          organizer: c.organizer.split(" ")[0] || c.organizer,
          summary: c.content,
          deadline_at: c.deadline_at,
          deadline_label: "14 hari lagi",
          team_mode_label: c.team_label,
          fee_text: c.fee_text,
          registration_url: c.registration_url || c.source_url,
        }),
      ),
      ...publishedJobs.slice(0, 1).map(
        (j): ChatItem => ({
          type: "job",
          id: j.id,
          title: j.title,
          company: j.company,
          kind: j.kind,
          work_mode: j.work_mode,
          platform_origin: j.platform_origin,
          duration_or_location: j.duration_label || j.location,
          application_url: j.application_url,
        }),
      ),
    ];

    return {
      answer:
        "Berdasarkan profilmu (Python, SQL, FastAPI, Pandas) dan target peluang aktif, berikut peluang relevan beserta celah keahlian yang sebaiknya diperkuat:",
      steps: [
        {
          step: 1,
          tool: "search_competitions",
          summary: "Mengambil lomba aktif yang relevan dengan minat AI & Data Analytics.",
        },
        {
          step: 2,
          tool: "search_jobs",
          summary: "Mengambil kualifikasi lowongan magang Data & AI terbaru.",
        },
        {
          step: 3,
          tool: "analyze_skill_gap",
          summary: "Memetakan skill yang sudah dimiliki vs persyaratan peluang teratas.",
        },
      ],
      items: topItems,
      learning_recommendations: [
        {
          skill: "Evaluasi RAG & Prompting",
          reason: "Banyak dipakai pada studi kasus lomba Data Mining & Applied AI.",
          suggestion:
            "Evaluasi RAG & teknik prompting untuk memperkuat kesiapan lomba Data Mining.",
        },
        {
          skill: "FastAPI & SQL Analitik",
          reason: "Meningkatkan daya saing pada tes teknis magang Data & AI.",
          suggestion:
            "Latihan endpoint FastAPI async + window function SQL pada dataset studi kasus.",
        },
      ],
    };
  }

  // 5. Jobs / internships search
  if (q.includes("magang") || q.includes("loker") || q.includes("intern") || q.includes("remote") || q.includes("kerja")) {
    const jobItems: ChatItem[] = publishedJobs
      .filter((j) => !j.flagged_reason)
      .map((j) => ({
        type: "job",
        id: j.id,
        title: j.title,
        company: j.company,
        kind: j.kind,
        work_mode: j.work_mode,
        platform_origin: j.platform_origin,
        duration_or_location: j.duration_label || j.location,
        application_url: j.application_url,
      }));

    return {
      answer: `Berikut ${jobItems.length} lowongan magang aktif yang paling cocok di bagian atas (dengan opsi bidang lain di bawah):`,
      steps: [
        {
          step: 1,
          tool: "search_jobs",
          summary: "Menyaring lowongan status published dan mengurutkan kecocokan dengan profil.",
        },
      ],
      items: jobItems,
      learning_recommendations: [
        {
          skill: "FastAPI dasar",
          reason: "Sering diminta untuk magang Data & Backend intern.",
          suggestion: "Siapkan 1 repositori mini FastAPI + dokumentasi OpenAPI di portofoliomu.",
        },
      ],
    };
  }

  // 6. Default: Competitions + Jobs blended recommendation
  const defaultItems: ChatItem[] = [
    ...publishedComps.slice(0, 2).map(
      (c, idx): ChatItem => ({
        type: "competition",
        id: c.id,
        title: c.title,
        organizer: c.organizer.split(" ")[0] || c.organizer,
        summary: c.content,
        deadline_at: c.deadline_at,
        deadline_label: idx === 0 ? "14 hari lagi" : c.deadline_label,
        team_mode_label: c.team_label,
        fee_text: c.fee_text,
        registration_url: c.registration_url || c.source_url,
      }),
    ),
    ...publishedJobs.slice(0, 1).map(
      (j): ChatItem => ({
        type: "job",
        id: j.id,
        title: j.title,
        company: j.company,
        kind: j.kind,
        work_mode: j.work_mode,
        platform_origin: j.platform_origin,
        duration_or_location: j.duration_label || j.location,
        application_url: j.application_url,
      }),
    ),
  ];

  return {
    answer: `Berikut ${defaultItems.length} peluang aktif dari database yang diurutkan dari yang paling sesuai dengan profilmu:`,
    steps: [
      {
        step: 1,
        tool: "search_competitions",
        summary: "Mencari kompetisi aktif yang telah lolos verifikasi kelayakan kampus.",
      },
      {
        step: 2,
        tool: "search_jobs",
        summary: "Melengkapi opsi peluang magang relevan untuk eksplorasi lintas bidang.",
      },
    ],
    items: defaultItems,
    learning_recommendations: [],
  };
}

/**
 * Klien API resmi CampusGrow-in sesuai kontrak docs/api.md.
 * Saat API_MODE === "live", seluruh method memanggil FastAPI /api/v1/*.
 * Saat API_MODE === "mock", method berjalan in-memory tanpa memerlukan backend hidup.
 */
export const apiClient = {
  mode: API_MODE,

  async login(payload: LoginRequest): Promise<AuthUser> {
    if (API_MODE === "live") {
      return liveRequest<AuthUser>("/auth/login", {
        method: "POST",
        body: JSON.stringify(payload),
      });
    }

    const email = payload.email.trim().toLowerCase();
    if (!email || !payload.password.trim()) {
      throw new Error("Email kampus dan kata sandi wajib diisi.");
    }

    if (email.includes("pending") || email === "hr@solusidata.id") {
      throw new Error(
        "Akun mitra Anda masih menunggu persetujuan Admin CDC sebelum dapat mengakses /chat.",
      );
    }
    if (email.includes("admin")) return DEMO_USERS.admin_cdc;
    if (email.includes("dosen") || email.includes("hendra")) return DEMO_USERS.lecturer;
    if (email.includes("partner") || email.includes("talent@bdn")) return DEMO_USERS.stakeholder;
    if (email.includes("student05")) return DEMO_USERS.student_empty;

    return DEMO_USERS.student;
  },

  async logout(): Promise<void> {
    if (API_MODE === "live") {
      await liveRequest("/auth/logout", { method: "POST" });
    }
  },

  async patchStudentProfile(patch: StudentProfilePatch): Promise<StudentProfilePatch> {
    if (API_MODE === "live") {
      return liveRequest<StudentProfilePatch>("/profile", {
        method: "PATCH",
        body: JSON.stringify(patch),
      });
    }
    return patch;
  },

  async sendChat(payload: ChatRequest, snapshot: MockStoreSnapshot): Promise<ChatResponse> {
    if (API_MODE === "live") {
      return liveRequest<ChatResponse>("/chat", {
        method: "POST",
        body: JSON.stringify({
          message: payload.message,
          history: (payload.history ?? []).slice(-6),
        }),
      });
    }
    return generateMockChatResponse(payload.message, snapshot);
  },

  async approveAgentAction(actionId: string): Promise<{ status: "approved" }> {
    if (API_MODE === "live") {
      return liveRequest<{ status: "approved" }>(`/agent-actions/${actionId}/approve`, {
        method: "POST",
      });
    }
    return { status: "approved" };
  },

  async rejectAgentAction(actionId: string): Promise<{ status: "rejected" }> {
    if (API_MODE === "live") {
      return liveRequest<{ status: "rejected" }>(`/agent-actions/${actionId}/reject`, {
        method: "POST",
      });
    }
    return { status: "rejected" };
  },
};
