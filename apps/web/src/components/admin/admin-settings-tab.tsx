"use client";

import * as React from "react";
import { Cpu, Globe, Megaphone, RefreshCw } from "lucide-react";
import { toast } from "sonner";
import { useAppState } from "@/components/providers/app-providers";
import { INITIAL_SYSTEM_SETTINGS } from "@/lib/api/mock-data";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { BroadcastDeliveryMode } from "@/lib/api/types";
import { cn } from "@/lib/utils";

/**
 * UI-EXTENSION (desain Figma admin-settings-desktop & admin-settings-mobile):
 * Panel Pengaturan Sistem (LLM, ambang kurasi, broadcast WA, & batas crawler).
 */
export function AdminSettingsTab() {
  const { systemSettings, updateSystemSettings, resetSystemSettings } = useAppState();
  const [draft, setDraft] = React.useState(systemSettings);
  const [testing, setTesting] = React.useState(false);
  const [pingMs, setPingMs] = React.useState(240);

  const handleTestConnection = () => {
    setTesting(true);
    setTimeout(() => {
      const nextPing = 180 + Math.floor(Math.random() * 90);
      setPingMs(nextPing);
      setTesting(false);
      toast.success(`Endpoint LLM merespons normal (${nextPing}ms).`);
    }, 450);
  };

  const handleSave = () => {
    updateSystemSettings(draft);
    toast.success("Pengaturan sistem disimpan (mode demo in-memory).");
  };

  const handleReset = () => {
    resetSystemSettings();
    setDraft(INITIAL_SYSTEM_SETTINGS);
    toast.info("Pengaturan dikembalikan ke bawaan .env.");
  };

  return (
    <div className="flex flex-col gap-5">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-ink sm:text-[22px]">
              Pengaturan Sistem
            </h1>
            <Badge variant="neutral">UI Extension</Badge>
          </div>
          <p className="mt-1 text-[13px] text-ink-muted">
            Konfigurasi endpoint LLM, ambang batas kurasi, broadcast WA, dan batas crawler
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button type="button" variant="outline" size="sm" onClick={handleReset}>
            Reset ke .env
          </Button>
          <Button type="button" size="sm" onClick={handleSave}>
            Simpan Pengaturan
          </Button>
        </div>
      </div>

      {/* 2-Col Grid */}
      <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-2">
        {/* Left: LLM Config */}
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2.5">
              <span className="flex size-8 items-center justify-center rounded-[8px] bg-brand-tint text-brand-text">
                <Cpu className="size-4" />
              </span>
              <CardTitle className="text-[16px]">Konfigurasi Model AI &amp; LLM</CardTitle>
            </div>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <div className="flex flex-col gap-1.5">
              <Label
                htmlFor="set-endpoint"
                className="text-[12px] font-semibold text-ink-muted"
              >
                Provider Endpoint
              </Label>
              <Input
                id="set-endpoint"
                value={draft.llm_base_url}
                onChange={(e) => setDraft({ ...draft, llm_base_url: e.target.value })}
                className="h-10 rounded-[8px] border-hairline bg-canvas font-mono text-[12px]"
              />
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="set-model" className="text-[12px] font-semibold text-ink-muted">
                Model Name
              </Label>
              <Input
                id="set-model"
                value={draft.llm_model}
                onChange={(e) => setDraft({ ...draft, llm_model: e.target.value })}
                className="h-10 rounded-[8px] border-hairline bg-canvas font-mono text-[12px]"
              />
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="set-key" className="text-[12px] font-semibold text-ink-muted">
                API Key
              </Label>
              <Input
                id="set-key"
                value={draft.llm_api_key_masked}
                onChange={(e) => setDraft({ ...draft, llm_api_key_masked: e.target.value })}
                className="h-10 rounded-[8px] border-hairline bg-canvas font-mono text-[12px]"
              />
            </div>

            <div className="flex flex-col gap-1.5">
              <Label
                htmlFor="set-timeout"
                className="text-[12px] font-semibold text-ink-muted"
              >
                Request Timeout
              </Label>
              <Input
                id="set-timeout"
                value={`${draft.llm_timeout_seconds} detik`}
                onChange={(e) => {
                  const parsed = Number.parseInt(e.target.value, 10);
                  if (!Number.isNaN(parsed)) {
                    setDraft({ ...draft, llm_timeout_seconds: parsed });
                  }
                }}
                className="h-10 rounded-[8px] border-hairline bg-canvas font-mono text-[12px]"
              />
            </div>

            <Separator />

            <div className="flex flex-wrap items-center justify-between gap-3">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handleTestConnection}
                disabled={testing}
              >
                <RefreshCw className={cn("size-3.5", testing && "animate-spin")} />
                <span>{testing ? "Menguji..." : "Tes Koneksi"}</span>
              </Button>

              <Badge variant="brand" className="h-7 gap-2 px-3 font-mono">
                <span className="relative flex size-2">
                  <span className="absolute inline-flex size-full animate-ping rounded-full bg-brand opacity-75" />
                  <span className="relative inline-flex size-2 rounded-full bg-brand" />
                </span>
                <span>Terhubung • {pingMs}ms</span>
              </Badge>
            </div>
          </CardContent>
        </Card>

        {/* Right Column: Kurasi/WA + Batas Worker */}
        <div className="flex flex-col gap-5">
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2.5">
                <span className="flex size-8 items-center justify-center rounded-[8px] bg-accent-tint text-accent-text">
                  <Megaphone className="size-4" />
                </span>
                <CardTitle className="text-[16px]">Kurasi Lomba &amp; Broadcast WA</CardTitle>
              </div>
            </CardHeader>
            <CardContent className="flex flex-col gap-4">
              <div className="flex flex-col gap-1.5">
                <Label
                  htmlFor="set-threshold"
                  className="text-[12px] font-semibold text-ink-muted"
                >
                  Ambang Auto-Publish Confidence
                </Label>
                <Input
                  id="set-threshold"
                  type="number"
                  step="0.01"
                  min="0.5"
                  max="1"
                  value={draft.auto_publish_threshold}
                  onChange={(e) =>
                    setDraft({
                      ...draft,
                      auto_publish_threshold: Number(e.target.value) || 0.85,
                    })
                  }
                  className="h-10 rounded-[8px] border-hairline bg-canvas font-mono text-[12px]"
                />
              </div>

              <div className="flex items-center justify-between gap-3">
                <span className="text-[13px] font-medium text-ink">
                  Wajib Approval Admin sebelum WA
                </span>
                <Switch
                  checked={draft.wa_require_approval}
                  onCheckedChange={(checked) =>
                    setDraft({ ...draft, wa_require_approval: checked })
                  }
                />
              </div>

              <div className="flex items-center justify-between gap-3">
                <span className="text-[13px] font-medium text-ink">Mode Broadcast WA</span>
                <Tabs
                  value={draft.wa_delivery_mode}
                  onValueChange={(v) =>
                    setDraft({ ...draft, wa_delivery_mode: v as BroadcastDeliveryMode })
                  }
                >
                  <TabsList className="h-8 border border-hairline bg-sidebar-surface p-0.5">
                    <TabsTrigger
                      value="manual"
                      className="px-3 text-[12px] data-active:bg-surface data-active:font-semibold data-active:text-ink cursor-pointer"
                    >
                      Manual
                    </TabsTrigger>
                    <TabsTrigger
                      value="bot"
                      className="px-3 text-[12px] data-active:bg-surface data-active:font-semibold data-active:text-ink cursor-pointer"
                    >
                      Bot
                    </TabsTrigger>
                  </TabsList>
                </Tabs>
              </div>

              <div className="flex flex-col gap-1.5">
                <Label
                  htmlFor="set-wagroup"
                  className="text-[12px] font-semibold text-ink-muted"
                >
                  Target Group ID WA
                </Label>
                <Input
                  id="set-wagroup"
                  value={draft.wa_group_id}
                  onChange={(e) => setDraft({ ...draft, wa_group_id: e.target.value })}
                  className="h-10 rounded-[8px] border-hairline bg-canvas font-mono text-[12px]"
                />
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-center gap-2.5">
                <span className="flex size-8 items-center justify-center rounded-[8px] bg-brand-tint text-brand-text">
                  <Globe className="size-4" />
                </span>
                <CardTitle className="text-[16px]">Batas Worker Crawler</CardTitle>
              </div>
            </CardHeader>
            <CardContent className="flex flex-col gap-4">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="flex flex-col gap-1.5">
                  <Label
                    htmlFor="set-maxurl"
                    className="text-[12px] font-semibold text-ink-muted"
                  >
                    Maks URL / Sumber
                  </Label>
                  <Input
                    id="set-maxurl"
                    value={`${draft.crawler_max_urls_per_source} URL`}
                    onChange={(e) => {
                      const parsed = Number.parseInt(e.target.value, 10);
                      if (!Number.isNaN(parsed)) {
                        setDraft({ ...draft, crawler_max_urls_per_source: parsed });
                      }
                    }}
                    className="h-10 rounded-[8px] border-hairline bg-canvas font-mono text-[12px]"
                  />
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label
                    htmlFor="set-sched"
                    className="text-[12px] font-semibold text-ink-muted"
                  >
                    Jadwal Default
                  </Label>
                  <Input
                    id="set-sched"
                    value={draft.crawler_default_schedule}
                    onChange={(e) =>
                      setDraft({ ...draft, crawler_default_schedule: e.target.value })
                    }
                    className="h-10 rounded-[8px] border-hairline bg-canvas font-mono text-[12px]"
                  />
                </div>
              </div>

              <div className="flex items-center justify-between gap-3">
                <span className="text-[13px] font-medium text-ink">
                  Crawler Otomatis Harian Aktif
                </span>
                <Switch
                  checked={draft.crawler_daily_enabled}
                  onCheckedChange={(checked) =>
                    setDraft({ ...draft, crawler_daily_enabled: checked })
                  }
                />
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
