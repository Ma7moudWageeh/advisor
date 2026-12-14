import React from "react";
import { cn } from "@/lib/utils";
import { Sparkles } from "lucide-react";

interface HookBadgeProps {
  label?: string;
  charCount?: number;
  size?: "sm" | "md" | "lg";
  className?: string;
}

export const HookBadge: React.FC<HookBadgeProps> = ({
  label = "Opening Hook (First 3s)",
  charCount,
  size = "md",
  className,
}) => {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 font-semibold leading-snug rounded-md select-none transition-all whitespace-nowrap",
        "bg-[#FF3366] text-white shadow-xs shadow-rose-500/25",
        size === "sm" && "text-[11px] px-2.5 py-0.5",
        size === "md" && "text-xs px-2.5 py-1",
        size === "lg" && "text-sm px-3.5 py-1.5 font-bold",
        className
      )}
    >
      <Sparkles className={cn("flex-shrink-0", size === "sm" ? "w-3 h-3" : "w-3.5 h-3.5")} />
      <span>{label}</span>
      {charCount !== undefined && (
        <span className="opacity-90 ms-1 text-[10px] border-s border-white/30 ps-1.5">
          {charCount}c
        </span>
      )}
    </span>
  );
};

export default HookBadge;
