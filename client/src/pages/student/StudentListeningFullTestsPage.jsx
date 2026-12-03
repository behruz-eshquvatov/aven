import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ChevronLeft, Headphones, Lock } from "lucide-react";
import PracticeTipsCarousel from "../../components/student/PracticeTipsCarousel";
import { LibraryListSkeleton } from "../../components/ui/Skeleton";
import {
  getListeningFullTests,
  prefetchListeningFullTest,
} from "../../services/studentService";
import { useLanguage } from "../../context/LanguageContext";
import { studentTranslations } from "../../data/studentTranslations";

function toReadableLabel(value) {
  const safe = String(value || "").trim();
  if (!safe) {
    return "Unknown";
  }

  return safe
    .replace(/[_-]+/g, " ")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function StudentListeningFullTestsPage() {
  const { t } = useLanguage();
  const tr = studentTranslations.listening.fullTestsPage;
  const trStatus = studentTranslations.exam.status;
  const [tests, setTests] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");

  const fullTestTips = useMemo(
    () => tr.tips.map((tip) => t(tip)),
    [t, tr.tips],
  );

  useEffect(() => {
    let isMounted = true;

    async function loadTests() {
      setIsLoading(true);
      setError("");

      try {
        const response = await getListeningFullTests({ force: true });
        if (!isMounted) {
          return;
        }

        const nextTests = Array.isArray(response?.tests) ? response.tests : [];
        setTests(nextTests);
        const firstUnlocked = nextTests.find((item) => {
          const progressStatus = String(item?.progressStatus || item?.progression?.status || "available")
            .trim()
            .toLowerCase();
          return progressStatus !== "locked" && item?._id;
        });
        if (firstUnlocked?._id) {
          void prefetchListeningFullTest(firstUnlocked._id);
        }
      } catch (nextError) {
        if (!isMounted) {
          return;
        }

        setError(nextError.message || t(tr.loadError));
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    }

    loadTests();

    return () => {
      isMounted = false;
    };
  }, [t, tr.loadError]);

  return (
    <div className="space-y-8 pt-2 sm:pt-4">
      <header>
        <Link
          className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.2em] text-slate-500 transition hover:text-slate-900"
          to="/student/tests/listening"
        >
          <ChevronLeft className="h-4 w-4" />
          {t(tr.backToLibrary)}
        </Link>
      </header>

      <PracticeTipsCarousel tips={fullTestTips} />

      {isLoading ? <LibraryListSkeleton /> : null}
      {error ? <p className="text-sm text-rose-600">{error}</p> : null}

      {!isLoading && !error ? (
        <section className="space-y-3">
          {tests.map((test) => {
            const progressStatus = String(test?.progressStatus || test?.progression?.status || "available")
              .trim()
              .toLowerCase();
            const isLocked = progressStatus === "locked";

            if (isLocked) {
              return (
                <div
                  key={test._id}
                  className="flex min-h-[104px] cursor-not-allowed items-center gap-4 rounded-none border border-slate-200/80 bg-white/90 px-5 py-5 opacity-80"
                >
                  <span className="flex h-12 w-12 items-center justify-center bg-slate-50 text-slate-500 shadow-sm">
                    <Headphones className="h-4 w-4" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-base font-semibold text-slate-900">{test.title || test._id}</p>
                    <p className="mt-1 truncate text-xs text-slate-500">
                      {toReadableLabel(test.module)} | {test.totalQuestions || 0} {t(trStatus.questions)} | {test.partsCount || 0} {t(trStatus.parts)}
                    </p>
                    <p className="mt-1 truncate text-xs text-slate-500">
                      {t(trStatus.statusLabel)}: {toReadableLabel(test.status)} | {t(trStatus.blocks)}: {test.totalBlocks || 0}
                    </p>
                  </div>
                  <span className="inline-flex min-w-[6.5rem] items-center justify-center gap-1 text-center text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
                    <Lock className="h-3.5 w-3.5" />
                    {t(trStatus.locked)}
                  </span>
                </div>
              );
            }

            return (
              <Link
                key={test._id}
                to={`/student/tests/listening/full/${encodeURIComponent(test._id)}`}
                className="group flex min-h-[104px] items-center gap-4 rounded-none border border-slate-200/80 bg-white/90 px-5 py-5 transition hover:border-emerald-200/80 hover:bg-white"
              >
                <span className="flex h-12 w-12 items-center justify-center bg-slate-50 text-slate-600 shadow-sm transition group-hover:text-emerald-600">
                  <Headphones className="h-4 w-4" />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-base font-semibold text-slate-900">{test.title || test._id}</p>
                  <p className="mt-1 truncate text-xs text-slate-500">
                    {toReadableLabel(test.module)} | {test.totalQuestions || 0} {t(trStatus.questions)} | {test.partsCount || 0} {t(trStatus.parts)}
                  </p>
                  <p className="mt-1 truncate text-xs text-slate-500">
                    {t(trStatus.statusLabel)}: {toReadableLabel(test.status)} | {t(trStatus.blocks)}: {test.totalBlocks || 0}
                  </p>
                </div>
                <span className="relative h-[1.1rem] min-w-[6.5rem] overflow-hidden text-center text-xs font-semibold uppercase tracking-[0.18em] text-emerald-600">
                  <span className="flex flex-col transition-transform duration-300 ease-out group-hover:-translate-y-1/2">
                    <span>{t(trStatus.open)}</span>
                    <span>{t(trStatus.open)}</span>
                  </span>
                </span>
              </Link>
            );
          })}
          {tests.length === 0 ? <p className="text-sm text-slate-600">{t(tr.empty)}</p> : null}
        </section>
      ) : null}
    </div>
  );
}

export default StudentListeningFullTestsPage;
