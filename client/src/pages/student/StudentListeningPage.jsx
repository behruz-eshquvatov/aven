import { useEffect, useMemo, useState } from "react";
import { LayoutGrid, List } from "lucide-react";
import { motion } from "framer-motion";
import useLocalStorageState from "../../hooks/useLocalStorageState";
import { getListeningLibraryStats } from "../../services/studentService";
import { useLanguage } from "../../context/LanguageContext";
import { studentTranslations } from "../../data/studentTranslations";
import StudentLibraryCard from "../../components/student/StudentLibraryCard";

function StudentListeningPage() {
  const { t } = useLanguage();
  const tr = studentTranslations.listening.hub;
  const [viewMode, setViewMode] = useLocalStorageState("student:listening:view-mode", "grid");
  const [testsCount, setTestsCount] = useState(null);
  const [partGroupsCount, setPartGroupsCount] = useState(null);
  const [loadError, setLoadError] = useState("");

  useEffect(() => {
    let isMounted = true;

    async function loadLibraryStats() {
      setLoadError("");

      try {
        const stats = await getListeningLibraryStats({ swr: true });

        if (!isMounted) {
          return;
        }

        setTestsCount(Number(stats?.testsCount) || 0);
        setPartGroupsCount(Number(stats?.partGroupsCount) || 0);
      } catch (nextError) {
        if (!isMounted) {
          return;
        }

        setLoadError(nextError.message || "Failed to load listening library overview.");
      }
    }

    loadLibraryStats();

    return () => {
      isMounted = false;
    };
  }, []);

  const sections = useMemo(
    () => [
      {
        title: t(tr.fullTests.title),
        description:
          testsCount === null
            ? t(tr.fullTests.descriptionDefault)
            : `${testsCount} ${t(tr.fullTests.descriptionWithCount)}`,
        to: "/student/tests/listening/full",
        cta: t(tr.openResources),
      },
      {
        title: t(tr.byPart.title),
        description:
          partGroupsCount === null
            ? t(tr.byPart.descriptionDefault)
            : `${partGroupsCount} ${t(tr.byPart.descriptionWithCount)}`,
        to: "/student/tests/listening/by-part",
        cta: t(tr.openResources),
      },
      {
        title: t(tr.multipleChoice.title),
        description: t(tr.multipleChoice.description),
        to: "/student/tests/listening/multiple_choice",
        cta: t(tr.openResources),
      },
      {
        title: t(tr.matching.title),
        description: t(tr.matching.description),
        to: "/student/tests/listening/matching",
        cta: t(tr.openResources),
      },
      {
        title: t(tr.gapFill.title),
        description: t(tr.gapFill.description),
        to: "/student/tests/listening/gap_fill",
        cta: t(tr.openResources),
      },
      {
        title: t(tr.mapDiagram.title),
        description: t(tr.mapDiagram.description),
        to: "/student/tests/listening/map_diagram_labeling",
        cta: t(tr.openResources),
      },
    ],
    [partGroupsCount, testsCount, t, tr],
  );

  const viewButtons = [
    { key: "list", icon: List },
    { key: "grid", icon: LayoutGrid },
  ];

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
                    layoutId="listening-view-switch"
                    transition={{ type: "spring", stiffness: 420, damping: 32 }}
                  />
                ) : null}
                <Icon className="relative z-10 h-4 w-4" />
              </motion.button>
            );
          })}
        </motion.div>
      </header>

      {loadError ? <p className="text-sm text-rose-600">{loadError}</p> : null}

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

export default StudentListeningPage;
