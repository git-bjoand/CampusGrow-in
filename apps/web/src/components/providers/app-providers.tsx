"use client";

import * as React from "react";
import { ThemeProvider as NextThemesProvider } from "next-themes";
import { TooltipProvider } from "@/components/ui/tooltip";
import { Toaster } from "@/components/ui/sonner";
import {
  DEMO_USERS,
  INITIAL_BROADCASTS,
  INITIAL_CHAT_THREADS,
  INITIAL_COMPETITIONS,
  INITIAL_CRAWL_JOBS,
  INITIAL_CRAWL_SEEN_URLS,
  INITIAL_CRAWL_SOURCES,
  INITIAL_JOBS,
  INITIAL_LECTURER_PROFILE,
  INITIAL_STAKEHOLDER_PROFILE,
  INITIAL_STAKEHOLDERS,
  INITIAL_STUDENT_PROFILE,
  INITIAL_SYSTEM_SETTINGS,
} from "@/lib/api/mock-data";
import { API_MODE, apiClient } from "@/lib/api/client";
import type {
  AuthUser,
  BroadcastDeliveryMode,
  ChatThread,
  CompetitionRecord,
  CrawlJobRunRecord,
  CrawlSeenUrlRecord,
  CrawlSourceRecord,
  JobRecord,
  LecturerProfile,
  StakeholderAccountRecord,
  StakeholderProfile,
  StudentProfile,
  StudentProfilePatch,
  SystemSettingsConfig,
  UserRole,
  WhatsappBroadcastRecord,
} from "@/lib/api/types";

const SESSION_STORAGE_KEY = "campusgrow_demo_session_role";
const sessionListeners = new Set<() => void>();

function notifySessionListeners() {
  sessionListeners.forEach((cb) => cb());
}

function subscribeDemoSession(callback: () => void) {
  sessionListeners.add(callback);
  if (typeof window !== "undefined") {
    window.addEventListener("storage", callback);
  }
  return () => {
    sessionListeners.delete(callback);
    if (typeof window !== "undefined") {
      window.removeEventListener("storage", callback);
    }
  };
}

function getDemoSessionSnapshot(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.sessionStorage.getItem(SESSION_STORAGE_KEY);
  } catch {
    return null;
  }
}

function writeDemoSession(roleKey: string | null) {
  if (typeof window === "undefined") return;
  try {
    if (roleKey) {
      window.sessionStorage.setItem(SESSION_STORAGE_KEY, roleKey);
    } else {
      window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
    }
  } catch {
    // ignore storage errors in restricted contexts
  }
  notifySessionListeners();
}

const emptySubscribe = () => () => {};

interface AppStateContextValue {
  currentUser: AuthUser;
  isAuthenticated: boolean;
  isSessionHydrated: boolean;
  loginAsRole: (roleKey: keyof typeof DEMO_USERS) => AuthUser;
  loginWithCredentials: (email: string, password: string) => Promise<AuthUser>;
  logout: () => Promise<void>;

  // Profiles
  studentProfile: StudentProfile;
  updateStudentProfile: (patch: StudentProfilePatch) => void;
  resetStudentProfile: () => void;

  // UI-EXTENSION: Lecturer profile
  lecturerProfile: LecturerProfile;
  updateLecturerProfile: (patch: Partial<LecturerProfile>) => void;
  resetLecturerProfile: () => void;

  // UI-EXTENSION: Stakeholder profile (Company Scouting vs Individual Project Owner)
  stakeholderProfile: StakeholderProfile;
  updateStakeholderProfile: (patch: Partial<StakeholderProfile>) => void;
  resetStakeholderProfile: () => void;

  // Chat (browser in-memory, stateless toward backend)
  threads: ChatThread[];
  activeThreadId: string | null;
  setActiveThreadId: (id: string | null) => void;
  createNewThread: () => void;
  sendChatMessage: (message: string) => Promise<void>;
  resolvePendingAction: (
    threadId: string,
    messageId: string,
    decision: "approved" | "rejected",
  ) => Promise<void>;

  // Admin & Opportunity records
  competitions: CompetitionRecord[];
  updateCompetition: (id: string, patch: Partial<CompetitionRecord>) => void;
  approveCompetitionAndQueueWa: (id: string) => void;
  extractCompetitionQuickPaste: (input: string) => CompetitionRecord;

