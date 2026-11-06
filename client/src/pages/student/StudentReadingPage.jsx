import { useMemo } from "react";
import { LayoutGrid, List } from "lucide-react";
import { motion } from "framer-motion";
import useLocalStorageState from "../../hooks/useLocalStorageState";
import { useLanguage } from "../../context/LanguageContext";
import { studentTranslations } from "../../data/studentTranslations";
import StudentLibraryCard from "../../components/student/StudentLibraryCard";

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
          <StudentLibraryCard key={section.title} section={section} viewMode={viewMode} />
        ))}
      </div>
    </div>
  );
}

export default Page;
