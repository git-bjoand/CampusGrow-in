import * as React from "react";
import { Button as ButtonPrimitive } from "@base-ui/react/button";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "cn";

const buttonVariants = cva(
  "group/button inline-flex shrink-0 items-center justify-center rounded-[8px] border border-transparent bg-clip-padding text-[13px] font-semibold whitespace-nowrap transition-all outline-none select-none cursor-pointer focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 active:not-aria-[haspopup]:translate-y-px disabled:pointer-events-none disabled:opacity-50 aria-invalid:border-destructive aria-invalid:ring-3 aria-invalid:ring-destructive/20 [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4",
  {
    variants: {
      variant: {
        default: "bg-brand text-white hover:bg-brand/90",
        outline:
          "border-strong-border bg-surface text-ink hover:bg-sidebar-surface aria-expanded:bg-sidebar-surface",
        secondary:
          "border-hairline bg-sidebar-surface text-ink hover:bg-sidebar-active aria-expanded:bg-sidebar-active",
        ghost:
          "text-ink-muted hover:bg-sidebar-active/70 hover:text-ink aria-expanded:bg-sidebar-active",
        destructive:
          "border-danger-border bg-danger-tint text-danger-text hover:bg-danger-tint/80 focus-visible:border-destructive/40 focus-visible:ring-destructive/20",
        link: "text-brand-text underline-offset-4 hover:underline",
      },
      size: {
        default: "h-9 gap-1.5 px-3.5",
        xs: "h-7 gap-1 rounded-[6px] px-2.5 text-[11px] [&_svg:not([class*='size-'])]:size-3",
        sm: "h-8 gap-1.5 rounded-[8px] px-3 text-[12px] [&_svg:not([class*='size-'])]:size-3.5",
        lg: "h-11 gap-2 rounded-[10px] px-5 text-[14px]",
        icon: "size-9 rounded-[8px]",
        "icon-xs": "size-7 rounded-[6px] [&_svg:not([class*='size-'])]:size-3.5",
        "icon-sm": "size-8 rounded-[8px]",
        "icon-lg": "size-10 rounded-[10px]",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  },
);

function Button({
  className,
  variant = "default",
  size = "default",
  render,
  nativeButton,
  ...props
}: ButtonPrimitive.Props & VariantProps<typeof buttonVariants>) {
  const rendersNonNativeButton =
    render !== undefined &&
    !(React.isValidElement(render) && render.type === "button");

  return (
    <ButtonPrimitive
      data-slot="button"
      render={render}
      nativeButton={nativeButton ?? !rendersNonNativeButton}
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  );
}

export { Button, buttonVariants };
