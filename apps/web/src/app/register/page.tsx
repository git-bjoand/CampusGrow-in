"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, Info } from "lucide-react";
import { toast } from "sonner";
import { AuthShell } from "@/components/auth/auth-shell";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useAppState } from "@/components/providers/app-providers";

/**
 * UI-EXTENSION (desain Figma register-desktop & register-mobile):
 * Layar Aktivasi Akun Kampus & Pengajuan Akun Mitra Eksternal dalam AuthShell identik /login.
 */
export default function RegisterPage() {
  const router = useRouter();
  const { loginAsRole } = useAppState();

  const [roleTab, setRoleTab] = React.useState<"campus" | "partner">("campus");
  const [email, setEmail] = React.useState("");
  const [campusId, setCampusId] = React.useState("G6401231042");
  const [organizationName, setOrganizationName] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [confirmPassword, setConfirmPassword] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!email.trim()) {
      setError("Email wajib diisi.");
      return;
    }
    if (roleTab === "campus" && !campusId.trim()) {
      setError("NIM / NIDN / NIP wajib diisi.");
      return;
    }
    if (roleTab === "partner" && !organizationName.trim()) {
      setError("Nama instansi atau organisasi wajib diisi.");
      return;
    }
    if (password.length < 6) {
      setError("Password minimal 6 karakter.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Konfirmasi password tidak cocok.");
      return;
    }

    if (roleTab === "campus") {
      const isLecturer =
        email.toLowerCase().includes("dosen") ||
        campusId.replace(/\s/g, "").length >= 16;
      loginAsRole(isLecturer ? "lecturer" : "student");
      toast.success("Akun kampus berhasil diaktivasi (mode demo lokal).");
      router.push("/chat");
    } else {
      toast.success(
        `Pengajuan akun ${organizationName} dicatat. Akun mitra aktif setelah disetujui Admin CDC.`,
      );
      router.push("/login");
    }
  };

  return (
    <AuthShell
      activeTab="register"
      extensionBadge="UI Extension"
      title={roleTab === "campus" ? "Aktivasi Akun Kampus" : "Daftar Akun Mitra Eksternal"}
      description={
        roleTab === "campus"
          ? "Cocokkan email kampus dan NIM/NIDN untuk mulai menggunakan CampusGrow-in."
          : "Ajukan akun stakeholder untuk mencari talenta mahasiswa yang membuka profil publik."
      }
    >
      <Tabs
        value={roleTab}
        onValueChange={(value) => {
          setRoleTab(value as "campus" | "partner");
          setError(null);
        }}
        className="mb-4 w-full"
      >
        <TabsList className="grid h-9 w-full grid-cols-2 rounded-[8px] border border-hairline bg-sidebar-surface p-1">
          <TabsTrigger
            value="campus"
            className="rounded-[6px] text-[12px] data-active:bg-brand data-active:font-semibold data-active:text-white dark:data-active:border-transparent dark:data-active:bg-brand dark:data-active:text-white cursor-pointer"
          >
            Mahasiswa / Dosen
          </TabsTrigger>
          <TabsTrigger
            value="partner"
            className="rounded-[6px] text-[12px] data-active:bg-brand data-active:font-semibold data-active:text-white dark:data-active:border-transparent dark:data-active:bg-brand dark:data-active:text-white cursor-pointer"
          >
            Mitra Eksternal
          </TabsTrigger>
        </TabsList>
      </Tabs>

      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        {roleTab === "partner" && (
          <div className="flex flex-col gap-2">
            <Label htmlFor="reg-org" className="text-[12px] font-semibold text-ink">
              Nama Instansi / Perusahaan / UMKM
            </Label>
            <Input
              id="reg-org"
              value={organizationName}
              onChange={(e) => setOrganizationName(e.target.value)}
              placeholder="Contoh: PT Solusi Data Nusantara"
              className="h-10 rounded-[8px] border-hairline bg-canvas px-3.5 text-[13px]"
            />
          </div>
        )}

        <div className="flex flex-col gap-2">
          <Label htmlFor="reg-email" className="text-[12px] font-semibold text-ink">
            {roleTab === "campus" ? "Email Kampus" : "Email Resmi Mitra"}
          </Label>
          <Input
            id="reg-email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder={roleTab === "campus" ? "nama@kampus.ac.id" : "hr@perusahaan.co.id"}
            className="h-10 rounded-[8px] border-hairline bg-canvas px-3.5 text-[13px]"
          />
        </div>

        {roleTab === "campus" && (
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="reg-id" className="text-[12px] font-semibold text-ink">
              NIM / NIDN / NIP
            </Label>
            <Input
              id="reg-id"
              value={campusId}
              onChange={(e) => setCampusId(e.target.value)}
              placeholder="G6401231042"
              className="h-10 rounded-[8px] border-hairline bg-canvas px-3.5 font-mono text-[12px]"
            />
            <p className="text-[11px] text-ink-subtle">
              Dicocokkan otomatis dengan data akademik kampus
            </p>
          </div>
        )}

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div className="flex flex-col gap-2">
            <Label htmlFor="reg-password" className="text-[12px] font-semibold text-ink">
              Password Baru
            </Label>
            <Input
              id="reg-password"
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="h-10 rounded-[8px] border-hairline bg-canvas px-3.5 text-[13px]"
            />
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="reg-confirm" className="text-[12px] font-semibold text-ink">
              Konfirmasi Password
            </Label>
            <Input
              id="reg-confirm"
              type="password"
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="••••••••"
              className="h-10 rounded-[8px] border-hairline bg-canvas px-3.5 text-[13px]"
            />
          </div>
        </div>

        {error && (
          <Alert variant="destructive">
            <AlertCircle className="size-4" />
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        <Button type="submit" size="lg" className="mt-1 w-full shadow-xs">
          {roleTab === "campus" ? "Aktifkan Akun Kampus" : "Ajukan Akun Mitra"}
        </Button>
      </form>

      <Alert variant="default" className="mt-4">
        <Info className="size-4 text-brand-text" />
        <AlertDescription>
          {roleTab === "campus"
            ? "Mitra atau instansi eksternal? Pilih tab Mitra Eksternal untuk mengajukan akun — aktif setelah disetujui Admin CDC."
            : "Pengajuan akun mitra akan ditinjau Admin CDC terlebih dahulu — setelah aktif, Anda dapat mencari kandidat mahasiswa Public di /chat."}
        </AlertDescription>
      </Alert>
    </AuthShell>
  );
}
