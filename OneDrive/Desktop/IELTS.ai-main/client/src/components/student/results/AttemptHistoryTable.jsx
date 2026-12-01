import { Table2 } from "lucide-react";
import { formatDateTime, formatSeconds } from "./resultsUtils";
import { useLanguage } from "../../../context/LanguageContext";
import { studentTranslations } from "../../../data/studentTranslations";

function AttemptHistoryTable({ attempts = [], activeAttemptId = "", onSelectAttempt }) {
  const { t } = useLanguage();
  const tr = studentTranslations.resultsPage.historyPage;
  const trCard = studentTranslations.resultsPage.card;

  return (
    <section className="space-y-3 rounded-none border border-slate-200 bg-white p-4">
      <div className="flex items-center gap-2">
        <Table2 className="h-4 w-4 text-slate-500" />
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-500">
          {t(tr.attemptHistory)}
        </p>
      </div>
      <div className="overflow-x-auto border border-slate-200">
        <table className="min-w-full border-collapse text-sm text-slate-700">
          <thead className="bg-slate-50">
            <tr>
              <th className="border border-slate-200 px-3 py-2 text-left font-semibold">{t(tr.attemptNumber)}</th>
              <th className="border border-slate-200 px-3 py-2 text-left font-semibold">{t(tr.score)}</th>
              <th className="border border-slate-200 px-3 py-2 text-left font-semibold">{t(tr.correctTotal)}</th>
              <th className="border border-slate-200 px-3 py-2 text-left font-semibold">{t(trCard.time).replace(/:$/, "")}</th>
              <th className="border border-slate-200 px-3 py-2 text-left font-semibold">{t(trCard.completed).replace(/:$/, "")}</th>
            </tr>
          </thead>
          <tbody>
            {(Array.isArray(attempts) ? attempts : []).map((attempt) => {
              const attemptNumber = Number(
                attempt?.groupAttemptNumber || attempt?.attemptNumber || 1,
              );
              const isActive = String(attempt?.attemptId || "") === String(activeAttemptId || "");

              return (
                <tr
                  className={`${isActive ? "bg-emerald-50/60" : "bg-white hover:bg-slate-50"} cursor-pointer`}
                  key={String(attempt?.attemptId || `attempt-${attemptNumber}`)}
                  onClick={() => onSelectAttempt?.(attempt)}
                >
                  <td className="border border-slate-200 px-3 py-2 font-semibold">
                    {t(tr.attemptNumber)} {attemptNumber}
                  </td>
                  <td className="border border-slate-200 px-3 py-2">{attempt?.scoreLabel || t(trCard.completedStatus)}</td>
                  <td className="border border-slate-200 px-3 py-2">
                    {Number(attempt?.score?.correctCount || 0)} / {Number(attempt?.score?.totalQuestions || 0)}
                  </td>
                  <td className="border border-slate-200 px-3 py-2">
                    {formatSeconds(attempt?.totalTimeSpentSeconds)}
                  </td>
                  <td className="border border-slate-200 px-3 py-2">
                    {formatDateTime(attempt?.submittedAt)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export default AttemptHistoryTable;
