import { forwardRef, useState } from "react";
import { Eye, EyeOff } from "lucide-react";

/**
 * Global standardized AppInput component.
 * Features:
 * - Square angular styling (rounded-none, border border-slate-200 bg-white)
 * - Emerald focus border (focus:border-emerald-300 outline-none)
 * - Automatic show/hide password toggle button when type === "password"
 * - Unified typography, padding and transitions
 */
export const AppInput = forwardRef(function AppInput(
  {
    type = "text",
    className = "",
    containerClassName = "",
    placeholder,
    value,
    onChange,
    disabled = false,
    autoFocus = false,
    ...rest
  },
  ref
) {
  const [showPassword, setShowPassword] = useState(false);
  const isPassword = type === "password";
  const resolvedType = isPassword ? (showPassword ? "text" : "password") : type;

  const baseInputClasses =
    "w-full rounded-none border border-slate-200 bg-white px-4 py-3 text-sm text-slate-900 outline-none transition-colors duration-200 placeholder:text-slate-400 focus:border-emerald-300 disabled:cursor-not-allowed disabled:bg-slate-50 disabled:text-slate-500";

  if (!isPassword) {
    return (
      <input
        ref={ref}
        type={resolvedType}
        value={value}
        onChange={onChange}
        disabled={disabled}
        autoFocus={autoFocus}
        placeholder={placeholder}
        className={`${baseInputClasses} ${className}`}
        {...rest}
      />
    );
  }

  return (
    <div className={`relative ${containerClassName}`}>
      <input
        ref={ref}
        type={resolvedType}
        value={value}
        onChange={onChange}
        disabled={disabled}
        autoFocus={autoFocus}
        placeholder={placeholder}
        className={`${baseInputClasses} pr-11 ${className}`}
        {...rest}
      />
      <button
        type="button"
        disabled={disabled}
        onClick={() => setShowPassword((prev) => !prev)}
        className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 transition-colors p-1 disabled:opacity-50"
        aria-label={showPassword ? "Hide password" : "Show password"}
      >
        {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
      </button>
    </div>
  );
});

export default AppInput;
