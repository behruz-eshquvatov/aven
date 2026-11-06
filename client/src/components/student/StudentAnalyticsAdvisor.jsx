import { ArrowUpRight } from "lucide-react";
import MagneticButton from "../ui/MagneticButton";
import { useLanguage } from "../../context/LanguageContext";
import { studentTranslations } from "../../data/studentTranslations";

function formatLocalizedAdvisorText(text, language) {
  if (!text || typeof text !== "string") return text;

  // Pattern 1: "{Area} is your most frequent weak area in this period, with {N} recorded mistakes."
  const weakMatch = text.match(/^(.*?) is your most frequent weak area in this period, with (\d+) recorded mistakes\.$/i);
  if (weakMatch) {
    const area = weakMatch[1];
    const count = weakMatch[2];
    if (language === "uz" || language === "uz-latn") {
      return `${area} ushbu davrda siz eng ko'p xatoga yo'l qo'ygan qismingiz bo'ldi (${count} ta qayd etilgan xato).`;
    }
    if (language === "ru") {
      return `${area} — ваша самая частая слабая зона за этот период (${count} зафиксированных ошибок).`;
    }
    return text;
  }

  // Pattern 2: "Complete more tasks to generate reliable insights."
  if (text.toLowerCase().includes("complete more tasks to generate reliable insights")) {
    if (language === "uz" || language === "uz-latn") {
      return "Aniq va ishonchli xulosalar olish uchun ko'proq topshiriqlarni bajaring.";
    }
    if (language === "ru") {
      return "Выполните больше заданий, чтобы получить точные рекомендации.";
    }
    return text;
  }

  // Pattern 3: "Your practice data is still thin for this period. A steadier routine will make score trends more reliable."
  if (text.toLowerCase().includes("your practice data is still thin")) {
    if (language === "uz" || language === "uz-latn") {
      return "Ushbu davr uchun mashg'ulot ma'lumotlaringiz hali yetarli emas. Muntazam shug'ullanish natijalarni barqarorlashtiradi.";
    }
    if (language === "ru") {
      return "Данных за этот период пока недостаточно. Регулярные тренировки сделают динамику более точной.";
    }
    return text;
  }

  // Pattern 4: "You completed {N} tasks with {M} minutes of recorded study time."
  const completedMatch = text.match(/^You completed (\d+) tasks? with (\d+) minutes of recorded study time\.$/i);
  if (completedMatch) {
    const tasks = completedMatch[1];
    const mins = completedMatch[2];
    if (language === "uz" || language === "uz-latn") {
      return `Siz jami ${tasks} ta topshiriqni ${mins} daqiqa davomida bajardingiz.`;
    }
    if (language === "ru") {
      return `Вы выполнили ${tasks} заданий за ${mins} минут зафиксированного времени.`;
    }
    return text;
  }

  return text;
}

