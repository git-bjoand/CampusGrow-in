import Image from "next/image";
import Link from "next/link";
import { cn } from "@/lib/utils";

interface BrandLogoProps {
  href?: string;
  className?: string;
  showWordmark?: boolean;
  size?: number;
}

export function BrandLogo({
  href,
  className,
  showWordmark = true,
  size = 28,
}: BrandLogoProps) {
  const inner = (
    <span className={cn("inline-flex items-center gap-3 select-none", className)}>
      <Image
        src="/assets/brand-mark.svg"
        alt="CampusGrow-in"
        width={size}
        height={size}
        unoptimized
        className="shrink-0 rounded-[8px]"
      />
      {showWordmark && (
        <span className="text-[16px] font-bold tracking-[-0.3px] text-brand-text whitespace-nowrap">
          CampusGrow-in
        </span>
      )}
    </span>
  );

  if (href) {
    return (
      <Link
        href={href}
        className="inline-flex items-center focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded-md"
      >
        {inner}
      </Link>
    );
  }

  return inner;
}