  jobs: JobRecord[];
  archiveJob: (id: string) => void;
  restoreJob: (id: string) => void;

  broadcasts: WhatsappBroadcastRecord[];
  waGlobalMode: BroadcastDeliveryMode;
  setWaGlobalMode: (mode: BroadcastDeliveryMode) => void;
  markBroadcastSent: (id: string) => void;
  retryBroadcast: (id: string) => void;

  crawlSources: CrawlSourceRecord[];
  crawlJobs: CrawlJobRunRecord[];
  crawlSeenUrls: CrawlSeenUrlRecord[];
  triggerCrawlJob: (payload: {
    name: string;
    target: "competition" | "job";
    source_label: string;
    schedule: string;
    keywords: string[];
    url_limit: number;
  }) => void;
  cancelCrawlJob: (id: string) => void;
  rerunCrawlJob: (id: string) => void;

  stakeholders: StakeholderAccountRecord[];
  setStakeholderActive: (id: string, active: boolean) => void;
  rejectStakeholder: (id: string) => void;

  // UI-EXTENSION: System settings
  systemSettings: SystemSettingsConfig;
  updateSystemSettings: (next: SystemSettingsConfig) => void;
  resetSystemSettings: () => void;
}

const AppStateContext = React.createContext<AppStateContextValue | null>(null);

function formatNowTime(): string {
  const now = new Date();
  return now.toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" });
}