function formatLocalizedRecommendation(rec, language) {
  if (!rec || typeof rec !== "string") return rec;

  if (rec.startsWith("Review ") && rec.includes("before your next practice set.")) {
    const area = rec.replace(/^Review\s+/i, "").replace(/\s+before your next practice set\.$/i, "");
    if (language === "uz" || language === "uz-latn") {
      return `Keyingi mashg'ulotdan oldin "${area}" mavzusini takrorlang.`;
    }
    if (language === "ru") {
      return `Повторите тему "${area}" перед следующим тренировочным сетом.`;
    }
    return rec;
  }

  if (rec.toLowerCase().includes("redo one related task and compare mistakes")) {
    if (language === "uz" || language === "uz-latn") {
      return "Tegishli bitta topshiriqni qayta bajaring va xatolarni darhol solishtiring.";
    }
    if (language === "ru") {
      return "Выполните заново одно связанное задание и сразу разберите ошибки.";
    }
    return rec;
  }

  if (rec.toLowerCase().includes("finish at least one reading or listening task")) {
    if (language === "uz" || language === "uz-latn") {
      return "Kamida bitta reading yoki listening topshirig'ini yakunlang.";
    }
    if (language === "ru") {
      return "Завершите хотя бы одно задание по reading или listening.";
    }
    return rec;
  }

  if (rec.toLowerCase().includes("track study time while practicing")) {
    if (language === "uz" || language === "uz-latn") {
      return "Tizim qonuniyatlarni aniqlashi uchun mashg'ulot vaqtini qayd qilib boring.";
    }
    if (language === "ru") {
      return "Фиксируйте время занятий, чтобы платформа могла выявить закономерности.";
    }
    return rec;
  }

  if (rec.toLowerCase().includes("study on at least three separate days")) {
    if (language === "uz" || language === "uz-latn") {
      return "Ushbu davrda kamida uch xil kunda shug'ullaning.";
    }
    if (language === "ru") {
      return "Занимайтесь минимум в три разных дня за этот период.";
    }
    return rec;
  }

  if (rec.toLowerCase().includes("complete one timed task before checking")) {
    if (language === "uz" || language === "uz-latn") {
      return "Batafsil tahlilni ko'rishdan oldin bitta vaqtli topshiriqni yakunlang.";
    }
    if (language === "ru") {
      return "Выполните одно задание на время перед повторной проверкой аналитики.";
    }
    return rec;
  }

  if (rec.toLowerCase().includes("keep reviewing mistakes within 24 hours")) {
    if (language === "uz" || language === "uz-latn") {
      return "Har bir urinishdan so'ng 24 soat ichida xatolaringizni ko'rib chiqing.";
    }
    if (language === "ru") {
      return "Разбирайте ошибки в течение 24 часов после каждой попытки.";
    }
    return rec;
  }

  if (rec.toLowerCase().includes("balance practice across listening, reading, and writing")) {
    if (language === "uz" || language === "uz-latn") {
      return "Natijalar aniq bo'lishi uchun listening, reading va writing mashg'ulotlarini teng olib boring.";
    }
    if (language === "ru") {
      return "Соблюдайте баланс между listening, reading и writing для более точной картины.";
    }
    return rec;
  }

  return rec;
}

export default function StudentAnalyticsAdvisor({ insight }) {
  const { t, language } = useLanguage();
  const tr = studentTranslations.analyticsPage.advisor;
  const rawRecommendations = Array.isArray(insight?.recommendations) ? insight.recommendations : [];

  const rawTitle = (insight?.title || "").toLowerCase();
  let localizedTitle = insight?.title || t(tr.defaultTitle);
  if (rawTitle.includes("weekly")) {
    localizedTitle = t(tr.weeklyTitle);
  } else if (rawTitle.includes("monthly")) {
    localizedTitle = t(tr.monthlyTitle);
  } else if (rawTitle.includes("lifetime")) {
    localizedTitle = t(tr.lifetimeTitle);
  }

  const localizedText = formatLocalizedAdvisorText(insight?.text || t(tr.defaultText), language);
  const recommendations = rawRecommendations.map((r) => formatLocalizedRecommendation(r, language));

  return (
    <section className="space-y-4">
      <div className="relative overflow-hidden border border-slate-900 bg-gradient-to-br from-[#020617] via-[#0b1324] to-[#0f172a] px-6 py-12 text-center text-slate-200">
        <div
          className="pointer-events-none absolute inset-0 opacity-20"
          style={{
            backgroundImage:
              "linear-gradient(rgba(148,163,184,0.24) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.24) 1px, transparent 1px)",
            backgroundSize: "36px 36px",
          }}
        />
        <div className="pointer-events-none absolute -left-24 -top-24 h-72 w-72 rounded-full bg-emerald-500/10 blur-3xl" />
        <div className="pointer-events-none absolute -right-28 top-10 h-64 w-64 rounded-full bg-sky-500/10 blur-3xl" />
        <div className="relative z-10 space-y-4">
          <p className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-300">
            {localizedTitle}
          </p>
          <p className="mx-auto max-w-3xl text-[1rem] font-medium leading-relaxed text-slate-200">
            {localizedText}
          </p>
        </div>

        <div className="relative z-10 mt-4 flex flex-col items-center justify-center gap-4">
          {recommendations.length > 0 ? (
            <div className="max-w-3xl text-sm text-slate-400">
              {recommendations.join(" ")}
            </div>
          ) : null}
          <MagneticButton
            to="/student/analytics/assistant"
            className="mt-6 inline-flex rounded-full shadow-[0_18px_40px_-30px_rgba(16,185,129,0.7)] cursor-pointer"
            innerClassName="emerald-gradient-fill flex items-center gap-2 rounded-full px-5 py-2.5 text-sm font-semibold text-white"
          >
            <span>{t(tr.openAiAnalysis)}</span>
            <ArrowUpRight className="h-4 w-4" />
          </MagneticButton>
        </div>
      </div>
    </section>
  );
}
