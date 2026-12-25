"use client";

import * as React from "react";
import { Briefcase, Building2, CheckCircle2, Info, User } from "lucide-react";
import { toast } from "sonner";
import { useAppState } from "@/components/providers/app-providers";
import { SKILL_OPTIONS } from "@/lib/api/mock-data";
import { SearchableTagSelect } from "@/components/shared/searchable-tag-select";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Separator } from "@/components/ui/separator";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Progress, ProgressLabel, ProgressValue } from "@/components/ui/progress";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { StakeholderAccountType } from "@/lib/api/types";

/**
 * UI-EXTENSION: Profil Stakeholder yang fleksibel untuk 2 kebutuhan nyata:
 * 1. "company": PT/UMKM/Instansi yang melakukan scouting (Identitas Pribadi + Company Profile).
 * 2. "individual": Individu/pemilik proyek butuh SDM cepat (Identitas Pribadi saja, tanpa Company Profile).
 */
export function StakeholderProfileView() {
  const { stakeholderProfile } = useAppState();
  const [resetTick, setResetTick] = React.useState(0);
  return (
    <StakeholderProfileForm
      key={`${stakeholderProfile.updated_at}-${resetTick}`}
      onDidReset={() => setResetTick((t) => t + 1)}
    />
  );
}

function StakeholderProfileForm({ onDidReset }: { onDidReset: () => void }) {
  const {
    stakeholderProfile,
    updateStakeholderProfile,
    resetStakeholderProfile,
  } = useAppState();

  const [accountType, setAccountType] = React.useState<StakeholderAccountType>(
    stakeholderProfile.account_type,
  );
  const [fullName, setFullName] = React.useState(stakeholderProfile.full_name);
  const [roleTitle, setRoleTitle] = React.useState(stakeholderProfile.role_title);
  const [contact, setContact] = React.useState(stakeholderProfile.contact);
  const [location, setLocation] = React.useState(stakeholderProfile.location);

  // Company fields (digunakan & ditampilkan hanya saat accountType === "company")
  const [companyName, setCompanyName] = React.useState(stakeholderProfile.company_name);
  const [companyIndustry, setCompanyIndustry] = React.useState(
    stakeholderProfile.company_industry,
  );
  const [companyWebsite, setCompanyWebsite] = React.useState(
    stakeholderProfile.company_website,
  );
  const [companyDescription, setCompanyDescription] = React.useState(
    stakeholderProfile.company_description,
  );

  // Konteks kebutuhan SDM / proyek
  const [projectSummary, setProjectSummary] = React.useState(
    stakeholderProfile.project_summary,
  );
  const [lookingForSkills, setLookingForSkills] = React.useState<string[]>(
    stakeholderProfile.looking_for_skills,
  );

  const isCompany = accountType === "company";

  const completeness = React.useMemo(() => {
    if (isCompany) {
      let score = 0;
      if (fullName.trim()) score += 15;
      if (contact.trim()) score += 15;
      if (companyName.trim()) score += 20;
      if (companyIndustry.trim()) score += 10;
      if (companyDescription.trim().length >= 10) score += 15;
      if (lookingForSkills.length > 0) score += 15;
      if (projectSummary.trim().length >= 10) score += 10;
      return score;
    }
    let score = 0;
    if (fullName.trim()) score += 25;
    if (roleTitle.trim()) score += 15;
    if (contact.trim()) score += 20;
    if (location.trim()) score += 10;
    if (lookingForSkills.length > 0) score += 15;
    if (projectSummary.trim().length >= 10) score += 15;
    return score;
  }, [
    companyDescription,
    companyIndustry,
    companyName,
    contact,
    fullName,
    isCompany,
    location,
    lookingForSkills.length,
    projectSummary,
    roleTitle,
  ]);

  const handleTypeChange = (nextType: StakeholderAccountType) => {
    setAccountType(nextType);
    updateStakeholderProfile({ account_type: nextType });
    toast.info(
      nextType === "company"
        ? "Mode Perusahaan aktif: Company Profile & Identitas PIC ditampilkan."
        : "Mode Individu aktif: Company Profile disembunyikan, cukup Identitas Pribadi.",
    );
  };

  const handleSave = () => {
    if (!fullName.trim()) {
      toast.error("Nama lengkap wajib diisi.");
      return;
    }
    if (isCompany && !companyName.trim()) {
      toast.error("Nama perusahaan / instansi wajib diisi pada mode Perusahaan.");
      return;
    }

    updateStakeholderProfile({
      account_type: accountType,
      full_name: fullName.trim(),
      role_title: roleTitle.trim(),
      contact: contact.trim(),
      location: location.trim(),
      company_name: isCompany ? companyName.trim() : "",
      company_industry: isCompany ? companyIndustry.trim() : "",
      company_website: isCompany ? companyWebsite.trim() : "",
      company_description: isCompany ? companyDescription.trim() : "",
      project_summary: projectSummary.trim(),
      looking_for_skills: lookingForSkills,
    });
    toast.success("Profil stakeholder berhasil disimpan.");
  };

  const handleReset = () => {
    resetStakeholderProfile();
    onDidReset();
    toast.info("Profil stakeholder dikembalikan ke data awal.");
  };

  const avatarInitials =
    (isCompany ? companyName : fullName)
      .split(" ")
      .filter(Boolean)
      .slice(0, 2)
      .map((w) => w[0]?.toUpperCase() ?? "")
      .join("") || "ST";

  return (
    <div className="mx-auto flex w-full max-w-[1140px] flex-col gap-5 px-5 py-6 sm:px-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-ink sm:text-[22px]">
              Profil Stakeholder
            </h1>
            <Badge variant="neutral">UI Extension</Badge>
          </div>
          <p className="mt-1 text-[13px] text-ink-muted">
            Sesuaikan profil sebagai perusahaan/instansi untuk scouting, atau cukup identitas
            pribadi jika Anda individu yang memiliki proyek dan membutuhkan SDM.
          </p>
        </div>
        <Badge variant="brand" className="h-7 px-3 text-[11px]">
          {isCompany ? (
            <Building2 className="size-3.5" />
          ) : (
            <User className="size-3.5" />
          )}
          <span>{isCompany ? "Mode Perusahaan / Scouting" : "Mode Individu / Proyek"}</span>
        </Badge>
      </div>

      {/* 2-Column Body */}
      <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[340px_1fr]">
        {/* Left Column */}
        <div className="flex flex-col gap-4">
          <Card className="overflow-hidden pt-0">
            <div className="bg-brand-gradient relative h-16 w-full px-4 pt-3">
              <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_85%_20%,rgba(255,255,255,0.22),transparent_60%)]" />
              <div className="relative flex justify-end">
                <Badge className="border-white/25 bg-white/15 text-[10px] font-medium text-white backdrop-blur-xs">
                  <CheckCircle2 className="size-3" />
                  <span>Terverifikasi CDC</span>
                </Badge>
              </div>
            </div>

            <CardHeader className="pt-0">
              <div className="flex flex-col gap-2.5">
                <Avatar className="-mt-9 size-14 ring-4 ring-surface after:border-transparent">
                  <AvatarFallback className="bg-brand-gradient text-[15px] font-bold text-white">
                    {avatarInitials}
                  </AvatarFallback>
                </Avatar>
                <div className="min-w-0">
                  <CardTitle className="truncate text-[16px]">
                    {isCompany ? companyName || "Nama Perusahaan" : fullName || "Nama Anda"}
                  </CardTitle>
                  <CardDescription className="truncate text-[12px]">
                    {isCompany
                      ? `PIC: ${fullName || "-"}`
                      : roleTitle || "Pemilik Proyek Individu"}
                  </CardDescription>
                </div>
              </div>
            </CardHeader>

            <CardContent className="flex flex-col gap-3 text-[13px] text-ink-muted">
              <div className="flex flex-col gap-1.5 rounded-[10px] border border-hairline bg-canvas/80 p-3 text-[12px]">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-ink-subtle">Email</span>
                  <span className="truncate font-medium text-ink">
                    {stakeholderProfile.email}
                  </span>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-ink-subtle">Domisili</span>
                  <span className="truncate font-medium text-ink">{location || "-"}</span>
                </div>
              </div>

              <Separator />

              <div className="flex flex-col gap-2">
                <Progress
                  value={completeness}
                  tone={completeness >= 80 ? "brand" : "accent"}
                >
                  <ProgressLabel>Kelengkapan Profil</ProgressLabel>
                  <ProgressValue />
                </Progress>
                <p className="text-[11px] leading-[1.45] text-ink-subtle">
                  Akun aktif dapat menemukan mahasiswa yang membuka profil publik (
                  <span className="font-mono">open_to_discovery = true</span>).
                </p>
              </div>
            </CardContent>
          </Card>

          {/* Tipe Profil Switcher Card */}
          <Card>
            <CardHeader>
              <CardTitle className="text-[14px]">Tipe Profil Stakeholder</CardTitle>
              <CardDescription className="text-[12px]">
                Pilih apakah Anda mewakili perusahaan/PT untuk scouting atau individu dengan
                kebutuhan proyek.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              <Tabs
                value={accountType}
                onValueChange={(v) => handleTypeChange(v as StakeholderAccountType)}
              >
                <TabsList className="grid h-10 w-full grid-cols-2 rounded-[8px] bg-sidebar-surface p-1">
                  <TabsTrigger
                    value="company"
                    className="gap-1.5 rounded-[6px] text-[12px] data-active:bg-brand data-active:font-semibold data-active:text-white dark:data-active:border-transparent dark:data-active:bg-brand dark:data-active:text-white cursor-pointer"
                  >
                    <Building2 className="size-3.5" />
                    <span>Perusahaan</span>
                  </TabsTrigger>
                  <TabsTrigger
                    value="individual"
                    className="gap-1.5 rounded-[6px] text-[12px] data-active:bg-brand data-active:font-semibold data-active:text-white dark:data-active:border-transparent dark:data-active:bg-brand dark:data-active:text-white cursor-pointer"
                  >
                    <User className="size-3.5" />
                    <span>Individu</span>
                  </TabsTrigger>
                </TabsList>
              </Tabs>

              <Alert variant="brand">
                <Info />
                <AlertDescription>
                  {isCompany
                    ? "Menampilkan Company Profile beserta identitas pribadi PIC agar mahasiswa mengenal instansi Anda."
                    : "Mode ringkas tanpa Company Profile — cocok untuk individu yang memiliki proyek dan membutuhkan SDM langsung."}
                </AlertDescription>
              </Alert>
            </CardContent>
          </Card>
        </div>

        {/* Right Column */}
        <Card className="overflow-visible">
          <CardContent className="flex flex-col gap-5">
            {/* Section 1: Identitas Pribadi (Always shown) */}
            <div className="flex flex-col gap-4">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="flex size-7 items-center justify-center rounded-[7px] bg-brand-tint text-brand-text">
                    <User className="size-3.5" />
                  </span>
                  <h2 className="text-[14px] font-semibold text-ink">
                    {isCompany ? "Identitas Pribadi / PIC" : "Identitas Pribadi"}
                  </h2>
                </div>
                <Badge variant="neutral">Wajib</Badge>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="st-fullname" className="text-[12px] font-semibold text-ink">
                    Nama Lengkap
                  </Label>
                  <Input
                    id="st-fullname"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Contoh: Rama Pratama"
                    className="h-10 rounded-[8px] border-hairline bg-canvas text-[13px]"
                  />
                </div>

                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="st-role" className="text-[12px] font-semibold text-ink">
                    {isCompany ? "Jabatan / Posisi" : "Peran / Latar Belakang"}
                  </Label>
                  <Input
                    id="st-role"
                    value={roleTitle}
                    onChange={(e) => setRoleTitle(e.target.value)}
                    placeholder={
                      isCompany
                        ? "Talent Acquisition / HR Lead"
                        : "Founder Proyek / Freelancer / Alumni"
                    }
                    className="h-10 rounded-[8px] border-hairline bg-canvas text-[13px]"
                  />
                </div>

                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="st-contact" className="text-[12px] font-semibold text-ink">
                    Kontak Utama (Email / WhatsApp)
                  </Label>
                  <Input
                    id="st-contact"
                    value={contact}
                    onChange={(e) => setContact(e.target.value)}
                    placeholder="nama@domain.id • 0812-xxxx-xxxx"
                    className="h-10 rounded-[8px] border-hairline bg-canvas text-[13px]"
                  />
                </div>

                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="st-location" className="text-[12px] font-semibold text-ink">
                    Domisili / Kota
                  </Label>
                  <Input
                    id="st-location"
                    value={location}
                    onChange={(e) => setLocation(e.target.value)}
                    placeholder="Bogor / Jakarta / Remote"
                    className="h-10 rounded-[8px] border-hairline bg-canvas text-[13px]"
                  />
                </div>
              </div>
            </div>

            {/* Section 2: Company Profile (HANYA tampil jika mode Perusahaan) */}
            {isCompany && (
              <>
                <Separator />
                <div className="flex flex-col gap-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="flex size-7 items-center justify-center rounded-[7px] bg-accent-tint text-accent-text">
                        <Building2 className="size-3.5" />
                      </span>
                      <h2 className="text-[14px] font-semibold text-ink">Company Profile</h2>
                    </div>
                    <Badge variant="brand">Mode Scouting Perusahaan</Badge>
                  </div>

                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <div className="flex flex-col gap-1.5">
                      <Label
                        htmlFor="st-company"
                        className="text-[12px] font-semibold text-ink"
                      >
                        Nama Perusahaan / PT / Instansi
                      </Label>
                      <Input
                        id="st-company"
                        value={companyName}
                        onChange={(e) => setCompanyName(e.target.value)}
                        placeholder="Contoh: PT Solusi Data Nusantara"
                        className="h-10 rounded-[8px] border-hairline bg-canvas text-[13px]"
                      />
                    </div>

                    <div className="flex flex-col gap-1.5">
                      <Label
                        htmlFor="st-industry"
                        className="text-[12px] font-semibold text-ink"
                      >
                        Bidang Industri
                      </Label>
                      <Input
                        id="st-industry"
                        value={companyIndustry}
                        onChange={(e) => setCompanyIndustry(e.target.value)}
                        placeholder="FinTech / SaaS / UMKM Digital"
                        className="h-10 rounded-[8px] border-hairline bg-canvas text-[13px]"
                      />
                    </div>
                  </div>

                  <div className="flex flex-col gap-1.5">
                    <Label
                      htmlFor="st-website"
                      className="text-[12px] font-semibold text-ink"
                    >
                      Website / LinkedIn Perusahaan
                    </Label>
                    <Input
                      id="st-website"
                      value={companyWebsite}
                      onChange={(e) => setCompanyWebsite(e.target.value)}
                      placeholder="https://perusahaan.co.id"
                      className="h-10 rounded-[8px] border-hairline bg-canvas text-[13px]"
                    />
                  </div>

                  <div className="flex flex-col gap-1.5">
                    <Label htmlFor="st-desc" className="text-[12px] font-semibold text-ink">
                      Deskripsi Singkat Perusahaan
                    </Label>
                    <Textarea
                      id="st-desc"
                      rows={2}
                      value={companyDescription}
                      onChange={(e) => setCompanyDescription(e.target.value)}
                      placeholder="Ceritakan profil singkat perusahaan & fokus kolaborasi dengan kampus..."
                      className="rounded-[10px] border-hairline bg-canvas px-3.5 py-2.5 text-[13px]"
                    />
                  </div>
                </div>
              </>
            )}

            <Separator />

            {/* Section 3: Kebutuhan Proyek / SDM (Opsional) */}
            <div className="flex flex-col gap-4">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="flex size-7 items-center justify-center rounded-[7px] bg-brand-tint text-brand-text">
                    <Briefcase className="size-3.5" />
                  </span>
                  <h2 className="text-[14px] font-semibold text-ink">
                    Kebutuhan SDM / Proyek Saat Ini
                  </h2>
                </div>
                <Badge variant="neutral">Opsional</Badge>
              </div>

              <div className="flex flex-col gap-2">
                <Label className="text-[12px] font-semibold text-ink">
                  Keahlian yang Dicari
                </Label>
                <SearchableTagSelect
                  options={SKILL_OPTIONS}
                  value={lookingForSkills}
                  onChange={setLookingForSkills}
                  placeholder="Pilih keahlian yang dibutuhkan..."
                  searchPlaceholder="Cari skill kandidat (mis. Next.js, Python)..."
                  highlightCount={2}
                  ariaLabel="Buka dropdown keahlian yang dicari"
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <Label htmlFor="st-proj" className="text-[12px] font-semibold text-ink">
                  Ringkasan Proyek / Kebutuhan Kolaborasi
                </Label>
                <Textarea
                  id="st-proj"
                  rows={2}
                  value={projectSummary}
                  onChange={(e) => setProjectSummary(e.target.value)}
                  placeholder="Contoh: Butuh mahasiswa untuk membangun website landing & dashboard analitik..."
                  className="rounded-[10px] border-hairline bg-canvas px-3.5 py-2.5 text-[13px]"
                />
              </div>
            </div>
          </CardContent>

          <CardFooter className="flex-wrap justify-between gap-3">
            <p className="text-[12px] text-ink-muted">
              Terakhir disimpan {stakeholderProfile.updated_at}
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
    </div>
  );
}
