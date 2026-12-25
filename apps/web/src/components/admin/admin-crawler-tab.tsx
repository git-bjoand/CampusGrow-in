"use client";

import * as React from "react";
import { Activity, ListChecks, Plus, Radar, X } from "lucide-react";
import { toast } from "sonner";
import { useAppState } from "@/components/providers/app-providers";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { CrawlJobRunRecord } from "@/lib/api/types";
import { cn } from "@/lib/utils";

function computeCrawlProgress(job: CrawlJobRunRecord): number {
  if (job.status === "completed") return 100;
  const ratioMatch = job.meta_text.match(/(\d+)\s*\/\s*(\d+)/);
  if (ratioMatch) {
    const done = Number(ratioMatch[1]);
    const total = Number(ratioMatch[2]);
    if (total > 0) return Math.min(100, Math.round((done / total) * 100));
  }
  if (job.status === "failed") return 28;
  return 45;
}

export function AdminCrawlerTab() {
  const {
    crawlJobs,
    crawlSeenUrls,
    triggerCrawlJob,
    cancelCrawlJob,
    rerunCrawlJob,
  } = useAppState();

  const [jobName, setJobName] = React.useState("Crawl Lomba Data & AI Mei");
  const [target, setTarget] = React.useState<"competition" | "job">("competition");
  const [sourceLabel, setSourceLabel] = React.useState("Google Search + 4 Situs Lomba");
  const [schedule, setSchedule] = React.useState("Harian 07:00 WIB");
  const [keywords, setKeywords] = React.useState<string[]>([
    "lomba AI mahasiswa",
    "hackathon 2026",
    "data science nasional",
  ]);
  const [addingKeyword, setAddingKeyword] = React.useState(false);
  const [newKeyword, setNewKeyword] = React.useState("");

  const [urlFilter, setUrlFilter] = React.useState<"all" | "needs_review" | "rejected">(
    "all",
  );

  const filteredUrls = React.useMemo(() => {
    if (urlFilter === "all") return crawlSeenUrls;
    if (urlFilter === "needs_review") {
      return crawlSeenUrls.filter((u) => u.decision === "needs_review");
    }
    return crawlSeenUrls.filter((u) => u.decision.startsWith("rejected"));
  }, [crawlSeenUrls, urlFilter]);

  const handleAddKeyword = () => {
    const val = newKeyword.trim();
    if (val && !keywords.includes(val)) {
      setKeywords((prev) => [...prev, val]);
    }
    setNewKeyword("");
    setAddingKeyword(false);
  };

  const handleRunJob = (e: React.FormEvent) => {
    e.preventDefault();
    triggerCrawlJob({
      name: jobName.trim() || "Crawl Manual Demo",
      target,
      source_label: sourceLabel.trim(),
      schedule: schedule.trim(),
      keywords,
      url_limit: 30,
    });
    toast.success(`Job crawler "${jobName}" dimulai (mode simulasi demo).`);
  };

  return (
    <div className="flex flex-col gap-4">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-ink sm:text-[22px]">
            Job Crawler &amp; Log Audit
          </h1>
          <p className="mt-1 text-[13px] text-ink-muted">
            Buat job crawling terjadwal atau manual, pantau status worker, dan audit URL
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => toast.info("Jadwal rutin aktif: Harian pukul 07:00 WIB.")}
          >
            Jadwal Rutin
          </Button>
          <Button
            type="button"
            size="sm"
            onClick={() => document.getElementById("crawler-job-name")?.focus()}
          >
            + Buat Job Crawler
          </Button>
        </div>
      </div>

      {/* Buat Job Crawler Cepat */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <span className="flex size-7 items-center justify-center rounded-[7px] bg-brand-tint text-brand-text">
              <Radar className="size-3.5" />
            </span>
            <CardTitle className="text-[14px]">Buat Job Crawler Cepat</CardTitle>
          </div>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleRunJob} className="flex flex-col gap-4">
            <div className="grid grid-cols-1 gap-3 md:grid-cols-[1.3fr_auto_1.3fr_1fr]">
              <div className="flex flex-col gap-1.5">
                <Label
                  htmlFor="crawler-job-name"
                  className="text-[11px] font-semibold text-ink-muted"
                >
                  Nama Job
                </Label>
                <Input
                  id="crawler-job-name"
                  value={jobName}
                  onChange={(e) => setJobName(e.target.value)}
                  className="h-9 rounded-[8px] border-hairline bg-canvas text-[13px]"
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <Label className="text-[11px] font-semibold text-ink-muted">Target</Label>
                <Tabs
                  value={target}
                  onValueChange={(v) => setTarget(v as "competition" | "job")}
                >
                  <TabsList className="h-9 rounded-[8px] border border-hairline bg-sidebar-surface p-0.5">
                    <TabsTrigger
                      value="competition"
                      className="px-3 text-[12px] data-active:bg-surface data-active:font-semibold data-active:text-brand-text cursor-pointer"
                    >
                      Lomba
                    </TabsTrigger>
                    <TabsTrigger
                      value="job"
                      className="px-3 text-[12px] data-active:bg-surface data-active:font-semibold data-active:text-brand-text cursor-pointer"
                    >
                      Loker
                    </TabsTrigger>
                  </TabsList>
                </Tabs>
              </div>

              <div className="flex flex-col gap-1.5">
                <Label
                  htmlFor="crawler-src"
                  className="text-[11px] font-semibold text-ink-muted"
                >
                  Sumber
                </Label>
                <Input
                  id="crawler-src"
                  value={sourceLabel}
                  onChange={(e) => setSourceLabel(e.target.value)}
                  className="h-9 rounded-[8px] border-hairline bg-canvas text-[13px]"
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <Label
                  htmlFor="crawler-sched"
                  className="text-[11px] font-semibold text-ink-muted"
                >
                  Jadwal
                </Label>
                <Input
                  id="crawler-sched"
                  value={schedule}
                  onChange={(e) => setSchedule(e.target.value)}
                  className="h-9 rounded-[8px] border-hairline bg-canvas text-[13px]"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-[12px] text-ink-muted">Kata kunci:</span>
                {keywords.map((kw) => (
                  <Badge key={kw} variant="brand" className="h-6 pr-1.5">
                    <span>{kw}</span>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon-xs"
                      onClick={() => setKeywords((prev) => prev.filter((x) => x !== kw))}
                      aria-label={`Hapus kata kunci ${kw}`}
                      className="size-4 p-0 hover:bg-transparent"
                    >
                      <X className="size-3" />
                    </Button>
                  </Badge>
                ))}
                {addingKeyword ? (
                  <Input
                    autoFocus
                    value={newKeyword}
                    onChange={(e) => setNewKeyword(e.target.value)}
                    onBlur={handleAddKeyword}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        e.preventDefault();
                        handleAddKeyword();
                      }
                    }}
                    placeholder="kata kunci..."
                    className="h-6 w-32 rounded-full border-strong-border bg-canvas px-2.5 text-[11px]"
                  />
                ) : (
                  <Button
                    type="button"
                    variant="outline"
                    size="xs"
                    onClick={() => setAddingKeyword(true)}
                    className="h-6 rounded-full border-hairline bg-canvas text-ink-muted"
                  >
                    <Plus className="size-3" />
                    <span>Tambah</span>
                  </Button>
                )}
              </div>

              <div className="flex items-center gap-3">
                <span className="font-mono text-[11px] text-ink-muted">Batas: 30 URL</span>
                <Button type="submit" size="sm">
                  Jalankan Job
                </Button>
              </div>
            </div>
          </form>
        </CardContent>
      </Card>

      {/* Bottom 2-Column Split */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Crawl Jobs List */}
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="flex size-7 items-center justify-center rounded-[7px] bg-brand-tint text-brand-text">
                  <Activity className="size-3.5" />
                </span>
                <CardTitle className="text-[14px]">Daftar Crawl Jobs</CardTitle>
              </div>
              <Badge variant="neutral">{crawlJobs.length} job</Badge>
            </div>
          </CardHeader>
          <CardContent className="flex flex-col gap-2.5">
            {crawlJobs.map((job) => {
              const isRunning = job.status === "running";
              const isFailed = job.status === "failed";
              const progressVal = computeCrawlProgress(job);

              return (
                <Card
                  key={job.id}
                  size="sm"
                  className={cn(
                    "card-interactive border-l-[3px] py-3.5",
                    isRunning
                      ? "border-brand/25 border-l-brand bg-brand-tint"
                      : isFailed
                        ? "border-danger-border border-l-danger-text bg-danger-tint"
                        : "border-l-brand/40 bg-canvas",
                  )}
                >
                  <CardContent className="flex flex-col gap-2.5">
                    <div className="flex items-center justify-between gap-3">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          {isRunning && (
                            <span className="relative flex size-2 shrink-0">
                              <span className="absolute inline-flex size-full animate-ping rounded-full bg-brand opacity-75" />
                              <span className="relative inline-flex size-2 rounded-full bg-brand" />
                            </span>
                          )}
                          <p className="truncate text-[13px] font-semibold text-ink">
                            {job.name}
                          </p>
                        </div>
                        <p
                          className={cn(
                            "mt-0.5 text-[12px]",
                            isRunning
                              ? "text-brand-text"
                              : isFailed
                                ? "text-danger-text"
                                : "text-ink-muted",
                          )}
                        >
                          {job.meta_text}
                        </p>
                      </div>
                      {isRunning ? (
                        <Button
                          type="button"
                          variant="destructive"
                          size="sm"
                          onClick={() => {
                            cancelCrawlJob(job.id);
                            toast.info(`Job "${job.name}" dihentikan.`);
                          }}
                        >
                          Cancel
                        </Button>
                      ) : (
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={() => {
                            rerunCrawlJob(job.id);
                            toast.success(`Job "${job.name}" dijalankan ulang.`);
                          }}
                        >
                          Re-run
                        </Button>
                      )}
                    </div>

                    <div className="flex items-center gap-2.5">
                      <Progress
                        value={progressVal}
                        tone={isFailed ? "danger" : "brand"}
                        trackClassName="h-1.5"
                      />
                      <span className="shrink-0 font-mono text-[10px] font-semibold text-ink-muted tabular-nums">
                        {progressVal}%
                      </span>
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </CardContent>
        </Card>

        {/* Audit URL Log */}
        <Card>
          <CardHeader className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="flex size-7 items-center justify-center rounded-[7px] bg-accent-tint text-accent-text">
                <ListChecks className="size-3.5" />
              </span>
              <CardTitle className="text-[14px]">Log Audit URL (crawl_seen_urls)</CardTitle>
            </div>
            <Tabs
              value={urlFilter}
              onValueChange={(v) =>
                setUrlFilter(v as "all" | "needs_review" | "rejected")
              }
            >
              <TabsList className="h-7 bg-sidebar-surface p-0.5">
                <TabsTrigger
                  value="all"
                  className="px-2.5 text-[11px] data-active:bg-brand data-active:text-white dark:data-active:border-transparent dark:data-active:bg-brand dark:data-active:text-white cursor-pointer"
                >
                  Semua
                </TabsTrigger>
                <TabsTrigger
                  value="needs_review"
                  className="px-2.5 text-[11px] data-active:bg-brand data-active:text-white dark:data-active:border-transparent dark:data-active:bg-brand dark:data-active:text-white cursor-pointer"
                >
                  needs_review
                </TabsTrigger>
                <TabsTrigger
                  value="rejected"
                  className="px-2.5 text-[11px] data-active:bg-brand data-active:text-white dark:data-active:border-transparent dark:data-active:bg-brand dark:data-active:text-white cursor-pointer"
                >
                  rejected
                </TabsTrigger>
              </TabsList>
            </Tabs>
          </CardHeader>

          <CardContent className="flex flex-col gap-2">
            {filteredUrls.map((row) => {
              const badgeVariant =
                row.decision === "accepted"
                  ? "brand"
                  : row.decision === "needs_review"
                    ? "accent"
                    : row.decision === "rejected_ineligible"
                      ? "danger"
                      : "neutral";

              return (
                <div
                  key={row.url_hash}
                  className="flex items-center justify-between gap-3 rounded-[8px] border border-hairline bg-canvas px-3.5 py-2.5 transition-colors hover:border-strong-border"
                >
                  <span className="truncate font-mono text-[12px] text-ink">
                    {row.canonical_url}
                  </span>
                  <Badge variant={badgeVariant} className="shrink-0 rounded-[6px] font-mono">
                    {row.decision}
                  </Badge>
                </div>
              );
            })}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
