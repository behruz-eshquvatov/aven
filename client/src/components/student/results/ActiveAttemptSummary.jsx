import { formatDateTime, formatSeconds } from "./resultsUtils";
import { useLanguage } from "../../../context/LanguageContext";
import { studentTranslations } from "../../../data/studentTranslations";

function ActiveAttemptSummary({ activeAttempt }) {
  const { t } = useLanguage();
  const tr = studentTranslations.resultsPage.historyPage;
  const trCard = studentTranslations.resultsPage.card;
  const attemptNumber = Number(
    activeAttempt?.groupAttemptNumber || activeAttempt?.attemptNumber || 1,
  );

  return (
    <section className="grid gap-3 sm:grid-cols-4">
      <article className="border border-slate-200 bg-white px-4 py-3">
        <p className="text-[0.65rem] font-semibold uppercase tracking-[0.16em] text-slate-500">
          {t(tr.activeAttempt)}
        </p>
        <p className="mt-1 text-xl font-semibold text-slate-900">
          #{attemptNumber}
        </p>
      </article>
      <article className="border border-slate-200 bg-white px-4 py-3">
        <p className="text-[0.65rem] font-semibold uppercase tracking-[0.16em] text-slate-500">
          {t(tr.score)}
        </p>
        <p className="mt-1 text-xl font-semibold text-slate-900">
          {activeAttempt?.scoreLabel || t(trCard.completedStatus)}
        </p>
      </article>
      <article className="border border-slate-200 bg-white px-4 py-3">
        <p className="text-[0.65rem] font-semibold uppercase tracking-[0.16em] text-slate-500">
          {t(tr.timeSpent)}
        </p>
        <p className="mt-1 text-xl font-semibold text-slate-900">
          {formatSeconds(activeAttempt?.totalTimeSpentSeconds)}
        </p>
      </article>
      <article className="border border-slate-200 bg-white px-4 py-3">
        <p className="text-[0.65rem] font-semibold uppercase tracking-[0.16em] text-slate-500">
          {t(tr.submitted)}
        </p>
        <p className="mt-1 text-sm font-semibold text-slate-900">
          {formatDateTime(activeAttempt?.submittedAt)}
        </p>
      </article>
    </section>
  );
}

export default ActiveAttemptSummary;
