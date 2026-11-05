import { memo } from "react";
import StudentActivityHeatmap from "./StudentActivityHeatmap";
import { useLanguage } from "../../context/LanguageContext";
import { studentTranslations } from "../../data/studentTranslations";

const StudentStudyActivities = memo(function StudentStudyActivities({
  entries = null,
}) {
  const { t } = useLanguage();

  return (
    <section className="space-y-4">
      <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-600">
        {t(studentTranslations.dashboard.studyActivities.heading)}
      </h2>
      <StudentActivityHeatmap entries={entries} />
    </section>
  );
});

export default StudentStudyActivities;
