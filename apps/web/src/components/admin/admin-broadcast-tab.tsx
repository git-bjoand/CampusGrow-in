"use client";

import * as React from "react";
import {
  AlertCircle,
  Check,
  CheckCheck,
  Copy,
  Megaphone,
  RotateCcw,
} from "lucide-react";
import { toast } from "sonner";
import { useAppState } from "@/components/providers/app-providers";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { BroadcastDeliveryMode } from "@/lib/api/types";
import { cn } from "@/lib/utils";

export function AdminBroadcastTab() {
  const {
    broadcasts,
    waGlobalMode,
    setWaGlobalMode,
    markBroadcastSent,
    retryBroadcast,
  } = useAppState();

  const [selectedId, setSelectedId] = React.useState<string>(broadcasts[0]?.id ?? "");
  const [copied, setCopied] = React.useState(false);
  const [confirmMarkSent, setConfirmMarkSent] = React.useState(false);

  const selected =
    broadcasts.find((b) => b.id === selectedId) ?? broadcasts[0] ?? null;

  const handleCopy = async () => {
    if (!selected) return;
    try {
      await navigator.clipboard.writeText(selected.rendered_message);
      setCopied(true);
      toast.success("Pesan pengumuman disalin ke clipboard.");
      setTimeout(() => setCopied(false), 1800);
    } catch {
      toast.error("Tidak dapat menyalin otomatis di browser ini.");
    }
  };

  return (
    <div className="flex flex-col gap-4">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-ink sm:text-[22px]">
            Broadcast Pengumuman WhatsApp
          </h1>
          <p className="mt-1 text-[13px] text-ink-muted">
            Pengumuman lomba satu arah ke grup resmi mahasiswa. Bukan kanal chat dua arah.
          </p>
        </div>

        <Tabs
          value={waGlobalMode}
          onValueChange={(v) => {
            const next = v as BroadcastDeliveryMode;
            setWaGlobalMode(next);
            toast.info(
              next === "manual"
                ? "Mode siaran diatur ke Manual Approval."
                : "Mode siaran diatur ke Bot Auto.",
            );
          }}
        >
          <TabsList className="h-9 rounded-[8px] border border-hairline bg-sidebar-surface p-0.5">
            <TabsTrigger
              value="manual"
              className="px-3.5 text-[12px] data-active:bg-surface data-active:font-semibold data-active:text-ink cursor-pointer"
            >
              Manual
            </TabsTrigger>
            <TabsTrigger
              value="bot"
              className="px-3.5 text-[12px] data-active:bg-surface data-active:font-semibold data-active:text-ink cursor-pointer"
            >
              Bot Auto
            </TabsTrigger>
          </TabsList>
        </Tabs>
      </div>

      {/* 2-Column Split */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[360px_1fr]">
        {/* Left Queue */}
        <Card size="sm">
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="flex size-7 items-center justify-center rounded-[7px] bg-brand-tint text-brand-text">
                  <Megaphone className="size-3.5" />
                </span>
                <CardTitle className="text-[14px]">Antrean Siaran</CardTitle>
              </div>
              <Badge variant="neutral">{broadcasts.length} item</Badge>
            </div>
          </CardHeader>
          <CardContent className="flex flex-col gap-2.5">
            {broadcasts.map((item) => {
              const isSelected = selected?.id === item.id;
              const isFailed = item.status === "failed";
              const isQueued = item.status === "queued";

              return (
                <Card
                  key={item.id}
                  size="sm"
                  onClick={() => setSelectedId(item.id)}
                  className={cn(
                    "card-interactive border-l-[3px] py-3.5 cursor-pointer",
                    isFailed
                      ? isSelected
                        ? "border-danger-text border-l-danger-text bg-danger-tint"
                        : "border-danger-border border-l-danger-text bg-danger-tint/70 hover:border-danger-text"
                      : isSelected
                        ? "border-brand border-l-brand bg-brand-tint/65"
                        : "border-l-brand/40 bg-canvas hover:border-strong-border",
                  )}
                >
                  <CardContent className="flex flex-col gap-1">
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={cn(
                          "font-mono text-[10px] font-bold uppercase tracking-wide",
                          isFailed
                            ? "text-danger-text"
                            : isQueued
                              ? "text-brand-text"
                              : "text-brand-text/80",
                        )}
                      >
                        {item.status.toUpperCase()} • {item.status_meta}
                      </span>
                      {item.status === "sent" && (
                        <CheckCheck className="size-3.5 text-brand-text" />
                      )}
                    </div>
                    <p className="text-[13px] font-semibold text-ink">
                      {item.competition_title}
                    </p>
                    <p className="text-[11px] text-ink-muted">
                      {item.last_error ?? item.target_group_label}
                    </p>
                  </CardContent>
                </Card>
              );
            })}
          </CardContent>
        </Card>

        {/* Right Preview */}
        {selected ? (
          <Card className="justify-between">
            <CardHeader>
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <CardTitle className="text-[16px]">Pratinjau Pesan Pengumuman</CardTitle>
                  <CardDescription className="mt-0.5 text-[12px]">
                    Target: {selected.target_group_label} • Mode:{" "}
                    {waGlobalMode === "manual" ? "Manual Approval" : "Bot Gateway"}
                  </CardDescription>
                </div>
                <Badge
                  variant={
                    selected.status === "failed"
                      ? "danger"
                      : selected.status === "sent"
                        ? "brand"
                        : "accent"
                  }
                  className="font-mono uppercase"
                >
                  {selected.status}
                </Badge>
              </div>
            </CardHeader>

            <CardContent className="flex flex-1 flex-col gap-3.5">
              {/* Realistic WhatsApp Group Preview Frame */}
              <div className="overflow-hidden rounded-[12px] border border-hairline bg-canvas">
                <div className="flex items-center justify-between gap-2 border-b border-hairline bg-sidebar-surface/90 px-4 py-2.5">
                  <div className="flex min-w-0 items-center gap-2.5">
                    <span className="bg-brand-gradient flex size-8 shrink-0 items-center justify-center rounded-full text-white">
                      <Megaphone className="size-3.5" />
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-[12px] font-semibold text-ink">
                        {selected.target_group_label}
                      </p>
                      <p className="text-[10px] text-ink-muted">
                        Kanal Pengumuman Resmi • Hanya Admin yang dapat mengirim
                      </p>
                    </div>
                  </div>
                  <Badge variant="brand" className="hidden shrink-0 text-[10px] sm:inline-flex">
                    Satu Arah
                  </Badge>
                </div>

                <div className="bg-dot-grid p-4 sm:p-5">
                  <div className="max-w-[540px] rounded-[14px] rounded-tl-[4px] border border-brand/20 bg-brand-tint/80 p-4 shadow-2xs">
                    <p className="mb-1.5 text-[11px] font-bold text-brand-text">
                      Admin CDC CampusGrow-in
                    </p>
                    <pre className="whitespace-pre-wrap font-sans text-[13px] leading-[1.6] text-ink">
                      {selected.rendered_message}
                    </pre>
                    <div className="mt-2.5 flex items-center justify-end gap-1.5 text-[10px] text-ink-muted">
                      <span className="font-mono">{selected.status_meta}</span>
                      <CheckCheck
                        className={cn(
                          "size-3.5",
                          selected.status === "sent"
                            ? "text-brand-text"
                            : "text-ink-subtle",
                        )}
                      />
                    </div>
                  </div>
                </div>
              </div>

              {selected.last_error && (
                <Alert variant="destructive">
                  <AlertCircle />
                  <AlertTitle>Pengiriman Gateway Gagal</AlertTitle>
                  <AlertDescription>
                    Error terakhir: {selected.last_error} ({selected.attempt_count}x percobaan)
                  </AlertDescription>
                </Alert>
              )}
            </CardContent>

            <CardFooter className="flex-wrap justify-between gap-3">
              <Button type="button" variant="outline" size="sm" onClick={() => void handleCopy()}>
                {copied ? (
                  <Check className="size-3.5 text-brand-text" />
                ) : (
                  <Copy className="size-3.5" />
                )}
                <span>{copied ? "Tersalin" : "Salin Pesan"}</span>
              </Button>

              {selected.status === "queued" && (
                <Button type="button" size="sm" onClick={() => setConfirmMarkSent(true)}>
                  Tandai Terkirim
                </Button>
              )}

              {selected.status === "failed" && (
                <Button
                  type="button"
                  size="sm"
                  onClick={() => {
                    retryBroadcast(selected.id);
                    toast.success("Siaran dikembalikan ke antrean (queued).");
                  }}
                >
                  <RotateCcw className="size-3.5" />
                  <span>Antrekan Ulang (Retry)</span>
                </Button>
              )}

              {selected.status === "sent" && (
                <Badge variant="brand" className="h-8 px-3 text-[12px]">
                  <CheckCheck className="size-3.5" />
                  <span>Terkirim ({selected.status_meta})</span>
                </Badge>
              )}
            </CardFooter>
          </Card>
        ) : (
          <Card className="items-center justify-center py-24">
            <p className="text-[13px] text-ink-muted">
              Pilih antrean broadcast untuk melihat pratinjau pesan.
            </p>
          </Card>
        )}
      </div>

      {/* Confirmation Dialog for Mark Sent */}
      <Dialog open={confirmMarkSent} onOpenChange={setConfirmMarkSent}>
        <DialogContent className="border-hairline bg-surface sm:max-w-[420px]">
          <DialogHeader>
            <DialogTitle>Tandai Pengumuman Sudah Terkirim?</DialogTitle>
            <DialogDescription>
              Pastikan pesan untuk &ldquo;{selected?.competition_title}&rdquo; sudah dikirim ke{" "}
              <strong>{selected?.target_group_label}</strong>. Status akan berubah menjadi{" "}
              <span className="font-mono">sent</span>.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="mx-0 mb-0 border-t-0 bg-transparent p-0 pt-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setConfirmMarkSent(false)}
            >
              Batal
            </Button>
            <Button
              type="button"
              onClick={() => {
                if (selected) {
                  markBroadcastSent(selected.id);
                  toast.success("Siaran ditandai sudah terkirim ke grup WA.");
                }
                setConfirmMarkSent(false);
              }}
            >
              Ya, Tandai Terkirim
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
