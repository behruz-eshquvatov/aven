import { useEffect, useMemo, useState } from "react";
import { LayoutGrid, List } from "lucide-react";
import { motion } from "framer-motion";
import { LibraryGridSkeleton } from "../../components/ui/Skeleton";
import useLocalStorageState from "../../hooks/useLocalStorageState";
import { apiRequest } from "../../lib/apiClient";
import { useLanguage } from "../../context/LanguageContext";
import { studentTranslations } from "../../data/studentTranslations";
import StudentLibraryCard from "../../components/student/StudentLibraryCard";

const ESSAY_SECTION_KEYS = [
  "opinion",
  "discussion",
  "advantages_disadvantages",
  "problem_solution",
  "direct_question",
  "two_part_question",
  "unknown",
];

function normalizeText(value) {
  return String(value || "").trim();
}

function StudentWritingTask2Page() {
  const { t } = useLanguage();
  const tr = studentTranslations.writing.hub2;
  const commonTr = studentTranslations.reading.hub;

  const [viewMode, setViewMode] = useLocalStorageState("student:writing-task2:view-mode", "grid");
  const [items, setItems] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let isMounted = true;

    async function loadItems() {
      setIsLoading(true);
      setError("");

      try {
        const response = await apiRequest("/writing-task2/items?status=published&limit=100", {});

        if (!isMounted) {
          return;
        }

        setItems(Array.isArray(response?.items) ? response.items : []);
      } catch (nextError) {
        if (!isMounted) {
          return;
        }

        setError(nextError.message || t(studentTranslations.writing.typePage.loadError) || "Failed to load Writing Task 2 sections.");
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    }

    loadItems();

    return () => {
      isMounted = false;
    };
  }, [t]);

  const itemsCountByType = useMemo(() => {
    const counter = new Map();
    items.forEach((item) => {
      const key = normalizeText(item?.essayType).toLowerCase();
      if (!key) {
        return;
      }

      counter.set(key, (counter.get(key) || 0) + 1);
    });

    return counter;
  }, [items]);

  const sections = useMemo(
    () =>
      ESSAY_SECTION_KEYS.map((key) => {
        const typeMeta = tr.types[key] || {
          title: { en: key, uz: key, "uz-latn": key, ru: key },
          description: { en: "", uz: "", "uz-latn": "", ru: "" },
        };
        const title = t(typeMeta.title);
        const description = t(typeMeta.description);
        const count = Number(itemsCountByType.get(key) || 0);

        return {
          title,
          description:
            count > 0
              ? `${description} (${count})`
              : description,
          to: `/student/tests/writingTask2/type/${encodeURIComponent(key)}`,
          cta: t(commonTr.openResources),
        };
      }),
    [itemsCountByType, t, tr.types, commonTr.openResources],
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
                    layoutId="writing-task2-view-switch"
                    transition={{ type: "spring", stiffness: 420, damping: 32 }}
                  />
                ) : null}
                <Icon className="relative z-10 h-4 w-4" />
              </motion.button>
            );
          })}
        </motion.div>
      </header>

      {isLoading ? <LibraryGridSkeleton /> : null}
      {error ? <p className="text-sm text-rose-600">{error}</p> : null}

      {!isLoading ? (
        <div
          className={`grid gap-4 ${
            viewMode === "grid" ? "md:grid-cols-2 xl:grid-cols-3" : "grid-cols-1"
          }`}
        >
          {sections.map((section) => (
            <StudentLibraryCard key={section.title} section={section} viewMode={viewMode} />
          ))}
        </div>
      ) : null}
    </div>
  );
}

export default StudentWritingTask2Page;
