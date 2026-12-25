"use client";

import * as React from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Award,
  ChevronsUpDown,
  Globe,
  LogOut,
  Megaphone,
  Moon,
  PanelLeft,
  Settings,
  Sun,
  Users,
} from "lucide-react";
import { useTheme } from "next-themes";
import { toast } from "sonner";
import { RouteGuard } from "@/components/auth/route-guard";
import { WorkspaceShell } from "@/components/workspace/workspace-shell";
import { BrandLogo } from "@/components/shared/brand-logo";
import { AdminCompetitionsTab } from "@/components/admin/admin-competitions-tab";
import { AdminBroadcastTab } from "@/components/admin/admin-broadcast-tab";
import { AdminCrawlerTab } from "@/components/admin/admin-crawler-tab";
import { AdminAccessTab } from "@/components/admin/admin-access-tab";
import { AdminSettingsTab } from "@/components/admin/admin-settings-tab";
import { useAppState } from "@/components/providers/app-providers";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Separator } from "@/components/ui/separator";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

type AdminSection = "competitions" | "broadcast" | "crawler" | "access" | "settings";

interface AdminNavItem {
  key: AdminSection;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  count: number;
  countVariant: "brand" | "accent" | "neutral";
}

const VALID_SECTIONS: AdminSection[] = [
  "competitions",
  "broadcast",
  "crawler",
  "access",
  "settings",
];

const SECTION_TITLES: Record<AdminSection, string> = {
  competitions: "Admin CDC • Lomba & Approval",
  broadcast: "Admin CDC • Broadcast WA",
  crawler: "Admin CDC • Job Crawler & Log",
  access: "Admin CDC • Loker & Akses Mitra",
  settings: "Admin CDC • Pengaturan Sistem",
};

function AdminWorkspaceContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { resolvedTheme, setTheme } = useTheme();
  const { currentUser, competitions, broadcasts, stakeholders, logout } = useAppState();

  const tabParam = searchParams.get("tab") as AdminSection | null;
  const activeSection: AdminSection =
    tabParam && VALID_SECTIONS.includes(tabParam) ? tabParam : "competitions";

  const setActiveSection = (next: AdminSection) => {
    router.replace(`/admin?tab=${next}`, { scroll: false });
  };

  const draftCount = competitions.filter((c) => c.status === "draft").length;
  const queuedWaCount = broadcasts.filter((b) => b.status === "queued").length;
  const pendingStakeholdersCount = stakeholders.filter((s) => !s.is_active).length;

  const handleLogout = async () => {
    await logout();
    toast.success("Sesi Admin CDC diakhiri.");
    router.push("/login");
  };

  const navItems: { group: string; items: AdminNavItem[] }[] = [
    {
      group: "KURASI & DISTRIBUSI",
      items: [
        {
          key: "competitions" as const,
          label: "Lomba & Approval",
          icon: Award,
          count: draftCount,
          countVariant: "accent" as const,
        },
        {
          key: "broadcast" as const,
          label: "Broadcast WA",
          icon: Megaphone,
          count: queuedWaCount,
          countVariant: "brand" as const,
        },
      ],
    },
    {
      group: "CRAWLER & PENGATURAN",
      items: [
        {
          key: "crawler" as const,
          label: "Job Crawler & Log",
          icon: Globe,
          count: 0,
          countVariant: "neutral" as const,
        },
        {
          key: "access" as const,
          label: "Loker & Akses Mitra",
          icon: Users,
          count: pendingStakeholdersCount,
          countVariant: "accent" as const,
        },
        {
          key: "settings" as const,
          label: "Pengaturan Sistem",
          icon: Settings,
          count: 0,
          countVariant: "neutral" as const,
        },
      ],
    },
  ];

  return (
    <WorkspaceShell
      sidebarTitle="Navigasi Admin CDC"
      headerTitle={SECTION_TITLES[activeSection]}
      headerActions={
        draftCount > 0 && activeSection === "competitions" ? (
          <Badge variant="accent" className="hidden sm:inline-flex">
            {draftCount} draft
          </Badge>
        ) : undefined
      }
      sidebar={({ collapsed, onToggleCollapse, onNavigate }) => {
        if (collapsed) {
          return (
            <aside className="flex h-full w-full flex-col items-center justify-between bg-sidebar-surface py-3">
              <div className="flex flex-col items-center gap-2">
                <Tooltip>
                  <TooltipTrigger
                    render={
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon-sm"
                        onClick={onToggleCollapse}
                        aria-label="Buka sidebar admin"
                      />
                    }
                  >
                    <PanelLeft className="size-4" />
                  </TooltipTrigger>
                  <TooltipContent side="right">Buka sidebar</TooltipContent>
                </Tooltip>
                <Separator className="my-1 w-8" />
                {navItems.flatMap((g) => g.items).map((item) => {
                  const Icon = item.icon;
                  const isActive = activeSection === item.key;
                  return (
                    <Tooltip key={item.key}>
                      <TooltipTrigger
                        render={
                          <Button
                            type="button"
                            variant={isActive ? "outline" : "ghost"}
                            size="icon-sm"
                            onClick={() => setActiveSection(item.key)}
                            aria-label={item.label}
                            className={cn(
                              isActive &&
                                "border-hairline bg-surface text-brand-text shadow-2xs",
                            )}
                          />
                        }
                      >
                        <Icon className="size-4" />
                      </TooltipTrigger>
                      <TooltipContent side="right">{item.label}</TooltipContent>
                    </Tooltip>
                  );
                })}
              </div>

              <Tooltip>
                <TooltipTrigger
                  render={
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon-sm"
                      onClick={() => void handleLogout()}
                      aria-label="Keluar"
                    />
                  }
                >
                  <LogOut className="size-4" />
                </TooltipTrigger>
                <TooltipContent side="right">Keluar</TooltipContent>
              </Tooltip>
            </aside>
          );
        }

        return (
          <aside className="flex h-full w-full flex-col justify-between bg-sidebar-surface p-3.5">
            <div className="flex flex-col gap-4">
              {/* Brand Row + CDC Badge + Collapse */}
              <div className="flex items-center justify-between gap-2 px-0.5">
                <div className="flex items-center gap-2">
                  <BrandLogo href="/" />
                  <Badge variant="accent" className="rounded-[6px] px-1.5 text-[10px]">
                    CDC
                  </Badge>
                </div>
                <Tooltip>
                  <TooltipTrigger
                    render={
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon-xs"
                        onClick={onToggleCollapse}
                        aria-label="Tutup sidebar admin"
                      />
                    }
                  >
                    <PanelLeft className="size-4" />
                  </TooltipTrigger>
                  <TooltipContent side="right">Tutup sidebar</TooltipContent>
                </Tooltip>
              </div>

              {/* Navigation Groups */}
              <nav className="flex flex-col gap-1" aria-label="Navigasi Admin CDC">
                {navItems.map((group, gIdx) => (
                  <React.Fragment key={group.group}>
                    <p
                      className={cn(
                        "px-2 pb-1 text-[10px] font-bold uppercase tracking-wider text-ink-subtle",
                        gIdx > 0 ? "pt-3" : "pt-0.5",
                      )}
                    >
                      {group.group}
                    </p>
                    {group.items.map((item) => {
                      const Icon = item.icon;
                      const isActive = activeSection === item.key;
                      return (
                        <Button
                          key={item.key}
                          type="button"
                          variant={isActive ? "outline" : "ghost"}
                          size="sm"
                          onClick={() => {
                            setActiveSection(item.key);
                            onNavigate?.();
                          }}
                          className={cn(
                            "h-9 w-full justify-between px-3 text-[13px]",
                            isActive
                              ? "border-hairline bg-surface font-semibold text-ink shadow-2xs"
                              : "font-normal text-ink-muted hover:text-ink",
                          )}
                        >
                          <span className="inline-flex items-center gap-2">
                            <Icon
                              className={cn(
                                "size-4 shrink-0",
                                isActive ? "text-brand-text" : "opacity-75",
                              )}
                            />
                            <span>{item.label}</span>
                          </span>
                          {item.count > 0 && (
                            <Badge
                              variant={item.countVariant}
                              className="h-5 px-1.5 text-[10px]"
                            >
                              {item.count}
                            </Badge>
                          )}
                        </Button>
                      );
                    })}
                  </React.Fragment>
                ))}
              </nav>
            </div>

            {/* Unified Footer with shadcn DropdownMenu */}
            <div className="mt-3">
              <Separator className="mb-3" />
              <DropdownMenu>
                <DropdownMenuTrigger
                  render={
                    <Button
                      type="button"
                      variant="ghost"
                      className="h-auto w-full justify-between rounded-[10px] px-2 py-2 text-left hover:bg-sidebar-active/70"
                    />
                  }
                >
                  <span className="flex min-w-0 items-center gap-2.5">
                    <Avatar className="size-8 after:border-transparent">
                      <AvatarFallback className="bg-brand-gradient text-[11px] font-bold text-white">
                        {currentUser.initials}
                      </AvatarFallback>
                    </Avatar>
                    <span className="min-w-0">
                      <span className="block truncate text-[13px] font-semibold text-ink">
                        {currentUser.display_name}
                      </span>
                      <span className="block truncate text-[11px] font-normal text-ink-muted">
                        {currentUser.email}
                      </span>
                    </span>
                  </span>
                  <ChevronsUpDown className="size-3.5 shrink-0 text-ink-muted" />
                </DropdownMenuTrigger>

                <DropdownMenuContent
                  side="top"
                  align="start"
                  sideOffset={8}
                  className="w-[232px] border border-hairline bg-popover shadow-lg ring-0"
                >
                  <DropdownMenuGroup>
                    <DropdownMenuLabel className="font-normal">
                      <p className="truncate text-[12px] font-semibold text-ink">
                        {currentUser.display_name}
                      </p>
                      <p className="truncate text-[11px] text-ink-muted">
                        {currentUser.email}
                      </p>
                    </DropdownMenuLabel>
                  </DropdownMenuGroup>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem
                    onClick={() => {
                      setActiveSection("settings");
                      onNavigate?.();
                    }}
                    className="cursor-pointer"
                  >
                    <Settings className="size-4 text-brand-text" />
                    <span>Pengaturan Sistem</span>
                  </DropdownMenuItem>
                  <DropdownMenuItem
                    onClick={() =>
                      setTheme(resolvedTheme === "dark" ? "light" : "dark")
                    }
                    className="cursor-pointer"
                  >
                    {resolvedTheme === "dark" ? (
                      <Sun className="size-4 text-accent-text" />
                    ) : (
                      <Moon className="size-4 text-ink-muted" />
                    )}
                    <span>
                      {resolvedTheme === "dark" ? "Mode Terang" : "Mode Gelap"}
                    </span>
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem
                    variant="destructive"
                    onClick={() => void handleLogout()}
                    className="cursor-pointer"
                  >
                    <LogOut className="size-4" />
                    <span>Keluar</span>
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </div>
          </aside>
        );
      }}
    >
      <main className="min-h-0 flex-1 overflow-y-auto px-4 py-5 sm:px-7">
        <div className="mx-auto w-full max-w-[1140px] pb-8">
          {activeSection === "competitions" && <AdminCompetitionsTab />}
          {activeSection === "broadcast" && <AdminBroadcastTab />}
          {activeSection === "crawler" && <AdminCrawlerTab />}
          {activeSection === "access" && <AdminAccessTab />}
          {activeSection === "settings" && <AdminSettingsTab />}
        </div>
      </main>
    </WorkspaceShell>
  );
}

export default function AdminPage() {
  return (
    <RouteGuard allowedRoles={["admin_cdc"]}>
      <React.Suspense
        fallback={
          <div className="flex min-h-screen items-center justify-center bg-canvas text-[13px] text-ink-muted">
            Memuat panel Admin CDC…
          </div>
        }
      >
        <AdminWorkspaceContent />
      </React.Suspense>
    </RouteGuard>
  );
}
