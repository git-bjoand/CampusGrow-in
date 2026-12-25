"use client";

import * as React from "react";
import { AlertTriangle, Briefcase, Building2 } from "lucide-react";
import { toast } from "sonner";
import { useAppState } from "@/components/providers/app-providers";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { cn } from "@/lib/utils";

export function AdminAccessTab() {
  const {
    stakeholders,
    setStakeholderActive,
    rejectStakeholder,
    jobs,
    archiveJob,
    restoreJob,
  } = useAppState();

  const [pendingConfirm, setPendingConfirm] = React.useState<{
    kind:
      | "approve_stakeholder"
      | "deactivate_stakeholder"
      | "reject_stakeholder"
      | "archive_job";
    id: string;
    label: string;
  } | null>(null);

  const pendingCount = stakeholders.filter((s) => !s.is_active).length;
  const activeJobsCount = jobs.filter((j) => j.status === "published").length;

  const executeConfirm = () => {
    if (!pendingConfirm) return;
    if (pendingConfirm.kind === "approve_stakeholder") {
      setStakeholderActive(pendingConfirm.id, true);
      toast.success(`Akun stakeholder "${pendingConfirm.label}" disetujui & aktif.`);
    } else if (pendingConfirm.kind === "deactivate_stakeholder") {
      setStakeholderActive(pendingConfirm.id, false);
      toast.info(`Akun stakeholder "${pendingConfirm.label}" dinonaktifkan.`);
    } else if (pendingConfirm.kind === "reject_stakeholder") {
      rejectStakeholder(pendingConfirm.id);
      toast.info(`Pengajuan "${pendingConfirm.label}" ditolak.`);
    } else if (pendingConfirm.kind === "archive_job") {
      archiveJob(pendingConfirm.id);
      toast.success(`Lowongan "${pendingConfirm.label}" diarsipkan dari pencarian /chat.`);
    }
    setPendingConfirm(null);
  };

  return (
    <div className="flex flex-col gap-5">
      <div>
        <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-ink sm:text-[22px]">
          Akses Mitra &amp; Moderasi Loker
        </h1>
        <p className="mt-1 text-[13px] text-ink-muted">
          Setujui akun stakeholder sebelum aktif di /chat dan arsipkan lowongan yang tidak
          relevan.
        </p>
      </div>

      {/* Stakeholder Verification Queue */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="flex size-7 items-center justify-center rounded-[7px] bg-brand-tint text-brand-text">
                <Building2 className="size-3.5" />
              </span>
              <CardTitle className="text-[14px]">
                Antrean Verifikasi Akun Stakeholder
              </CardTitle>
            </div>
            <Badge variant={pendingCount > 0 ? "accent" : "brand"}>
              {pendingCount} Pending
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="flex flex-col gap-2.5">
          {stakeholders.map((acc) => (
            <Card
              key={acc.id}
              size="sm"
              className={cn(
                "card-interactive border-l-[3px] bg-canvas py-3.5",
                acc.is_active ? "border-l-brand/60" : "border-l-accent-text",
              )}
            >
              <CardContent className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                <div className="flex min-w-0 items-start gap-3">
                  <span
                    className={cn(
                      "mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-[8px]",
                      acc.is_active
                        ? "bg-brand-tint text-brand-text"
                        : "bg-accent-tint text-accent-text",
                    )}
                  >
                    <Building2 className="size-4" />
                  </span>
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-[13px] font-semibold text-ink">
                        {acc.organization_name}
                      </p>
                      <Badge variant={acc.is_active ? "brand" : "accent"}>
                        {acc.status_label}
                      </Badge>
                    </div>
                    <p className="mt-1 font-mono text-[11px] text-ink-muted">
                      {acc.email} • {acc.meta_label}
                    </p>
                  </div>
                </div>

                <div className="flex shrink-0 items-center gap-2">
                  {!acc.is_active ? (
                    <>
                      <Button
                        type="button"
                        variant="destructive"
                        size="sm"
                        onClick={() =>
                          setPendingConfirm({
                            kind: "reject_stakeholder",
                            id: acc.id,
                            label: acc.organization_name,
                          })
                        }
                      >
                        Tolak
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        onClick={() =>
                          setPendingConfirm({
                            kind: "approve_stakeholder",
                            id: acc.id,
                            label: acc.organization_name,
                          })
                        }
                      >
                        Setujui &amp; Aktifkan
                      </Button>
                    </>
                  ) : (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() =>
                        setPendingConfirm({
                          kind: "deactivate_stakeholder",
                          id: acc.id,
                          label: acc.organization_name,
                        })
                      }
                    >
                      Nonaktifkan
                    </Button>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
        </CardContent>
      </Card>

      {/* Job Moderation List */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="flex size-7 items-center justify-center rounded-[7px] bg-accent-tint text-accent-text">
                <Briefcase className="size-3.5" />
              </span>
              <CardTitle className="text-[14px]">Pengecualian &amp; Moderasi Loker</CardTitle>
            </div>
            <Badge variant="brand">{activeJobsCount} Aktif</Badge>
          </div>
        </CardHeader>
        <CardContent className="flex flex-col gap-2.5">
          {jobs.map((job) => {
            const isFlagged = Boolean(job.flagged_reason) && job.status === "published";
            const isArchived = job.status === "archived";

            return (
              <Card
                key={job.id}
                size="sm"
                className={cn(
                  "card-interactive border-l-[3px] py-3.5",
                  isFlagged
                    ? "border-danger-text border-l-danger-text bg-danger-tint/70"
                    : isArchived
                      ? "border-l-strong-border bg-canvas opacity-80"
                      : "border-l-brand/50 bg-canvas",
                )}
              >
                <CardContent className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                  <div className="flex min-w-0 items-start gap-3">
                    <span
                      className={cn(
                        "mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-[8px]",
                        isFlagged
                          ? "bg-danger-tint text-danger-text"
                          : "bg-brand-tint text-brand-text",
                      )}
                    >
                      {isFlagged ? (
                        <AlertTriangle className="size-4" />
                      ) : (
                        <Briefcase className="size-4" />
                      )}
                    </span>
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-[13px] font-semibold text-ink">
                          {job.title} — {job.company}
                        </p>
                        {isFlagged && (
                          <Badge variant="danger" className="text-[10px]">
                            Perlu Moderasi
                          </Badge>
                        )}
                      </div>
                      <p
                        className={cn(
                          "mt-0.5 font-mono text-[11px]",
                          isFlagged ? "text-danger-text" : "text-ink-muted",
                        )}
                      >
                        {isFlagged
                          ? `${job.platform_origin} • ${job.flagged_reason}`
                          : `${job.platform_origin} • ${job.work_mode} • Berlaku s/d ${job.valid_until_label} • ${job.status}`}
                      </p>
                    </div>
                  </div>

                  {!isArchived ? (
                    <Button
                      type="button"
                      variant={isFlagged ? "destructive" : "outline"}
                      size="sm"
                      onClick={() =>
                        setPendingConfirm({
                          kind: "archive_job",
                          id: job.id,
                          label: job.title,
                        })
                      }
                    >
                      Arsipkan
                    </Button>
                  ) : (
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      onClick={() => {
                        restoreJob(job.id);
                        toast.success(`Lowongan "${job.title}" dipulihkan.`);
                      }}
                    >
                      Pulihkan
                    </Button>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </CardContent>
      </Card>

      {/* Confirmation Dialog */}
      <Dialog
        open={pendingConfirm !== null}
        onOpenChange={(open) => {
          if (!open) setPendingConfirm(null);
        }}
      >
        <DialogContent className="border-hairline bg-surface sm:max-w-[420px]">
          <DialogHeader>
            <DialogTitle>Konfirmasi Tindakan Admin</DialogTitle>
            <DialogDescription>
              {pendingConfirm?.kind === "approve_stakeholder" &&
                `Aktifkan akun stakeholder "${pendingConfirm.label}" agar dapat mencari mahasiswa Public di /chat?`}
              {pendingConfirm?.kind === "deactivate_stakeholder" &&
                `Nonaktifkan akses stakeholder "${pendingConfirm.label}"?`}
              {pendingConfirm?.kind === "reject_stakeholder" &&
                `Tolak dan hapus pengajuan akun "${pendingConfirm.label}"?`}
              {pendingConfirm?.kind === "archive_job" &&
                `Arsipkan lowongan "${pendingConfirm.label}" agar tidak muncul di /chat?`}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="mx-0 mb-0 border-t-0 bg-transparent p-0 pt-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setPendingConfirm(null)}
            >
              Batal
            </Button>
            <Button
              type="button"
              onClick={executeConfirm}
              variant={
                pendingConfirm?.kind === "approve_stakeholder" ? "default" : "destructive"
              }
            >
              Konfirmasi
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
