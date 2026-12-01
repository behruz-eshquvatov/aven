import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ChevronLeft, ChevronRight, Lock, PenLine } from "lucide-react";
import { apiRequest } from "../../lib/apiClient";
import PracticeTipsCarousel from "../../components/student/PracticeTipsCarousel";
import { LibraryListSkeleton } from "../../components/ui/Skeleton";
import { useLanguage } from "../../context/LanguageContext";
import { studentTranslations } from "../../data/studentTranslations";

const VISUAL_TYPE_META = {
  line_chart: {
    title: { en: "Line Charts", uz: "Chiziqli grafiklar", "uz-latn": "Çiziqli grafiklar", ru: "Линейные графики" },
    tips: [
      {
        en: "Start with an overview sentence covering the main trend direction across the period.",
        uz: "Davr mobaynidagi asosiy tendensiyani qamrab oluvchi umumiy jumladan boshlang.",
        "uz-latn": "Davr mobaynidagi asosiy tendensiyani qamrab oluvçi umumiy cumladan başlang.",
        ru: "Начните с общего предложения, описывающего основное направление тренда.",
      },
      {
        en: "Group similar trends together instead of describing every single data point.",
        uz: "Har bir nuqtani alohida tasvirlash o'rniga o'xshash tendensiyalarni guruhlang.",
        "uz-latn": "Har bir nuqtani alohida tasvirlaş örniga öxşaş tendensiyalarni guruhlang.",
        ru: "Группируйте схожие тренды вместо перечисления каждой точки данных.",
      },
      {
        en: "Use precise trend verbs such as rise, decline, level off, and fluctuate.",
        uz: "Aniq o'zgarish fe'llaridan foydalaning: rise, decline, level off, fluctuate.",
        "uz-latn": "Aniq özgariş fellaridan foydalaning: rise, decline, level off, fluctuate.",
        ru: "Используйте точные глаголы динамики: rise, decline, level off, fluctuate.",
      },
    ],
  },
  bar_chart: {
    title: { en: "Bar Charts", uz: "Ustunli grafiklar", "uz-latn": "Ustunli grafiklar", ru: "Столбчатые диаграммы" },
    tips: [
      {
        en: "Compare categories directly and highlight the biggest and smallest values first.",
        uz: "Kategoriyalarni to'g'ridan-to'g'ri taqqoslang va avval eng katta hamda eng kichik ko'rsatkichlarni ajrating.",
        "uz-latn": "Kategoriyalarni tög'ridan-tög'ri taqqoslang va avval eng katta hamda eng kiçik körsatkiçlarni acrating.",
        ru: "Сравнивайте категории напрямую и сначала выделите наибольшие и наименьшие значения.",
      },
      {
        en: "Group bars with similar patterns in one paragraph to avoid repetitive listing.",
        uz: "Takrorlanishning oldini olish uchun o'xshash ustunlarni bitta xatboshida guruhlang.",
        "uz-latn": "Takrorlanişning oldini oliş uçun öxşaş ustunlarni bitta xatbaşida guruhlang.",
        ru: "Группируйте схожие столбцы в одном абзаце, чтобы избежать монотонного перечисления.",
      },
      {
        en: "Use clear comparison language: higher than, lower than, while, whereas.",
        uz: "Aniq qiyosiy so'zlardan foydalaning: higher than, lower than, while, whereas.",
        "uz-latn": "Aniq qiyosiy sözlardan foydalaning: higher than, lower than, while, whereas.",
        ru: "Используйте четкие сравнительные конструкции: higher than, lower than, while, whereas.",
      },
    ],
  },
  pie_chart: {
    title: { en: "Pie Charts", uz: "Doiraviy diagrammalar", "uz-latn": "Doiraviy diagrammalar", ru: "Круговые диаграммы" },
    tips: [
      {
        en: "Focus on major shares and key contrasts rather than every tiny slice.",
        uz: "Har bir mayda bo'lakni emas, asosiy ulushlar va muhim farqlarni ko'rsating.",
        "uz-latn": "Har bir mayda bölakni emas, asosiy uluşlar va muhim farqlarni körsating.",
        ru: "Фокусируйтесь на крупных долях и ключевых различиях, а не на мелких деталях.",
      },
      {
        en: "Combine proportions logically, for example by ranking largest to smallest.",
        uz: "Ulushlarni mantiqiy tarzda birlashtiring, masalan kattasidan kichigiga tartiblab.",
        "uz-latn": "Uluşlarni mantiqiy tarzda birlaştiring, masalan kattasidan kiçigiga tartiblab.",
        ru: "Логично объединяйте пропорции, например, ранжируя от большего к меньшему.",
      },
      {
        en: "Use percentage language accurately and keep tense consistent.",
        uz: "Foiz iboralarini to'g'ri ishlating va zamon uyg'unligini saqlang.",
        "uz-latn": "Foiz iboralarini tög'ri işlating va zamon uyg'unligini saqlang.",
        ru: "Точно используйте выражения процентов и сохраняйте согласованность времен.",
      },
    ],
  },
  table: {
    title: { en: "Tables", uz: "Jadvallar", "uz-latn": "Cadvallar", ru: "Таблицы" },
    tips: [
      {
        en: "Scan first for standout highs, lows, and notable gaps before writing details.",
        uz: "Batafsil yozishdan oldin eng yuqori, past va ajralib turuvchi ko'rsatkichlarni ko'zdan kechiring.",
        "uz-latn": "Batafsil yozişdan oldin eng yuqori, past va acralib turuvçi körsatkiçlarni közdan keçiring.",
        ru: "Перед детализацией найдите максимальные, минимальные и резкие отклонения.",
      },
      {
        en: "Group related rows or columns to build coherent comparison paragraphs.",
        uz: "Mantiqiy qiyoslash xatboshilarini tuzish uchun o'zaro bog'liq qator yoki ustunlarni birlashtiring.",
        "uz-latn": "Mantiqiy qiyoslaş xatbaşilarini tuziş uçun özaro bog'liq qator yoki ustunlarni birlaştiring.",
        ru: "Группируйте связанные строки или столбцы для связного сравнения.",
      },
      {
        en: "Avoid copying numbers endlessly. Select only data that supports your overview.",
        uz: "Raqamlarni tinimsiz ko'chirib yozmang. Faqat xulosangizni tasdiqlovchi ma'lumotlarni tanlang.",
        "uz-latn": "Raqamlarni tinimsiz köçirib yozmang. Faqat xulosangizni tasdiqlovçi ma'lumotlarni tanlang.",
        ru: "Не копируйте все числа подряд. Отбирайте только ключевые данные в поддержку обзора.",
      },
    ],
  },
  process_diagram: {
    title: { en: "Process Diagrams", uz: "Jarayon sxemalari", "uz-latn": "Carayon sxemalari", ru: "Диаграммы процессов" },
    tips: [
      {
        en: "Begin with an overview of total stages and whether the process is linear or cyclic.",
        uz: "Bosqichlarning umumiy soni va jarayon chiziqli yoki davriy ekanligini ko'rsatuvchi xulosadan boshlang.",
        "uz-latn": "Bosqiçlarning umumiy soni va carayon çiziqli yoki davriy ekanligini körsatuvçi xulosadan başlang.",
        ru: "Начните с обзора общего числа этапов и типа процесса (линейный или циклический).",
      },
      {
        en: "Describe steps in exact order using sequence connectors like first, then, finally.",
        uz: "Qadamlarni ketma-ketlik bog'lovchilari orqali aniq tartibda tasvirlang: first, then, finally.",
        "uz-latn": "Qadamlarni ketma-ketlik bog'lovçilari orqali aniq tartibda tasvirlang: first, then, finally.",
        ru: "Описывайте шаги строго по порядку с помощью связующих слов: first, then, finally.",
      },
      {
        en: "Use passive voice where suitable to focus on process steps over actors.",
        uz: "Bajaruvchiga emas, bosqichga urg'u berish uchun mos o'rinlarda majhul nisbatdan (passive voice) foydalaning.",
        "uz-latn": "Bacaruvçiga emas, bosqiçga urg'u beriş uçun mos örinlarda machul nisbatdan (passive voice) foydalaning.",
        ru: "Используйте пассивный залог там, где важно действие, а не исполнитель.",
      },
    ],
  },
  map: {
    title: { en: "Maps", uz: "Xaritalar", "uz-latn": "Xaritalar", ru: "Карты" },
    tips: [
      {
        en: "Start with the main overall changes before describing specific locations.",
        uz: "Muayyan joylarni tasvirlashdan avval asosiy umumiy o'zgarishlardan boshlang.",
        "uz-latn": "Muayyan coylarni tasvirlaşdan avval asosiy umumiy özgarişlardan başlang.",
        ru: "Начните с ключевых общих изменений перед описанием конкретных локаций.",
      },
      {
        en: "Use directional language precisely: north, southeast, adjacent to, in the center.",
        uz: "Yo'nalish va joylashuv so'zlarini aniq ishlating: north, southeast, adjacent to, in the center.",
        "uz-latn": "Yönaliş va coylaşuv sözlarini aniq işlating: north, southeast, adjacent to, in the center.",
        ru: "Точно используйте обозначения сторон света: north, southeast, adjacent to, in the center.",
      },
      {
        en: "Group changes by area or type, such as new buildings, roads, and removed features.",
        uz: "O'zgarishlarni hudud yoki tur bo'yicha guruhlang: yangi binolar, yo'llar, olib tashlangan obyektlar.",
        "uz-latn": "Özgarişlarni hudud yoki tur böyiça guruhlang: yangi binolar, yöllar, olib taşlangan obyektlar.",
        ru: "Группируйте изменения по зонам или типу: новые здания, дороги, снесённые объекты.",
      },
    ],
  },
  mixed_visual: {
    title: { en: "Mixed Visuals", uz: "Aralash vizuallar", "uz-latn": "Aralaş vizuallar", ru: "Смешанные визуалы" },
    tips: [
      {
        en: "Write one overview that links both visuals instead of treating them as separate tasks.",
        uz: "Ikkala vizualni alohida ajratmasdan, ularni bog'lovchi yagona umumiy sharh yozing.",
        "uz-latn": "Ikkala vizualni alohida acratmasdan, ularni bog'lovçi yagona umumiy şarh yozing.",
        ru: "Напишите единый обзор, объединяющий оба визуала, а не два раздельных текста.",
      },
      {
        en: "Prioritize the strongest cross-visual comparisons and key numerical contrasts.",
        uz: "Vizuallar o'rtasidagi eng kuchli taqqoslashlar va asosiy raqamli farqlarga ustuvorlik bering.",
        "uz-latn": "Vizuallar örtasidagi eng kuçli taqqoslaşlar va asosiy raqamli farqlarga ustuvorlik bering.",
        ru: "Сфокусируйтесь на ключевых перекрестных сравнениях и контрастах данных.",
      },
      {
        en: "Keep paragraphing clear so each paragraph has one comparison focus.",
        uz: "Har bir xatboshida bitta aniq taqqoslash mavzusi bo'lishini ta'minlang.",
        "uz-latn": "Har bir xatbaşida bitta aniq taqqoslaş mavzusi bölişini ta'minlang.",
        ru: "Соблюдайте четкую структуру: один абзац — один аспект сравнения.",
      },
    ],
  },
};

