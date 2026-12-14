import React, { ButtonHTMLAttributes } from "react";
import { cn } from "@/lib/utils";
import { Loader2 } from "lucide-react";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "wave" | "outline" | "ghost";
  size?: "sm" | "md" | "lg";
  isLoading?: boolean;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      className,
      variant = "secondary",
      size = "md",
      isLoading = false,
      leftIcon,
      rightIcon,
      children,
      disabled,
      ...props
    },
    ref
  ) => {
    const baseStyles =
      "inline-flex items-center justify-center font-heading font-semibold leading-snug transition-all duration-200 select-none rounded-xl focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-offset-white disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer whitespace-nowrap";

    const variantStyles = {
      primary:
        "bg-[#FF3366] text-white hover:brightness-110 active:scale-[0.98] shadow-md shadow-rose-500/20 focus:ring-[#FF3366] font-bold",
      secondary:
        "bg-white text-slate-700 border border-slate-200 hover:border-slate-300 hover:bg-slate-50 active:scale-[0.99] focus:ring-indigo-500 shadow-2xs",
      wave:
        "bg-gradient-to-r from-blue-600 via-indigo-600 to-purple-600 text-white hover:brightness-110 active:scale-[0.98] shadow-sm focus:ring-indigo-500",
      outline:
        "border border-slate-200 bg-white text-slate-600 hover:text-slate-900 hover:bg-slate-50 hover:border-slate-300 focus:ring-indigo-500 shadow-2xs",
      ghost:
        "text-slate-600 hover:text-slate-900 hover:bg-slate-100 focus:ring-indigo-500",
    };

    const sizeStyles = {
      sm: "min-h-[34px] text-xs px-3 py-1.5 gap-1.5",
      md: "min-h-[42px] text-sm px-4 py-2 gap-2",
      lg: "min-h-[48px] text-sm sm:text-base px-6 py-3 gap-2.5 font-bold",
    };

    return (
      <button
        ref={ref}
        disabled={disabled || isLoading}
        className={cn(baseStyles, variantStyles[variant], sizeStyles[size], className)}
        {...props}
      >
        {isLoading ? (
          <Loader2 className="w-4 h-4 animate-spin text-current flex-shrink-0" />
        ) : (
          leftIcon && <span className="flex-shrink-0 inline-flex items-center">{leftIcon}</span>
        )}
        <span>{children}</span>
        {!isLoading && rightIcon && (
          <span className="flex-shrink-0 inline-flex items-center">{rightIcon}</span>
        )}
      </button>
    );
  }
);

Button.displayName = "Button";
export default Button;
