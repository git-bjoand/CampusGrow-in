"use client";

import * as React from "react";
import Image from "next/image";
import {
  ArrowUp,
  BookOpen,
  Briefcase,
  CheckCircle2,
  ChevronDown,
  ExternalLink,
  GraduationCap,
  Lightbulb,
  Loader2,
  Lock,
  Plus,
  Search,
  ShieldAlert,
  Sparkles,
  Trophy,
  UserCheck,
  Users,
  XCircle,
} from "lucide-react";
import { toast } from "sonner";
import { WorkspaceShell } from "@/components/workspace/workspace-shell";
import { AppSidebar } from "@/components/workspace/app-sidebar";
import { DetailDrawerContent } from "@/components/workspace/detail-drawer";
import { useAppState } from "@/components/providers/app-providers";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Kbd } from "@/components/ui/kbd";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import type { ChatItem } from "@/lib/api/types";
import { cn } from "@/lib/utils";

const STARTER_CHIPS_BY_ROLE = {
  student: [
    {
      label: "Lomba & Skill-Gap",
      hint: "Rekomendasi + saran belajar",
      icon: Trophy,
      prompt: "Carikan lomba AI untuk semester 4 dan saran belajar biar siap.",
    },
    {
      label: "Magang Remote",
      hint: "Lowongan aktif terbaru",
      icon: Briefcase,
      prompt: "Ada lowongan magang remote bidang data atau software yang masih buka?",
    },
    {
      label: "Dosen Pembimbing",
      hint: "Status Tersedia Membimbing",
      icon: BookOpen,
      prompt: "Siapa dosen pembimbing yang terbuka membimbing topik NLP atau Data Mining?",
    },
    {
      label: "Atur Privasi",
      hint: "Konfirmasi HITL #2",
      icon: Lock,
      prompt: "Buka profil saya jadi Public biar bisa ditemukan dosen.",
    },
  ],
  lecturer: [
    {
      label: "Mahasiswa Riset NLP",
      hint: "Kandidat opt-in Public",
      icon: GraduationCap,
      prompt: "Carikan mahasiswa opt-in yang cocok untuk riset NLP & Data Mining.",
    },
    {
      label: "Lomba untuk Dibagikan",
      hint: "Terverifikasi Admin CDC",
      icon: Trophy,
      prompt: "Lomba mahasiswa nasional apa yang sedang aktif untuk saya bagikan?",
    },
    {
      label: "Kandidat Tim GEMASTIK",
      hint: "Skill Python & AI",
      icon: Users,
      prompt: "Tampilkan kandidat mahasiswa Public dengan keahlian Python & AI.",
    },
  ],
  stakeholder: [
    {
      label: "Kandidat Web & Next.js",
      hint: "Profil Public siap proyek",
      icon: Briefcase,
      prompt: "Kami mencari kandidat mahasiswa Public untuk proyek web Next.js & dashboard.",
    },
    {
      label: "Talenta Data & AI",
      hint: "Skill Python & SQL",
      icon: GraduationCap,
      prompt: "Tampilkan mahasiswa yang membuka profil dengan skill Python & SQL.",
    },
  ],
  guest: [
    {
      label: "Cari Lomba Aktif",
      hint: "Kompetisi nasional buka",
      icon: Trophy,
      prompt: "Lomba mahasiswa nasional apa saja yang sedang buka pendaftaran?",
    },
    {
      label: "Magang Mahasiswa",
      hint: "Remote & hybrid",
      icon: Briefcase,
      prompt: "Ada lowongan magang remote bidang data atau software yang masih buka?",
    },
    {
      label: "Cari Talenta Publik",
      hint: "Scouting SDM proyek cepat",
      icon: Users,
      prompt: "Kami butuh mahasiswa yang membuka profil publik untuk kolaborasi proyek digital.",
    },
    {
      label: "Dosen Pembimbing",
      hint: "Bidang AI & Data Mining",
      icon: BookOpen,
      prompt: "Siapa dosen pembimbing yang terbuka membimbing topik AI atau Data Mining?",
    },
  ],
} as const;

