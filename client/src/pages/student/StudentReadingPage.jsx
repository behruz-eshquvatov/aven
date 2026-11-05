import { useEffect, useMemo, useRef } from "react";
import { ChevronRight, LayoutGrid, List } from "lucide-react";
import MagneticButton from "../../components/ui/MagneticButton";
import { motion } from "framer-motion";
import useLocalStorageState from "../../hooks/useLocalStorageState";
import { useLanguage } from "../../context/LanguageContext";
import { studentTranslations } from "../../data/studentTranslations";

function ResourceCard({ section, viewMode }) {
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
      className="group/resource-card relative z-0 overflow-visible bg-slate-200 p-[1.5px] transition-colors duration-600 cursor-default"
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
        <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-emerald-300/45 to-transparent opacity-0 transition-opacity duration-500 group-hover/resource-card:opacity-100" />

        {viewMode === "grid" ? (
          <div className="relative z-10 flex-1">
            <h3 className="text-xl sm:text-[1.4rem] font-medium leading-[1.25] tracking-[-0.03em] text-slate-900">
              {section.title}
            </h3>
            <p className="mt-3 sm:mt-4 text-sm sm:text-[1rem] font-medium leading-relaxed tracking-[-0.02em] text-slate-700 transition-colors duration-300 group-hover/resource-card:text-slate-900">
              {section.description}
            </p>
          </div>
        ) : (
          <div className="relative z-10 flex flex-col sm:flex-row w-full sm:items-center gap-4 sm:gap-6">
            <div className="w-full sm:max-w-[70%]">
              <h3 className="text-xl sm:text-[1.4rem] font-medium leading-[1.25] tracking-[-0.03em] text-slate-900">
                {section.title}
              </h3>
              <p className="mt-2 sm:mt-4 text-sm sm:text-[1rem] font-medium leading-relaxed tracking-[-0.02em] text-slate-700 transition-colors duration-300 group-hover/resource-card:text-slate-900">
                {section.description}
              </p>
            </div>
            <div className="mt-2 sm:mt-0 flex w-full sm:w-auto sm:ml-auto items-center justify-start sm:justify-end">
              <MagneticButton
                to={section.to}
                disableGlow
                className="w-full sm:w-auto rounded-full"
                innerClassName="emerald-gradient-fill inline-flex w-full sm:w-auto sm:min-w-32 items-center justify-center gap-2 rounded-full border border-emerald-300/20 px-5 py-2.5 sm:py-3 text-sm font-semibold text-white shadow-[0_18px_45px_-28px_rgba(16,185,129,0.72)] transition-shadow duration-300 group-hover/resource-card:shadow-[0_22px_55px_-30px_rgba(16,185,129,0.82)]"
              >
                {section.cta}
                <ChevronRight className="h-4 w-4 transition-transform duration-300 group-hover/resource-card:translate-x-1" />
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
                innerClassName="emerald-gradient-fill inline-flex w-full sm:w-auto sm:min-w-32 items-center justify-center gap-2 rounded-full border border-emerald-300/20 px-5 py-2.5 sm:py-3 text-sm font-semibold text-white shadow-[0_18px_45px_-28px_rgba(16,185,129,0.72)] transition-shadow duration-300 group-hover/resource-card:shadow-[0_22px_55px_-30px_rgba(16,185,129,0.82)]"
              >
                {section.cta}
                <ChevronRight className="h-4 w-4 transition-transform duration-300 group-hover/resource-card:translate-x-1" />
              </MagneticButton>
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
}

function Page() {
  const { t } = useLanguage();
  const tr = studentTranslations.reading.hub;
  const [viewMode, setViewMode] = useLocalStorageState("student:reading:view-mode", "grid");
  const viewButtons = [
    { key: "list", icon: List },
    { key: "grid", icon: LayoutGrid },
  ];

  const sections = useMemo(
    () => [
      {
        title: t(tr.fullPassages.title),
        description: t(tr.fullPassages.description),
        to: "/student/tests/reading/full",
        cta: t(tr.openResources),
      },
      {
        title: t(tr.byPassage.title),
        description: t(tr.byPassage.description),
        to: "/student/tests/reading/by-passage",
        cta: t(tr.openResources),
      },
      {
        title: t(tr.multipleChoice.title),
        description: t(tr.multipleChoice.description),
        to: "/student/tests/reading/multiple_choice",
        cta: t(tr.openResources),
      },
      {
        title: t(tr.binaryJudgement.title),
        description: t(tr.binaryJudgement.description),
        to: "/student/tests/reading/binary_judgement",
        cta: t(tr.openResources),
      },
      {
        title: t(tr.matching.title),
        description: t(tr.matching.description),
        to: "/student/tests/reading/matching",
        cta: t(tr.openResources),
      },
      {
        title: t(tr.gapFill.title),
        description: t(tr.gapFill.description),
        to: "/student/tests/reading/gap_fill",
        cta: t(tr.openResources),
      },
      {
        title: t(tr.shortAnswer.title),
        description: t(tr.shortAnswer.description),
        to: "/student/tests/reading/short_answer",
        cta: t(tr.openResources),
      },
      {
        title: t(tr.diagramLabeling.title),
        description: t(tr.diagramLabeling.description),
        to: "/student/tests/reading/diagram_labeling",
        cta: t(tr.openResources),
      },
    ],
    [t, tr]
  );

  return (
    <div className="space-y-8">
      <header className="flex items-center justify-between">
        <p className="text-xs font-semibold uppercase tracking-[0.26em] text-slate-600">
          {t(tr.libraryTitle)}
        </p>
        <motion.div
          layout
          className="relative hidden items-center rounded-full border border-slate-200 bg-white p-1 shadow-[0_18px_40px_-32px_rgba(15,23,42,0.25)] lg:flex"
          transition={{ type: "spring", stiffness: 420, damping: 32 }}
        >
          {viewButtons.map((item) => {
            const Icon = item.icon;
            const isActive = viewMode === item.key;

            return (
              <motion.button
                layout
                className={`relative z-10 inline-flex h-11 w-11 items-center justify-center rounded-full transition-colors duration-300 ${
                  isActive ? "text-white" : "text-slate-500 hover:text-slate-900"
                }`}
                key={item.key}
                onClick={() => setViewMode(item.key)}
                transition={{ type: "spring", stiffness: 420, damping: 32 }}
                type="button"
              >
                {isActive ? (
                  <motion.span
                    className="absolute inset-0 rounded-full bg-slate-900"
                    layoutId="resource-view-switch"
                    transition={{ type: "spring", stiffness: 420, damping: 32 }}
                  />
                ) : null}
                <Icon className="relative z-10 h-4 w-4" />
              </motion.button>
            );
          })}
        </motion.div>
      </header>

      <div
        className={`grid gap-4 ${
          viewMode === "grid" ? "md:grid-cols-2 xl:grid-cols-3" : "grid-cols-1"
        }`}
      >
        {sections.map((section) => (
          <ResourceCard key={section.title} section={section} viewMode={viewMode} />
        ))}
      </div>
    </div>
  );
}

export default Page;
