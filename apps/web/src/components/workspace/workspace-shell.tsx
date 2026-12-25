"use client";

import * as React from "react";
import { PanelLeft } from "lucide-react";
import { ThemeToggle } from "@/components/shared/theme-toggle";
import { DemoRoleSwitcher } from "@/components/shared/demo-role-switcher";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { cn } from "@/lib/utils";

interface SidebarRenderContext {
  collapsed: boolean;
  onToggleCollapse: () => void;
  onNavigate?: () => void;
}

interface WorkspaceShellProps {
  sidebar: (ctx: SidebarRenderContext) => React.ReactNode;
  sidebarTitle: string;
  headerTitle: React.ReactNode;
  headerActions?: React.ReactNode;
  mobileHeaderExtra?: React.ReactNode;
  rightPanel?: React.ReactNode;
  children: React.ReactNode;
  contentClassName?: string;
}

/**
 * Shell workspace terpadu untuk /chat, /profile, dan /admin.
 * Menjamin tinggi topbar (52px), lebar sidebar (260px / 64px collapsed),
 * tombol DemoRoleSwitcher, dan posisi ThemeToggle 100% identik di semua route.
 */
export function WorkspaceShell({
  sidebar,
  sidebarTitle,
  headerTitle,
  headerActions,
  mobileHeaderExtra,
  rightPanel,
  children,
  contentClassName,
}: WorkspaceShellProps) {
  const [collapsed, setCollapsed] = React.useState(false);
  const [mobileOpen, setMobileOpen] = React.useState(false);

  return (
    <div className="flex h-screen w-full overflow-hidden bg-canvas text-ink">
      {/* Unified Desktop Sidebar */}
      <div
        className={cn(
          "hidden h-full shrink-0 border-r border-hairline bg-sidebar-surface transition-[width] duration-150 md:flex",
          collapsed ? "w-[64px]" : "w-[260px]",
        )}
      >
        {sidebar({
          collapsed,
          onToggleCollapse: () => setCollapsed((c) => !c),
        })}
      </div>

      {/* Unified Mobile Sidebar Sheet */}
      <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
        <SheetContent
          side="left"
          showCloseButton={false}
          className="w-[292px] max-w-[85vw] border-r border-hairline bg-sidebar-surface p-0"
        >
          <SheetTitle className="sr-only">{sidebarTitle}</SheetTitle>
          {sidebar({
            collapsed: false,
            onToggleCollapse: () => setMobileOpen(false),
            onNavigate: () => setMobileOpen(false),
          })}
        </SheetContent>
      </Sheet>

      {/* Center Column */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        {/* Unified 52px Topbar (Desktop & Mobile) */}
        <header className="flex h-[52px] shrink-0 items-center justify-between gap-3 border-b border-hairline bg-canvas px-4 md:px-6">
          <div className="flex min-w-0 items-center gap-2.5">
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              onClick={() => setMobileOpen(true)}
              aria-label="Buka menu navigasi"
              className="md:hidden"
            >
              <PanelLeft className="size-4" />
            </Button>
            <div className="min-w-0 truncate text-[14px] font-semibold text-ink">
              {headerTitle}
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {headerActions}
            {mobileHeaderExtra && (
              <div className="flex items-center md:hidden">{mobileHeaderExtra}</div>
            )}
            <DemoRoleSwitcher />
            <ThemeToggle className="hidden md:inline-flex" />
            <ThemeToggle compact className="md:hidden" />
          </div>
        </header>

        {/* Main Slot */}
        <div className={cn("flex min-h-0 flex-1 flex-col overflow-hidden", contentClassName)}>
          {children}
        </div>
      </div>

      {/* Optional Desktop Right Panel (Detail Drawer on /chat) */}
      {rightPanel}
    </div>
  );
}