function buildSearchStages(query: string): string[] {
  const q = query.toLowerCase();
  let stage2 = "Memindai database peluang aktif & kelayakan kampus…";
  if (
    q.includes("mahasiswa") ||
    q.includes("talenta") ||
    q.includes("kandidat") ||
    q.includes("rekan")
  ) {
    stage2 = "Menyaring kandidat mahasiswa yang membuka profil Public…";
  } else if (q.includes("dosen") || q.includes("pembimbing") || q.includes("nlp")) {
    stage2 = "Mencari dosen dengan status Tersedia Membimbing…";
  } else if (
    q.includes("gap") ||
    q.includes("kurang") ||
    q.includes("belajar") ||
    q.includes("siap")
  ) {
    stage2 = "Menganalisis skill-gap profil terhadap kualifikasi target…";
  } else if (
    q.includes("magang") ||
    q.includes("loker") ||
    q.includes("remote") ||
    q.includes("intern")
  ) {
    stage2 = "Menelusuri lowongan magang aktif & mencocokkan keahlian…";
  } else if (
    q.includes("public") ||
    q.includes("private") ||
    q.includes("privasi") ||
    q.includes("skill")
  ) {
    stage2 = "Memeriksa izin akun & menyiapkan usulan perubahan (HITL #2)…";
  }
  return [
    "Memahami maksud pertanyaan…",
    stage2,
    "Menyusun jawaban & kartu hasil terstruktur…",
  ];
}

function subscribeDesktopLg(callback: () => void) {
  const mq = window.matchMedia("(min-width: 1024px)");
  mq.addEventListener("change", callback);
  return () => mq.removeEventListener("change", callback);
}

function getDesktopLgSnapshot() {
  return window.matchMedia("(min-width: 1024px)").matches;
}

