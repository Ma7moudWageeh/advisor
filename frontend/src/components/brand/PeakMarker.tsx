import React from "react";
import { cn } from "@/lib/utils";
import { Zap } from "lucide-react";

interface PeakMarkerProps {
  label?: string;
  size?: "sm" | "md";
  className?: string;
  showIcon?: boolean;
}

export const PeakMarker: React.FC<PeakMarkerProps> = ({
  label = "Best Peak Slot",
  size = "sm",
  className,
  showIcon = true,
}) => {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 font-heading font-semibold leading-snug rounded-md select-none whitespace-nowrap flex-shrink-0",
        "bg-[#FF3366] text-white shadow-xs shadow-rose-500/25",
        size === "sm" ? "text-[11px] px-2 py-0.5" : "text-xs px-2.5 py-1",
        className
      )}
      title="Highest audience activity window this week"
    >
      {showIcon && <Zap className="w-3 h-3 fill-current flex-shrink-0" />}
      <span>{label}</span>
    </span>
  );
};

export default PeakMarker;
