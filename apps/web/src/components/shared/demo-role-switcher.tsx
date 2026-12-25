"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import {
  ArrowLeftRight,
  BookOpen,
  Briefcase,
  Check,
  GraduationCap,
  ShieldCheck,
  UserRound,
} from "lucide-react";
import { toast } from "sonner";
import { useAppState } from "@/components/providers/app-providers";
import { API_MODE } from "@/lib/api/client";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";

const DEMO_ROLE_ITEMS = [
  {
    key: "guest" as const,
    label: "Tamu (Guest)",
    name: "Akses Cepat Tanpa Profil",
    meta: "Eksplor peluang & talenta publik cepat • /chat",
    icon: UserRound,
    target: "/chat",
  },
  {
    key: "student" as const,
    label: "Mahasiswa",
    name: "Alya Rahma",
    meta: "Ilmu Komputer (S1) • Sem 4 • /chat & /profile",
    icon: GraduationCap,
    target: "/chat",
  },
  {
    key: "lecturer" as const,
    label: "Dosen",
    name: "Dr. Hendra Wijaya, M.Kom.",
    meta: "FMIPA • Pembimbing AI • /chat & /profile",
    icon: BookOpen,
    target: "/chat",
  },
  {
    key: "stakeholder" as const,
    label: "Stakeholder Aktif",
    name: "Bank Digital Nusantara",
    meta: "Mitra Terverifikasi • /chat & /profile",
    icon: Briefcase,
    target: "/chat",
  },
  {
    key: "admin_cdc" as const,
    label: "Admin CDC",
    name: "Admin CDC",
    meta: "Kurasi Lomba, WA, Crawler & Akses • /admin",
    icon: ShieldCheck,
    target: "/admin",
  },
];

export function DemoRoleSwitcher({ compact = false }: { compact?: boolean }) {
  const router = useRouter();
  const { currentUser, loginAsRole } = useAppState();
  const [open, setOpen] = React.useState(false);

  if (API_MODE !== "mock") return null;

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <Tooltip>
        <TooltipTrigger
          render={
            <DialogTrigger
              render={
                <Button
                  type="button"
                  variant="outline"
                  size={compact ? "icon-sm" : "sm"}
                  aria-label="Ganti role demo"
                  className="border-hairline bg-surface text-ink hover:bg-sidebar-surface"
                />
              }
            />
          }
        >
          <ArrowLeftRight className="size-3.5 shrink-0" />
          {!compact && <span className="hidden sm:inline">Ganti Role Demo</span>}
        </TooltipTrigger>
        <TooltipContent side="bottom">Ganti role cepat (Mode Demo)</TooltipContent>
      </Tooltip>

      <DialogContent className="border-hairline bg-surface sm:max-w-[440px]">
        <DialogHeader>
          <div className="flex items-center gap-2">
            <Badge variant="brand">Mode Demo</Badge>
            <DialogTitle>Ganti Role Pengujian</DialogTitle>
          </div>
          <DialogDescription>
            Pilih role untuk menguji perbedaan hak akses, tampilan profil, dan alur HITL.
          </DialogDescription>
        </DialogHeader>

        <div className="flex flex-col gap-2">
          {DEMO_ROLE_ITEMS.map((item) => {
            const Icon = item.icon;
            const isCurrent = currentUser.role === item.key;
            return (
              <Button
                key={item.key}
                type="button"
                variant={isCurrent ? "secondary" : "outline"}
                onClick={() => {
                  const user = loginAsRole(item.key);
                  setOpen(false);
                  toast.success(`Beralih ke ${user.display_name} (${item.label})`);
                  router.push(item.target);
                }}
                className="h-auto w-full justify-between px-3.5 py-3 text-left"
              >
                <span className="flex min-w-0 items-center gap-3">
                  <Icon className="size-4 shrink-0 text-brand-text" />
                  <span className="min-w-0">
                    <span className="block truncate text-[13px] font-semibold text-ink">
                      {item.label} — {item.name}
                    </span>
                    <span className="block truncate text-[11px] font-normal text-ink-muted">
                      {item.meta}
                    </span>
                  </span>
                </span>
                {isCurrent && <Check className="size-4 shrink-0 text-brand-text" />}
              </Button>
            );
          })}
        </div>
      </DialogContent>
    </Dialog>
  );
}
