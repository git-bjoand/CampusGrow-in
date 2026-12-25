"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  ArrowUp,
  Award,
  BookOpen,
  Briefcase,
  CheckCheck,
  ChevronDown,
  ExternalLink,
  FileText,
  GraduationCap,
  Megaphone,
  Plus,
  ShieldCheck,
  Sparkles,
  Upload,
} from "lucide-react";
import { toast } from "sonner";
import { BrandLogo } from "@/components/shared/brand-logo";
import { ThemeToggle } from "@/components/shared/theme-toggle";
import { useAppState } from "@/components/providers/app-providers";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";

export default function LandingPage() {
  const router = useRouter();
  const { isAuthenticated, currentUser, loginAsRole } = useAppState();

  const isRealAccount = isAuthenticated && currentUser.role !== "guest";
  const topbarAuthHref = isRealAccount
    ? currentUser.role === "admin_cdc"
      ? "/admin"
      : "/chat"
    : "/login";

  const handleStartGuestChat = () => {
    loginAsRole("guest");
    toast.info("Masuk ke obrolan sebagai akun Guest.");
    router.push("/chat");
  };

  return (
    <div className="flex min-h-screen flex-col bg-canvas text-ink">
      {/* Topbar */}
      <header className="sticky top-0 z-30 h-[68px] border-b border-hairline/80 bg-canvas/85 backdrop-blur-md">
        <div className="mx-auto flex h-full max-w-[1200px] items-center justify-between px-5 sm:px-8">
          <BrandLogo href="/" />
          <nav className="flex items-center gap-3 sm:gap-5">
            <a
              href="#fitur"
              className="hidden text-[14px] font-medium text-ink-muted transition-colors hover:text-ink sm:inline-block"
            >
              Fitur
            </a>
            <a
              href="#untuk-kampus"
              className="hidden text-[14px] font-medium text-ink-muted transition-colors hover:text-ink sm:inline-block"
            >
              Untuk Kampus
            </a>
            <Button render={<Link href={topbarAuthHref} />} size="default">
              {isRealAccount ? "Buka Workspace" : "Masuk"}
            </Button>
            <ThemeToggle className="hidden sm:inline-flex" />
            <ThemeToggle compact className="sm:hidden" />
          </nav>
        </div>
      </header>

      <main className="flex-1">
        {/* Hero Show-Off with Ambient Mesh & Subtle Dot Grid */}
        <section className="relative overflow-hidden bg-hero-mesh">
          <div className="pointer-events-none absolute inset-0 bg-dot-grid opacity-35 [mask-image:radial-gradient(ellipse_70%_55%_at_50%_15%,#000_35%,transparent_100%)]" />

          <div className="relative mx-auto max-w-[1080px] px-5 pt-14 pb-18 sm:px-8 sm:pt-20 sm:pb-24">
            <div className="mx-auto max-w-[740px] text-center">
              <Badge
                variant="brand"
                className="mb-5 h-7 gap-1.5 border-brand/25 bg-surface/90 px-3.5 text-[12px] shadow-2xs backdrop-blur-xs"
              >
                <Sparkles className="size-3.5 text-brand-text" />
                <span>Agentic AI • Ekosistem Talenta Kampus</span>
              </Badge>

              <h1 className="text-[34px] font-bold leading-[1.12] tracking-[-0.035em] text-ink sm:text-[52px]">
                Satu obrolan untuk{" "}
                <span className="bg-gradient-to-r from-[#135d4b] via-[#1b7a62] to-[#26967a] bg-clip-text text-transparent dark:from-[#4ac4a2] dark:via-[#63d4b4] dark:to-[#8ce6cc]">
                  semua peluang kampus.
                </span>
              </h1>

              <p className="mx-auto mt-4 max-w-[580px] text-[15px] leading-[1.65] text-ink-muted sm:text-[17px]">
                Temukan lomba terkurasi, magang relevan, analisis skill-gap, rekan tim, hingga
                dosen pembimbing lewat satu ruang chat berbasis data.
              </p>

              <div className="mt-8 flex flex-col items-center justify-center gap-3">
                <Button
                  type="button"
                  size="lg"
                  onClick={handleStartGuestChat}
                  className="h-12 rounded-[12px] px-7 text-[15px] shadow-[0_10px_24px_-8px_rgba(19,93,75,0.5)] transition-transform hover:-translate-y-0.5"
                >
                  <span>Mulai Sekarang</span>
                  <ArrowRight className="size-4" />
                </Button>
                <p className="text-[12px] text-ink-subtle">
                  Langsung coba chat sebagai akun Guest — tanpa perlu login terlebih dahulu
                </p>
              </div>

              {/* 4 Role Pillar Pills */}
              <div className="mt-7 flex flex-wrap items-center justify-center gap-2">
                <Badge variant="outline" className="h-7 gap-1.5 bg-surface/85 px-3 text-ink-muted">
                  <GraduationCap className="size-3.5 text-brand-text" />
                  <span>Mahasiswa</span>
                </Badge>
                <Badge variant="outline" className="h-7 gap-1.5 bg-surface/85 px-3 text-ink-muted">
                  <BookOpen className="size-3.5 text-brand-text" />
                  <span>Dosen Pembimbing</span>
                </Badge>
                <Badge variant="outline" className="h-7 gap-1.5 bg-surface/85 px-3 text-ink-muted">
                  <Briefcase className="size-3.5 text-brand-text" />
                  <span>Stakeholder &amp; Mitra</span>
                </Badge>
                <Badge variant="outline" className="h-7 gap-1.5 bg-surface/85 px-3 text-ink-muted">
                  <ShieldCheck className="size-3.5 text-accent-text" />
                  <span>Admin CDC</span>
                </Badge>
              </div>
            </div>

            {/* Interactive Browser Preview Card with Soft Emerald Halo */}
            <div className="relative mt-12">
              <div className="pointer-events-none absolute -inset-2 rounded-[22px] bg-gradient-to-b from-brand/15 via-transparent to-accent-text/10 blur-xl" />
              <Card className="relative gap-0 rounded-[16px] border-hairline/90 py-0 shadow-[0_24px_60px_-24px_rgba(22,27,25,0.18)] dark:shadow-[0_24px_60px_-24px_rgba(0,0,0,0.65)]">
                {/* Browser Bar */}
                <div className="flex items-center justify-between border-b border-hairline bg-sidebar-surface px-4 py-2.5">
                  <div className="flex items-center gap-1.5">
                    <span className="size-2.5 rounded-full bg-[#e58b7e]" />
                    <span className="size-2.5 rounded-full bg-[#e6c473]" />
                    <span className="size-2.5 rounded-full bg-[#68b88e]" />
                  </div>
                  <Badge
                    variant="outline"
                    className="rounded-[6px] bg-surface px-3 font-mono text-[11px] font-normal text-ink-muted"
                  >
                    campusgrow.ac.id/chat
                  </Badge>
                  <Badge variant="brand" className="hidden text-[10px] sm:inline-flex">
                    Live Preview
                  </Badge>
                </div>

                {/* App Preview Body */}
                <div className="grid grid-cols-1 md:grid-cols-[220px_1fr]">
                  {/* Mini Sidebar */}
                  <div className="hidden flex-col gap-3 border-r border-hairline bg-sidebar-surface p-3.5 md:flex">
                    <BrandLogo size={22} className="gap-2 text-[13px]" />
                    <Button
                      type="button"
                      onClick={handleStartGuestChat}
                      variant="outline"
                      size="sm"
                      className="justify-start border-hairline bg-surface"
                    >
                      <Plus className="size-3.5" />
                      <span>Obrolan Baru</span>
                    </Button>
                    <Separator />
                    <div className="flex flex-col gap-1">
                      <span className="px-2 text-[10px] font-semibold uppercase tracking-wider text-ink-subtle">
                        RIWAYAT
                      </span>
                      <div className="rounded-[7px] bg-sidebar-active px-2.5 py-1.5 text-[12px] font-semibold text-ink">
                        Lomba AI &amp; Magang Data
                      </div>
                      <div className="rounded-[7px] px-2.5 py-1.5 text-[12px] text-ink-muted">
                        Dosen Pembimbing NLP
                      </div>
                      <div className="rounded-[7px] px-2.5 py-1.5 text-[12px] text-ink-muted">
                        Rekan Tim UI/UX
                      </div>
                    </div>
                  </div>

                  {/* Mini Chat Area */}
                  <div className="flex flex-col justify-between gap-5 bg-canvas p-5 sm:p-6">
                    <div className="flex flex-col gap-4">
                      <div className="flex justify-end">
                        <div className="rounded-[18px] rounded-br-[6px] bg-bubble-user px-4 py-2.5 text-[13px] text-ink shadow-2xs">
                          Carikan lomba AI dan magang data yang cocok untuk semester 4.
                        </div>
                      </div>

                      <div className="flex flex-col gap-3">
                        <div className="inline-flex items-center gap-1.5 text-[12px] font-semibold text-brand-text">
                          <Sparkles className="size-3.5" />
                          <span>Langkah pencarian (3)</span>
                          <ChevronDown className="size-3.5" />
                        </div>
                        <p className="text-[13px] text-ink">
                          Berikut peluang aktif yang sesuai dengan keahlian Python &amp;
                          profilmu:
                        </p>

                        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                          <Card
                            size="sm"
                            className="card-interactive gap-2 border-l-[3px] border-l-brand"
                          >
                            <CardContent className="flex flex-col gap-2">
                              <div className="flex items-center gap-1.5">
                                <Badge variant="brand">Lomba</Badge>
                                <Badge variant="accent">14 hari lagi</Badge>
                              </div>
                              <p className="text-[13px] font-semibold text-ink">
                                GEMASTIK 2026 — Divisi Data Mining
                              </p>
                              <p className="text-[11px] text-ink-muted">
                                Puspresnas • Tim 2–3 orang • 18 Mei 2026
                              </p>
                              <Button
                                type="button"
                                variant="link"
                                size="xs"
                                onClick={handleStartGuestChat}
                                className="mt-1 h-auto w-fit px-0 text-[12px]"
                              >
                                <span>Buka Detail</span>
                                <ExternalLink className="size-3" />
                              </Button>
                            </CardContent>
                          </Card>

                          <Card
                            size="sm"
                            className="card-interactive gap-2 border-l-[3px] border-l-accent-text/70"
                          >
                            <CardContent className="flex flex-col gap-2">
                              <div className="flex items-center gap-1.5">
                                <Badge variant="brand">Magang</Badge>
                                <Badge variant="neutral">Remote</Badge>
                              </div>
                              <p className="text-[13px] font-semibold text-ink">
                                Junior Data &amp; AI Intern
                              </p>
                              <p className="text-[11px] text-ink-muted">
                                PT Solusi Data Nusantara • 3–6 bulan
                              </p>
                              <Button
                                type="button"
                                variant="link"
                                size="xs"
                                onClick={handleStartGuestChat}
                                className="mt-1 h-auto w-fit px-0 text-[12px]"
                              >
                                <span>Buka Detail</span>
                                <ExternalLink className="size-3" />
                              </Button>
                            </CardContent>
                          </Card>
                        </div>

                        <div className="rounded-[10px] border border-brand/15 bg-brand-tint/60 px-3.5 py-2.5 text-[12px] text-ink">
                          <span className="font-semibold text-brand-text">
                            Saran persiapan:{" "}
                          </span>
                          perkuat studi kasus evaluasi RAG dan FastAPI dasar sebelum seleksi
                          berkas.
                        </div>
                      </div>
                    </div>

                    {/* Mini Composer */}
                    <Button
                      type="button"
                      variant="outline"
                      onClick={handleStartGuestChat}
                      className="h-auto w-full justify-between rounded-full border-hairline bg-surface py-2 pr-2 pl-3.5 text-[13px] font-normal text-ink-muted shadow-xs hover:border-brand/40 hover:bg-surface"
                    >
                      <span className="inline-flex items-center gap-2.5 truncate">
                        <Plus className="size-4 shrink-0 text-brand-text" />
                        <span className="truncate">
                          Tanya lomba, magang, atau dosen pembimbing...
                        </span>
                      </span>
                      <span className="inline-flex size-8 shrink-0 items-center justify-center rounded-full bg-brand text-white">
                        <ArrowUp className="size-4" />
                      </span>
                    </Button>
                  </div>
                </div>
              </Card>
            </div>
          </div>
        </section>

        {/* Bento Show-Off Grid */}
        <section
          id="fitur"
          className="border-t border-hairline bg-surface/50 py-16 sm:py-22"
        >
          <div className="mx-auto max-w-[1120px] px-5 sm:px-8">
            <div className="max-w-[600px]">
              <Badge variant="brand" className="mb-2.5 uppercase tracking-[0.06em]">
                Dirancang Untuk Ekosistem Kampus
              </Badge>
              <h2 className="text-[26px] font-bold tracking-[-0.025em] text-ink sm:text-[32px]">
                Semua kebutuhan karier dan kolaborasi, dalam satu ruang.
              </h2>
            </div>

            <div className="mt-9 grid grid-cols-1 gap-5 md:grid-cols-2">
              <Card className="card-interactive bg-canvas">
                <CardHeader>
                  <div className="mb-1 flex size-10 items-center justify-center rounded-[10px] border border-brand/20 bg-brand-tint text-brand-text">
                    <Award className="size-5" />
                  </div>
                  <CardTitle className="text-[16px]">
                    Sertifikat &amp; Portofolio Mahasiswa
                  </CardTitle>
                  <CardDescription>
                    Unggah foto sertifikat, PDF, atau tautan kredensial untuk memperkuat
                    rekomendasi peluang.
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <Card size="sm" className="gap-3">
                    <CardContent className="flex flex-col gap-3">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[13px] font-semibold text-ink">
                          Google Data Analytics
                        </span>
                        <Badge variant="brand" className="font-mono">
                          PDF
                        </Badge>
                      </div>
                      <Separator />
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[13px] font-semibold text-ink">
                          Machine Learning Terapan
                        </span>
                        <Badge variant="accent">Tautan</Badge>
                      </div>
                      <div>
                        <Badge variant="neutral" className="h-7 rounded-[8px] px-2.5 text-ink">
                          <Upload className="size-3 text-brand-text" />
                          <span>+ Unggah Foto / PDF</span>
                        </Badge>
                      </div>
                    </CardContent>
                  </Card>
                </CardContent>
              </Card>

              <Card className="card-interactive bg-canvas">
                <CardHeader>
                  <div className="mb-1 flex size-10 items-center justify-center rounded-[10px] border border-brand/20 bg-brand-tint text-brand-text">
                    <BookOpen className="size-5" />
                  </div>
                  <CardTitle className="text-[16px]">
                    Dosen Pembimbing &amp; Publikasi
                  </CardTitle>
                  <CardDescription>
                    Temukan dosen berdasarkan bidang riset, artikel, paper, dan ketersediaan
                    membimbing.
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <Card size="sm">
                    <CardContent className="flex flex-col gap-3">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <p className="text-[14px] font-semibold text-ink">
                            Dr. Hendra Wijaya
                          </p>
                          <p className="text-[12px] text-ink-muted">
                            NLP &amp; Data Mining • FMIPA
                          </p>
                        </div>
                        <Badge variant="brand">Tersedia Membimbing</Badge>
                      </div>
                      <div className="flex items-center gap-2 rounded-[8px] border border-hairline bg-canvas px-3 py-2 text-[12px] font-semibold text-ink">
                        <FileText className="size-3.5 text-brand-text" />
                        <span>2 Publikasi • Paper &amp; Artikel</span>
                      </div>
                    </CardContent>
                  </Card>
                </CardContent>
              </Card>

              <Card className="card-interactive bg-canvas">
                <CardHeader>
                  <div className="mb-1 flex size-10 items-center justify-center rounded-[10px] border border-accent-text/20 bg-accent-tint text-accent-text">
                    <Megaphone className="size-5" />
                  </div>
                  <CardTitle className="text-[16px]">Info Lomba ke WhatsApp Resmi</CardTitle>
                  <CardDescription>
                    Pengumuman lomba terkurasi dikirim langsung ke grup resmi mahasiswa tanpa
                    spam.
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <Card
                    size="sm"
                    className="border-brand/20 bg-brand-tint/60"
                  >
                    <CardContent className="flex flex-col gap-1.5">
                      <span className="font-mono text-[11px] font-bold text-brand-text">
                        [INFO LOMBA TERVERIFIKASI]
                      </span>
                      <p className="text-[13px] font-semibold text-ink">
                        GEMASTIK 2026 — Divisi Data Mining
                      </p>
                      <div className="flex items-center justify-between gap-2 text-[12px] text-ink-muted">
                        <span>Deadline 18 Mei 2026 • Gratis</span>
                        <span className="inline-flex items-center gap-1 font-mono text-[10px] text-brand-text">
                          <span>10:15</span>
                          <CheckCheck className="size-3.5" />
                        </span>
                      </div>
                    </CardContent>
                  </Card>
                </CardContent>
              </Card>

              <Card className="card-interactive bg-canvas">
                <CardHeader>
                  <div className="mb-1 flex size-10 items-center justify-center rounded-[10px] border border-brand/20 bg-brand-tint text-brand-text">
                    <ShieldCheck className="size-5" />
                  </div>
                  <CardTitle className="text-[16px]">Privasi Terkendali Penuh</CardTitle>
                  <CardDescription>
                    Profilmu selalu privat secara bawaan dan hanya tampil bila kamu
                    mengizinkannya lewat konfirmasi HITL.
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <Card size="sm">
                    <CardContent className="flex flex-col gap-2">
                      <div className="flex items-center justify-between gap-3">
                        <span className="text-[13px] font-semibold text-ink">
                          Visibilitas Profil
                        </span>
                        <div className="inline-flex rounded-[8px] border border-hairline bg-sidebar-surface p-0.5 text-[11px]">
                          <span className="rounded-[6px] bg-surface px-2.5 py-1 font-semibold text-ink shadow-2xs">
                            Private
                          </span>
                          <span className="px-2.5 py-1 font-medium text-ink-muted">
                            Public
                          </span>
                        </div>
                      </div>
                      <p className="text-[12px] text-ink-muted">
                        Hanya muncul jika kamu izinkan.
                      </p>
                    </CardContent>
                  </Card>
                </CardContent>
              </Card>
            </div>
          </div>
        </section>

        {/* Closing CTA — Selalu menuju /login */}
        <section
          id="untuk-kampus"
          className="mx-auto max-w-[1120px] px-5 py-14 sm:px-8 sm:py-18"
        >
          <div className="relative overflow-hidden rounded-[18px] bg-brand-gradient px-7 py-10 text-white shadow-[0_20px_50px_-24px_rgba(19,93,75,0.65)] sm:px-12">
            <div className="pointer-events-none absolute inset-0 bg-dot-grid opacity-15" />
            <div className="relative flex flex-col items-start justify-between gap-6 sm:flex-row sm:items-center">
              <div>
                <Badge className="mb-3 border-white/20 bg-white/15 text-white">
                  Akses Penuh Profil &amp; Kolaborasi
                </Badge>
                <h2 className="text-[22px] font-bold tracking-[-0.02em] sm:text-[28px]">
                  Siap menemukan peluang berikutnya?
                </h2>
                <p className="mt-1.5 text-[14px] text-white/85">
                  Masuk menggunakan akun kampus atau mitra untuk personalisasi penuh dengan
                  asisten AI.
                </p>
              </div>
              <Button
                render={<Link href="/login" />}
                size="lg"
                className="h-11 shrink-0 bg-white px-6 text-[#135d4b] shadow-sm hover:bg-white/95"
              >
                <span>Masuk ke CampusGrow-in</span>
                <ArrowRight className="size-4" />
              </Button>
            </div>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-hairline bg-canvas">
        <div className="mx-auto flex h-[80px] max-w-[1120px] items-center justify-between px-5 sm:px-8">
          <BrandLogo href="/" size={24} />
          <p className="text-[12px] text-ink-muted">© 2026 CampusGrow-in</p>
        </div>
      </footer>
    </div>
  );
}
