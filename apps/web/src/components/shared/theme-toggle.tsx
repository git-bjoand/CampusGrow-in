"use client";

import * as React from "react";
import { Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { Button } from "@/components/ui/button";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

const emptySubscribe = () => () => {};

interface ThemeToggleProps {
  compact?: boolean;
  className?: string;
}

/**
 * Tombol tema konsisten di seluruh route (selalu label "Gelap" / "Terang",
 * tinggi 32px seragam dengan tombol topbar, dan compact circular di mobile).
 */
export function ThemeToggle({ compact = false, className }: ThemeToggleProps) {
  const { resolvedTheme, setTheme } = useTheme();
  const mounted = React.useSyncExternalStore(
    emptySubscribe,
    () => true,
    () => false,
  );

  const isDark = mounted && resolvedTheme === "dark";
  const label = isDark ? "Terang" : "Gelap";
  const tooltipText = isDark ? "Beralih ke mode terang" : "Beralih ke mode gelap";

  return (
    <Tooltip>
      <TooltipTrigger
        render={
          <Button
            type="button"
            variant="outline"
            size={compact ? "icon-sm" : "sm"}
            onClick={() => setTheme(isDark ? "light" : "dark")}
            aria-label={tooltipText}
            className={cn(
              "rounded-full border-hairline bg-surface text-ink hover:bg-sidebar-surface",
              !compact && "px-3.5",
              className,
            )}
          />
        }
      >
        {isDark ? (
          <Sun className="size-3.5 shrink-0" />
        ) : (
          <Moon className="size-3.5 shrink-0" />
        )}
        {!compact && <span className="whitespace-nowrap">{label}</span>}
      </TooltipTrigger>
      <TooltipContent side="bottom">{tooltipText}</TooltipContent>
    </Tooltip>
  );
}
