"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  ChevronsUpDown,
  LogIn,
  LogOut,
  MessageSquare,
  Moon,
  PanelLeft,
  Plus,
  Search,
  Sun,
  User,
} from "lucide-react";
import { useTheme } from "next-themes";
import { toast } from "sonner";
import { BrandLogo } from "@/components/shared/brand-logo";
import { useAppState } from "@/components/providers/app-providers";
import { Button, buttonVariants } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Kbd } from "@/components/ui/kbd";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Separator } from "@/components/ui/separator";
import { ScrollArea } from "@/components/ui/scroll-area";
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

interface AppSidebarProps {
  collapsed?: boolean;
  onToggleCollapse?: () => void;
  onNavigate?: () => void;
  className?: string;
}

export function AppSidebar({
  collapsed = false,
  onToggleCollapse,
  onNavigate,
  className,
}: AppSidebarProps) {
  const pathname = usePathname();
  const router = useRouter();
  const { resolvedTheme, setTheme } = useTheme();
  const {
    currentUser,
    studentProfile,
    lecturerProfile,
    stakeholderProfile,
    threads,
    activeThreadId,
    setActiveThreadId,
    createNewThread,
    logout,
  } = useAppState();

  const [searchQuery, setSearchQuery] = React.useState("");
  const searchInputRef = React.useRef<HTMLInputElement>(null);

  const ownerRole = currentUser.role === "admin_cdc" ? "student" : currentUser.role;
  const roleThreads = React.useMemo(
    () =>
      threads.filter((t) => {
        if (t.owner_role !== ownerRole) return false;
        if (!searchQuery.trim()) return true;
        return t.title.toLowerCase().includes(searchQuery.trim().toLowerCase());
      }),
    [ownerRole, searchQuery, threads],
  );

  const todayThreads = roleThreads.filter((t) => t.bucket === "Hari Ini");
  const last7DaysThreads = roleThreads.filter((t) => t.bucket === "7 Hari Terakhir");

  const handleNewChat = React.useCallback(() => {
    createNewThread();
    if (pathname !== "/chat") {
      router.push("/chat");
    }
    onNavigate?.();
  }, [createNewThread, onNavigate, pathname, router]);

  React.useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        handleNewChat();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [handleNewChat]);

  const handleSelectThread = (threadId: string) => {
    setActiveThreadId(threadId);
    if (pathname !== "/chat") {
      router.push("/chat");
    }
    onNavigate?.();
  };

  const handleLogout = async () => {
    await logout();
    toast.success("Sesi diakhiri.");
    router.push("/login");
  };

  if (collapsed) {
    return (
      <aside
        className={cn(
          "flex h-full w-full flex-col items-center justify-between bg-sidebar-surface py-3",
          className,
        )}
      >
        <div className="flex flex-col items-center gap-2.5">
          {onToggleCollapse && (
            <Tooltip>
              <TooltipTrigger
                render={
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon-sm"
                    onClick={onToggleCollapse}
                    aria-label="Buka sidebar"
                  />
                }
              >
                <PanelLeft className="size-4" />
              </TooltipTrigger>
              <TooltipContent side="right">Buka sidebar</TooltipContent>
            </Tooltip>
          )}

          <Tooltip>
            <TooltipTrigger
              render={
                <Button
                  type="button"
                  variant="outline"
                  size="icon-sm"
                  onClick={handleNewChat}
                  aria-label="Obrolan Baru"
                  className="border-hairline bg-surface shadow-2xs"
                />
              }
            >
              <Plus className="size-4" />
            </TooltipTrigger>
            <TooltipContent side="right">Obrolan Baru (Ctrl K)</TooltipContent>
          </Tooltip>

          {currentUser.role !== "guest" ? (
            <Tooltip>
              <TooltipTrigger
                render={
                  <Link
                    href="/profile"
                    aria-label="Profil Saya"
                    className={buttonVariants({
                      variant: pathname === "/profile" ? "secondary" : "ghost",
                      size: "icon-sm",
                    })}
                  />
                }
              >
                <User className="size-4" />
              </TooltipTrigger>
              <TooltipContent side="right">Profil Saya</TooltipContent>
            </Tooltip>
          ) : (
            <Tooltip>
              <TooltipTrigger
                render={
                  <Link
                    href="/login"
                    aria-label="Masuk Akun"
                    className={buttonVariants({
                      variant: "ghost",
                      size: "icon-sm",
                    })}
                  />
                }
              >
                <LogIn className="size-4" />
              </TooltipTrigger>
              <TooltipContent side="right">Masuk Akun</TooltipContent>
            </Tooltip>
          )}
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

  const isProfileActive = pathname === "/profile";
  const isGuest = currentUser.role === "guest";
  const showStudentVisibilityPill = currentUser.role === "student";
  const showLecturerStatusPill = currentUser.role === "lecturer";
  const showStakeholderTypePill = currentUser.role === "stakeholder";

  return (
    <aside
      className={cn(
        "flex h-full w-full flex-col justify-between bg-sidebar-surface p-3.5",
        className,
      )}
    >
      <div className="flex min-h-0 flex-1 flex-col gap-3">
        {/* Brand Row */}
        <div className="flex items-center justify-between px-0.5">
          <BrandLogo href="/" />
          {onToggleCollapse && (
            <Tooltip>
              <TooltipTrigger
                render={
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon-xs"
                    onClick={onToggleCollapse}
                    aria-label="Tutup sidebar"
                  />
                }
              >
                <PanelLeft className="size-4" />
              </TooltipTrigger>
              <TooltipContent side="right">Tutup sidebar</TooltipContent>
            </Tooltip>
          )}
        </div>

        {/* New Chat Button with shadcn Kbd */}
        <Button
          type="button"
          variant="outline"
          onClick={handleNewChat}
          className={cn(
            "h-[38px] w-full justify-between rounded-[10px] bg-surface px-3 font-semibold text-ink shadow-2xs hover:border-brand/40 hover:bg-surface",
            pathname === "/chat" && activeThreadId === null
              ? "border-brand ring-2 ring-brand/15"
              : "border-hairline",
          )}
        >
          <span className="inline-flex items-center gap-2">
            <Plus className="size-4 text-brand-text" />
            <span>Obrolan Baru</span>
          </span>
          <Kbd className="border border-hairline bg-sidebar-surface px-1.5 font-mono text-[10px] text-ink-muted">
            Ctrl K
          </Kbd>
        </Button>

        {/* Shortcuts */}
        <div className="flex flex-col gap-1">
          {!isGuest ? (
            <Button
              render={<Link href="/profile" onClick={() => onNavigate?.()} />}
              variant={isProfileActive ? "secondary" : "ghost"}
              size="sm"
              className={cn(
                "h-[36px] w-full justify-between px-3 text-[13px]",
                isProfileActive
                  ? "border-hairline bg-surface font-semibold text-ink shadow-2xs"
                  : "font-normal text-ink",
              )}
            >
              <span className="inline-flex items-center gap-2">
                <User className="size-4 shrink-0 text-brand-text" />
                <span>Profil Saya</span>
              </span>
              {showStudentVisibilityPill && (
                <Badge
                  variant={studentProfile.open_to_discovery ? "brand" : "neutral"}
                  className="h-5 px-2 text-[10px]"
                >
                  {studentProfile.open_to_discovery ? "Public" : "Private"}
                </Badge>
              )}
              {showLecturerStatusPill && (
                <Badge
                  variant={lecturerProfile.open_to_supervision ? "brand" : "neutral"}
                  className="h-5 px-2 text-[10px]"
                >
                  {lecturerProfile.open_to_supervision ? "Aktif" : "Off"}
                </Badge>
              )}
              {showStakeholderTypePill && (
                <Badge variant="brand" className="h-5 px-2 text-[10px]">
                  {stakeholderProfile.account_type === "company"
                    ? "Perusahaan"
                    : "Individu"}
                </Badge>
              )}
            </Button>
          ) : (
            <Button
              render={<Link href="/login" onClick={() => onNavigate?.()} />}
              variant="outline"
              size="sm"
              className="h-[36px] w-full justify-start gap-2 border-brand/25 bg-brand-tint/70 px-3 text-[13px] font-semibold text-brand-text hover:bg-brand-tint"
            >
              <LogIn className="size-4 shrink-0" />
              <span>Masuk Akun</span>
            </Button>
          )}

          {/* Inline Search Input */}
          <div className="relative">
            <Search
              onClick={() => searchInputRef.current?.focus()}
              className="pointer-events-none absolute top-1/2 left-3 size-3.5 -translate-y-1/2 text-ink-muted"
            />
            <Input
              ref={searchInputRef}
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Cari obrolan…"
              aria-label="Cari obrolan"
              className="h-[34px] rounded-[8px] border-transparent bg-transparent pl-8.5 text-[13px] shadow-none hover:bg-sidebar-active/40 focus-visible:border-hairline focus-visible:bg-surface"
            />
          </div>
        </div>

        <Separator />

        {/* Thread History Groups */}
        <ScrollArea className="min-h-0 flex-1 pr-1">
          <div className="flex flex-col gap-4">
            {todayThreads.length > 0 && (
              <div className="flex flex-col gap-1">
                <p className="px-2 text-[10px] font-bold uppercase tracking-wider text-ink-subtle">
                  Hari Ini
                </p>
                {todayThreads.map((thread) => {
                  const isActive = pathname === "/chat" && activeThreadId === thread.id;
                  return (
                    <Button
                      key={thread.id}
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => handleSelectThread(thread.id)}
                      className={cn(
                        "h-[34px] w-full justify-start gap-2 px-2.5 text-left text-[13px]",
                        isActive
                          ? "border border-hairline bg-surface font-semibold text-ink shadow-2xs"
                          : "font-normal text-ink-muted hover:text-ink",
                      )}
                    >
                      <MessageSquare
                        className={cn(
                          "size-3.5 shrink-0",
                          isActive ? "text-brand-text" : "opacity-50",
                        )}
                      />
                      <span className="truncate">{thread.title}</span>
                    </Button>
                  );
                })}
              </div>
            )}

            {last7DaysThreads.length > 0 && (
              <div className="flex flex-col gap-1">
                <p className="px-2 text-[10px] font-bold uppercase tracking-wider text-ink-subtle">
                  7 Hari Terakhir
                </p>
                {last7DaysThreads.map((thread) => {
                  const isActive = pathname === "/chat" && activeThreadId === thread.id;
                  return (
                    <Button
                      key={thread.id}
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => handleSelectThread(thread.id)}
                      className={cn(
                        "h-[32px] w-full justify-start gap-2 px-2.5 text-left text-[13px]",
                        isActive
                          ? "border border-hairline bg-surface font-semibold text-ink shadow-2xs"
                          : "font-normal text-ink-muted hover:text-ink",
                      )}
                    >
                      <MessageSquare
                        className={cn(
                          "size-3.5 shrink-0",
                          isActive ? "text-brand-text" : "opacity-50",
                        )}
                      />
                      <span className="truncate">{thread.title}</span>
                    </Button>
                  );
                })}
              </div>
            )}

            {roleThreads.length === 0 && (
              <p className="px-2 text-[12px] text-ink-muted">
                {isGuest
                  ? "Mulai obrolan baru di panel utama."
                  : "Tidak ada obrolan yang cocok."}
              </p>
            )}
          </div>
        </ScrollArea>
      </div>

      {/* Rich User Footer with shadcn DropdownMenu */}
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
                {currentUser.subtitle && (
                  <span className="block truncate text-[11px] font-normal text-ink-muted">
                    {currentUser.subtitle}
                  </span>
                )}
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
                <p className="truncate text-[11px] text-ink-muted">{currentUser.email}</p>
              </DropdownMenuLabel>
            </DropdownMenuGroup>
            <DropdownMenuSeparator />
            {!isGuest ? (
              <DropdownMenuItem
                onClick={() => {
                  router.push("/profile");
                  onNavigate?.();
                }}
                className="cursor-pointer"
              >
                <User className="size-4 text-brand-text" />
                <span>Profil Saya</span>
              </DropdownMenuItem>
            ) : (
              <DropdownMenuItem
                onClick={() => {
                  router.push("/login");
                  onNavigate?.();
                }}
                className="cursor-pointer"
              >
                <LogIn className="size-4 text-brand-text" />
                <span>Masuk Akun Kampus / Mitra</span>
              </DropdownMenuItem>
            )}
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
              <span>{resolvedTheme === "dark" ? "Mode Terang" : "Mode Gelap"}</span>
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
}
