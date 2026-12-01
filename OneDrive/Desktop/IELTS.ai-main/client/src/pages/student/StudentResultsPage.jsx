import { useEffect, useMemo, useState } from "react";
import { History } from "lucide-react";
import { apiRequest } from "../../lib/apiClient";
import ResultsFilterTabs from "../../components/student/results/ResultsFilterTabs";
import ResultGroupCard from "../../components/student/results/ResultGroupCard";
import { ResultsSkeleton } from "../../components/ui/Skeleton";
import { useLanguage } from "../../context/LanguageContext";
import { studentTranslations } from "../../data/studentTranslations";
import {
  formatCompletionDateGroup,
  getCompletionDateKey,
} from "../../components/student/results/resultsUtils";

const FILTER_ORDER = [
  "all",
  "writing_task1",
  "writing_task2",
  "reading_full_test",
  "listening_full_test",
  "part_by_part",
  "question_type_task",
];

const HIDDEN_FILTER_KEYS = new Set([
  "reading_question_task",
  "listening_question_task",
]);

function StudentResultsPage() {
  const { t, language } = useLanguage();
  const tr = studentTranslations.resultsPage;
  const [activeFilter, setActiveFilter] = useState("all");
  const [filters, setFilters] = useState([]);
  const [groups, setGroups] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState("");

  useEffect(() => {
    let isMounted = true;

    async function loadResultsGroups() {
      setIsLoading(true);
      setErrorMessage("");

      try {
        const response = await apiRequest(
          `/students/me/results?category=${encodeURIComponent(activeFilter)}`,
        );
        if (!isMounted) {
          return;
        }

        setFilters(Array.isArray(response?.filters) ? response.filters : []);
        setGroups(Array.isArray(response?.groups) ? response.groups : []);
      } catch (error) {
        if (!isMounted) {
          return;
        }
        setErrorMessage(error?.message || t(tr.empty.errorDefault));
        setGroups([]);
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    }

    void loadResultsGroups();

    return () => {
      isMounted = false;
    };
  }, [activeFilter, t, tr.empty.errorDefault]);

  const orderedFilters = useMemo(() => {
    const visibleFilters = (Array.isArray(filters) ? filters : []).filter(
      (item) => !HIDDEN_FILTER_KEYS.has(String(item?.key || "")),
    );

    const mapByKey = new Map(
      visibleFilters.map((item) => [String(item?.key || ""), item]),
    );

    const prioritized = FILTER_ORDER.map((key) => {
      const existing = mapByKey.get(key);
      const translatedLabel = tr.filterLabels[key] ? t(tr.filterLabels[key]) : undefined;
      return (
        existing
          ? { ...existing, label: translatedLabel || existing.label }
          : { key, label: translatedLabel || key.toUpperCase(), count: 0 }
      );
    });
    const extras = visibleFilters
      .filter((item) => !FILTER_ORDER.includes(String(item?.key || "")))
      .map((item) => {
        const translatedLabel = tr.filterLabels[item?.key] ? t(tr.filterLabels[item.key]) : undefined;
        return translatedLabel ? { ...item, label: translatedLabel } : item;
      });
    return [...prioritized, ...extras];
  }, [filters, t, tr.filterLabels]);

  const groupedResults = useMemo(() => {
    const sortedGroups = [...groups].sort((first, second) => {
      const firstTime = new Date(first?.latestSubmittedAt || 0).valueOf();
      const secondTime = new Date(second?.latestSubmittedAt || 0).valueOf();
      return (Number.isFinite(secondTime) ? secondTime : 0) - (Number.isFinite(firstTime) ? firstTime : 0);
    });

    return sortedGroups.reduce((collection, group) => {
      const dateKey = getCompletionDateKey(group?.latestSubmittedAt);
      const existing = collection.find((item) => item.dateKey === dateKey);

      if (existing) {
        existing.groups.push(group);
        return collection;
      }

      collection.push({
        dateKey,
        label: formatCompletionDateGroup(group?.latestSubmittedAt, { t, trDates: tr.dates, language }),
        groups: [group],
      });
      return collection;
    }, []);
  }, [groups, t, tr.dates, language]);

  return (
    <div className="space-y-5">
      <header>
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-500">
          {t(tr.header)}
        </p>
      </header>

      <ResultsFilterTabs
        activeKey={activeFilter}
        filters={orderedFilters}
        onChange={setActiveFilter}
      />

      {isLoading ? (
        <ResultsSkeleton />
      ) : null}

      {errorMessage ? (
        <div className="border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {errorMessage}
        </div>
      ) : null}

      {!isLoading && !errorMessage && groups.length === 0 ? (
        <div className="space-y-3 border border-slate-200 bg-white px-5 py-8 text-center">
          <History className="mx-auto h-8 w-8 text-slate-400" />
          <p className="text-base font-semibold text-slate-900">{t(tr.empty.title)}</p>
          <p className="text-sm text-slate-600">
            {t(tr.empty.description)}
          </p>
        </div>
      ) : null}

      {!isLoading && !errorMessage && groupedResults.length > 0 ? (
        <section className="space-y-6">
          {groupedResults.map((resultGroup) => (
            <div className="space-y-3" key={resultGroup.dateKey}>
              <h2 className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
                {resultGroup.label}
              </h2>
              <div className="space-y-4">
                {resultGroup.groups.map((group) => (
                  <ResultGroupCard
                    group={group}
                    key={group?.taskGroupId || `${group?.taskType || "task"}-${group?.taskRefId || "item"}`}
                  />
                ))}
              </div>
            </div>
          ))}
        </section>
      ) : null}
    </div>
  );
}

export default StudentResultsPage;
