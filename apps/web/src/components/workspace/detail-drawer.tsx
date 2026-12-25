"use client";

import * as React from "react";
import { Award, ExternalLink, ShieldCheck, X } from "lucide-react";
import type { ChatItem, CompetitionRecord, JobRecord } from "@/lib/api/types";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

interface DetailDrawerContentProps {
  item: ChatItem;
  competition?: CompetitionRecord;
  job?: JobRecord;
  onClose: () => void;
  onAskFollowUp: (prompt: string) => void;
  className?: string;
}

export function DetailDrawerContent({
  item,
  competition,
  job,
  onClose,
  onAskFollowUp,
  className,
}: DetailDrawerContentProps) {
  const closeBtn = (
    <Tooltip>
      <TooltipTrigger
        render={
          <Button
            type="button"
            variant="secondary"
            size="icon-sm"
            onClick={onClose}
            aria-label="Tutup detail"
          />
        }
      >
        <X className="size-4" />
      </TooltipTrigger>
      <TooltipContent side="left">Tutup detail</TooltipContent>
    </Tooltip>
  );

  if (item.type === "competition") {
    const title = competition?.title ?? item.title;
    const organizer = competition?.organizer ?? item.organizer;
    const deadlineLabel = competition?.deadline_label ?? item.deadline_label;
    const teamLabel = competition?.team_label ?? item.team_mode_label;
    const levelLabel = competition?.level_label ?? "Nasional";
    const feeText = competition?.fee_text ?? item.fee_text;
    const eligibilityQuote =
      competition?.eligibility_quote ??
      competition?.eligibility ??
      "Mahasiswa aktif perguruan tinggi terdaftar.";
    const matchReason =
      competition?.match_reason ??
      "Sesuai dengan profil akademik dan keahlian utama yang tercatat.";
    const officialUrl =
      competition?.registration_url ??
      competition?.guidebook_url ??
      competition?.source_url ??
      item.registration_url;

    return (
      <div className={cn("flex h-full flex-col bg-surface p-6 text-ink", className)}>
        <ScrollArea className="min-h-0 flex-1 pr-1">
          <div className="flex flex-col gap-4">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Badge variant="brand">Lomba</Badge>
                <Badge variant="accent">{item.deadline_label}</Badge>
              </div>
              {closeBtn}
            </div>

            <div>
              <h2 className="text-[19px] font-bold leading-[1.3] tracking-[-0.02em] text-ink">
                {title}
              </h2>
              <p className="mt-1.5 text-[13px] text-ink-muted">
                {organizer} • Deadline {deadlineLabel}
              </p>
            </div>

            <Card size="sm" className="bg-canvas">
              <CardContent className="grid grid-cols-2 gap-2.5 text-[12px]">
                <div>
                  <p className="text-ink-subtle">Format</p>
                  <p className="mt-0.5 font-semibold text-ink">{teamLabel}</p>
                </div>
                <div>
                  <p className="text-ink-subtle">Tingkat</p>
                  <p className="mt-0.5 font-semibold text-ink">{levelLabel}</p>
                </div>
                <div>
                  <p className="text-ink-subtle">Biaya</p>
                  <p className="mt-0.5 font-semibold text-ink">{feeText}</p>
                </div>
                <div>
                  <p className="text-ink-subtle">Status</p>
                  <p className="mt-0.5 font-semibold text-brand-text">Pendaftaran Dibuka</p>
                </div>
              </CardContent>
            </Card>

            <Alert variant="default" className="border-l-[3px] border-l-brand">
              <ShieldCheck className="size-4 text-brand-text" />
              <AlertTitle className="text-[11px] uppercase tracking-[0.06em] text-brand-text">
                SYARAT PESERTA RESMI
              </AlertTitle>
              <AlertDescription className="text-[13px] text-ink">
                &ldquo;{eligibilityQuote}&rdquo;
              </AlertDescription>
            </Alert>

            <Alert variant="brand">
              <Award className="size-4" />
              <AlertTitle>Kecocokan dengan Profilmu</AlertTitle>
              <AlertDescription className="text-[13px]">{matchReason}</AlertDescription>
            </Alert>

            {competition?.content && (
              <p className="text-[13px] leading-[1.6] text-ink-muted">{competition.content}</p>
            )}
          </div>
        </ScrollArea>

        <Separator className="my-4" />
        <div className="flex flex-col gap-2.5">
          <Button
            render={<a href={officialUrl} target="_blank" rel="noopener noreferrer" />}
            size="lg"
            className="w-full"
          >
            <span>Buka Sumber Resmi &amp; Guidebook</span>
            <ExternalLink className="size-3.5" />
          </Button>
          <Button
            type="button"
            variant="outline"
            size="lg"
            onClick={() =>
              onAskFollowUp(`Apa saja persiapan & skill-gap saya untuk ${title}?`)
            }
            className="w-full"
          >
            Tanya AI tentang Lomba Ini
          </Button>
        </div>
      </div>
    );
  }

  if (item.type === "job") {
    const title = job?.title ?? item.title;
    const company = job?.company ?? item.company;
    const applyUrl = job?.application_url ?? item.application_url;

    return (
      <div className={cn("flex h-full flex-col bg-surface p-6 text-ink", className)}>
        <ScrollArea className="min-h-0 flex-1 pr-1">
          <div className="flex flex-col gap-4">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Badge variant="brand">
                  {item.kind === "internship" ? "Magang" : "Loker"}
                </Badge>
                <Badge variant="neutral" className="capitalize">
                  {item.work_mode}
                </Badge>
              </div>
              {closeBtn}
            </div>

            <div>
              <h2 className="text-[19px] font-bold leading-[1.3] tracking-[-0.02em] text-ink">
                {title}
              </h2>
              <p className="mt-1.5 text-[13px] text-ink-muted">
                {company} • Sumber {item.platform_origin}
              </p>
            </div>

            <Card size="sm" className="bg-canvas">
              <CardContent className="grid grid-cols-2 gap-2.5 text-[12px]">
                <div>
                  <p className="text-ink-subtle">Lokasi</p>
                  <p className="mt-0.5 font-semibold text-ink">
                    {job?.location ?? item.duration_or_location}
                  </p>
                </div>
                <div>
                  <p className="text-ink-subtle">Durasi</p>
                  <p className="mt-0.5 font-semibold text-ink">
                    {job?.duration_label ?? item.duration_or_location}
                  </p>
                </div>
                <div>
                  <p className="text-ink-subtle">Kompensasi</p>
                  <p className="mt-0.5 font-semibold text-ink">
                    {job?.compensation_label ?? "Sesuai ketentuan"}
                  </p>
                </div>
                <div>
                  <p className="text-ink-subtle">Berlaku s/d</p>
                  <p className="mt-0.5 font-semibold text-ink">
                    {job?.valid_until_label ?? "30 Jun 2026"}
                  </p>
                </div>
              </CardContent>
            </Card>

            {job?.content && (
              <Card size="sm" className="bg-canvas">
                <CardContent>
                  <p className="text-[11px] font-bold uppercase tracking-[0.06em] text-brand-text">
                    DESKRIPSI POSISI
                  </p>
                  <p className="mt-1.5 text-[13px] leading-[1.55] text-ink">{job.content}</p>
                </CardContent>
              </Card>
            )}

            {job?.tags && job.tags.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {job.tags.map((tag) => (
                  <Badge key={tag} variant="neutral">
                    {tag}
                  </Badge>
                ))}
              </div>
            )}

            {job?.match_reason && (
              <Alert variant="brand">
                <Award className="size-4" />
                <AlertTitle>Kecocokan dengan Profilmu</AlertTitle>
                <AlertDescription className="text-[13px]">{job.match_reason}</AlertDescription>
              </Alert>
            )}
          </div>
        </ScrollArea>

        <Separator className="my-4" />
        <div className="flex flex-col gap-2.5">
          <Button
            render={<a href={applyUrl} target="_blank" rel="noopener noreferrer" />}
            size="lg"
            className="w-full"
          >
            <span>Buka Tautan Lamaran ({item.platform_origin})</span>
            <ExternalLink className="size-3.5" />
          </Button>
          <Button
            type="button"
            variant="outline"
            size="lg"
            onClick={() =>
              onAskFollowUp(`Kalau melamar ${title} di ${company}, kurangnya apa?`)
            }
            className="w-full"
          >
            Analisis Skill-Gap Posisi Ini
          </Button>
        </div>
      </div>
    );
  }

  if (item.type === "student") {
    return (
      <div className={cn("flex h-full flex-col bg-surface p-6 text-ink", className)}>
        <ScrollArea className="min-h-0 flex-1 pr-1">
          <div className="flex flex-col gap-4">
            <div className="flex items-center justify-between gap-2">
              <Badge variant="brand">Mahasiswa • Profil Public</Badge>
              {closeBtn}
            </div>
            <div>
              <h2 className="text-[19px] font-bold text-ink">{item.name}</h2>
              <p className="mt-1 text-[13px] text-ink-muted">
                {item.study_program} • Semester {item.semester}
              </p>
            </div>
            <div>
              <p className="text-[12px] font-semibold text-ink-muted">Keahlian</p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {item.skills.map((skill) => (
                  <Badge key={skill} variant="brand">
                    {skill}
                  </Badge>
                ))}
              </div>
            </div>
            {item.experiences && (
              <Card size="sm" className="bg-canvas">
                <CardContent className="text-[13px] leading-[1.55] text-ink">
                  {item.experiences}
                </CardContent>
              </Card>
            )}
            {item.portfolio_links && item.portfolio_links.length > 0 && (
              <div className="flex flex-col gap-2">
                <p className="text-[12px] font-semibold text-ink-muted">Portofolio</p>
                {item.portfolio_links.map((link) => (
                  <Button
                    key={link.url}
                    render={<a href={link.url} target="_blank" rel="noopener noreferrer" />}
                    variant="outline"
                    className="justify-between border-hairline bg-canvas text-brand-text"
                  >
                    <span>{link.title}</span>
                    <ExternalLink className="size-3.5" />
                  </Button>
                ))}
              </div>
            )}
            {item.public_contact && (
              <Card size="sm" className="bg-canvas">
                <CardContent>
                  <p className="text-[11px] font-semibold text-ink-muted">Kontak Publik</p>
                  <p className="mt-1 font-mono text-[12px] text-ink">{item.public_contact}</p>
                </CardContent>
              </Card>
            )}
          </div>
        </ScrollArea>

        <Separator className="my-4" />
        <Button
          type="button"
          size="lg"
          onClick={() =>
            onAskFollowUp(`Ringkas kecocokan ${item.name} untuk kolaborasi proyek atau lomba.`)
          }
          className="w-full"
        >
          Bandingkan dengan Kebutuhan Proyek
        </Button>
      </div>
    );
  }

  return (
    <div className={cn("flex h-full flex-col bg-surface p-6 text-ink", className)}>
      <ScrollArea className="min-h-0 flex-1 pr-1">
        <div className="flex flex-col gap-4">
          <div className="flex items-center justify-between gap-2">
            <Badge variant="brand">Tersedia Membimbing</Badge>
            {closeBtn}
          </div>
          <div>
            <h2 className="text-[19px] font-bold text-ink">{item.name}</h2>
            <p className="mt-1 text-[13px] text-ink-muted">{item.faculty}</p>
          </div>
          <div>
            <p className="text-[12px] font-semibold text-ink-muted">
              Bidang Keahlian &amp; Riset
            </p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {item.expertise.map((exp) => (
                <Badge key={exp} variant="brand">
                  {exp}
                </Badge>
              ))}
            </div>
          </div>
          {item.experiences && (
            <Card size="sm" className="bg-canvas">
              <CardContent className="text-[13px] leading-[1.55] text-ink">
                {item.experiences}
              </CardContent>
            </Card>
          )}
          {item.public_contact && (
            <Card size="sm" className="bg-canvas">
              <CardContent>
                <p className="text-[11px] font-semibold text-ink-muted">
                  Kontak Bimbingan Publik
                </p>
                <p className="mt-1 text-[12px] text-ink">{item.public_contact}</p>
              </CardContent>
            </Card>
          )}
        </div>
      </ScrollArea>

      <Separator className="my-4" />
      <Button
        type="button"
        size="lg"
        onClick={() =>
          onAskFollowUp(
            `Buatkan draf pesan singkat untuk menghubungi ${item.name} terkait bimbingan lomba.`,
          )
        }
        className="w-full"
      >
        Susun Draf Pesan Bimbingan
      </Button>
    </div>
  );
}
