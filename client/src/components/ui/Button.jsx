import React, { forwardRef } from "react";
import MagneticButton from "./MagneticButton";

const SIZES = {
  sm: "px-3 py-1.5 text-xs font-semibold uppercase tracking-[0.12em]",
  md: "px-5 py-2.5 text-sm font-semibold tracking-normal",
  lg: "px-7 py-3.5 text-base font-semibold tracking-normal",
};

const VARIANTS = {
  primary:
    "emerald-gradient-fill border border-emerald-300/20 text-white shadow-[0_14px_28px_-26px_rgba(16,185,129,0.35)] hover:brightness-105 active:scale-[0.98]",
  secondary:
    "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 hover:border-slate-400 active:scale-[0.98]",
  danger:
    "border border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-100 hover:border-rose-300 active:scale-[0.98]",
  ghost:
    "border border-transparent bg-transparent text-slate-600 hover:bg-slate-100 hover:text-slate-900 active:scale-[0.98]",
};

export const Button = forwardRef(function Button(
  {
    children,
    size = "md",
    variant = "primary",
    isLoading = false,
    loadingText,
    disabled = false,
    isMagnetic = false,
    className = "",
    icon: Icon,
    iconPosition = "left",
    type = "button",
    ...props
  },
  ref
) {
  const sizeClasses = SIZES[size] || SIZES.md;
  const variantClasses = VARIANTS[variant] || VARIANTS.primary;

  const baseClasses =
    "inline-flex items-center justify-center gap-2 rounded-full transition-all duration-200 disabled:cursor-not-allowed disabled:opacity-50 select-none";

  const combinedClasses = `${baseClasses} ${sizeClasses} ${variantClasses} ${className}`.trim();

  const content = (
    <>
      {isLoading ? (
        <span className="inline-block h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
      ) : Icon && iconPosition === "left" ? (
        <Icon className="h-4 w-4 shrink-0" />
      ) : null}
      <span>{isLoading && loadingText ? loadingText : children}</span>
      {!isLoading && Icon && iconPosition === "right" ? (
        <Icon className="h-4 w-4 shrink-0" />
      ) : null}
    </>
  );

  if (isMagnetic) {
    return (
      <MagneticButton
        type={type}
        disabled={disabled || isLoading}
        innerClassName={combinedClasses}
        {...props}
      >
        {content}
      </MagneticButton>
    );
  }

  return (
    <button
      ref={ref}
      type={type}
      disabled={disabled || isLoading}
      className={combinedClasses}
      {...props}
    >
      {content}
    </button>
  );
});

export default Button;
