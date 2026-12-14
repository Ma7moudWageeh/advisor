import React, { SelectHTMLAttributes } from "react";
import { cn } from "@/lib/utils";
import { ChevronDown } from "lucide-react";

export interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  wrapperClassName?: string;
}

/**
 * RTL/LTR-safe Select component.
 * Disables native and @tailwindcss/forms physical background chevrons and renders
 * a single logically positioned ChevronDown at `end-3` with generous `pe-10` clearance.
 */
export const Select = React.forwardRef<HTMLSelectElement, SelectProps>(
  ({ className, wrapperClassName, children, ...props }, ref) => {
    return (
      <div className={cn("relative w-full", wrapperClassName)}>
        <select
          ref={ref}
          className={cn(
            "w-full min-h-[42px] bg-white border border-slate-300 text-slate-900 rounded-xl ps-3.5 pe-10 py-2 text-sm leading-normal shadow-2xs transition-all cursor-pointer",
            "appearance-none bg-none focus:border-indigo-600 focus:ring-4 focus:ring-indigo-500/10 focus:outline-none disabled:opacity-60 disabled:cursor-not-allowed",
            className
          )}
          {...props}
        >
          {children}
        </select>
        <ChevronDown
          aria-hidden="true"
          className="w-4 h-4 text-slate-400 pointer-events-none absolute end-3 top-1/2 -translate-y-1/2"
        />
      </div>
    );
  }
);

Select.displayName = "Select";
export default Select;
