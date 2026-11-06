import { useEffect, useRef } from "react";
import { ChevronRight } from "lucide-react";
import MagneticButton from "../ui/MagneticButton";

/**
 * Universal Library Resource Card component.
 * Used identically across:
 * - StudentListeningPage (Listening Library)
 * - StudentReadingPage (Reading Library)
 * - StudentWritingTask1Page (Writing Task 1 Library)
 * - StudentWritingTask2Page (Writing Task 2 Library)
 *
 * Any future visual or interactive changes to library cards will apply everywhere instantly.
 */
export default function StudentLibraryCard({ section, viewMode = "grid" }) {
  const cardRef = useRef(null);

  useEffect(() => {
    const handlePointerMove = (event) => {
      if (!cardRef.current) return;
      const rect = cardRef.current.getBoundingClientRect();
      const x = event.clientX - rect.left;
      const y = event.clientY - rect.top;
      cardRef.current.style.setProperty("--card-x", `${x}px`);
      cardRef.current.style.setProperty("--card-y", `${y}px`);
    };

    window.addEventListener("pointermove", handlePointerMove, { passive: true });
    return () => window.removeEventListener("pointermove", handlePointerMove);
  }, []);

  return (
    <div
      ref={cardRef}
      className="group/library-card relative z-0 overflow-visible bg-slate-200 p-[1.5px] transition-colors duration-600 cursor-default"
      style={{
        backgroundImage:
          "radial-gradient(480px circle at var(--card-x, 50%) var(--card-y, 50%), rgba(16,185,129,1), transparent 68%), radial-gradient(760px circle at var(--card-x, 50%) var(--card-y, 50%), rgba(16,185,129,0.14), transparent 62%)",
      }}
    >
      <div
        className={`relative flex justify-center h-full flex-col overflow-hidden bg-[#f7f4ef] ${
          viewMode === "grid" ? "aspect-auto sm:aspect-square p-5 sm:p-6" : "min-h-[140px] px-5 sm:px-6 py-4"
        }`}
      >
        <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-emerald-300/45 to-transparent opacity-0 transition-opacity duration-500 group-hover/library-card:opacity-100" />

        {viewMode === "grid" ? (
          <div className="relative z-10 flex-1">
            <h3 className="text-xl sm:text-[1.4rem] font-semibold leading-[1.25] tracking-[-0.03em] text-slate-900">
              {section.title}
            </h3>
            <p className="mt-3 sm:mt-4 text-sm sm:text-[1rem] font-normal leading-relaxed tracking-[-0.02em] text-slate-700 transition-colors duration-300 group-hover/library-card:text-slate-900">
              {section.description}
            </p>
          </div>
        ) : (
          <div className="relative z-10 flex flex-col sm:flex-row w-full sm:items-center gap-4 sm:gap-6">
            <div className="w-full sm:max-w-[70%]">
              <h3 className="text-xl sm:text-[1.4rem] font-semibold leading-[1.25] tracking-[-0.03em] text-slate-900">
                {section.title}
              </h3>
              <p className="mt-2 sm:mt-4 text-sm sm:text-[1rem] font-normal leading-relaxed tracking-[-0.02em] text-slate-700 transition-colors duration-300 group-hover/library-card:text-slate-900">
                {section.description}
              </p>
            </div>
            <div className="mt-2 sm:mt-0 flex w-full sm:w-auto sm:ml-auto items-center justify-start sm:justify-end">
              <MagneticButton
                to={section.to}
                disableGlow
                className="w-full sm:w-auto rounded-full"
                innerClassName="emerald-gradient-fill inline-flex w-full sm:w-auto sm:min-w-32 items-center justify-center gap-2 rounded-full border border-emerald-300/20 px-5 py-2.5 sm:py-3 text-sm font-semibold text-white shadow-[0_18px_45px_-28px_rgba(16,185,129,0.72)] transition-shadow duration-300 group-hover/library-card:shadow-[0_22px_55px_-30px_rgba(16,185,129,0.82)]"
              >
                {section.cta}
                <ChevronRight className="h-4 w-4 transition-transform duration-300 group-hover/library-card:translate-x-1" />
              </MagneticButton>
            </div>
          </div>
        )}

        {viewMode === "grid" ? (
          <div className="relative z-10 mt-6 sm:mt-8 border-t border-slate-200/80 pt-4">
            <div className="flex justify-end">
              <MagneticButton
                to={section.to}
                disableGlow
                className="w-full sm:w-auto rounded-full"
                innerClassName="emerald-gradient-fill inline-flex w-full sm:w-auto sm:min-w-32 items-center justify-center gap-2 rounded-full border border-emerald-300/20 px-5 py-2.5 sm:py-3 text-sm font-semibold text-white shadow-[0_18px_45px_-28px_rgba(16,185,129,0.72)] transition-shadow duration-300 group-hover/library-card:shadow-[0_22px_55px_-30px_rgba(16,185,129,0.82)]"
              >
                {section.cta}
                <ChevronRight className="h-4 w-4 transition-transform duration-300 group-hover/library-card:translate-x-1" />
              </MagneticButton>
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
}
