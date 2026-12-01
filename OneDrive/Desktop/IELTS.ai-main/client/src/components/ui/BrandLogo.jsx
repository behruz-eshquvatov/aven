import React from "react";

export function BrandLogo({ className = "h-8 w-auto", variant = "dark", alt = "AVEN" }) {
  const src = variant === "white" ? "/logo-white.png?v=2" : "/logo.png?v=2";
  return (
    <img
      src={src}
      alt={alt}
      className={`object-contain select-none ${className}`}
      loading="eager"
    />
  );
}

export function BrandMark({ className = "h-8 w-auto", variant = "dark", alt = "AVEN" }) {
  const src = variant === "white" ? "/logo-mark-white.png?v=2" : "/logo-mark.png?v=2";
  return (
    <img
      src={src}
      alt={alt}
      className={`object-contain object-center select-none ${className}`}
      loading="eager"
    />
  );
}

export default BrandLogo;
