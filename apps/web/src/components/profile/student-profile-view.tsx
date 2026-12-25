"use client";

import * as React from "react";
import Image from "next/image";
import {
  Award,
  Briefcase,
  Globe,
  ImagePlus,
  Link2,
  Lock,
  ShieldCheck,
  Sparkles,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { toast } from "sonner";
import { useAppState } from "@/components/providers/app-providers";
import { INTEREST_OPTIONS, SKILL_OPTIONS } from "@/lib/api/mock-data";
import { SearchableTagSelect } from "@/components/shared/searchable-tag-select";
import { Switch } from "@/components/ui/switch";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Progress, ProgressLabel, ProgressValue } from "@/components/ui/progress";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { CertificateItem } from "@/lib/api/types";

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function StudentProfileView() {
  const { studentProfile } = useAppState();
  const [resetTick, setResetTick] = React.useState(0);
  return (
    <StudentProfileForm
      key={`${studentProfile.updated_at}-${resetTick}`}
      onDidReset={() => setResetTick((t) => t + 1)}
    />
  );
}

function StudentProfileForm({ onDidReset }: { onDidReset: () => void }) {
  const { studentProfile, updateStudentProfile, resetStudentProfile } = useAppState();

  const [interests, setInterests] = React.useState<string[]>(studentProfile.interests);
  const [skills, setSkills] = React.useState<string[]>(studentProfile.skills);
  const [experiences, setExperiences] = React.useState(studentProfile.experiences);
  const [portfolioUrl, setPortfolioUrl] = React.useState(
    studentProfile.portfolio_links[0]?.url ?? "",
  );
  const [publicContact, setPublicContact] = React.useState(studentProfile.public_contact);
  const [openToDiscovery, setOpenToDiscovery] = React.useState(
    studentProfile.open_to_discovery,
  );
  const [certificates, setCertificates] = React.useState<CertificateItem[]>(
    studentProfile.certificates,
  );

  const [certDialogOpen, setCertDialogOpen] = React.useState(false);
  const [certToDelete, setCertToDelete] = React.useState<CertificateItem | null>(null);
  const [certPhotoLightbox, setCertPhotoLightbox] = React.useState<CertificateItem | null>(
    null,
  );

  const [certTitle, setCertTitle] = React.useState("");
  const [certIssuer, setCertIssuer] = React.useState("");
  const [certYear, setCertYear] = React.useState("2026");
  const [certUrl, setCertUrl] = React.useState("");
  const [certFileName, setCertFileName] = React.useState<string | null>(null);
  const [certFileMeta, setCertFileMeta] = React.useState<string | null>(null);
  const [certFileKind, setCertFileKind] = React.useState<"photo" | "pdf" | null>(null);
  const [certPhotoPreview, setCertPhotoPreview] = React.useState<string | null>(null);
  const fileInputRef = React.useRef<HTMLInputElement>(null);

  const completeness = React.useMemo(() => {
    let score = 0;
    if (certificates.length > 0) score += 20;
    if (interests.length > 0) score += 20;
    if (skills.length > 0) score += 20;
    if (experiences.trim().length >= 10) score += 15;
    if (portfolioUrl.trim().length > 0) score += 15;
    if (publicContact.trim().length > 0) score += 10;
    return score;
  }, [certificates.length, experiences, interests.length, portfolioUrl, publicContact, skills.length]);

  const studentInitials =
    studentProfile.full_name
      .split(" ")
      .filter(Boolean)
      .slice(0, 2)
      .map((w) => w[0]?.toUpperCase() ?? "")
      .join("") || "AR";

  const clearSelectedFile = () => {
    setCertFileName(null);
    setCertFileMeta(null);
    setCertFileKind(null);
    setCertPhotoPreview(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (file.size > 5 * 1024 * 1024) {
      toast.error("Ukuran file maksimal 5 MB.");
      clearSelectedFile();
      return;
    }

    const isImage = file.type.startsWith("image/");
    const isPdf = file.type === "application/pdf";
    if (!isImage && !isPdf) {
      toast.error("Format didukung: foto (JPG, PNG, WEBP) atau PDF.");
      clearSelectedFile();
      return;
    }

    setCertFileName(file.name);
    setCertFileMeta(
      `${isImage ? "Foto Sertifikat" : "File PDF"} (${formatBytes(file.size)})`,
    );
    setCertFileKind(isImage ? "photo" : "pdf");

    if (isImage) {
      const reader = new FileReader();
      reader.onload = () => {
        if (typeof reader.result === "string") {
          setCertPhotoPreview(reader.result);
        }
      };
      reader.readAsDataURL(file);
    } else {
      setCertPhotoPreview(null);
    }
  };

  const handleToggleVisibility = (checked: boolean) => {
    setOpenToDiscovery(checked);
    updateStudentProfile({ open_to_discovery: checked });
    toast.success(
      checked
        ? "Visibilitas diubah ke Public — dosen & mitra kini dapat menemukan profilmu."
        : "Visibilitas dikembalikan ke Private.",
    );
  };

  const handleAddCertificate = (e: React.FormEvent) => {
    e.preventDefault();
    if (!certTitle.trim() || !certIssuer.trim()) {
      toast.error("Judul sertifikat dan penerbit wajib diisi.");
      return;
    }

    const attachmentType: CertificateItem["attachment_type"] =
      certFileKind ?? "link";

    const created: CertificateItem = {
      id: `cert-${Date.now()}`,
      title: certTitle.trim(),
      issuer: certIssuer.trim(),
      year: Number(certYear) || 2026,
      url: certUrl.trim() || undefined,
      attachment_type: attachmentType,
      meta_label: certFileMeta ?? "Tautan Kredensial",
      photo_preview_url: certPhotoPreview ?? undefined,
      file_name: certFileName ?? undefined,
    };

    const next = [...certificates, created];
    setCertificates(next);
    updateStudentProfile({ certificates: next });

    setCertTitle("");
    setCertIssuer("");
    setCertYear("2026");
    setCertUrl("");
    clearSelectedFile();
    setCertDialogOpen(false);
    toast.success("Sertifikat berhasil ditambahkan ke profil.");
  };

  const handleConfirmDeleteCert = () => {
    if (!certToDelete?.id) return;
    const next = certificates.filter((c) => c.id !== certToDelete.id);
    setCertificates(next);
    updateStudentProfile({ certificates: next });
    toast.info(`Sertifikat "${certToDelete.title}" dihapus.`);
    setCertToDelete(null);
  };

  const handleSave = () => {
    updateStudentProfile({
      interests,
      skills,
      experiences: experiences.trim(),
      portfolio_links: portfolioUrl.trim()
        ? [{ title: "Portofolio Utama", url: portfolioUrl.trim() }]
        : [],
      certificates,
      public_contact: publicContact.trim(),
      open_to_discovery: openToDiscovery,
    });
    toast.success("Profil mahasiswa berhasil disimpan.");
  };

  const handleReset = () => {
    resetStudentProfile();
    onDidReset();
    toast.info("Profil dikembalikan ke data awal.");
  };

  return (
    <div className="mx-auto flex w-full max-w-[1140px] flex-col gap-5 px-5 py-6 sm:px-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-ink sm:text-[22px]">
            Profil &amp; Privasi Mahasiswa
          </h1>
          <p className="mt-1 text-[13px] text-ink-muted">
            Data akademik dikelola kampus secara read-only; kelola profil mandiri dan privasimu di
            sini.
          </p>
        </div>
        <Badge variant={openToDiscovery ? "brand" : "neutral"} className="h-7 px-3 text-[11px]">
          {openToDiscovery ? (
            <Globe className="size-3.5" />
          ) : (
            <Lock className="size-3.5" />
          )}
          <span>{openToDiscovery ? "Profil Public (Opt-in)" : "Profil Private"}</span>
        </Badge>
      </div>

      {/* 2-Column Body */}
      <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[336px_1fr]">
        {/* Left Column */}
        <div className="flex flex-col gap-4">
          <Card className="overflow-hidden pt-0">
            {/* Brand Gradient Cover Banner */}
            <div className="bg-brand-gradient relative h-16 w-full px-4 pt-3">
              <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_85%_20%,rgba(255,255,255,0.22),transparent_60%)]" />
              <div className="relative flex justify-end">
                <Badge className="border-white/25 bg-white/15 text-[10px] font-medium text-white backdrop-blur-xs">
                  Semester {studentProfile.semester}
                </Badge>
              </div>
            </div>

            <CardHeader className="pt-0">
              <div className="flex flex-col gap-2.5">
                <Avatar className="-mt-9 size-14 ring-4 ring-surface after:border-transparent">
                  <AvatarFallback className="bg-brand-gradient text-[15px] font-bold text-white">
                    {studentInitials}
                  </AvatarFallback>
                </Avatar>
                <div className="min-w-0">
                  <CardTitle className="truncate text-[16px]">
                    {studentProfile.full_name}
                  </CardTitle>
                  <CardDescription className="text-[12px]">
                    Mahasiswa Aktif • {studentProfile.education_level} {studentProfile.study_program_name}
                  </CardDescription>
                </div>
              </div>
            </CardHeader>

            <CardContent className="flex flex-col gap-3 text-[13px] text-ink-muted">
              <div className="flex flex-col gap-1.5 rounded-[10px] border border-hairline bg-canvas/80 p-3 text-[12px]">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-ink-subtle">NIM</span>
                  <span className="font-mono font-medium text-ink">{studentProfile.nim}</span>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-ink-subtle">Fakultas</span>
                  <span className="truncate font-medium text-ink">{studentProfile.faculty}</span>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-ink-subtle">Email</span>
                  <span className="truncate font-medium text-ink">{studentProfile.email}</span>
                </div>
              </div>

              <Separator />

              {/* Profile Completeness Progress */}
              <div className="flex flex-col gap-2">
                <Progress
                  value={completeness}
                  tone={completeness >= 80 ? "brand" : "accent"}
                >
                  <ProgressLabel>Kelengkapan Profil</ProgressLabel>
                  <ProgressValue />
                </Progress>
                <p className="text-[11px] leading-[1.45] text-ink-subtle">
                  {completeness >= 85
                    ? "Profil lengkap — rekomendasi lomba & loker AI akan makin akurat."
                    : "Lengkapi sertifikat, minat, dan keahlian agar pencocokan AI lebih tepat."}
                </p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <span className="flex size-8 items-center justify-center rounded-[8px] bg-brand-tint text-brand-text">
                    {openToDiscovery ? (
                      <Globe className="size-4" />
                    ) : (
                      <Lock className="size-4" />
                    )}
                  </span>
                  <CardTitle className="text-[14px]">Visibilitas Profil</CardTitle>
                </div>
                <Switch
                  checked={openToDiscovery}
                  onCheckedChange={handleToggleVisibility}
                  aria-label="Ubah visibilitas profil"
                />
              </div>
            </CardHeader>
            <CardContent>
              <Alert variant={openToDiscovery ? "brand" : "default"}>
                {openToDiscovery ? <ShieldCheck /> : <Lock />}
                <AlertTitle>
                  {openToDiscovery
                    ? "Public (Opt-in Aktif)"
                    : "Private (Default Kampus)"}
                </AlertTitle>
                <AlertDescription>
                  {openToDiscovery
                    ? "Dosen pembimbing dan mitra terverifikasi dapat menemukan profilmu sesuai keahlian. Perubahan lewat chat tetap memerlukan konfirmasimu."
                    : "Profilmu tersembunyi dari pencarian dosen atau mitra hingga kamu mengaktifkannya. Perubahan lewat chat selalu meminta persetujuanmu."}
                </AlertDescription>
              </Alert>
            </CardContent>
          </Card>
        </div>

        {/* Right Column */}
        <Card className="overflow-visible">
          <CardContent className="flex flex-col gap-5">
            {/* Certificates Box */}
            <Card size="sm" className="border-hairline bg-canvas/85">
              <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="flex items-start gap-2.5">
                  <span className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-[8px] bg-brand-tint text-brand-text">
                    <Award className="size-4" />
                  </span>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <CardTitle className="text-[14px]">
                        Sertifikat &amp; Bukti Kemampuan
                      </CardTitle>
                      <Badge variant="brand" className="h-5 px-2 text-[10px]">
                        {certificates.length} item
                      </Badge>
                    </div>
                    <CardDescription className="mt-1 text-[12px]">
                      Unggah foto sertifikat (JPG/PNG/WEBP), PDF (maks 5 MB), atau tautan
                      kredensial untuk memperkuat rekomendasi peluang.
                    </CardDescription>
                  </div>
                </div>
                <Button
                  type="button"
                  size="sm"
                  onClick={() => setCertDialogOpen(true)}
                  className="shrink-0"
                >
                  <Upload className="size-3.5" />
                  <span>Unggah Sertifikat</span>
                </Button>
              </CardHeader>
              <CardContent className="flex flex-col gap-2.5">
                {certificates.map((cert) => (
                  <Card
                    key={cert.id ?? cert.title}
                    size="sm"
                    className="card-interactive border-l-[3px] border-l-brand/50 py-3"
                  >
                    <CardContent className="flex items-center justify-between gap-3">
                      <div className="flex min-w-0 items-center gap-3">
                        {cert.photo_preview_url && (
                          <Button
                            type="button"
                            variant="outline"
                            onClick={() => setCertPhotoLightbox(cert)}
                            aria-label={`Lihat foto ${cert.title}`}
                            className="size-11 shrink-0 overflow-hidden rounded-[8px] border-hairline p-0"
                          >
                            <Image
                              src={cert.photo_preview_url}
                              alt={cert.title}
                              width={44}
                              height={44}
                              unoptimized
                              className="size-full object-cover"
                            />
                          </Button>
                        )}
                        <div className="min-w-0">
                          <p className="truncate text-[13px] font-semibold text-ink">
                            {cert.title}
                          </p>
                          <p className="mt-0.5 truncate text-[12px] text-ink-muted">
                            {cert.issuer} • {cert.year} •{" "}
                            {cert.meta_label ?? "Tautan Kredensial"}
                          </p>
                        </div>
                      </div>
                      <div className="flex shrink-0 items-center gap-2">
                        <Badge
                          variant={
                            cert.attachment_type === "photo" ||
                            cert.attachment_type === "pdf"
                              ? "brand"
                              : "accent"
                          }
                          className="font-mono"
                        >
                          {cert.attachment_type === "photo"
                            ? "Foto"
                            : cert.attachment_type === "pdf"
                              ? "PDF"
                              : "Tautan"}
                        </Badge>
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon-xs"
                          onClick={() => setCertToDelete(cert)}
                          aria-label={`Hapus ${cert.title}`}
                          className="hover:bg-danger-tint hover:text-danger-text"
                        >
                          <Trash2 className="size-3.5" />
                        </Button>
                      </div>
                    </CardContent>
                  </Card>
                ))}
                {certificates.length === 0 && (
                  <p className="text-[12px] text-ink-muted">
                    Belum ada sertifikat ditambahkan.
                  </p>
                )}
              </CardContent>
            </Card>

            {/* Minat & Keahlian — Dropdown Search */}
            <div className="flex flex-col gap-3">
              <div className="flex items-center gap-2">
                <span className="flex size-7 items-center justify-center rounded-[7px] bg-accent-tint text-accent-text">
                  <Sparkles className="size-3.5" />
                </span>
                <h2 className="text-[14px] font-semibold text-ink">
                  Minat Bidang &amp; Keahlian Utama
                </h2>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="flex flex-col gap-2">
                  <Label className="text-[12px] font-semibold text-ink">Minat Bidang</Label>
                  <SearchableTagSelect
                    options={INTEREST_OPTIONS}
                    value={interests}
                    onChange={setInterests}
                    placeholder="Pilih minat bidang..."
                    searchPlaceholder="Cari minat bidang (mis. AI, FinTech)..."
                    highlightCount={1}
                    ariaLabel="Buka dropdown minat bidang"
                  />
                </div>

                <div className="flex flex-col gap-2">
                  <Label className="text-[12px] font-semibold text-ink">Keahlian Utama</Label>
                  <SearchableTagSelect
                    options={SKILL_OPTIONS}
                    value={skills}
                    onChange={setSkills}
                    placeholder="Pilih keahlian utama..."
                    searchPlaceholder="Cari keahlian (mis. Python, Next.js)..."
                    highlightCount={2}
                    ariaLabel="Buka dropdown keahlian utama"
                  />
                </div>
              </div>
            </div>

            <Separator />

            {/* Pengalaman & Proyek */}
            <div className="flex flex-col gap-2.5">
              <div className="flex items-center gap-2">
                <span className="flex size-7 items-center justify-center rounded-[7px] bg-brand-tint text-brand-text">
                  <Briefcase className="size-3.5" />
                </span>
                <Label htmlFor="student-exp" className="text-[14px] font-semibold text-ink">
                  Pengalaman &amp; Proyek
                </Label>
              </div>
              <Textarea
                id="student-exp"
                rows={2}
                value={experiences}
                onChange={(e) => setExperiences(e.target.value)}
                className="rounded-[10px] border-hairline bg-canvas px-3.5 py-2.5 text-[13px] text-ink"
              />
            </div>

            <Separator />

            {/* Portofolio & Kontak Publik */}
            <div className="flex flex-col gap-3">
              <div className="flex items-center gap-2">
                <span className="flex size-7 items-center justify-center rounded-[7px] bg-brand-tint text-brand-text">
                  <Link2 className="size-3.5" />
                </span>
                <h2 className="text-[14px] font-semibold text-ink">
                  Tautan Portofolio &amp; Kontak Publik
                </h2>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="flex flex-col gap-2">
                  <Label htmlFor="student-port" className="text-[12px] font-semibold text-ink">
                    Tautan Portofolio
                  </Label>
                  <Input
                    id="student-port"
                    value={portfolioUrl}
                    onChange={(e) => setPortfolioUrl(e.target.value)}
                    placeholder="https://github.com/username"
                    className="h-10 rounded-[8px] border-hairline bg-canvas px-3.5 text-[13px]"
                  />
                </div>

                <div className="flex flex-col gap-2">
                  <Label htmlFor="student-contact" className="text-[12px] font-semibold text-ink">
                    Kontak Publik (saat profil Public)
                  </Label>
                  <Input
                    id="student-contact"
                    value={publicContact}
                    onChange={(e) => setPublicContact(e.target.value)}
                    placeholder="linkedin.com/in/username"
                    className="h-10 rounded-[8px] border-hairline bg-canvas px-3.5 text-[13px]"
                  />
                </div>
              </div>
            </div>
          </CardContent>

          <CardFooter className="flex-wrap justify-between gap-3">
            <p className="text-[12px] text-ink-muted">
              Terakhir disimpan {studentProfile.updated_at}
            </p>
            <div className="flex items-center gap-2.5">
              <Button type="button" variant="outline" onClick={handleReset}>
                Reset
              </Button>
              <Button type="button" onClick={handleSave}>
                Simpan Profil
              </Button>
            </div>
          </CardFooter>
        </Card>
      </div>

      {/* Add Certificate Dialog (dengan Upload Foto / PDF + Preview) */}
      <Dialog
        open={certDialogOpen}
        onOpenChange={(open) => {
          setCertDialogOpen(open);
          if (!open) clearSelectedFile();
        }}
      >
        <DialogContent className="border-hairline bg-surface sm:max-w-[460px]">
          <DialogHeader>
            <DialogTitle>Unggah Sertifikat &amp; Kredensial</DialogTitle>
            <DialogDescription>
              Unggah foto sertifikat (JPG/PNG/WEBP), PDF, atau sertakan tautan verifikasi.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleAddCertificate} className="flex flex-col gap-3.5">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="cert-title" className="text-[12px] font-semibold">
                Nama Sertifikat
              </Label>
              <Input
                id="cert-title"
                value={certTitle}
                onChange={(e) => setCertTitle(e.target.value)}
                placeholder="Contoh: AWS Cloud Practitioner"
                className="h-10 bg-canvas"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="cert-issuer" className="text-[12px] font-semibold">
                  Penerbit
                </Label>
                <Input
                  id="cert-issuer"
                  value={certIssuer}
                  onChange={(e) => setCertIssuer(e.target.value)}
                  placeholder="Coursera / Dicoding"
                  className="h-10 bg-canvas"
                />
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="cert-year" className="text-[12px] font-semibold">
                  Tahun
                </Label>
                <Input
                  id="cert-year"
                  type="number"
                  value={certYear}
                  onChange={(e) => setCertYear(e.target.value)}
                  className="h-10 bg-canvas"
                />
              </div>
            </div>

            {/* Upload Foto / PDF Section */}
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="cert-photo-file" className="text-[12px] font-semibold">
                Upload Foto Sertifikat / PDF (opsional, maks 5 MB)
              </Label>
              <Input
                ref={fileInputRef}
                id="cert-photo-file"
                type="file"
                accept="image/png,image/jpeg,image/webp,application/pdf"
                onChange={handleFileChange}
                className="sr-only"
              />

              {certFileName ? (
                <Card size="sm" className="bg-canvas py-3">
                  <CardContent className="flex items-center justify-between gap-3">
                    <div className="flex min-w-0 items-center gap-3">
                      {certPhotoPreview ? (
                        <div className="size-14 shrink-0 overflow-hidden rounded-[8px] border border-hairline bg-surface">
                          <Image
                            src={certPhotoPreview}
                            alt="Pratinjau foto sertifikat"
                            width={56}
                            height={56}
                            unoptimized
                            className="size-full object-cover"
                          />
                        </div>
                      ) : (
                        <Badge variant="brand" className="h-10 rounded-[8px] px-3 font-mono">
                          PDF
                        </Badge>
                      )}
                      <div className="min-w-0">
                        <p className="truncate text-[12px] font-semibold text-ink">
                          {certFileName}
                        </p>
                        <p className="text-[11px] text-ink-muted">{certFileMeta}</p>
                      </div>
                    </div>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon-xs"
                      onClick={clearSelectedFile}
                      aria-label="Hapus file terpilih"
                    >
                      <X className="size-4" />
                    </Button>
                  </CardContent>
                </Card>
              ) : (
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => fileInputRef.current?.click()}
                  className="h-auto w-full flex-col gap-1.5 rounded-[10px] border-dashed border-strong-border bg-canvas py-5 text-ink-muted hover:bg-sidebar-surface hover:text-ink"
                >
                  <ImagePlus className="size-5 text-brand-text" />
                  <span className="text-[12px] font-semibold text-ink">
                    Pilih Foto Sertifikat atau PDF
                  </span>
                  <span className="text-[11px] font-normal text-ink-muted">
                    Format JPG, PNG, WEBP, atau PDF • Maksimal 5 MB
                  </span>
                </Button>
              )}
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="cert-url" className="text-[12px] font-semibold">
                Tautan Kredensial (opsional)
              </Label>
              <Input
                id="cert-url"
                value={certUrl}
                onChange={(e) => setCertUrl(e.target.value)}
                placeholder="https://..."
                className="h-10 bg-canvas"
              />
            </div>

            <DialogFooter className="mx-0 mb-0 border-t-0 bg-transparent p-0 pt-2">
              <Button
                type="button"
                variant="outline"
                onClick={() => setCertDialogOpen(false)}
              >
                Batal
              </Button>
              <Button type="submit">Tambahkan</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Photo Preview Lightbox */}
      <Dialog
        open={certPhotoLightbox !== null}
        onOpenChange={(open) => {
          if (!open) setCertPhotoLightbox(null);
        }}
      >
        <DialogContent className="border-hairline bg-surface sm:max-w-[540px]">
          <DialogHeader>
            <DialogTitle>{certPhotoLightbox?.title}</DialogTitle>
            <DialogDescription>
              {certPhotoLightbox?.issuer} • {certPhotoLightbox?.year}
            </DialogDescription>
          </DialogHeader>
          {certPhotoLightbox?.photo_preview_url && (
            <div className="overflow-hidden rounded-[10px] border border-hairline bg-canvas">
              <Image
                src={certPhotoLightbox.photo_preview_url}
                alt={certPhotoLightbox.title}
                width={500}
                height={360}
                unoptimized
                className="max-h-[360px] w-full object-contain"
              />
            </div>
          )}
        </DialogContent>
      </Dialog>

      {/* Confirm Delete Certificate Dialog */}
      <Dialog
        open={certToDelete !== null}
        onOpenChange={(open) => {
          if (!open) setCertToDelete(null);
        }}
      >
        <DialogContent className="border-hairline bg-surface sm:max-w-[400px]">
          <DialogHeader>
            <DialogTitle>Hapus Sertifikat?</DialogTitle>
            <DialogDescription>
              Sertifikat &ldquo;{certToDelete?.title}&rdquo; akan dihapus dari profil Anda.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="mx-0 mb-0 border-t-0 bg-transparent p-0 pt-2">
            <Button type="button" variant="outline" onClick={() => setCertToDelete(null)}>
              Batal
            </Button>
            <Button type="button" variant="destructive" onClick={handleConfirmDeleteCert}>
              Hapus
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
