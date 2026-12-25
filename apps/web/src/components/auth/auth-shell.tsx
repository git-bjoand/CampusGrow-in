"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { BrandLogo } from "@/components/shared/brand-logo";
import { ThemeToggle } from "@/components/shared/theme-toggle";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";

interface AuthShellProps {
  activeTab: "login" | "register";
  title: string;
  description: string;
  extensionBadge?: string;
  children: React.ReactNode;
}

/**
 * Shell otentikasi tunggal (/login & /register) dengan ambient glow lembut,
 * aksen top-bar emerald-terracotta, dan struktur kartu 460px yang identik.
 */
export function AuthShell({
  activeTab,
  title,
  description,
  extensionBadge,
  children,
}: AuthShellProps) {
  const router = useRouter();

  const handleTabChange = (value: string) => {
    if (value === "login" && activeTab !== "login") {
      router.push("/login");
    } else if (value === "register" && activeTab !== "register") {
      router.push("/register");
    }
  };

  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center overflow-hidden bg-canvas bg-hero-mesh px-5 py-10">
      <div className="pointer-events-none absolute inset-0 bg-dot-grid opacity-30 [mask-image:radial-gradient(ellipse_60%_50%_at_50%_40%,#000_25%,transparent_100%)]" />

      {/* Consistent Theme Toggle top-right on desktop & mobile */}
      <div className="fixed top-5 right-5 z-20">
        <ThemeToggle className="hidden sm:inline-flex" />
        <ThemeToggle compact className="sm:hidden" />
      </div>

      <Card className="relative z-10 w-full max-w-[460px] gap-5 pt-0 pb-6 shadow-[0_20px_50px_-24px_rgba(22,27,25,0.18)] dark:shadow-[0_20px_50px_-24px_rgba(0,0,0,0.65)] sm:pb-7 [--card-spacing:--spacing(6)]">
        {/* Crisp Brand Accent Top Ribbon */}
        <div className="h-1.5 w-full bg-gradient-to-r from-[#135d4b] via-[#1f8a6e] to-[#c46a3b]" />

        <CardHeader className="gap-4">
          <div className="flex items-center justify-between gap-2">
            <BrandLogo href="/" />
            {extensionBadge && <Badge variant="neutral">{extensionBadge}</Badge>}
          </div>

          <Tabs value={activeTab} onValueChange={handleTabChange} className="w-full">
            <TabsList className="grid h-10 w-full grid-cols-2 rounded-[8px] border border-hairline bg-sidebar-surface p-1">
              <TabsTrigger
                value="login"
                className="rounded-[6px] text-[13px] font-medium data-active:bg-surface data-active:font-semibold data-active:text-ink data-active:shadow-2xs cursor-pointer"
              >
                Masuk
              </TabsTrigger>
              <TabsTrigger
                value="register"
                className="rounded-[6px] text-[13px] font-medium data-active:bg-surface data-active:font-semibold data-active:text-ink data-active:shadow-2xs cursor-pointer"
              >
                Aktivasi &amp; Daftar
              </TabsTrigger>
            </TabsList>
          </Tabs>

          <div className="pt-0.5">
            <CardTitle className="text-[20px] font-semibold tracking-[-0.02em]">
              {title}
            </CardTitle>
            <CardDescription className="mt-1">{description}</CardDescription>
          </div>
        </CardHeader>

        <CardContent>{children}</CardContent>
      </Card>
    </div>
  );
}
