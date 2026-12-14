import React, { HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: "default" | "reel" | "carousel" | "static" | "observed" | "calibrated" | "alert";
  size?: "sm" | "md";
}

export const Badge: React.FC<BadgeProps> = ({
  className,
  variant = "default",
  size = "md",
  children,
  ...props
}) => {
  const variantStyles = {
    default: "bg-slate-100 text-slate-700 border border-slate-200",
    reel: "bg-blue-50 text-blue-700 border border-blue-200/80",
    carousel: "bg-indigo-50 text-indigo-700 border border-indigo-200/80",
    static: "bg-purple-50 text-purple-700 border border-purple-200/80",
    observed: "bg-emerald-50 text-emerald-700 border border-emerald-200/80",
    calibrated: "bg-amber-50 text-amber-700 border border-amber-200/80",
    alert: "bg-rose-50 text-[#FF3366] border border-rose-200 font-bold",
  };

  const sizeStyles = {
    sm: "text-[11px] px-2 py-0.5 leading-snug",
    md: "text-xs px-2.5 py-1 leading-snug",
  };

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 font-semibold rounded-md select-none transition-colors whitespace-nowrap flex-shrink-0",
        variantStyles[variant],
        sizeStyles[size],
        className
      )}
      {...props}
    >
      {children}
    </span>
  );
};

export default Badge;
