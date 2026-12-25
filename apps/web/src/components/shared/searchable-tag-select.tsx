"use client";

import * as React from "react";
import { Check, ChevronsUpDown, Plus, Search, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { cn } from "@/lib/utils";

interface SearchableTagSelectProps {
  options: string[];
  value: string[];
  onChange: (next: string[]) => void;
  placeholder?: string;
  searchPlaceholder?: string;
  highlightCount?: number;
  allowCustom?: boolean;
  ariaLabel?: string;
  className?: string;
}

/**
 * Dropdown pencarian multi-pilih berbasis shadcn Popover + ScrollArea + Badge.
 */
export function SearchableTagSelect({
  options,
  value,
  onChange,
  placeholder = "Pilih item...",
  searchPlaceholder = "Cari...",
  highlightCount = 2,
  allowCustom = true,
  ariaLabel = "Pilih opsi",
  className,
}: SearchableTagSelectProps) {
  const [open, setOpen] = React.useState(false);
  const [query, setQuery] = React.useState("");
  const searchInputRef = React.useRef<HTMLInputElement>(null);

  const allOptions = React.useMemo(() => {
    const merged = new Set([...options, ...value]);
    return Array.from(merged);
  }, [options, value]);

  const trimmedQuery = query.trim();
  const filtered = React.useMemo(() => {
    if (!trimmedQuery) return allOptions;
    const q = trimmedQuery.toLowerCase();
    return allOptions.filter((opt) => opt.toLowerCase().includes(q));
  }, [allOptions, trimmedQuery]);

  const hasExactMatch = React.useMemo(() => {
    if (!trimmedQuery) return true;
    const q = trimmedQuery.toLowerCase();
    return allOptions.some((opt) => opt.toLowerCase() === q);
  }, [allOptions, trimmedQuery]);

  const toggleItem = (item: string) => {
    if (value.includes(item)) {
      onChange(value.filter((v) => v !== item));
    } else {
      onChange([...value, item]);
    }
  };

  const addCustomItem = () => {
    if (!trimmedQuery) return;
    if (!value.includes(trimmedQuery)) {
      onChange([...value, trimmedQuery]);
    }
    setQuery("");
  };

  return (
    <div className={cn("flex w-full flex-col gap-2", className)}>
      {/* Selected Chips Box */}
      <div className="flex min-h-[44px] w-full flex-wrap items-center gap-1.5 rounded-[10px] border border-hairline bg-canvas px-3 py-2">
        {value.length > 0 ? (
          value.map((item, idx) => (
            <Badge
              key={item}
              variant={idx < highlightCount ? "brand" : "neutral"}
              className="h-6 rounded-[6px] pr-1.5"
            >
              <span>{item}</span>
              <Button
                type="button"
                variant="ghost"
                size="icon-xs"
                onClick={() => onChange(value.filter((x) => x !== item))}
                aria-label={`Hapus ${item}`}
                className="size-4 p-0 hover:bg-transparent"
              >
                <X className="size-3" />
              </Button>
            </Badge>
          ))
        ) : (
          <span className="text-[12px] text-ink-muted">{placeholder}</span>
        )}
      </div>

      {/* Popover Search Trigger */}
      <Popover
        open={open}
        onOpenChange={(nextOpen) => {
          setOpen(nextOpen);
          if (nextOpen) {
            requestAnimationFrame(() => searchInputRef.current?.focus());
          }
        }}
      >
        <PopoverTrigger
          render={
            <Button
              type="button"
              variant="outline"
              size="sm"
              aria-label={ariaLabel}
              className="h-9 w-full justify-between border-hairline bg-surface px-3 font-medium text-ink-muted hover:bg-sidebar-surface hover:text-ink"
            />
          }
        >
          <span className="inline-flex items-center gap-2 truncate text-[12px]">
            <Search className="size-3.5 text-brand-text" />
            <span className="truncate">{searchPlaceholder}</span>
          </span>
          <span className="inline-flex shrink-0 items-center gap-1.5">
            <Badge variant="brand" className="h-5 px-1.5 font-mono text-[10px]">
              {value.length}
            </Badge>
            <ChevronsUpDown className="size-3.5 opacity-70" />
          </span>
        </PopoverTrigger>

        <PopoverContent
          align="start"
          sideOffset={6}
          className="w-(--anchor-width) min-w-[260px] gap-0 border border-hairline bg-popover p-0 shadow-lg ring-0"
        >
          <div className="relative p-2">
            <Search className="pointer-events-none absolute top-1/2 left-4.5 size-3.5 -translate-y-1/2 text-ink-muted" />
            <Input
              ref={searchInputRef}
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  if (filtered.length === 1) {
                    toggleItem(filtered[0]);
                    setQuery("");
                  } else if (allowCustom && trimmedQuery && !hasExactMatch) {
                    addCustomItem();
                  }
                }
              }}
              placeholder={searchPlaceholder}
              aria-label={searchPlaceholder}
              className="h-8 rounded-[8px] border-hairline bg-canvas pl-8 text-[12px]"
            />
          </div>

          <Separator />

          <ScrollArea className="max-h-52">
            <div className="flex flex-col gap-0.5 p-1.5">
              {filtered.map((opt) => {
                const selected = value.includes(opt);
                return (
                  <Button
                    key={opt}
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => toggleItem(opt)}
                    className={cn(
                      "h-8 w-full justify-between px-2.5 text-left text-[12px]",
                      selected
                        ? "bg-brand-tint/80 font-semibold text-brand-text hover:bg-brand-tint"
                        : "font-normal text-ink",
                    )}
                  >
                    <span className="truncate">{opt}</span>
                    {selected && <Check className="size-3.5 shrink-0 text-brand-text" />}
                  </Button>
                );
              })}

              {filtered.length === 0 && !allowCustom && (
                <p className="px-2.5 py-4 text-center text-[12px] text-ink-muted">
                  Tidak ditemukan opsi yang cocok.
                </p>
              )}

              {allowCustom && trimmedQuery && !hasExactMatch && (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={addCustomItem}
                  className="h-8 w-full justify-start gap-1.5 px-2.5 text-[12px] font-semibold text-brand-text"
                >
                  <Plus className="size-3.5 shrink-0" />
                  <span className="truncate">Tambah &ldquo;{trimmedQuery}&rdquo;</span>
                </Button>
              )}
            </div>
          </ScrollArea>

          <Separator />
          <div className="flex items-center justify-between bg-canvas/70 px-3 py-1.5 text-[11px] text-ink-muted">
            <span>{value.length} dipilih</span>
            <Button
              type="button"
              variant="link"
              size="xs"
              onClick={() => setOpen(false)}
              className="h-auto px-0 text-[11px]"
            >
              Selesai
            </Button>
          </div>
        </PopoverContent>
      </Popover>
    </div>
  );
}
