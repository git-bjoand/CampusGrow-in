import { mergeProps } from "@base-ui/react/merge-props";
import { useRender } from "@base-ui/react/use-render";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "cn";

const badgeVariants = cva(
  "group/badge inline-flex h-5.5 w-fit shrink-0 items-center justify-center gap-1 overflow-hidden rounded-full border border-transparent px-2.5 py-0.5 text-[11px] font-semibold whitespace-nowrap transition-colors focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 [&>svg]:pointer-events-none [&>svg]:size-3!",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground",
        brand: "bg-brand-tint text-brand-text border-brand/15",
        accent: "bg-accent-tint text-accent-text border-accent-text/15",
        danger: "bg-danger-tint text-danger-text border-danger-border",
        neutral: "bg-sidebar-surface text-ink-muted border-hairline",
        secondary: "bg-secondary text-secondary-foreground",
        destructive: "bg-danger-tint text-danger-text border-danger-border",
        outline: "border-hairline bg-surface text-ink",
        ghost: "hover:bg-muted hover:text-muted-foreground",
        link: "text-brand-text underline-offset-4 hover:underline",
      },
    },
    defaultVariants: {
      variant: "brand",
    },
  },
);

function Badge({
  className,
  variant = "brand",
  render,
  ...props
}: useRender.ComponentProps<"span"> & VariantProps<typeof badgeVariants>) {
  return useRender({
    defaultTagName: "span",
    props: mergeProps<"span">(
      {
        className: cn(badgeVariants({ variant }), className),
      },
      props,
    ),
    render,
    state: {
      slot: "badge",
      variant,
    },
  });
}

export { Badge, badgeVariants };
