"use client";

import * as React from "react";
import {
  Award,
  CheckCircle2,
  ExternalLink,
  FileText,
  GraduationCap,
  Lock,
  Mail,
  Plus,
  Sparkles,
  X,
} from "lucide-react";
import { toast } from "sonner";
import { useAppState } from "@/components/providers/app-providers";
import { Switch } from "@/components/ui/switch";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Progress, ProgressLabel, ProgressValue } from "@/components/ui/progress";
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
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { LecturerPublication } from "@/lib/api/types";

/**
 * UI-EXTENSION (desain Figma profile-lecturer-desktop & profile-lecturer-mobile):
 * Profil & Pembimbingan Dosen dengan toggle open_to_supervision, bidang riset, & publikasi.
 */
export function LecturerProfileView() {
  const { lecturerProfile } = useAppState();
  const [resetTick, setResetTick] = React.useState(0);
  return (
    <LecturerProfileForm
      key={`${lecturerProfile.updated_at}-${resetTick}`}
      onDidReset={() => setResetTick((t) => t + 1)}
    />
  );
}

function LecturerProfileForm({ onDidReset }: { onDidReset: () => void }) {
  const { lecturerProfile, updateLecturerProfile, resetLecturerProfile } = useAppState();

  const [expertise, setExpertise] = React.useState<string[]>(lecturerProfile.expertise);
  const [experiences, setExperiences] = React.useState(lecturerProfile.experiences);
  const [publicContact, setPublicContact] = React.useState(lecturerProfile.public_contact);
  const [openToSupervision, setOpenToSupervision] = React.useState(
    lecturerProfile.open_to_supervision,
  );
  const [publications, setPublications] = React.useState<LecturerPublication[]>(
    lecturerProfile.publications,
  );

  const [addingTag, setAddingTag] = React.useState(false);
  const [newTag, setNewTag] = React.useState("");

  const [pubDialogOpen, setPubDialogOpen] = React.useState(false);
  const [pubTitle, setPubTitle] = React.useState("");
  const [pubVenue, setPubVenue] = React.useState("");
  const [pubYear, setPubYear] = React.useState("2026");
  const [pubUrl, setPubUrl] = React.useState("");
  const [pubKind, setPubKind] = React.useState<"Paper" | "Artikel">("Paper");

  const completeness = React.useMemo(() => {
    let score = 20; // Academic data baseline
    if (publications.length > 0) score += 25;
    if (expertise.length > 0) score += 20;
    if (experiences.trim().length >= 10) score += 20;
    if (publicContact.trim().length > 0) score += 15;
    return score;
  }, [experiences, expertise.length, publicContact, publications.length]);

  const lecturerInitials =
    lecturerProfile.full_name
      .replace(/^(Dr\.|Prof\.|Ir\.)\s*/gi, "")
      .split(" ")
      .filter(Boolean)
      .slice(0, 2)
      .map((w) => w[0]?.toUpperCase() ?? "")
      .join("") || "HW";

  const handleToggleSupervision = (checked: boolean) => {
    setOpenToSupervision(checked);
    updateLecturerProfile({ open_to_supervision: checked });
    toast.success(
      checked
        ? "Status Tersedia Membimbing aktif — mahasiswa kini dapat menemukan Anda."
        : "Ketersediaan membimbing dinonaktifkan.",
    );
  };

  const handleAddTag = () => {
    const val = newTag.trim();
    if (val && !expertise.includes(val)) {
      setExpertise((prev) => [...prev, val]);
    }
    setNewTag("");
    setAddingTag(false);
  };

  const handleAddPublication = (e: React.FormEvent) => {
    e.preventDefault();
    if (!pubTitle.trim() || !pubVenue.trim()) {
      toast.error("Judul publikasi dan jurnal/konferensi wajib diisi.");
      return;
    }
    const created: LecturerPublication = {
      id: `pub-${Date.now()}`,
      title: pubTitle.trim(),
      venue: pubVenue.trim(),
      year: Number(pubYear) || 2026,
      reference: pubUrl.trim() ? "Tautan DOI / URL" : "PDF",
      kind: pubKind,
      url: pubUrl.trim() || "https://example.test/publication",
    };
    const next = [created, ...publications];
    setPublications(next);
    updateLecturerProfile({ publications: next });
    setPubTitle("");
    setPubVenue("");
    setPubUrl("");
    setPubDialogOpen(false);
    toast.success("Publikasi ilmiah ditambahkan.");
  };

  const handleSave = () => {
    updateLecturerProfile({
      expertise,
      experiences: experiences.trim(),
      public_contact: publicContact.trim(),
      open_to_supervision: openToSupervision,
      publications,
    });
    toast.success("Profil pembimbingan dosen berhasil disimpan.");
  };

  const handleReset = () => {
    resetLecturerProfile();
    onDidReset();
    toast.info("Profil dosen dikembalikan ke data awal.");
  };

  return (
    <div className="mx-auto flex w-full max-w-[1140px] flex-col gap-5 px-5 py-6 sm:px-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-ink sm:text-[22px]">
              Profil &amp; Pembimbingan Dosen
            </h1>
            <Badge variant="neutral">UI Extension</Badge>
          </div>
          <p className="mt-1 text-[13px] text-ink-muted">
            Kelola ketersediaan membimbing, bidang riset, serta publikasi ilmiah.
          </p>
        </div>
        <Badge
          variant={openToSupervision ? "brand" : "neutral"}
          className="h-7 px-3 text-[11px]"
        >
          <GraduationCap className="size-3.5" />
          <span>
            {openToSupervision ? "Tersedia Membimbing" : "Bimbingan Nonaktif"}
          </span>
        </Badge>
      </div>

      {/* 2-Column Body */}
      <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[356px_1fr]">
        {/* Left Column */}
        <div className="flex flex-col gap-4">
          <Card className="overflow-hidden pt-0">
            <div className="bg-brand-gradient relative h-16 w-full px-4 pt-3">
              <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_85%_20%,rgba(255,255,255,0.22),transparent_60%)]" />
              <div className="relative flex justify-end">
                <Badge className="border-white/25 bg-white/15 text-[10px] font-medium text-white backdrop-blur-xs">
                  <Lock className="size-3" />
                  <span>Data Kampus</span>
                </Badge>
              </div>
            </div>

            <CardHeader className="pt-0">
              <div className="flex flex-col gap-2.5">
                <Avatar className="-mt-9 size-14 ring-4 ring-surface after:border-transparent">
                  <AvatarFallback className="bg-brand-gradient text-[15px] font-bold text-white">
                    {lecturerInitials}
                  </AvatarFallback>
                </Avatar>
                <div className="min-w-0">
                  <CardTitle className="truncate text-[16px]">
                    {lecturerProfile.full_name}
                  </CardTitle>
                  <CardDescription className="truncate text-[12px]">
                    {lecturerProfile.study_program_name} • {lecturerProfile.faculty}
                  </CardDescription>
                </div>
              </div>
            </CardHeader>

            <CardContent className="flex flex-col gap-3">
              <div className="flex flex-col gap-1.5 rounded-[10px] border border-hairline bg-canvas/80 p-3 text-[12px]">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-ink-subtle">NIP</span>
                  <span className="font-mono font-medium text-ink">
                    {lecturerProfile.campus_staff_id}
                  </span>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-ink-subtle">Email</span>
                  <span className="truncate font-medium text-ink">
                    {lecturerProfile.email}
                  </span>
                </div>
              </div>

              <Separator />

              <Progress
                value={completeness}
                tone={completeness >= 80 ? "brand" : "accent"}
              >
                <ProgressLabel>Kelengkapan Profil</ProgressLabel>
                <ProgressValue />
              </Progress>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <span className="flex size-8 items-center justify-center rounded-[8px] bg-brand-tint text-brand-text">
                    <GraduationCap className="size-4" />
                  </span>
                  <CardTitle className="text-[14px]">Ketersediaan Membimbing</CardTitle>
                </div>
                <Switch
                  checked={openToSupervision}
                  onCheckedChange={handleToggleSupervision}
                  aria-label="Aktifkan ketersediaan membimbing"
                />
              </div>
            </CardHeader>
            <CardContent>
              <Alert variant={openToSupervision ? "brand" : "default"}>
                {openToSupervision ? <CheckCircle2 /> : <Lock />}
                <AlertTitle>
                  {openToSupervision
                    ? "Aktif Menerima Bimbingan"
                    : "Bawaan Nonaktif"}
                </AlertTitle>
                <AlertDescription>
                  {openToSupervision
                    ? "Mahasiswa dapat menemukan profil dan bidang riset Anda saat mencari calon dosen pembimbing di /chat."
                    : "Aktifkan agar mahasiswa dapat menemukan Anda sebagai calon pembimbing lomba atau riset."}
                </AlertDescription>
              </Alert>
            </CardContent>
          </Card>
        </div>

        {/* Right Column */}
        <Card>
          <CardContent className="flex flex-col gap-5">
            {/* Publications Box */}
            <Card size="sm" className="border-hairline bg-canvas/85">
              <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="flex items-start gap-2.5">
                  <span className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-[8px] bg-brand-tint text-brand-text">
                    <FileText className="size-4" />
                  </span>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <CardTitle className="text-[14px]">
                        Artikel, Paper &amp; Publikasi
                      </CardTitle>
                      <Badge variant="brand" className="h-5 px-2 text-[10px]">
                        {publications.length} publikasi
                      </Badge>
                    </div>
                    <CardDescription className="mt-1 text-[12px]">
                      Tautkan DOI, Google Scholar, atau referensi riset bagi mahasiswa.
                    </CardDescription>
                  </div>
                </div>
                <Button
                  type="button"
                  size="sm"
                  onClick={() => setPubDialogOpen(true)}
                  className="shrink-0"
                >
                  + Tambah Publikasi
                </Button>
              </CardHeader>
              <CardContent className="flex flex-col gap-2.5">
                {publications.map((pub) => (
                  <Card
                    key={pub.id}
                    size="sm"
                    className="card-interactive border-l-[3px] border-l-brand/50 py-3"
                  >
                    <CardContent className="flex items-center justify-between gap-3">
                      <div className="min-w-0">
                        <p className="truncate text-[13px] font-semibold text-ink">
                          {pub.title}
                        </p>
                        <p className="mt-0.5 text-[12px] text-ink-muted">
                          {pub.venue} • {pub.year} • {pub.reference}
                        </p>
                      </div>
                      <div className="flex shrink-0 items-center gap-2">
                        <Badge variant={pub.kind === "Paper" ? "brand" : "accent"}>
                          {pub.kind}
                        </Badge>
                        <Button
                          render={
                            <a
                              href={pub.url}
                              target="_blank"
                              rel="noopener noreferrer"
                              aria-label={`Buka ${pub.title}`}
                            />
                          }
                          variant="ghost"
                          size="icon-xs"
                        >
                          <ExternalLink className="size-3.5" />
                        </Button>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </CardContent>
            </Card>

            {/* Bidang Keahlian & Riset */}
            <div className="flex flex-col gap-2.5">
              <div className="flex items-center gap-2">
                <span className="flex size-7 items-center justify-center rounded-[7px] bg-accent-tint text-accent-text">
                  <Sparkles className="size-3.5" />
                </span>
                <Label className="text-[14px] font-semibold text-ink">
                  Bidang Keahlian &amp; Riset
                </Label>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {expertise.map((tag) => (
                  <Badge key={tag} variant="brand" className="h-7 pr-1.5 text-[12px]">
                    <span>{tag}</span>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon-xs"
                      onClick={() => setExpertise((prev) => prev.filter((x) => x !== tag))}
                      aria-label={`Hapus bidang ${tag}`}
                      className="size-4 p-0 hover:bg-transparent"
                    >
                      <X className="size-3" />
                    </Button>
                  </Badge>
                ))}
                {addingTag ? (
                  <Input
                    autoFocus
                    value={newTag}
                    onChange={(e) => setNewTag(e.target.value)}
                    onBlur={handleAddTag}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        e.preventDefault();
                        handleAddTag();
                      }
                    }}
                    placeholder="Tambah bidang..."
                    className="h-7 w-36 rounded-full border-strong-border bg-canvas px-3 text-[12px]"
                  />
                ) : (
                  <Button
                    type="button"
                    variant="outline"
                    size="xs"
                    onClick={() => setAddingTag(true)}
                    className="rounded-full border-hairline text-ink-muted"
                  >
                    <Plus className="size-3" />
                    <span>Tambah</span>
                  </Button>
                )}
              </div>
            </div>

            <Separator />

            {/* Rekam Jejak Bimbingan */}
            <div className="flex flex-col gap-2.5">
              <div className="flex items-center gap-2">
                <span className="flex size-7 items-center justify-center rounded-[7px] bg-brand-tint text-brand-text">
                  <Award className="size-3.5" />
                </span>
                <Label htmlFor="lec-exp" className="text-[14px] font-semibold text-ink">
                  Rekam Jejak Bimbingan
                </Label>
              </div>
              <Textarea
                id="lec-exp"
                rows={2}
                value={experiences}
                onChange={(e) => setExperiences(e.target.value)}
                className="rounded-[10px] border-hairline bg-canvas px-3.5 py-2.5 text-[13px]"
              />
            </div>

            <Separator />

            {/* Kontak Bimbingan Publik */}
            <div className="flex flex-col gap-2.5">
              <div className="flex items-center gap-2">
                <span className="flex size-7 items-center justify-center rounded-[7px] bg-brand-tint text-brand-text">
                  <Mail className="size-3.5" />
                </span>
                <Label htmlFor="lec-contact" className="text-[14px] font-semibold text-ink">
                  Kontak Bimbingan Publik
                </Label>
              </div>
              <Input
                id="lec-contact"
                value={publicContact}
                onChange={(e) => setPublicContact(e.target.value)}
                className="h-10 rounded-[8px] border-hairline bg-canvas px-3.5 text-[13px]"
              />
            </div>
          </CardContent>

          <CardFooter className="justify-between gap-2.5">
            <p className="text-[12px] text-ink-muted">
              Terakhir disimpan {lecturerProfile.updated_at}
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

      {/* Add Publication Dialog */}
      <Dialog open={pubDialogOpen} onOpenChange={setPubDialogOpen}>
        <DialogContent className="border-hairline bg-surface sm:max-w-[440px]">
          <DialogHeader>
            <DialogTitle>Tambah Publikasi Ilmiah</DialogTitle>
            <DialogDescription>
              Tautkan artikel, paper, atau referensi riset untuk mahasiswa bimbingan.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleAddPublication} className="flex flex-col gap-3.5">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="pub-title" className="text-[12px] font-semibold">
                Judul Publikasi
              </Label>
              <Input
                id="pub-title"
                value={pubTitle}
                onChange={(e) => setPubTitle(e.target.value)}
                placeholder="Contoh: Adaptive Campus Talent Retrieval"
                className="h-10 bg-canvas"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="pub-venue" className="text-[12px] font-semibold">
                  Jurnal / Konferensi
                </Label>
                <Input
                  id="pub-venue"
                  value={pubVenue}
                  onChange={(e) => setPubVenue(e.target.value)}
                  placeholder="IEEE / Jurnal Nasional"
                  className="h-10 bg-canvas"
                />
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="pub-year" className="text-[12px] font-semibold">
                  Tahun
                </Label>
                <Input
                  id="pub-year"
                  type="number"
                  value={pubYear}
                  onChange={(e) => setPubYear(e.target.value)}
                  className="h-10 bg-canvas"
                />
              </div>
            </div>
            <Tabs
              value={pubKind}
              onValueChange={(v) => setPubKind(v as "Paper" | "Artikel")}
            >
              <TabsList className="grid h-9 w-full grid-cols-2 bg-sidebar-surface p-1">
                <TabsTrigger value="Paper" className="text-[12px] cursor-pointer">
                  Paper
                </TabsTrigger>
                <TabsTrigger value="Artikel" className="text-[12px] cursor-pointer">
                  Artikel
                </TabsTrigger>
              </TabsList>
            </Tabs>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="pub-url" className="text-[12px] font-semibold">
                Tautan DOI / URL
              </Label>
              <Input
                id="pub-url"
                value={pubUrl}
                onChange={(e) => setPubUrl(e.target.value)}
                placeholder="https://doi.org/..."
                className="h-10 bg-canvas"
              />
            </div>
            <DialogFooter className="mx-0 mb-0 border-t-0 bg-transparent p-0 pt-2">
              <Button
                type="button"
                variant="outline"
                onClick={() => setPubDialogOpen(false)}
              >
                Batal
              </Button>
              <Button type="submit">Tambahkan</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
