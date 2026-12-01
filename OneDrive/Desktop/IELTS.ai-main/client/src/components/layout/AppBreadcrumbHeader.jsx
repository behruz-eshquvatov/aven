import { Link } from "react-router-dom";
import { ChevronRight } from "lucide-react";

export default function AppBreadcrumbHeader({ items = [], segments = [] }) {
  // Normalize items: can be array of strings or array of { label, to }
  const normalizedItems = (items.length > 0 ? items : segments)
    .map((item) => {
      if (typeof item === "string") {
        const trimmed = item.trim();
        return trimmed ? { label: trimmed, to: null } : null;
      }
      if (item && typeof item === "object") {
        const label = String(item.label || "").trim();
        return label ? { label, to: item.to || null } : null;
      }
      return null;
    })
    .filter(Boolean);

  return (
    <nav
      aria-label="Page breadcrumb"
      className="flex min-w-0 items-center gap-1.5 sm:gap-2 text-sm font-medium text-slate-600"
    >
      {normalizedItems.map((item, index) => {
        const isLast = index === normalizedItems.length - 1;
        const isFirst = index === 0 && normalizedItems.length > 1;

        return (
          <span
            className={`flex min-w-0 items-center gap-1.5 sm:gap-2 ${
              isFirst ? "hidden sm:inline-flex" : ""
            }`}
            key={`${item.label}-${index}`}
          >
            {index > 0 ? (
              <ChevronRight
                className={`h-4 w-4 shrink-0 text-slate-400 ${
                  index === 1 ? "hidden sm:block" : ""
                }`}
              />
            ) : null}
            {item.to && !isLast ? (
              <Link
                to={item.to}
                className="truncate text-slate-600 transition-colors hover:text-emerald-700 hover:underline"
              >
                {item.label}
              </Link>
            ) : (
              <span
                className={`truncate ${
                  isLast ? "font-semibold text-slate-900" : "text-slate-600"
                }`}
              >
                {item.label}
              </span>
            )}
          </span>
        );
      })}
    </nav>
  );
}
