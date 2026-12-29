import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { twMerge } from "tailwind-merge";
const variants = cva(
  "inline-flex items-center justify-center gap-2 rounded-full min-h-11 px-4 py-3 text-sm font-semibold transition disabled:pointer-events-none",
  {
    variants: {
      variant: {
        default: "bg-emerald-900 text-white hover:bg-emerald-950",
        outline: "border border-green-800/20 bg-white hover:bg-green-50",
      },
    },
    defaultVariants: { variant: "default" },
  },
);
export function Button({
  className,
  variant,
  asChild = false,
  ...props
}: React.ComponentProps<"button"> &
  VariantProps<typeof variants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot : "button";
  return (
    <Comp className={twMerge(variants({ variant }), className)} {...props} />
  );
}
