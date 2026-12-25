"use client";

import * as React from "react";
import { ExternalLink, Quote, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { useAppState } from "@/components/providers/app-providers";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Checkbox } from "@/components/ui/checkbox";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Progress, ProgressLabel, ProgressValue } from "@/components/ui/progress";
import {
  Card,
  CardContent,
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
import type { CompetitionRecord, CompetitionStatus } from "@/lib/api/types";
import { cn } from "@/lib/utils";

interface CompetitionDetailEditorProps {
  competition: CompetitionRecord;
  onSaveDraft: (id: string, patch: Partial<CompetitionRecord>) => void;
  onApprove: (id: string, patch: Partial<CompetitionRecord>) => void;
  onReject: (id: string) => void;
  onArchive: (id: string) => void;
}

function getConfidenceTone(score: number): "brand" | "accent" | "danger" {
  if (score >= 0.85) return "brand";
  if (score >= 0.5) return "accent";
  return "danger";
}

function CompetitionDetailEditor({
  competition,
  onSaveDraft,
  onApprove,
  onReject,
  onArchive,
}: CompetitionDetailEditorProps) {
  const [organizer, setOrganizer] = React.useState(competition.organizer);
  const [deadlineLabel, setDeadlineLabel] = React.useState(competition.deadline_label);
  const [feeText, setFeeText] = React.useState(competition.fee_text);
  const [teamLabel, setTeamLabel] = React.useState(competition.team_label);
  const [campusEligible, setCampusEligible] = React.useState(competition.campus_eligible);
  const [confirmAction, setConfirmAction] = React.useState<"approve" | "reject" | null>(
    null,
  );

  const currentPatch = (): Partial<CompetitionRecord> => ({
    organizer: organizer.trim(),
    deadline_label: deadlineLabel.trim(),
    fee_text: feeText.trim(),
    team_label: teamLabel.trim(),
    campus_eligible: campusEligible,
  });

  const handleConfirmApprove = () => {
    if (!campusEligible) {
      toast.error("Centang kelayakan kampus (campus_eligible) sebelum publikasi.");
      setConfirmAction(null);
      return;
    }
    onApprove(competition.id, { ...currentPatch(), campus_eligible: true });
    setConfirmAction(null);
  };

  const handleConfirmReject = () => {
    onReject(competition.id);
    setConfirmAction(null);
  };

  const confTone = getConfidenceTone(competition.ai_confidence);
  const confPercent = Math.round(competition.ai_confidence * 100);

  return (
    <Card className="h-full justify-between">
      <CardHeader className="flex flex-col gap-3">
        <div className="flex w-full flex-wrap items-start justify-between gap-2">
          <CardTitle className="text-[17px] leading-[1.35] sm:text-[18px]">
            {competition.title}
          </CardTitle>
          <div className="flex items-center gap-2.5">
            <Badge variant={confTone} className="rounded-[6px] font-mono">
              conf {competition.ai_confidence.toFixed(2)}
            </Badge>
            <Button
              render={
                <a
                  href={competition.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                />
              }
              variant="link"
              size="xs"
              className="h-auto px-0 text-[12px]"
            >
              <span>Sumber Asli</span>
              <ExternalLink className="size-3.5" />
            </Button>
          </div>
        </div>

        {/* Confidence Visual Progress */}
        <div className="w-full rounded-[10px] border border-hairline bg-canvas/85 px-3.5 py-2.5">
          <Progress value={confPercent} tone={confTone}>
            <ProgressLabel>Skor Confidence Ekstraksi AI</ProgressLabel>
            <ProgressValue />
          </Progress>
        </div>
      </CardHeader>

      <CardContent className="flex flex-1 flex-col gap-4">
        {/* Eligibility Quote Alert */}
        <Alert variant="accent">
          <Quote />
          <AlertTitle>Kutipan syarat (eligibility_quote)</AlertTitle>
          <AlertDescription className="text-[13px] leading-[1.55] text-ink">
            &ldquo;{competition.eligibility_quote}&rdquo;
          </AlertDescription>
        </Alert>

        {/* Editable 2x2 Fields */}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="comp-org" className="text-[12px] font-semibold text-ink-muted">
              Penyelenggara
            </Label>
            <Input
              id="comp-org"
              value={organizer}
              onChange={(e) => setOrganizer(e.target.value)}
              className="h-10 rounded-[8px] border-hairline bg-canvas text-[13px]"
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label
              htmlFor="comp-deadline"
              className="text-[12px] font-semibold text-ink-muted"
            >
              Deadline
            </Label>
            <Input
              id="comp-deadline"
              value={deadlineLabel}
              onChange={(e) => setDeadlineLabel(e.target.value)}
              className="h-10 rounded-[8px] border-hairline bg-canvas text-[13px]"
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="comp-fee" className="text-[12px] font-semibold text-ink-muted">
              Biaya
            </Label>
            <Input
              id="comp-fee"
              value={feeText}
              onChange={(e) => setFeeText(e.target.value)}
              className="h-10 rounded-[8px] border-hairline bg-canvas text-[13px]"
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="comp-team" className="text-[12px] font-semibold text-ink-muted">
              Format Tim
            </Label>
            <Input
              id="comp-team"
              value={teamLabel}
              onChange={(e) => setTeamLabel(e.target.value)}
              className="h-10 rounded-[8px] border-hairline bg-canvas text-[13px]"
            />
          </div>
        </div>

        {/* Campus Eligibility Verification Banner */}
        <label className="flex items-center gap-3 rounded-[10px] border border-brand/25 bg-brand-tint px-4 py-3 text-[13px] font-semibold text-brand-text cursor-pointer">
          <Checkbox
            checked={campusEligible}
            onCheckedChange={(checked) => setCampusEligible(Boolean(checked))}
          />
          <span>Terverifikasi layak untuk mahasiswa kampus ini (campus_eligible)</span>
        </label>
      </CardContent>

      <CardFooter className="flex-wrap justify-between gap-3">
        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant="destructive"
            size="sm"
            onClick={() => setConfirmAction("reject")}
          >
            Tolak
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => onArchive(competition.id)}
          >
            Arsipkan
          </Button>
        </div>

        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => onSaveDraft(competition.id, currentPatch())}
          >
            Simpan Draft
          </Button>
          <Button
            type="button"
            size="sm"
            onClick={() => setConfirmAction("approve")}
          >
            Setujui &amp; Antrekan WA
          </Button>
        </div>
      </CardFooter>

      {/* Confirmation Dialog (HITL #1) */}
      <Dialog
        open={confirmAction !== null}
        onOpenChange={(open) => {
          if (!open) setConfirmAction(null);
        }}
      >
        <DialogContent className="border-hairline bg-surface sm:max-w-[420px]">
          <DialogHeader>
            <DialogTitle>
              {confirmAction === "approve"
                ? "Publikasikan & Antrekan Broadcast WA?"
                : "Tolak Draft Lomba Ini?"}
            </DialogTitle>
            <DialogDescription>
              {confirmAction === "approve"
                ? `Lomba "${competition.title}" akan langsung tampil di pencarian /chat dan ditambahkan ke antrean Broadcast WA.`
                : `Draft "${competition.title}" akan dipindahkan ke daftar Ditolak dan tidak tampil kepada mahasiswa.`}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="mx-0 mb-0 border-t-0 bg-transparent p-0 pt-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setConfirmAction(null)}
            >
              Batal
            </Button>
            {confirmAction === "approve" ? (
              <Button type="button" onClick={handleConfirmApprove}>
                Ya, Publikasikan
              </Button>
            ) : (
              <Button
                type="button"
                variant="destructive"
                onClick={handleConfirmReject}
              >
                Ya, Tolak Draft
              </Button>
            )}
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  );
}

