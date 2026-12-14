import React from "react";

export interface LogoMarkProps {
  className?: string;
  size?: "sm" | "md" | "lg" | number | string;
  showText?: boolean;
}

export const LogoMark: React.FC<LogoMarkProps> = ({ className = "h-9 w-auto" }) => (
  <img src="/logo.png" alt="AdVisor Logo" className={`${className} object-contain`} />
);

export default LogoMark;
