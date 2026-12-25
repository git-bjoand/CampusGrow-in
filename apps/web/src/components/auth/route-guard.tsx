"use client";

import * as React from "react";
import { usePathname, useRouter } from "next/navigation";
import { ShieldAlert, ArrowRight, RefreshCw } from "lucide-react";
import { toast } from "sonner";
import { useAppState } from "@/components/providers/app-providers";
import { API_MODE } from "@/lib/api/client";
import type { UserRole } from "@/lib/api/types";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { BrandLogo } from "@/components/shared/brand-logo";
import { ThemeToggle } from "@/components/shared/theme-toggle";

const ROLE_LABELS: Record<UserRole, string> = {
  student: "Mahasiswa",
  lecturer: "Dosen",
  stakeholder: "Stakeholder",
  admin_cdc: "Admin CDC",
  guest: "Tamu (Guest)",
};

interface RouteGuardProps {
  allowedRoles: UserRole[];
  children: React.ReactNode;
}

export function RouteGuard({ allowedRoles, children }: RouteGuardProps) {
  const router = useRouter();
  const pathname = usePathname();
  const { currentUser, isAuthenticated, isSessionHydrated, loginAsRole, logout } =
    useAppState();

  React.useEffect(() => {
    if (isSessionHydrated && !isAuthenticated) {
      const nextParam = pathname ? `?next=${encodeURIComponent(pathname)}` : "";
      router.replace(`/login${nextParam}`);
    }
  }, [isAuthenticated, isSessionHydrated, pathname, router]);

  if (!isSessionHydrated || !isAuthenticated) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-canvas px-5">
        <Card className="w-full max-w-[380px] text-center">
          <CardHeader className="items-center justify-items-center">
            <BrandLogo />
            <CardTitle className="mt-2">Mengarahkan ke Halaman Masuk…</CardTitle>
            <CardDescription>
              Halaman <span className="font-mono">{pathname}</span> memerlukan sesi login aktif.
            </CardDescription>
          </CardHeader>
        </Card>
      </div>
    );
  }

  if (currentUser.role === "stakeholder" && !currentUser.is_active) {
    return (
      <div className="relative flex min-h-screen items-center justify-center bg-canvas px-5">
        <div className="fixed top-5 right-5">
          <ThemeToggle />
        </div>
        <Card className="w-full max-w-[440px]">
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <Badge variant="accent">Menunggu Persetujuan</Badge>
              <ShieldAlert className="size-4 text-accent-text" />
            </div>
            <CardTitle className="mt-1">Akun Mitra Belum Diaktifkan</CardTitle>
            <CardDescription>
              Akun <strong>{currentUser.display_name}</strong> perlu disetujui Admin CDC
              sebelum dapat mengakses pencarian talenta di <span className="font-mono">/chat</span>.
            </CardDescription>
          </CardHeader>
          <CardFooter className="justify-end gap-2">
            <Button
              variant="outline"
              onClick={async () => {
                await logout();
                router.push("/login");
              }}
            >
              Kembali ke Login
            </Button>
          </CardFooter>
        </Card>
      </div>
    );
  }

  if (!allowedRoles.includes(currentUser.role)) {
    const homePath = currentUser.role === "admin_cdc" ? "/admin" : "/chat";
    const firstAllowed = allowedRoles[0];

    const handleQuickDemoSwitch = () => {
      const targetUser = loginAsRole(firstAllowed);
      toast.success(`Beralih ke demo ${targetUser.display_name}`);
    };

    return (
      <div className="relative flex min-h-screen items-center justify-center bg-canvas px-5">
        <div className="fixed top-5 right-5">
          <ThemeToggle />
        </div>
        <Card className="w-full max-w-[460px]">
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <Badge variant="danger">Akses Dibatasi (403)</Badge>
              <Badge variant="neutral">Role aktif: {ROLE_LABELS[currentUser.role]}</Badge>
            </div>
            <CardTitle className="mt-2">Halaman Tidak Sesuai Hak Akses Role</CardTitle>
            <CardDescription>
              Route <span className="font-mono text-ink">{pathname}</span> hanya dapat diakses
              oleh role{" "}
              <strong className="text-ink">
                {allowedRoles.map((r) => ROLE_LABELS[r]).join(", ")}
              </strong>
              . Anda saat ini masuk sebagai{" "}
              <strong className="text-ink">
                {currentUser.display_name.replace(/\.+$/, "")}
              </strong>
              .
            </CardDescription>
          </CardHeader>
          <CardContent className="text-[12px] text-ink-muted">
            Kontrol akses ini mengikuti pemetaan role kanonis pada{" "}
            <span className="font-mono">docs/ui-dan-halaman.md</span>.
          </CardContent>
          <CardFooter className="flex-wrap justify-between gap-2">
            {API_MODE === "mock" ? (
              <Button variant="outline" size="sm" onClick={handleQuickDemoSwitch}>
                <RefreshCw className="size-3.5" />
                <span>Demo {ROLE_LABELS[firstAllowed]}</span>
              </Button>
            ) : (
              <span />
            )}
            <Button size="sm" onClick={() => router.push(homePath)}>
              <span>Ke {homePath === "/admin" ? "Panel Admin" : "Halaman Chat"}</span>
              <ArrowRight className="size-3.5" />
            </Button>
          </CardFooter>
        </Card>
      </div>
    );
  }

  return <>{children}</>;
}