function normalizeText(value) {
  return String(value || "").trim();
}

function toReadableLabel(value) {
  return normalizeText(value)
    .replace(/[_-]+/g, " ")
    .replace(/\s+/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function getProgressStatus(item) {
  return String(item?.progressStatus || item?.progression?.status || "available")
    .trim()
    .toLowerCase();
}

function sortUnlockedFirst(first, second) {
  const firstLocked = getProgressStatus(first) === "locked";
  const secondLocked = getProgressStatus(second) === "locked";

  if (firstLocked === secondLocked) {
    return 0;
  }

  return firstLocked ? 1 : -1;
}

function getTaskTitle(item) {
  const question = normalizeText(item?.questionTopic || item?.question || item?.prompt);
  return `Writing Task 1${question ? `: ${question}` : ""}`;
}

function buildVisiblePageItems(currentPage, totalPages) {
  if (totalPages <= 7) {
    return Array.from({ length: totalPages }, (_, index) => index + 1);
  }

  if (currentPage <= 3) {
    return [1, 2, 3, 4, "ellipsis-right", totalPages];
  }

  if (currentPage >= totalPages - 2) {
    return [1, "ellipsis-left", totalPages - 3, totalPages - 2, totalPages - 1, totalPages];
  }

  return [1, "ellipsis-left", currentPage - 1, currentPage, currentPage + 1, "ellipsis-right", totalPages];
}

function StudentWritingTask1TypePage() {
  const { t } = useLanguage();
  const tr = studentTranslations.writing.typePage;
  const examTr = studentTranslations.exam.status;

  const { visualType: visualTypeParam = "" } = useParams();
  const visualType = normalizeText(visualTypeParam).toLowerCase();

  const [items, setItems] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const pageSize = 10;

  const sectionMeta = VISUAL_TYPE_META[visualType] || {
    title: { en: toReadableLabel(visualType) || "Writing Task 1", uz: toReadableLabel(visualType) || "Writing Task 1", "uz-latn": toReadableLabel(visualType) || "Writing Task 1", ru: toReadableLabel(visualType) || "Writing Task 1" },
    tips: [
      {
        en: "Start with an overview sentence covering the most important information.",
        uz: "Eng muhim ma'lumotlarni qamrab oluvchi umumiy xulosa jumlasidan boshlang.",
        "uz-latn": "Eng muhim ma'lumotlarni qamrab oluvçi umumiy xulosa cumlasidan başlang.",
        ru: "Начните с вводного предложения, охватывающего самую главную информацию.",
      },
    ],
  };

  const tips = useMemo(() => sectionMeta.tips.map((tip) => t(tip)), [sectionMeta.tips, t]);

  const orderedItems = useMemo(
    () => [...items].sort(sortUnlockedFirst),
    [items],
  );

  useEffect(() => {
    let isMounted = true;

    async function loadTypeItems() {
      setIsLoading(true);
      setError("");

      try {
        const queryParams = new URLSearchParams({
          status: "published",
          visualType,
          page: String(currentPage),
          limit: String(pageSize),
        });

        const response = await apiRequest(`/writing-task1/items?${queryParams.toString()}`);
        if (!isMounted) {
          return;
        }

        const nextItems = Array.isArray(response?.items) ? response.items : [];
        setItems(nextItems);

        const pagination = response?.pagination || {};
        const calculatedTotalPages = Math.max(
          1,
          Number(pagination?.totalPages) || Math.ceil((Number(pagination?.total) || nextItems.length) / pageSize),
        );
        setTotalPages(calculatedTotalPages);
      } catch (nextError) {
        if (!isMounted) {
          return;
        }

        setError(nextError.message || t(tr.loadError) || "Failed to load writing tasks.");
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    }

    if (visualType) {
      loadTypeItems();
    }

    return () => {
      isMounted = false;
    };
  }, [currentPage, t, tr.loadError, visualType]);

  return (
    <div className="space-y-8 pt-2 sm:pt-4">
      <header>
        <Link
          className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.2em] text-slate-500 transition hover:text-slate-900"
          to="/student/tests/writingTask1"
        >
          <ChevronLeft className="h-4 w-4" />
          {t(tr.backToTask1)}
        </Link>
      </header>

      <PracticeTipsCarousel tips={tips} />

      <section className="space-y-1">
        <h1 className="text-xl font-semibold tracking-[-0.02em] text-slate-900">
          {t(sectionMeta.title)}
        </h1>
      </section>

      {isLoading ? <LibraryListSkeleton /> : null}
      {error ? <p className="text-sm text-rose-600">{error}</p> : null}

      {!isLoading && !error ? (
        <section className="space-y-3">
          {orderedItems.map((item) => {
            const isLocked = getProgressStatus(item) === "locked";

            if (isLocked) {
              return (
                <div
                  key={item._id}
                  className="flex min-h-[104px] cursor-not-allowed items-center gap-4 rounded-none border border-slate-200/80 bg-white/90 px-5 py-5 opacity-80"
                >
                  <span className="flex h-12 w-12 items-center justify-center bg-slate-50 text-slate-400 shadow-sm">
                    <PenLine className="h-4 w-4" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-base font-semibold text-slate-700">
                      {getTaskTitle(item)}
                    </p>
                    <p className="mt-1 truncate text-xs text-slate-500">
                      {toReadableLabel(item?.visualType)} | {toReadableLabel(item?.status)}
                    </p>
                  </div>
                  <span className="inline-flex min-w-[6.5rem] items-center justify-center gap-1 text-center text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
                    <Lock className="h-3.5 w-3.5" />
                    {t(examTr.locked)}
                  </span>
                </div>
              );
            }

            return (
              <Link
                key={item._id}
                to={`/student/tests/writingTask1/${encodeURIComponent(item._id)}`}
                className="group flex min-h-[104px] items-center gap-4 rounded-none border border-slate-200/80 bg-white/90 px-5 py-5 transition hover:border-emerald-200/80 hover:bg-white"
              >
                <span className="flex h-12 w-12 items-center justify-center bg-slate-50 text-slate-600 shadow-sm transition group-hover:text-emerald-600">
                  <PenLine className="h-4 w-4" />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-base font-semibold text-slate-900">
                    {getTaskTitle(item)}
                  </p>
                  <p className="mt-1 truncate text-xs text-slate-500">
                    {toReadableLabel(item?.visualType)} | {toReadableLabel(item?.status)}
                  </p>
                </div>
                <span className="relative h-[1.1rem] min-w-[6.5rem] overflow-hidden text-center text-xs font-semibold uppercase tracking-[0.18em] text-emerald-600">
                  <span className="flex flex-col transition-transform duration-300 ease-out group-hover:-translate-y-1/2">
                    <span>{t(examTr.open)}</span>
                    <span>{t(examTr.open)}</span>
                  </span>
                </span>
              </Link>
            );
          })}

          {items.length === 0 ? <p className="text-sm text-slate-600">{t(tr.empty)}</p> : null}
        </section>
      ) : null}

      {!error && totalPages > 1 ? (
        <div className="mt-4 flex items-center justify-center gap-3">
          <button
            aria-label="Previous page"
            className="inline-flex h-9 w-9 items-center justify-center border border-emerald-500 bg-gradient-to-r from-emerald-500 to-emerald-400 text-white transition hover:from-emerald-600 hover:to-emerald-500 disabled:cursor-not-allowed disabled:border-emerald-300 disabled:from-emerald-300 disabled:to-emerald-200 disabled:opacity-70"
            disabled={isLoading || currentPage <= 1}
            onClick={() => setCurrentPage((page) => Math.max(page - 1, 1))}
            type="button"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>

          <div className="flex items-center gap-1.5">
            {buildVisiblePageItems(currentPage, totalPages).map((item, index) => {
              if (typeof item !== "number") {
                return (
                  <span key={`${item}-${index}`} className="px-2 text-xs font-semibold tracking-[0.12em] text-slate-400">
                    ...
                  </span>
                );
              }

              const isActive = item === currentPage;
              return (
                <button
                  key={item}
                  className={`inline-flex h-9 min-w-9 items-center justify-center px-2 text-xs font-semibold tracking-[0.12em] transition ${
                    isActive
                      ? "border border-emerald-400 bg-emerald-50 text-emerald-700"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                  disabled={isLoading}
                  onClick={() => setCurrentPage(item)}
                  type="button"
                >
                  {item}
                </button>
              );
            })}
          </div>

          <button
            aria-label="Next page"
            className="inline-flex h-9 w-9 items-center justify-center border border-emerald-500 bg-gradient-to-r from-emerald-500 to-emerald-400 text-white transition hover:from-emerald-600 hover:to-emerald-500 disabled:cursor-not-allowed disabled:border-emerald-300 disabled:from-emerald-300 disabled:to-emerald-200 disabled:opacity-70"
            disabled={isLoading || currentPage >= totalPages}
            onClick={() => setCurrentPage((page) => Math.min(page + 1, totalPages))}
            type="button"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      ) : null}
    </div>
  );
}

export default StudentWritingTask1TypePage;