export function AdminCompetitionsTab() {
  const {
    competitions,
    updateCompetition,
    approveCompetitionAndQueueWa,
    extractCompetitionQuickPaste,
  } = useAppState();

  const [statusFilter, setStatusFilter] = React.useState<CompetitionStatus>("draft");
  const [selectedId, setSelectedId] = React.useState<string>("comp-ds-summit-draft");
  const [quickPasteInput, setQuickPasteInput] = React.useState("");

  const counts = React.useMemo(
    () => ({
      draft: competitions.filter((c) => c.status === "draft").length,
      published: competitions.filter((c) => c.status === "published").length,
      rejected: competitions.filter((c) => c.status === "rejected").length,
    }),
    [competitions],
  );

  const filtered = React.useMemo(
    () => competitions.filter((c) => c.status === statusFilter),
    [competitions, statusFilter],
  );

  const selected = filtered.find((c) => c.id === selectedId) ?? filtered[0] ?? null;

  const handleQuickPaste = (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickPasteInput.trim()) {
      toast.error("Tempel URL poster atau teks info lomba terlebih dahulu.");
      return;
    }
    const created = extractCompetitionQuickPaste(quickPasteInput);
    setQuickPasteInput("");
    setStatusFilter("draft");
    setSelectedId(created.id);
    toast.success(`Draft "${created.title}" berhasil diekstrak ke antrean review.`);
  };

  return (
    <div className="flex flex-col gap-4">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-ink sm:text-[22px]">
            Kurasi &amp; Approval Lomba
          </h1>
          <p className="mt-1 text-[13px] text-ink-muted">
            Tinjau draft hasil ekstraksi AI sebelum dipublikasikan ke /chat dan antrean WA.
          </p>
        </div>
        <Badge variant="accent" className="h-7 px-3 text-[12px]">
          {counts.draft} draft menunggu
        </Badge>
      </div>

      {/* Quick Paste Bar */}
      <Card size="sm" className="border-brand/20 py-3 [--card-spacing:--spacing(3)]">
        <CardContent>
          <form
            onSubmit={handleQuickPaste}
            className="flex flex-col gap-2.5 sm:flex-row sm:items-center"
          >
            <div className="flex flex-1 items-center gap-2.5">
              <span className="flex size-8 shrink-0 items-center justify-center rounded-[8px] bg-brand-tint text-brand-text">
                <Sparkles className="size-4" />
              </span>
              <Input
                type="text"
                value={quickPasteInput}
                onChange={(e) => setQuickPasteInput(e.target.value)}
                placeholder="Tempel URL poster atau info lomba untuk ekstraksi otomatis..."
                aria-label="URL poster atau teks info lomba"
                className="h-9 flex-1 border-0 bg-transparent px-1 shadow-none focus-visible:ring-0"
              />
            </div>
            <Button type="submit" size="sm" className="shrink-0">
              Ekstrak Draft
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* Master-Detail Split */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[340px_1fr]">
        {/* Left Queue List */}
        <Card size="sm">
          <CardContent className="flex flex-col gap-3">
            <Tabs
              value={statusFilter}
              onValueChange={(v) => setStatusFilter(v as CompetitionStatus)}
            >
              <TabsList className="grid h-8 w-full grid-cols-3 bg-sidebar-surface p-0.5">
                <TabsTrigger
                  value="draft"
                  className="text-[11px] data-active:bg-brand data-active:text-white dark:data-active:border-transparent dark:data-active:bg-brand dark:data-active:text-white cursor-pointer"
                >
                  Draft ({counts.draft})
                </TabsTrigger>
                <TabsTrigger
                  value="published"
                  className="text-[11px] data-active:bg-brand data-active:text-white dark:data-active:border-transparent dark:data-active:bg-brand dark:data-active:text-white cursor-pointer"
                >
                  Aktif ({counts.published})
                </TabsTrigger>
                <TabsTrigger
                  value="rejected"
                  className="text-[11px] data-active:bg-brand data-active:text-white dark:data-active:border-transparent dark:data-active:bg-brand dark:data-active:text-white cursor-pointer"
                >
                  Ditolak ({counts.rejected})
                </TabsTrigger>
              </TabsList>
            </Tabs>

            <div className="flex flex-col gap-2.5">
              {filtered.map((comp) => {
                const isSelected = selected?.id === comp.id;
                const tone = getConfidenceTone(comp.ai_confidence);
                const confPercent = Math.round(comp.ai_confidence * 100);
                const confTextClass =
                  tone === "brand"
                    ? "text-brand-text"
                    : tone === "accent"
                      ? "text-accent-text"
                      : "text-danger-text";
                const borderAccent =
                  tone === "brand"
                    ? "border-l-brand"
                    : tone === "accent"
                      ? "border-l-accent-text"
                      : "border-l-danger-text";

                return (
                  <Card
                    key={comp.id}
                    size="sm"
                    onClick={() => setSelectedId(comp.id)}
                    className={cn(
                      "card-interactive border-l-[3px] py-3.5 cursor-pointer",
                      borderAccent,
                      isSelected
                        ? "border-brand/40 bg-brand-tint"
                        : "bg-canvas hover:border-strong-border",
                    )}
                  >
                    <CardContent className="flex flex-col gap-2">
                      <div className="flex items-center justify-between gap-2 text-[11px]">
                        <span className={cn("font-mono font-bold", confTextClass)}>
                          conf {comp.ai_confidence.toFixed(2)}
                        </span>
                        <span className="text-ink-muted">
                          {comp.review_hint ?? comp.status}
                        </span>
                      </div>
                      <p className="text-[13px] font-semibold leading-[1.35] text-ink">
                        {comp.title}
                      </p>
                      <Progress
                        value={confPercent}
                        tone={tone}
                        trackClassName="h-1.5"
                      />
                      <p className="text-[11px] text-ink-muted">
                        Deadline {comp.deadline_label} • {comp.fee_text}
                      </p>
                    </CardContent>
                  </Card>
                );
              })}

              {filtered.length === 0 && (
                <p className="py-8 text-center text-[12px] text-ink-muted">
                  Tidak ada lomba pada kategori ini.
                </p>
              )}
            </div>
          </CardContent>
        </Card>

        {/* Right Detail Inspector */}
        {selected ? (
          <CompetitionDetailEditor
            key={selected.id}
            competition={selected}
            onSaveDraft={(id, patch) => {
              updateCompetition(id, patch);
              toast.success("Perubahan draft disimpan.");
            }}
            onApprove={(id, patch) => {
              updateCompetition(id, patch);
              approveCompetitionAndQueueWa(id);
              toast.success("Lomba dipublikasikan ke /chat & masuk antrean Broadcast WA.");
            }}
            onReject={(id) => {
              updateCompetition(id, { status: "rejected" });
              toast.info(`Draft "${selected.title}" ditolak.`);
            }}
            onArchive={(id) => {
              updateCompetition(id, { status: "archived" });
              toast.info(`Lomba "${selected.title}" diarsipkan.`);
            }}
          />
        ) : (
          <Card className="items-center justify-center py-24">
            <p className="text-[13px] text-ink-muted">
              Pilih item lomba di sebelah kiri untuk meninjau detail.
            </p>
          </Card>
        )}
      </div>
    </div>
  );
}
