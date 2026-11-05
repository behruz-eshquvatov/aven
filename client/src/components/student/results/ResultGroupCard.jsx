import { BookOpenText, ClipboardList, Headphones, PenLine } from "lucide-react";
import { Link } from "react-router-dom";
import { formatCompletionTime } from "./resultsUtils";
import { useLanguage } from "../../../context/LanguageContext";
import { studentTranslations } from "../../../data/studentTranslations";

function getGroupTypeMeta(group = {}) {
  const category = String(group?.category || "").toLowerCase();
  const taskType = String(group?.taskType || "").toLowerCase();
  const source = `${category} ${taskType}`;

  if (source.includes("listening")) {
    return { Icon: Headphones };
  }

  if (source.includes("writing")) {
    return { Icon: PenLine };
  }

  if (source.includes("reading")) {
    return { Icon: BookOpenText };
  }

  return { Icon: ClipboardList };
}

function ResultGroupCard({ group }) {
  const { t } = useLanguage();
  const tr = studentTranslations.resultsPage.card;
  const latestAttempt = group?.latestAttempt || null;
  const openRoute = group?.navigation?.route || latestAttempt?.navigation?.route || "/student/results";
  const latestTimeLabel = latestAttempt?.totalTimeSpentLabel || "0m";
  const attemptsCount = Number(group?.attemptsCount ?? group?.attemptCount ?? 0);
  const title = group?.readableTitle || group?.title || t(tr.completedStatus);
  const { Icon } = getGroupTypeMeta(group);

  const reviewLabel = t(tr.review);

  return (
    <article className="rounded-none border border-slate-200/90 bg-white/95 p-3.5 sm:p-5">
      <div className="flex flex-col gap-3 sm:grid sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center sm:gap-4">
        <div className="flex min-w-0 items-start sm:items-center gap-3 sm:gap-4">
          <span className="hidden sm:flex h-14 w-14 shrink-0 items-center justify-center border border-slate-200 bg-slate-50 text-slate-500">
            <Icon className="h-5 w-5" />
          </span>
          <div className="min-w-0 flex-1">
            <div className="flex items-start justify-between gap-2">
              <h2 className="min-w-0 flex-1 truncate text-base sm:text-lg font-semibold leading-6 sm:leading-7 text-slate-800">
                {title}
              </h2>
              <Link
                className="group/review sm:hidden inline-flex shrink-0 items-center justify-center border-none bg-transparent py-0.5 text-xs font-semibold uppercase tracking-[0.16em] text-emerald-600/90 transition-colors duration-300 hover:text-emerald-700"
                to={openRoute}
              >
                {reviewLabel}
              </Link>
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-1.5 sm:gap-2 text-sm text-slate-600">
              <p className="inline-flex items-center gap-1 border border-slate-200/80 bg-white px-2 py-0.5 sm:px-2.5 sm:py-1 text-[0.62rem] sm:text-[0.68rem] font-semibold uppercase tracking-[0.12em] sm:tracking-[0.16em]">
                <span className="text-slate-500">{t(tr.attempts)}</span>
                <span className="font-semibold text-slate-700">{attemptsCount}</span>
              </p>
              <p className="inline-flex items-center gap-1 border border-slate-200/80 bg-white px-2 py-0.5 sm:px-2.5 sm:py-1 text-[0.62rem] sm:text-[0.68rem] font-semibold uppercase tracking-[0.12em] sm:tracking-[0.16em]">
                <span className="text-slate-500">{t(tr.latest)}</span>
                <span className="font-semibold text-slate-700">{group?.latestScoreLabel || t(tr.completedStatus)}</span>
              </p>
              <p className="inline-flex items-center gap-1 border border-slate-200/80 bg-white px-2 py-0.5 sm:px-2.5 sm:py-1 text-[0.62rem] sm:text-[0.68rem] font-semibold uppercase tracking-[0.12em] sm:tracking-[0.16em]">
                <span className="text-slate-500">{t(tr.time)}</span>
                <span className="font-semibold text-slate-700">{latestTimeLabel}</span>
              </p>
              <p className="inline-flex items-center gap-1 border border-slate-200/80 bg-white px-2 py-0.5 sm:px-2.5 sm:py-1 text-[0.62rem] sm:text-[0.68rem] font-semibold uppercase tracking-[0.12em] sm:tracking-[0.16em]">
                <span className="text-slate-500">{t(tr.completed)}</span>
                <span className="font-semibold text-slate-700">{formatCompletionTime(group?.latestSubmittedAt)}</span>
              </p>
            </div>
          </div>
        </div>
        <Link
          className="group/review hidden sm:inline-flex min-w-[7rem] shrink-0 items-center justify-center gap-2.5 justify-self-end border-none bg-transparent px-4 py-3 text-xs font-semibold uppercase tracking-[0.2em] text-emerald-600/85 transition-colors duration-300 hover:text-emerald-700"
          to={openRoute}
        >
          <span className="relative block h-[1.1rem] overflow-hidden">
            <span className="flex flex-col transition-transform duration-300 ease-out group-hover/review:-translate-y-1/2">
              <span className="h-[1.1rem]">{reviewLabel}</span>
              <span className="h-[1.1rem] text-emerald-700">{reviewLabel}</span>
            </span>
          </span>
        </Link>
      </div>

    </article>
  );
}

export default ResultGroupCard;
