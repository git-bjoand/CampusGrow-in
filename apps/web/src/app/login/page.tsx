"use client";

import * as React from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  AlertCircle,
  BookOpen,
  Briefcase,
  GraduationCap,
  ShieldCheck,
} from "lucide-react";
import { toast } from "sonner";
import { AuthShell } from "@/components/auth/auth-shell";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { useAppState } from "@/components/providers/app-providers";
import type { UserRole } from "@/lib/api/types";

function resolvePostLoginPath(role: UserRole, nextParam: string | null): string {
  const defaultHome = role === "admin_cdc" ? "/admin" : "/chat";
  if (!nextParam || !nextParam.startsWith("/")) return defaultHome;
  if (nextParam.startsWith("/admin")) {
    return role === "admin_cdc" ? nextParam : defaultHome;
  }
  if (nextParam.startsWith("/profile")) {
    return role === "student" || role === "lecturer" || role === "stakeholder"
      ? nextParam
      : defaultHome;
  }
  if (nextParam.startsWith("/chat")) {
    return role === "admin_cdc" ? defaultHome : nextParam;
  }
  return defaultHome;
}

const DEMO_TILES = [
  {
    key: "student" as const,
    label: "Mahasiswa",
    sub: "Alya • IF S1",
    icon: GraduationCap,
    accent: "bg-brand-tint text-brand-text",
  },
  {
    key: "lecturer" as const,
    label: "Dosen",
    sub: "Dr. Hendra • AI",
    icon: BookOpen,
    accent: "bg-brand-tint text-brand-text",
  },
  {
    key: "stakeholder" as const,
    label: "Stakeholder",
    sub: "Mitra Terverifikasi",
    icon: Briefcase,
    accent: "bg-brand-tint text-brand-text",
  },
  {
    key: "admin_cdc" as const,
    label: "Admin CDC",
    sub: "Kurasi & WA",
    icon: ShieldCheck,
    accent: "bg-accent-tint text-accent-text",
  },
];

function LoginFormContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const nextParam = searchParams.get("next");
  const { loginWithCredentials, loginAsRole } = useAppState();

  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const user = await loginWithCredentials(email, password);
      toast.success(`Masuk sebagai ${user.display_name}`);
      router.push(resolvePostLoginPath(user.role, nextParam));
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Gagal masuk. Periksa kembali kredensial Anda.";
      setError(message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleQuickDemo = (
    roleKey: "student" | "lecturer" | "stakeholder" | "admin_cdc",
  ) => {
    setError(null);
    const user = loginAsRole(roleKey);
    toast.success(`Akses demo aktif: ${user.display_name}`);
    router.push(resolvePostLoginPath(user.role, nextParam));
  };

  return (
    <AuthShell
      activeTab="login"
      title="Masuk ke akun kampus"
      description="Masuk menggunakan email kampus atau pilih akun demo cepat di bawah."
    >
      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <div className="flex flex-col gap-2">
          <Label htmlFor="login-email" className="text-[12px] font-semibold text-ink">
            Email Kampus
          </Label>
          <Input
            id="login-email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="nama@kampus.ac.id"
            autoComplete="email"
            className="h-10 rounded-[8px] border-hairline bg-canvas px-3.5 text-[13px]"
          />
        </div>

        <div className="flex flex-col gap-2">
          <Label htmlFor="login-password" className="text-[12px] font-semibold text-ink">
            Kata Sandi
          </Label>
          <Input
            id="login-password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="••••••••••••"
            autoComplete="current-password"
            className="h-10 rounded-[8px] border-hairline bg-canvas px-3.5 text-[13px]"
          />
        </div>

        {error && (
          <Alert variant="destructive">
            <AlertCircle className="size-4" />
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        <Button
          type="submit"
          size="lg"
          disabled={submitting}
          className="mt-1 w-full shadow-xs"
        >
          {submitting ? "Memproses..." : "Masuk"}
        </Button>
      </form>

      {/* Demo Divider */}
      <div className="my-5 flex items-center gap-3">
        <Separator className="flex-1" />
        <span className="text-[11px] font-semibold uppercase tracking-wider text-ink-subtle">
          Akses Demo Cepat
        </span>
        <Separator className="flex-1" />
      </div>

      {/* Rich 2x2 Quick Demo Role Tiles */}
      <div className="grid grid-cols-2 gap-2.5">
        {DEMO_TILES.map((tile) => {
          const Icon = tile.icon;
          return (
            <Button
              key={tile.key}
              type="button"
              variant="outline"
              onClick={() => handleQuickDemo(tile.key)}
              className="h-auto justify-start gap-2.5 rounded-[10px] border-hairline bg-canvas px-3 py-2.5 text-left transition-all hover:border-brand/40 hover:bg-sidebar-surface"
            >
              <span
                className={`flex size-8 shrink-0 items-center justify-center rounded-[8px] ${tile.accent}`}
              >
                <Icon className="size-4" />
              </span>
              <span className="min-w-0">
                <span className="block truncate text-[13px] font-semibold text-ink">
                  {tile.label}
                </span>
                <span className="block truncate text-[11px] font-normal text-ink-muted">
                  {tile.sub}
                </span>
              </span>
            </Button>
          );
        })}
      </div>
    </AuthShell>
  );
}

export default function LoginPage() {
  return (
    <React.Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-canvas text-[13px] text-ink-muted">
          Memuat halaman masuk…
        </div>
      }
    >
      <LoginFormContent />
    </React.Suspense>
  );
}