export function ChatWorkspace() {
  const isDesktopLg = React.useSyncExternalStore(
    subscribeDesktopLg,
    getDesktopLgSnapshot,
    () => true,
  );
  const {
    currentUser,
    threads,
    activeThreadId,
    createNewThread,
    sendChatMessage,
    resolvePendingAction,
    competitions,
    jobs,
  } = useAppState();

  const [selectedItem, setSelectedItem] = React.useState<ChatItem | null>(null);
  const [inputValue, setInputValue] = React.useState("");
  const [isSending, setIsSending] = React.useState(false);
  const [thinkingQuery, setThinkingQuery] = React.useState("");
  const [thinkingStage, setThinkingStage] = React.useState(0);
  const [quickPopoverOpen, setQuickPopoverOpen] = React.useState(false);

  const scrollEndRef = React.useRef<HTMLDivElement>(null);

  const activeThread = React.useMemo(
    () => threads.find((t) => t.id === activeThreadId) ?? null,
    [activeThreadId, threads],
  );

  const messages = activeThread?.messages ?? [];
  const isEmpty = messages.length === 0;

  React.useEffect(() => {
    scrollEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, isSending, thinkingStage]);

  React.useEffect(() => {
    if (!isSending) return;
    const t1 = setTimeout(() => setThinkingStage(1), 380);
    const t2 = setTimeout(() => setThinkingStage(2), 860);
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
    };
  }, [isSending]);

  const roleKey: "student" | "lecturer" | "stakeholder" | "guest" =
    currentUser.role === "lecturer"
      ? "lecturer"
      : currentUser.role === "stakeholder"
        ? "stakeholder"
        : currentUser.role === "guest"
          ? "guest"
          : "student";

  const starterChips = STARTER_CHIPS_BY_ROLE[roleKey];
  const firstName = currentUser.display_name.split(" ")[0] || "Kamu";
  const searchStages = React.useMemo(
    () => buildSearchStages(thinkingQuery),
    [thinkingQuery],
  );

  const handleSend = async (customText?: string) => {
    const text = (customText ?? inputValue).trim();
    if (!text || isSending) return;
    setInputValue("");
    setQuickPopoverOpen(false);
    setThinkingQuery(text);
    setThinkingStage(0);
    setIsSending(true);
    try {
      await sendChatMessage(text);
    } catch {
      toast.error("Gagal memproses pesan. Coba lagi.");
    } finally {
      setIsSending(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void handleSend();
    }
  };

  const handleActionDecision = async (
    threadId: string,
    messageId: string,
    decision: "approved" | "rejected",
  ) => {
    await resolvePendingAction(threadId, messageId, decision);
    if (decision === "approved") {
      toast.success("Perubahan profil diterapkan (HITL #2 disetujui).");
    } else {
      toast.info("Usulan perubahan profil dibatalkan.");
    }
  };

  const selectedCompetition =
    selectedItem?.type === "competition"
      ? competitions.find((c) => c.id === selectedItem.id)
      : undefined;
  const selectedJob =
    selectedItem?.type === "job"
      ? jobs.find((j) => j.id === selectedItem.id)
      : undefined;

  const quickPromptPopover = (
    <Popover open={quickPopoverOpen} onOpenChange={setQuickPopoverOpen}>
      <PopoverTrigger
        render={
          <Button
            type="button"
            variant="secondary"
            size="icon-xs"
            aria-label="Prompt cepat"
            className="rounded-full"
          />
        }
      >
        <Plus className="size-3.5" />
      </PopoverTrigger>
      <PopoverContent
        side="top"
        align="start"
        sideOffset={8}
        className="w-[260px] gap-1 border border-hairline bg-popover p-1.5 shadow-lg ring-0"
      >
        <p className="px-2 py-1 text-[10px] font-bold uppercase tracking-wider text-ink-subtle">
          Prompt Cepat
        </p>
        {starterChips.map((chip) => {
          const Icon = chip.icon;
          return (
            <Button
              key={chip.label}
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => void handleSend(chip.prompt)}
              className="h-auto w-full justify-start gap-2.5 px-2 py-2 text-left"
            >
              <span className="flex size-6 shrink-0 items-center justify-center rounded-[6px] bg-brand-tint text-brand-text">
                <Icon className="size-3.5" />
              </span>
              <span className="min-w-0">
                <span className="block truncate text-[12px] font-semibold text-ink">
                  {chip.label}
                </span>
                <span className="block truncate text-[11px] font-normal text-ink-muted">
                  {chip.hint}
                </span>
              </span>
            </Button>
          );
        })}
      </PopoverContent>
    </Popover>
  );

  return (
    <>
      <WorkspaceShell
        sidebarTitle="Menu Navigasi Obrolan"
        headerTitle={activeThread?.title ?? "Obrolan Baru"}
        headerActions={
          roleKey === "guest" ? (
            <Badge variant="accent" className="hidden sm:inline-flex">
              Mode Guest
            </Badge>
          ) : undefined
        }
        mobileHeaderExtra={
          <Tooltip>
            <TooltipTrigger
              render={
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  onClick={() => {
                    createNewThread();
                    setSelectedItem(null);
                  }}
                  aria-label="Obrolan baru"
                />
              }
            >
              <Plus className="size-4" />
            </TooltipTrigger>
            <TooltipContent side="bottom">Obrolan baru</TooltipContent>
          </Tooltip>
        }
        sidebar={({ collapsed, onToggleCollapse, onNavigate }) => (
          <AppSidebar
            collapsed={collapsed}
            onToggleCollapse={onToggleCollapse}
            onNavigate={onNavigate}
          />
        )}
        rightPanel={
          selectedItem && isDesktopLg ? (
            <aside className="h-full w-[420px] shrink-0 border-l border-hairline bg-surface">
              <DetailDrawerContent
                item={selectedItem}
                competition={selectedCompetition}
                job={selectedJob}
                onClose={() => setSelectedItem(null)}
                onAskFollowUp={(prompt) => {
                  void handleSend(prompt);
                }}
              />
            </aside>
          ) : undefined
        }
      >
        {isEmpty ? (
          <div className="relative flex flex-1 flex-col items-center justify-center overflow-y-auto bg-hero-mesh px-5 py-10">
            <div className="flex w-full max-w-[680px] flex-col items-center">
              <Badge variant="brand" className="mb-4 h-6 gap-1.5 px-3">
                <Sparkles className="size-3" />
                <span>
                  {roleKey === "guest"
                    ? "Mode Guest • Eksplorasi Cepat"
                    : "Asisten Agentic CampusGrow-in"}
                </span>
              </Badge>

              <div className="flex items-center justify-center gap-3 text-center">
                <Image
                  src="/assets/brand-mark.svg"
                  alt=""
                  width={32}
                  height={32}
                  unoptimized
                  className="shrink-0 rounded-[9px] shadow-xs"
                />
                <h1 className="text-[22px] font-bold tracking-[-0.025em] text-ink sm:text-[28px]">
                  {roleKey === "student"
                    ? `Halo ${firstName}, mau cari peluang apa hari ini?`
                    : roleKey === "lecturer"
                      ? `Halo ${currentUser.display_name}, butuh kandidat atau info lomba?`
                      : roleKey === "guest"
                        ? "Halo, mau jelajahi peluang atau talenta kampus?"
                        : `Halo ${currentUser.display_name}, talenta proyek apa yang dicari?`}
                </h1>
              </div>

              <Card className="mt-6 w-full gap-2 rounded-[20px] border-hairline/90 py-3.5 shadow-[0_14px_34px_-18px_rgba(19,93,75,0.22)] transition-all focus-within:border-brand/50 focus-within:ring-4 focus-within:ring-brand/10 dark:shadow-[0_14px_34px_-18px_rgba(0,0,0,0.6)] [--card-spacing:--spacing(4)]">
                <CardContent className="flex flex-col gap-2.5">
                  <Textarea
                    rows={2}
                    value={inputValue}
                    onChange={(e) => setInputValue(e.target.value)}
                    onKeyDown={handleKeyDown}
                    placeholder="Tanya lomba, magang, skill-gap, atau dosen pembimbing..."
                    aria-label="Tulis pertanyaan"
                    className="min-h-0 resize-none border-0 bg-transparent p-0 text-[14px] shadow-none focus-visible:ring-0"
                  />
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      {quickPromptPopover}
                      <span className="hidden text-[11px] text-ink-subtle sm:inline-flex sm:items-center sm:gap-1">
                        Tekan <Kbd className="h-4.5 border border-hairline bg-canvas text-[10px]">Enter</Kbd> untuk kirim
                      </span>
                    </div>
                    <Button
                      type="button"
                      size="icon-sm"
                      onClick={() => void handleSend()}
                      disabled={!inputValue.trim() || isSending}
                      aria-label="Kirim pesan"
                      className="rounded-full shadow-xs"
                    >
                      {isSending ? (
                        <Loader2 className="size-4 animate-spin" />
                      ) : (
                        <ArrowUp className="size-4" />
                      )}
                    </Button>
                  </div>
                </CardContent>
              </Card>

              {/* Rich Starter Prompt Cards */}
              <div className="mt-5 grid w-full grid-cols-1 gap-2.5 sm:grid-cols-2">
                {starterChips.map((chip) => {
                  const Icon = chip.icon;
                  return (
                    <Button
                      key={chip.label}
                      type="button"
                      variant="outline"
                      onClick={() => void handleSend(chip.prompt)}
                      className="card-interactive h-auto justify-start gap-3 rounded-[12px] border-hairline bg-surface/90 px-3.5 py-3 text-left hover:border-brand/35 hover:bg-surface"
                    >
                      <span className="flex size-9 shrink-0 items-center justify-center rounded-[9px] bg-brand-tint text-brand-text">
                        <Icon className="size-4" />
                      </span>
                      <span className="min-w-0">
                        <span className="block truncate text-[13px] font-semibold text-ink">
                          {chip.label}
                        </span>
                        <span className="block truncate text-[11px] font-normal text-ink-muted">
                          {chip.hint}
                        </span>
                      </span>
                    </Button>
                  );
                })}
              </div>
            </div>
          </div>
        ) : (
          <>
            <div className="min-h-0 flex-1 overflow-y-auto px-4 py-5 sm:px-7">
              <div className="mx-auto flex w-full max-w-[748px] flex-col gap-6 pb-4">
                {messages.map((msg) => {
                  if (msg.role === "user") {
                    return (
                      <div key={msg.id} className="flex justify-end">
                        <div className="max-w-[82%] rounded-[20px] rounded-br-[6px] border border-hairline/70 bg-bubble-user px-4 py-3 text-[14px] leading-[1.55] text-ink shadow-2xs">
                          {msg.content}
                        </div>
                      </div>
                    );
                  }

                  return (
                    <div key={msg.id} className="flex items-start gap-3">
                      {/* Crisp AI Assistant Emblem */}
                      <div className="mt-0.5 hidden size-7 shrink-0 items-center justify-center rounded-[8px] border border-brand/20 bg-brand-tint text-brand-text sm:flex">
                        <Sparkles className="size-3.5" />
                      </div>

                      <div className="flex min-w-0 flex-1 flex-col gap-3">
                        {/* Collapsible Langkah Agen */}
                        {msg.steps && msg.steps.length > 0 && (
                          <Collapsible>
                            <CollapsibleTrigger className="group inline-flex items-center gap-1.5 rounded-full border border-hairline bg-surface px-2.5 py-1 text-[11px] font-semibold text-ink-muted shadow-2xs transition-colors hover:border-brand/30 hover:text-ink cursor-pointer">
                              <Search className="size-3 text-brand-text" />
                              <span>Langkah pencarian ({msg.steps.length})</span>
                              <ChevronDown className="size-3.5 transition-transform duration-150 group-data-[panel-open]:rotate-180" />
                            </CollapsibleTrigger>
                            <CollapsibleContent className="mt-2">
                              <Card size="sm" className="border-brand/15 bg-surface/90">
                                <CardContent className="flex flex-col gap-2.5 text-[12px]">
                                  {msg.steps.map((s) => (
                                    <div key={s.step} className="flex items-start gap-2.5">
                                      <Badge
                                        variant="brand"
                                        className="mt-0.5 size-5 justify-center p-0 font-mono text-[10px]"
                                      >
                                        {s.step}
                                      </Badge>
                                      <div className="min-w-0">
                                        <Badge
                                          variant="neutral"
                                          className="rounded-[4px] font-mono text-[10px] text-brand-text"
                                        >
                                          {s.tool}
                                        </Badge>
                                        <p className="mt-1 text-ink-muted">{s.summary}</p>
                                      </div>
                                    </div>
                                  ))}
                                </CardContent>
                              </Card>
                            </CollapsibleContent>
                          </Collapsible>
                        )}

                        <p className="text-[14px] leading-[1.6] text-ink">{msg.content}</p>

                        {/* DB Result Cards with Accent Strip & Hover Lift */}
                        {msg.items && msg.items.length > 0 && (
                          <div
                            className={cn(
                              "grid grid-cols-1 gap-3",
                              !selectedItem && "sm:grid-cols-2",
                            )}
                          >
                            {msg.items.map((item) => {
                              const isSelected =
                                selectedItem?.id === item.id &&
                                selectedItem?.type === item.type;

                              if (item.type === "competition") {
                                return (
                                  <Card
                                    key={`${item.type}-${item.id}`}
                                    size="sm"
                                    onClick={() => setSelectedItem(item)}
                                    className={cn(
                                      "card-interactive justify-between border-l-[3px] border-l-brand cursor-pointer",
                                      isSelected
                                        ? "border-brand bg-brand-tint/45 ring-1 ring-brand/20"
                                        : "hover:border-brand/40",
                                    )}
                                  >
                                    <CardContent className="flex h-full flex-col justify-between gap-2.5">
                                      <div className="flex flex-col gap-2">
                                        <div className="flex items-center justify-between gap-2">
                                          <div className="flex items-center gap-1.5">
                                            <Badge variant="brand">Lomba</Badge>
                                            <Badge variant="accent">
                                              {item.deadline_label}
                                            </Badge>
                                          </div>
                                          <Trophy className="size-4 shrink-0 text-brand-text/70" />
                                        </div>
                                        <h3 className="text-[14px] font-semibold leading-[1.35] text-ink">
                                          {item.title}
                                        </h3>
                                        <p className="text-[12px] text-ink-muted">
                                          {item.organizer} • {item.team_mode_label} •{" "}
                                          {item.fee_text}
                                        </p>
                                      </div>
                                      <div className="flex items-center justify-between border-t border-hairline/70 pt-2.5">
                                        <Button
                                          type="button"
                                          variant="link"
                                          size="xs"
                                          onClick={(e) => {
                                            e.stopPropagation();
                                            setSelectedItem(item);
                                          }}
                                          className="h-auto px-0 text-[12px]"
                                        >
                                          Lihat Detail
                                        </Button>
                                        <Button
                                          render={
                                            <a
                                              href={item.registration_url}
                                              target="_blank"
                                              rel="noopener noreferrer"
                                              onClick={(e) => e.stopPropagation()}
                                            />
                                          }
                                          variant="ghost"
                                          size="xs"
                                          className="h-auto px-1.5 text-[12px] font-normal text-ink-muted"
                                        >
                                          <span>Daftar</span>
                                          <ExternalLink className="size-3" />
                                        </Button>
                                      </div>
                                    </CardContent>
                                  </Card>
                                );
                              }

                              if (item.type === "job") {
                                return (
                                  <Card
                                    key={`${item.type}-${item.id}`}
                                    size="sm"
                                    onClick={() => setSelectedItem(item)}
                                    className={cn(
                                      "card-interactive justify-between border-l-[3px] border-l-accent-text/75 cursor-pointer",
                                      isSelected
                                        ? "border-brand bg-brand-tint/45 ring-1 ring-brand/20"
                                        : "hover:border-brand/40",
                                    )}
                                  >
                                    <CardContent className="flex h-full flex-col justify-between gap-2.5">
                                      <div className="flex flex-col gap-2">
                                        <div className="flex items-center justify-between gap-2">
                                          <div className="flex items-center gap-1.5">
                                            <Badge variant="brand">
                                              {item.kind === "internship" ? "Magang" : "Loker"}
                                            </Badge>
                                            <Badge variant="neutral" className="capitalize">
                                              {item.work_mode}
                                            </Badge>
                                          </div>
                                          <Briefcase className="size-4 shrink-0 text-accent-text/75" />
                                        </div>
                                        <h3 className="text-[14px] font-semibold leading-[1.35] text-ink">
                                          {item.title}
                                        </h3>
                                        <p className="text-[12px] text-ink-muted">
                                          {item.company} • {item.duration_or_location} •{" "}
                                          {item.platform_origin}
                                        </p>
                                      </div>
                                      <div className="flex items-center justify-between border-t border-hairline/70 pt-2.5">
                                        <Button
                                          type="button"
                                          variant="link"
                                          size="xs"
                                          onClick={(e) => {
                                            e.stopPropagation();
                                            setSelectedItem(item);
                                          }}
                                          className="h-auto px-0 text-[12px]"
                                        >
                                          Lihat Detail
                                        </Button>
                                        <Button
                                          render={
                                            <a
                                              href={item.application_url}
                                              target="_blank"
                                              rel="noopener noreferrer"
                                              onClick={(e) => e.stopPropagation()}
                                            />
                                          }
                                          variant="ghost"
                                          size="xs"
                                          className="h-auto px-1.5 text-[12px] font-normal text-ink-muted"
                                        >
                                          <span>Lamar</span>
                                          <ExternalLink className="size-3" />
                                        </Button>
                                      </div>
                                    </CardContent>
                                  </Card>
                                );
                              }

                              if (item.type === "student") {
                                return (
                                  <Card
                                    key={`${item.type}-${item.id}`}
                                    size="sm"
                                    onClick={() => setSelectedItem(item)}
                                    className={cn(
                                      "card-interactive justify-between border-l-[3px] border-l-brand cursor-pointer",
                                      isSelected
                                        ? "border-brand bg-brand-tint/45 ring-1 ring-brand/20"
                                        : "hover:border-brand/40",
                                    )}
                                  >
                                    <CardContent className="flex h-full flex-col justify-between gap-2">
                                      <div className="flex flex-col gap-1.5">
                                        <div className="flex items-center justify-between gap-2">
                                          <Badge variant="brand">Mahasiswa Public</Badge>
                                          <UserCheck className="size-4 shrink-0 text-brand-text/70" />
                                        </div>
                                        <h3 className="text-[14px] font-semibold text-ink">
                                          {item.name}
                                        </h3>
                                        <p className="text-[12px] text-ink-muted">
                                          {item.study_program} • Sem {item.semester}
                                        </p>
                                        <div className="mt-1 flex flex-wrap gap-1">
                                          {item.skills.slice(0, 4).map((s) => (
                                            <Badge
                                              key={s}
                                              variant="neutral"
                                              className="rounded-[6px] font-normal text-ink"
                                            >
                                              {s}
                                            </Badge>
                                          ))}
                                        </div>
                                      </div>
                                      <Button
                                        type="button"
                                        variant="link"
                                        size="xs"
                                        className="mt-2 h-auto w-fit px-0 text-[12px]"
                                      >
                                        Lihat Detail
                                      </Button>
                                    </CardContent>
                                  </Card>
                                );
                              }

                              return (
                                <Card
                                  key={`${item.type}-${item.id}`}
                                  size="sm"
                                  onClick={() => setSelectedItem(item)}
                                  className={cn(
                                    "card-interactive justify-between border-l-[3px] border-l-brand cursor-pointer",
                                    isSelected
                                      ? "border-brand bg-brand-tint/45 ring-1 ring-brand/20"
                                      : "hover:border-brand/40",
                                  )}
                                >
                                  <CardContent className="flex h-full flex-col justify-between gap-2">
                                    <div className="flex flex-col gap-1.5">
                                      <div className="flex items-center justify-between gap-2">
                                        <Badge variant="brand">Tersedia Membimbing</Badge>
                                        <GraduationCap className="size-4 shrink-0 text-brand-text/70" />
                                      </div>
                                      <h3 className="text-[14px] font-semibold text-ink">
                                        {item.name}
                                      </h3>
                                      <p className="text-[12px] text-ink-muted">
                                        {item.faculty}
                                      </p>
                                      <div className="mt-1 flex flex-wrap gap-1">
                                        {item.expertise.slice(0, 3).map((e) => (
                                          <Badge
                                            key={e}
                                            variant="neutral"
                                            className="rounded-[6px] font-normal text-ink"
                                          >
                                            {e}
                                          </Badge>
                                        ))}
                                      </div>
                                    </div>
                                    <Button
                                      type="button"
                                      variant="link"
                                      size="xs"
                                      className="mt-2 h-auto w-fit px-0 text-[12px]"
                                    >
                                      Lihat Detail
                                    </Button>
                                  </CardContent>
                                </Card>
                              );
                            })}
                          </div>
                        )}

                        {/* Styled Skill-Gap / Learning Recommendations Card */}
                        {msg.learning_recommendations &&
                          msg.learning_recommendations.length > 0 && (
                            <Card
                              size="sm"
                              className="border-brand/15 bg-brand-tint/45"
                            >
                              <CardContent className="flex flex-col gap-2">
                                <div className="flex items-center gap-1.5 text-[12px] font-semibold text-brand-text">
                                  <Lightbulb className="size-3.5" />
                                  <span>Saran Persiapan &amp; Penutupan Skill-Gap</span>
                                </div>
                                <ul className="flex flex-col gap-1.5 text-[13px] text-ink">
                                  {msg.learning_recommendations.map((rec) => (
                                    <li
                                      key={rec.skill}
                                      className="flex items-start gap-2 leading-[1.5]"
                                    >
                                      <span className="mt-2 size-1.5 shrink-0 rounded-full bg-brand" />
                                      <span>{rec.suggestion}</span>
                                    </li>
                                  ))}
                                </ul>
                              </CardContent>
                            </Card>
                          )}

                        {/* HITL #2 Confirmation Card */}
                        {msg.pending_action && activeThread && (
                          <Card
                            size="sm"
                            className={cn(
                              msg.pending_action.status === "pending"
                                ? "border-accent-text/25 bg-accent-tint shadow-xs"
                                : msg.pending_action.status === "approved"
                                  ? "border-brand/25 bg-brand-tint"
                                  : "border-hairline bg-surface",
                            )}
                          >
                            <CardContent className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                              <div className="flex items-start gap-3">
                                <span
                                  className={cn(
                                    "mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-[8px]",
                                    msg.pending_action.status === "pending"
                                      ? "bg-surface/80 text-accent-text"
                                      : msg.pending_action.status === "approved"
                                        ? "bg-surface/80 text-brand-text"
                                        : "bg-sidebar-surface text-ink-muted",
                                  )}
                                >
                                  {msg.pending_action.status === "approved" ? (
                                    <CheckCircle2 className="size-4" />
                                  ) : (
                                    <ShieldAlert className="size-4" />
                                  )}
                                </span>
                                <div>
                                  <p className="text-[14px] font-semibold text-ink">
                                    {msg.pending_action.title}
                                  </p>
                                  <p className="mt-0.5 text-[12px] text-ink-muted">
                                    {msg.pending_action.summary}
                                  </p>
                                </div>
                              </div>

                              {msg.pending_action.status === "pending" ? (
                                <div className="flex shrink-0 items-center gap-2">
                                  <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    onClick={() =>
                                      void handleActionDecision(
                                        activeThread.id,
                                        msg.id,
                                        "rejected",
                                      )
                                    }
                                    className="flex-1 sm:flex-none"
                                  >
                                    Batal
                                  </Button>
                                  <Button
                                    type="button"
                                    size="sm"
                                    onClick={() =>
                                      void handleActionDecision(
                                        activeThread.id,
                                        msg.id,
                                        "approved",
                                      )
                                    }
                                    className="flex-1 sm:flex-none"
                                  >
                                    Setujui
                                  </Button>
                                </div>
                              ) : msg.pending_action.status === "approved" ? (
                                <Badge variant="brand" className="h-7 px-3 text-[12px]">
                                  <CheckCircle2 className="size-3.5" />
                                  <span>Disetujui &amp; Diterapkan</span>
                                </Badge>
                              ) : (
                                <Badge variant="neutral" className="h-7 px-3 text-[12px]">
                                  <XCircle className="size-3.5" />
                                  <span>Dibatalkan</span>
                                </Badge>
                              )}
                            </CardContent>
                          </Card>
                        )}
                      </div>
                    </div>
                  );
                })}

                {/* Live AI Searching Animation with shadcn Skeleton */}
                {isSending && (
                  <div className="flex items-start gap-3 animate-in fade-in-0 slide-in-from-bottom-2 duration-200">
                    <div className="mt-0.5 hidden size-7 shrink-0 items-center justify-center rounded-[8px] border border-brand/25 bg-brand-tint text-brand-text sm:flex">
                      <Sparkles className="size-3.5 animate-pulse" />
                    </div>

                    <Card
                      size="sm"
                      role="status"
                      aria-live="polite"
                      className="flex-1 border-brand/25 bg-surface shadow-xs"
                    >
                      <CardContent className="flex flex-col gap-3">
                        <div className="flex items-center justify-between gap-3">
                          <div className="flex items-center gap-2.5">
                            <span className="relative flex size-6 shrink-0 items-center justify-center rounded-full bg-brand-tint text-brand-text">
                              <span className="absolute inset-0 animate-ping rounded-full bg-brand/20" />
                              <Loader2 className="relative size-3.5 animate-spin" />
                            </span>
                            <div className="flex items-center gap-2">
                              <span className="text-[13px] font-semibold text-ink">
                                {searchStages[thinkingStage] ?? searchStages[0]}
                              </span>
                              <span className="inline-flex items-center gap-1" aria-hidden="true">
                                <span className="size-1.5 animate-bounce rounded-full bg-brand [animation-delay:0ms]" />
                                <span className="size-1.5 animate-bounce rounded-full bg-brand [animation-delay:150ms]" />
                                <span className="size-1.5 animate-bounce rounded-full bg-brand [animation-delay:300ms]" />
                              </span>
                            </div>
                          </div>
                          <Badge variant="brand" className="hidden font-mono sm:inline-flex">
                            <Search className="size-3" />
                            <span>Agentic Search</span>
                          </Badge>
                        </div>

                        <div className="flex flex-col gap-1.5 pl-8.5 text-[12px]">
                          {searchStages.map((stageLabel, idx) => {
                            const isDone = idx < thinkingStage;
                            const isActive = idx === thinkingStage;
                            return (
                              <div
                                key={stageLabel}
                                className={cn(
                                  "flex items-center gap-2 transition-opacity duration-200",
                                  isDone
                                    ? "text-brand-text"
                                    : isActive
                                      ? "font-medium text-ink"
                                      : "text-ink-subtle opacity-50",
                                )}
                              >
                                {isDone ? (
                                  <CheckCircle2 className="size-3.5 shrink-0 text-brand-text" />
                                ) : isActive ? (
                                  <Loader2 className="size-3.5 shrink-0 animate-spin text-brand-text" />
                                ) : (
                                  <span className="size-3.5 shrink-0 rounded-full border border-strong-border" />
                                )}
                                <span>{stageLabel}</span>
                              </div>
                            );
                          })}
                        </div>

                        {/* Real shadcn Skeleton Preview Cards */}
                        <div className="grid grid-cols-1 gap-2.5 pt-1 sm:grid-cols-2">
                          <div className="rounded-[10px] border border-hairline bg-canvas p-3">
                            <div className="flex gap-2">
                              <Skeleton className="h-4 w-14 rounded-full" />
                              <Skeleton className="h-4 w-16 rounded-full" />
                            </div>
                            <Skeleton className="mt-2.5 h-3.5 w-3/4" />
                            <Skeleton className="mt-2 h-2.5 w-1/2" />
                          </div>
                          <div className="hidden rounded-[10px] border border-hairline bg-canvas p-3 sm:block">
                            <div className="flex gap-2">
                              <Skeleton className="h-4 w-16 rounded-full" />
                              <Skeleton className="h-4 w-14 rounded-full" />
                            </div>
                            <Skeleton className="mt-2.5 h-3.5 w-2/3" />
                            <Skeleton className="mt-2 h-2.5 w-1/2" />
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                  </div>
                )}

                <div ref={scrollEndRef} />
              </div>
            </div>

            {/* Bottom Floating Composer */}
            <div className="shrink-0 px-4 pt-2 pb-4 sm:px-7 sm:pb-5">
              <div className="mx-auto w-full max-w-[748px]">
                <Card className="gap-2 rounded-[20px] border-hairline/90 py-3 shadow-[0_10px_28px_-14px_rgba(22,27,25,0.16)] transition-all focus-within:border-brand/50 focus-within:ring-4 focus-within:ring-brand/10 dark:shadow-[0_10px_28px_-14px_rgba(0,0,0,0.6)] [--card-spacing:--spacing(4)]">
                  <CardContent className="flex flex-col gap-2">
                    <Textarea
                      rows={1}
                      value={inputValue}
                      onChange={(e) => setInputValue(e.target.value)}
                      onKeyDown={handleKeyDown}
                      placeholder={
                        selectedItem
                          ? "Tanya lanjutan tentang peluang ini..."
                          : "Tulis pertanyaan…"
                      }
                      aria-label="Tulis pertanyaan"
                      className="min-h-[24px] max-h-32 resize-none border-0 bg-transparent p-0 text-[14px] shadow-none focus-visible:ring-0"
                    />
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        {quickPromptPopover}
                        <span className="hidden text-[11px] text-ink-subtle sm:inline-flex sm:items-center sm:gap-1">
                          <Kbd className="h-4.5 border border-hairline bg-canvas text-[10px]">
                            Enter
                          </Kbd>{" "}
                          kirim
                        </span>
                      </div>
                      <Button
                        type="button"
                        size="icon-sm"
                        onClick={() => void handleSend()}
                        disabled={!inputValue.trim() || isSending}
                        aria-label="Kirim"
                        className="rounded-full shadow-xs"
                      >
                        {isSending ? (
                          <Loader2 className="size-4 animate-spin" />
                        ) : (
                          <ArrowUp className="size-4" />
                        )}
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              </div>
            </div>
          </>
        )}
      </WorkspaceShell>

      {/* Mobile / Tablet Detail Drawer Sheet (< 1024px) */}
      {!isDesktopLg && (
        <Sheet
          open={Boolean(selectedItem)}
          onOpenChange={(open) => {
            if (!open) setSelectedItem(null);
          }}
        >
          <SheetContent
            side="right"
            showCloseButton={false}
            className="w-full max-w-[420px] border-l border-hairline bg-surface p-0"
          >
            <SheetTitle className="sr-only">Detail Peluang</SheetTitle>
            {selectedItem && (
              <DetailDrawerContent
                item={selectedItem}
                competition={selectedCompetition}
                job={selectedJob}
                onClose={() => setSelectedItem(null)}
                onAskFollowUp={(prompt) => {
                  setSelectedItem(null);
                  void handleSend(prompt);
                }}
              />
            )}
          </SheetContent>
        </Sheet>
      )}
    </>
  );
}