export function AppProviders({ children }: { children: React.ReactNode }) {
  // Sesi aktif disimpan ringan di sessionStorage (hanya key role demo; hilang saat Logout/tutup tab)
  // agar reload F5 pada /admin?tab=... dan navigasi URL langsung menjaga status login & RouteGuard 403.
  const isSessionHydrated = React.useSyncExternalStore(
    emptySubscribe,
    () => true,
    () => false,
  );
  const storedRoleKey = React.useSyncExternalStore(
    subscribeDemoSession,
    getDemoSessionSnapshot,
    () => null,
  );
  const isAuthenticated = Boolean(storedRoleKey && DEMO_USERS[storedRoleKey]);
  const currentUser: AuthUser =
    (storedRoleKey && DEMO_USERS[storedRoleKey]) || DEMO_USERS.student;

  const [studentProfile, setStudentProfile] = React.useState<StudentProfile>(
    INITIAL_STUDENT_PROFILE,
  );
  const [lecturerProfile, setLecturerProfile] = React.useState<LecturerProfile>(
    INITIAL_LECTURER_PROFILE,
  );
  const [stakeholderProfile, setStakeholderProfile] = React.useState<StakeholderProfile>(
    INITIAL_STAKEHOLDER_PROFILE,
  );

  const [threads, setThreads] = React.useState<ChatThread[]>(INITIAL_CHAT_THREADS);
  const [activeThreadId, setActiveThreadId] = React.useState<string | null>("thread-student-1");

  const [competitions, setCompetitions] =
    React.useState<CompetitionRecord[]>(INITIAL_COMPETITIONS);
  const [jobs, setJobs] = React.useState<JobRecord[]>(INITIAL_JOBS);
  const [broadcasts, setBroadcasts] =
    React.useState<WhatsappBroadcastRecord[]>(INITIAL_BROADCASTS);
  const [waGlobalMode, setWaGlobalMode] = React.useState<BroadcastDeliveryMode>("manual");

  const [crawlSources] = React.useState<CrawlSourceRecord[]>(INITIAL_CRAWL_SOURCES);
  const [crawlJobs, setCrawlJobs] = React.useState<CrawlJobRunRecord[]>(INITIAL_CRAWL_JOBS);
  const [crawlSeenUrls, setCrawlSeenUrls] =
    React.useState<CrawlSeenUrlRecord[]>(INITIAL_CRAWL_SEEN_URLS);
  const [stakeholders, setStakeholders] =
    React.useState<StakeholderAccountRecord[]>(INITIAL_STAKEHOLDERS);
  const [systemSettings, setSystemSettings] =
    React.useState<SystemSettingsConfig>(INITIAL_SYSTEM_SETTINGS);

  const selectDefaultThreadForRole = React.useCallback(
    (role: UserRole, currentThreads: ChatThread[]) => {
      if (role === "admin_cdc") return;
      const match = currentThreads.find((t) => t.owner_role === role);
      setActiveThreadId(match ? match.id : null);
    },
    [],
  );

  const loginAsRole = React.useCallback(
    (roleKey: keyof typeof DEMO_USERS) => {
      const user = DEMO_USERS[roleKey] ?? DEMO_USERS.student;
      writeDemoSession(String(roleKey));
      selectDefaultThreadForRole(user.role, threads);
      return user;
    },
    [selectDefaultThreadForRole, threads],
  );

  const loginWithCredentials = React.useCallback(
    async (email: string, password: string) => {
      const user = await apiClient.login({ email, password });
      const matchedKey =
        (Object.entries(DEMO_USERS).find(([, u]) => u.id === user.id)?.[0] as
          | keyof typeof DEMO_USERS
          | undefined) ?? "student";
      writeDemoSession(String(matchedKey));
      selectDefaultThreadForRole(user.role, threads);
      return user;
    },
    [selectDefaultThreadForRole, threads],
  );

  const logout = React.useCallback(async () => {
    await apiClient.logout();
    writeDemoSession(null);
  }, []);

  const updateStudentProfile = React.useCallback((patch: StudentProfilePatch) => {
    setStudentProfile((prev) => ({
      ...prev,
      ...patch,
      updated_at: `hari ini, ${formatNowTime()}`,
    }));
  }, []);

  const resetStudentProfile = React.useCallback(() => {
    setStudentProfile(INITIAL_STUDENT_PROFILE);
  }, []);

  const updateLecturerProfile = React.useCallback((patch: Partial<LecturerProfile>) => {
    setLecturerProfile((prev) => ({
      ...prev,
      ...patch,
      updated_at: `hari ini, ${formatNowTime()}`,
    }));
  }, []);

  const resetLecturerProfile = React.useCallback(() => {
    setLecturerProfile(INITIAL_LECTURER_PROFILE);
  }, []);

  const updateStakeholderProfile = React.useCallback(
    (patch: Partial<StakeholderProfile>) => {
      setStakeholderProfile((prev) => ({
        ...prev,
        ...patch,
        updated_at: `hari ini, ${formatNowTime()}`,
      }));
    },
    [],
  );

  const resetStakeholderProfile = React.useCallback(() => {
    setStakeholderProfile(INITIAL_STAKEHOLDER_PROFILE);
  }, []);

  const createNewThread = React.useCallback(() => {
    setActiveThreadId(null);
  }, []);

  const sendChatMessage = React.useCallback(
    async (rawMessage: string) => {
      const message = rawMessage.trim();
      if (!message) return;

      const ownerRole: Exclude<UserRole, "admin_cdc"> =
        currentUser.role === "admin_cdc" ? "student" : currentUser.role;

      let targetThreadId = activeThreadId;
      const existingThread = threads.find((t) => t.id === activeThreadId);
      const history = (existingThread?.messages ?? []).slice(-6).map((m) => ({
        role: m.role,
        content: m.content,
      }));

      const userTurnId = `msg-u-${Date.now()}`;
      const nowLabel = formatNowTime();

      if (!targetThreadId || !existingThread) {
        targetThreadId = `thread-${Date.now()}`;
        const shortTitle =
          message.length > 34 ? `${message.slice(0, 34).trim()}…` : message;
        const newThread: ChatThread = {
          id: targetThreadId,
          title: shortTitle,
          bucket: "Hari Ini",
          owner_role: ownerRole,
          messages: [
            {
              id: userTurnId,
              role: "user",
              content: message,
              created_at: nowLabel,
            },
          ],
        };
        setThreads((prev) => [newThread, ...prev]);
        setActiveThreadId(targetThreadId);
      } else {
        setThreads((prev) =>
          prev.map((t) =>
            t.id === targetThreadId
              ? {
                  ...t,
                  messages: [
                    ...t.messages,
                    {
                      id: userTurnId,
                      role: "user",
                      content: message,
                      created_at: nowLabel,
                    },
                  ],
                }
              : t,
          ),
        );
      }

      if (API_MODE === "mock") {
        // Beri jeda realistis agar animasi pencarian AI bertahap terbaca jelas oleh pengguna
        await new Promise((resolve) => setTimeout(resolve, 1350));
      }

      const response = await apiClient.sendChat(
        { message, history },
        {
          user: currentUser,
          studentProfile,
          lecturerProfile,
          competitions,
          jobs,
        },
      );

      const assistantTurnId = `msg-a-${Date.now() + 1}`;
      const capturedThreadId = targetThreadId;
      setThreads((prev) =>
        prev.map((t) =>
          t.id === capturedThreadId
            ? {
                ...t,
                messages: [
                  ...t.messages,
                  {
                    id: assistantTurnId,
                    role: "assistant",
                    content: response.answer,
                    created_at: formatNowTime(),
                    steps: response.steps,
                    items: response.items,
                    learning_recommendations: response.learning_recommendations,
                    pending_action: response.pending_action,
                  },
                ],
              }
            : t,
        ),
      );
    },
    [
      activeThreadId,
      competitions,
      currentUser,
      jobs,
      lecturerProfile,
      studentProfile,
      threads,
    ],
  );

  const resolvePendingAction = React.useCallback(
    async (
      threadId: string,
      messageId: string,
      decision: "approved" | "rejected",
    ) => {
      let payloadToApply: StudentProfilePatch | null = null;
      let actionId = "";

      for (const thread of threads) {
        if (thread.id !== threadId) continue;
        const msg = thread.messages.find((m) => m.id === messageId);
        if (msg?.pending_action) {
          payloadToApply = msg.pending_action.proposed_payload;
          actionId = msg.pending_action.id;
        }
      }

      if (decision === "approved") {
        await apiClient.approveAgentAction(actionId);
        if (payloadToApply) {
          updateStudentProfile(payloadToApply);
        }
      } else {
        await apiClient.rejectAgentAction(actionId);
      }

      setThreads((prev) =>
        prev.map((t) =>
          t.id === threadId
            ? {
                ...t,
                messages: t.messages.map((m) =>
                  m.id === messageId && m.pending_action
                    ? {
                        ...m,
                        pending_action: {
                          ...m.pending_action,
                          status: decision,
                        },
                      }
                    : m,
                ),
              }
            : t,
        ),
      );
    },
    [threads, updateStudentProfile],
  );

  const updateCompetition = React.useCallback(
    (id: string, patch: Partial<CompetitionRecord>) => {
      setCompetitions((prev) =>
        prev.map((c) => (c.id === id ? { ...c, ...patch } : c)),
      );
    },
    [],
  );

  const approveCompetitionAndQueueWa = React.useCallback(
    (id: string) => {
      const target = competitions.find((c) => c.id === id);
      if (!target) return;

      setCompetitions((prev) =>
        prev.map((c) =>
          c.id === id ? { ...c, status: "published", campus_eligible: true } : c,
        ),
      );

      setBroadcasts((prev) => {
        if (prev.some((b) => b.competition_id === id)) return prev;
        const nextItem: WhatsappBroadcastRecord = {
          id: `wa-${Date.now()}`,
          competition_id: target.id,
          competition_title: target.title,
          target_group_id: systemSettings.wa_group_id,
          target_group_label: "Grup Resmi Info Lomba Kampus",
          delivery_mode: waGlobalMode,
          status: "queued",
          status_meta:
            waGlobalMode === "manual" ? "SIAP KIRIM (MANUAL)" : "ANTREAN BOT AUTO",
          rendered_message: `[INFO LOMBA TERVERIFIKASI]\n${target.title}\n\nPenyelenggara: ${target.organizer}\nDeadline Pendaftaran: ${target.deadline_label}\nSyarat: ${target.eligibility}\nBiaya: ${target.fee_text}\nTautan Resmi: ${target.registration_url || target.source_url}`,
          attempt_count: 0,
          scheduled_at: new Date().toISOString(),
        };
        return [nextItem, ...prev];
      });
    },
    [competitions, systemSettings.wa_group_id, waGlobalMode],
  );

  const extractCompetitionQuickPaste = React.useCallback((input: string) => {
    const clean = input.trim();
    const isUrl = /^https?:\/\//i.test(clean);
    const title = isUrl
      ? `Draft Lomba dari ${clean.replace(/^https?:\/\//i, "").split("/")[0]}`
      : clean.slice(0, 62);

    const created: CompetitionRecord = {
      id: `comp-qp-${Date.now()}`,
      title: title || "Draft Lomba Ekstraksi Quick-Paste",
      organizer: "Penyelenggara Terdeteksi AI",
      category: "teknologi",
      team_mode: "team",
      team_label: "Tim 2–3 mahasiswa",
      level_label: "Nasional",
      tags: ["quick-paste", "mahasiswa"],
      fee_text: "Gratis",
      content: isUrl
        ? `Hasil ekstraksi otomatis dari tautan sumber ${clean}. Mohon verifikasi syarat kelayakan kampus sebelum dipublikasikan.`
        : clean,
      eligibility: "Mahasiswa aktif perguruan tinggi D3/D4/S1 (perlu verifikasi).",
      eligibility_quote: isUrl
        ? `Kutipan diekstrak dari ${clean}: "Terbuka untuk mahasiswa aktif perguruan tinggi di Indonesia."`
        : clean.slice(0, 140),
      campus_eligible: true,
      ai_confidence: 0.78,
      review_hint: "Hasil Quick-Paste",
      source_url: isUrl ? clean : `https://example.test/quick-paste/${Date.now()}`,
      registration_url: isUrl ? clean : undefined,
      deadline_at: "2026-06-20T23:59:00+07:00",
      deadline_label: "20 Juni 2026",
      status: "draft",
    };

    setCompetitions((prev) => [created, ...prev]);
    return created;
  }, []);

  const archiveJob = React.useCallback((id: string) => {
    setJobs((prev) =>
      prev.map((j) => (j.id === id ? { ...j, status: "archived" } : j)),
    );
  }, []);

  const restoreJob = React.useCallback((id: string) => {
    setJobs((prev) =>
      prev.map((j) => (j.id === id ? { ...j, status: "published" } : j)),
    );
  }, []);

  const markBroadcastSent = React.useCallback((id: string) => {
    const nowLabel = formatNowTime();
    setBroadcasts((prev) =>
      prev.map((b) =>
        b.id === id
          ? {
              ...b,
              status: "sent",
              status_meta: `TERKIRIM ${nowLabel}`,
              sent_at: new Date().toISOString(),
              last_error: undefined,
            }
          : b,
      ),
    );
  }, []);

  const retryBroadcast = React.useCallback(
    (id: string) => {
      setBroadcasts((prev) =>
        prev.map((b) =>
          b.id === id
            ? {
                ...b,
                status: "queued",
                status_meta:
                  waGlobalMode === "manual"
                    ? "SIAP KIRIM (MANUAL)"
                    : "DIANTREKAN ULANG (BOT)",
                last_error: undefined,
              }
            : b,
        ),
      );
    },
    [waGlobalMode],
  );

  const triggerCrawlJob = React.useCallback(
    (payload: {
      name: string;
      target: "competition" | "job";
      source_label: string;
      schedule: string;
      keywords: string[];
      url_limit: number;
    }) => {
      const nowLabel = formatNowTime();
      const created: CrawlJobRunRecord = {
        id: `cjob-${Date.now()}`,
        name: payload.name || "Crawl Manual Demo",
        target: payload.target,
        source_label: payload.source_label,
        schedule: payload.schedule,
        keywords: payload.keywords,
        url_limit: payload.url_limit,
        status: "running",
        meta_text: `Running • 1/${payload.url_limit} URL diproses • ${nowLabel} WIB`,
      };
      setCrawlJobs((prev) => [created, ...prev]);
      setCrawlSeenUrls((prev) => [
        {
          url_hash: `h-${Date.now()}`,
          canonical_url:
            payload.target === "competition"
              ? `lomba.kampus.id/challenge-${Date.now().toString().slice(-4)}`
              : `glints.com/id/intern-${Date.now().toString().slice(-4)}`,
          target_type: payload.target,
          decision: "needs_review",
          checked_at: `${nowLabel} WIB`,
        },
        ...prev,
      ]);
    },
    [],
  );

  const cancelCrawlJob = React.useCallback((id: string) => {
    setCrawlJobs((prev) =>
      prev.map((job) =>
        job.id === id
          ? {
              ...job,
              status: "completed",
              meta_text: `Stopped • Dibatalkan manual pada ${formatNowTime()} WIB`,
            }
          : job,
      ),
    );
  }, []);

  const rerunCrawlJob = React.useCallback((id: string) => {
    setCrawlJobs((prev) =>
      prev.map((job) =>
        job.id === id
          ? {
              ...job,
              status: "running",
              meta_text: `Running • 4/${job.url_limit} URL diproses • ${formatNowTime()} WIB`,
            }
          : job,
      ),
    );
  }, []);

  const setStakeholderActive = React.useCallback((id: string, active: boolean) => {
    setStakeholders((prev) =>
      prev.map((s) =>
        s.id === id
          ? {
              ...s,
              is_active: active,
              status_label: active ? "Aktif" : "Nonaktif",
              meta_label: active
                ? `Disetujui hari ini, ${formatNowTime()}`
                : `Dinonaktifkan hari ini, ${formatNowTime()}`,
            }
          : s,
      ),
    );
  }, []);

  const rejectStakeholder = React.useCallback((id: string) => {
    setStakeholders((prev) => prev.filter((s) => s.id !== id));
  }, []);

  const updateSystemSettings = React.useCallback((next: SystemSettingsConfig) => {
    setSystemSettings(next);
    setWaGlobalMode(next.wa_delivery_mode);
  }, []);

  const resetSystemSettings = React.useCallback(() => {
    setSystemSettings(INITIAL_SYSTEM_SETTINGS);
    setWaGlobalMode(INITIAL_SYSTEM_SETTINGS.wa_delivery_mode);
  }, []);

  const value = React.useMemo<AppStateContextValue>(
    () => ({
      currentUser,
      isAuthenticated,
      isSessionHydrated,
      loginAsRole,
      loginWithCredentials,
      logout,
      studentProfile,
      updateStudentProfile,
      resetStudentProfile,
      lecturerProfile,
      updateLecturerProfile,
      resetLecturerProfile,
      stakeholderProfile,
      updateStakeholderProfile,
      resetStakeholderProfile,
      threads,
      activeThreadId,
      setActiveThreadId,
      createNewThread,
      sendChatMessage,
      resolvePendingAction,
      competitions,
      updateCompetition,
      approveCompetitionAndQueueWa,
      extractCompetitionQuickPaste,
      jobs,
      archiveJob,
      restoreJob,
      broadcasts,
      waGlobalMode,
      setWaGlobalMode,
      markBroadcastSent,
      retryBroadcast,
      crawlSources,
      crawlJobs,
      crawlSeenUrls,
      triggerCrawlJob,
      cancelCrawlJob,
      rerunCrawlJob,
      stakeholders,
      setStakeholderActive,
      rejectStakeholder,
      systemSettings,
      updateSystemSettings,
      resetSystemSettings,
    }),
    [
      currentUser,
      isAuthenticated,
      isSessionHydrated,
      loginAsRole,
      loginWithCredentials,
      logout,
      studentProfile,
      updateStudentProfile,
      resetStudentProfile,
      lecturerProfile,
      updateLecturerProfile,
      resetLecturerProfile,
      stakeholderProfile,
      updateStakeholderProfile,
      resetStakeholderProfile,
      threads,
      activeThreadId,
      createNewThread,
      sendChatMessage,
      resolvePendingAction,
      competitions,
      updateCompetition,
      approveCompetitionAndQueueWa,
      extractCompetitionQuickPaste,
      jobs,
      archiveJob,
      restoreJob,
      broadcasts,
      waGlobalMode,
      markBroadcastSent,
      retryBroadcast,
      crawlSources,
      crawlJobs,
      crawlSeenUrls,
      triggerCrawlJob,
      cancelCrawlJob,
      rerunCrawlJob,
      stakeholders,
      setStakeholderActive,
      rejectStakeholder,
      systemSettings,
      updateSystemSettings,
      resetSystemSettings,
    ],
  );

  return (
    <NextThemesProvider
      attribute="class"
      defaultTheme="light"
      enableSystem={false}
      disableTransitionOnChange
    >
      <TooltipProvider>
        <AppStateContext.Provider value={value}>
          {children}
          <Toaster position="bottom-right" />
        </AppStateContext.Provider>
      </TooltipProvider>
    </NextThemesProvider>
  );
}

export function useAppState(): AppStateContextValue {
  const ctx = React.useContext(AppStateContext);
  if (!ctx) {
    throw new Error("useAppState must be used inside AppProviders");
  }
  return ctx;
}
