/**
 * Global SectionEyebrow component.
 * Used for section subtitles, library headers, and modal category labels across the platform.
 * Ensures consistent uppercase tracking, typography, and color styling everywhere.
 */
export default function SectionEyebrow({
  children,
  className = "",
  as: Component = "p",
  variant = "slate",
  ...rest
}) {
  const variantClasses = {
    slate: "text-slate-600",
    muted: "text-slate-500",
    light: "text-slate-400",
    white: "text-white/60",
    emerald: "text-emerald-700",
  };

  const selectedColor = variantClasses[variant] || variantClasses.slate;

  return (
    <Component
      className={`text-xs font-semibold uppercase tracking-[0.26em] ${selectedColor} ${className}`}
      {...rest}
    >
      {children}
    </Component>
  );
}
