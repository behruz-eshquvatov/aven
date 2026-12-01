import { LayoutGroup } from "framer-motion";
import { useEffect, useMemo, useState } from "react";
import StudentTodayTasks from "../../components/student/StudentTodayTasks";
import { getDailyTasks } from "../../services/studentService";
import { useLanguage } from "../../context/LanguageContext";
import { studentTranslations } from "../../data/studentTranslations";

function RollingLabel({ label, active }) {
  return (
    <span className="relative block h-[1.2rem] overflow-hidden">
      <span
        className={`flex flex-col transition-transform duration-300 ease-out group-hover/filter:-translate-y-1/2 ${
          active ? "-translate-y-1/2" : "translate-y-0"
        }`}
      >
        <span className="h-[1.2rem]">{label}</span>
        <span className="h-[1.2rem] text-slate-950">{label}</span>
      </span>
    </span>
  );
}

function StudentDailyTasksPage() {
  const { t } = useLanguage();
  const filtersDict = studentTranslations.dailyTasksPage.filters;

  const filters = useMemo(
    () => [
      { key: "All", label: t(filtersDict.all) },
      { key: "Completed", label: t(filtersDict.completed) },
    ],
    [t, filtersDict]
  );

  const [activeFilterKey, setActiveFilterKey] = useState("All");
  const [isCompact, setIsCompact] = useState(false);
  const [units, setUnits] = useState([]);
  const [isLoadingUnits, setIsLoadingUnits] = useState(true);
  const [unitsError, setUnitsError] = useState("");

  useEffect(() => {
    function handleScroll() {
      setIsCompact(window.scrollY > 0);
    }

    handleScroll();
    window.addEventListener("scroll", handleScroll, { passive: true });
    window.addEventListener("resize", handleScroll);
    return () => {
      window.removeEventListener("scroll", handleScroll);
      window.removeEventListener("resize", handleScroll);
    };
  }, []);

  useEffect(() => {
    let isMounted = true;

    const loadUnits = async () => {
      setUnitsError("");
      setIsLoadingUnits(true);
      try {
        const response = await getDailyTasks({ swr: true });
        if (!isMounted) {
          return;
        }
        setUnits(Array.isArray(response?.units) ? response.units : []);
      } catch (error) {
        if (!isMounted) {
          return;
        }
        setUnitsError(error?.message || "Failed to load daily tasks.");
      } finally {
        if (isMounted) {
          setIsLoadingUnits(false);
        }
      }
    };

    void loadUnits();

    return () => {
      isMounted = false;
    };
  }, []);

  return (
    <div className="space-y-4 pt-16">
      <LayoutGroup>
        <div
          className={`fixed left-20 right-0 top-16 z-20 px-6 transition-all duration-200 ease-out lg:px-10 ${
            isCompact
              ? "py-3 border-b border-slate-200 bg-[#fbf8f2]"
              : "py-5 border-b border-transparent bg-transparent"
          }`}
        >
          <div className="mx-auto flex w-full max-w-7xl flex-wrap gap-2">
            {filters.map((filter) => {
              const isActive = activeFilterKey === filter.key;
              return (
                <button
                  className={`group/filter relative rounded-none border border-transparent px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] transition-colors ${
                    isActive ? "text-slate-950" : "text-slate-600 hover:text-slate-950"
                  }`}
                  key={filter.key}
                  type="button"
                  onClick={() => setActiveFilterKey(filter.key)}
                >
                  <RollingLabel active={isActive} label={filter.label} />
                  {isActive ? (
                    <span className="absolute inset-x-3 bottom-0 h-px rounded-full bg-slate-950" />
                  ) : null}
                </button>
              );
            })}
          </div>
        </div>
      </LayoutGroup>

      <StudentTodayTasks
        showHeader={false}
        showAllLink={false}
        activeFilter={activeFilterKey}
        unitsData={units}
        isLoadingData={isLoadingUnits}
        errorData={unitsError}
      />
    </div>
  );
}

export default StudentDailyTasksPage;
