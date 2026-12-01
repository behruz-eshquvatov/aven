import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ChevronLeft, ChevronRight, Lock, PenLine } from "lucide-react";
import { apiRequest } from "../../lib/apiClient";
import PracticeTipsCarousel from "../../components/student/PracticeTipsCarousel";
import { LibraryListSkeleton } from "../../components/ui/Skeleton";
import { useLanguage } from "../../context/LanguageContext";
import { studentTranslations } from "../../data/studentTranslations";

const ESSAY_TYPE_META = {
  opinion: {
    title: { en: "Opinion Essays", uz: "Fikr bildirish insholari", "uz-latn": "Fikr bildiriş inşolari", ru: "Opinion эссе" },
    tips: [
      {
        en: "State your thesis clearly in the introduction and keep that position consistent.",
        uz: "Kirish qismida o'z fikringizni aniq bildiring va butun insho davomida shu pozitsiyani saqlang.",
        "uz-latn": "Kiriş qismida öz fikringizni aniq bildiring va butun inşo davomida şu pozitsiyani saqlang.",
        ru: "Четко сформулируйте тезис во введении и последовательно придерживайтесь этой позиции.",
      },
      {
        en: "Use one main idea per body paragraph and support it with a concrete example.",
        uz: "Har bir asosiy xatboshida bitta asosiy g'oyani yoriting va uni aniq misol bilan mustahkamlang.",
        "uz-latn": "Har bir asosiy xatbaşida bitta asosiy g'oyani yoriting va uni aniq misol bilan mustahkamlang.",
        ru: "Используйте одну главную мысль на абзац и подкрепляйте ее конкретным примером.",
      },
      {
        en: "Conclude by restating your position without introducing a new argument.",
        uz: "Yangi dalillar kiritmagan holda o'z nuqtai nazaringizni qayta ta'kidlab xulosa qiling.",
        "uz-latn": "Yangi dalillar kiritmagan holda öz nuqtai nazaringizni qayta ta'kidlab xulosa qiling.",
        ru: "Завершите вывод повторением позиции без введения новых аргументов.",
      },
    ],
  },
  discussion: {
    title: { en: "Discussion Essays", uz: "Muhokama insholari", "uz-latn": "Muhokama inşolari", ru: "Discussion эссе" },
    tips: [
      {
        en: "Present both views fairly before giving your own clearly reasoned position.",
        uz: "O'zingizning asosli fikringizni berishdan oldin har ikki tomon qarashlarini xolis bayon qiling.",
        "uz-latn": "Özingizning asosli fikringizni berişdan oldin har ikki tomon qaraşlarini xolis bayon qiling.",
        ru: "Объективно представьте обе точки зрения, прежде чем изложить собственную обоснованную позицию.",
      },
      {
        en: "Use balanced paragraph structure so one side does not dominate by mistake.",
        uz: "Bir tomon tasodifan ustunlik qilib ketmasligi uchun xatboshilarda muvozanatni saqlang.",
        "uz-latn": "Bir tomon tasodifan ustunlik qilib ketmasligi uçun xatbaşilarda muvozanatni saqlang.",
        ru: "Соблюдайте баланс абзацев, чтобы одна сторона не доминировала случайно.",
      },
      {
        en: "Link viewpoints logically with cohesive transitions and clear comparison language.",
        uz: "Qarashlarni mantiqiy bog'lovchilar va aniq qiyoslash tili orqali bog'lang.",
        "uz-latn": "Qaraşlarni mantiqiy bog'lovçilar va aniq qiyoslaş tili orqali bog'lang.",
        ru: "Логично связывайте точки зрения с помощью связующих слов и четких сравнений.",
      },
    ],
  },
  advantages_disadvantages: {
    title: { en: "Advantages & Disadvantages", uz: "Afzalliklar va kamchiliklar", "uz-latn": "Afzalliklar va kamçiliklar", ru: "Плюсы и минусы" },
    tips: [
      {
        en: "Identify the strongest benefits and drawbacks rather than listing many weak points.",
        uz: "Ko'plab zaif fikrlarni sanab o'tmasdan, eng kuchli ijobiy va salbiy tomonlarni aniqlang.",
        "uz-latn": "Köplab zaif fikrlarni sanab ötmasdan, eng kuçli icobiy va salbiy tomonlarni aniqlang.",
        ru: "Выбирайте самые сильные плюсы и минусы вместо перечисления множества слабых деталей.",
      },
      {
        en: "Keep balance unless the prompt asks you to decide which side is stronger.",
        uz: "Savol qaysi tomon kuchliroqligini so'ramagan bo'lsa, xolis muvozanatni saqlang.",
        "uz-latn": "Savol qaysi tomon kuçliroqligini söramagan bölsa, xolis muvozanatni saqlang.",
        ru: "Сохраняйте нейтральный баланс, если тема прямо не требует выбрать сильнейшую сторону.",
      },
      {
        en: "Use precise comparative language to weigh impact and significance.",
        uz: "Ta'sir va ahamiyatni solishtirish uchun aniq qiyoslash iboralaridan foydalaning.",
        "uz-latn": "Ta'sir va ahamiyatni soliştiriş uçun aniq qiyoslaş iboralaridan foydalaning.",
        ru: "Используйте точный сравнительный язык для оценки значимости аргументов.",
      },
    ],
  },
  problem_solution: {
    title: { en: "Problem & Solution", uz: "Muammo va yechim", "uz-latn": "Muammo va yeçim", ru: "Проблема и решение" },
    tips: [
      {
        en: "Explain root causes clearly before proposing solutions.",
        uz: "Yechimlar taklif qilishdan oldin muammoning tub sabablarini aniq tushuntiring.",
        "uz-latn": "Yeçimlar taklif qilişdan oldin muammoning tub sabablarini aniq tuşuntiring.",
        ru: "Четко объясните коренные причины до предложения решений.",
      },
      {
        en: "Provide practical and realistic solutions, not vague recommendations.",
        uz: "Umumiy tavsiyalar emas, amaliy va hayotiy yechimlarni taqdim eting.",
        "uz-latn": "Umumiy tavsiyalar emas, amaliy va hayotiy yeçimlarni taqdim eting.",
        ru: "Предлагайте практичные и реалистичные решения, а не абстрактные советы.",
      },
      {
        en: "Show how each solution addresses a specific problem.",
        uz: "Har bir yechim qaysi aniq muammoni bartaraf etishini ko'rsatib bering.",
        "uz-latn": "Har bir yeçim qaysi aniq muammoni bartaraf etişini körsatib bering.",
        ru: "Показывайте, как каждое решение устраняет конкретную проблему.",
      },
    ],
  },
  direct_question: {
    title: { en: "Direct Questions", uz: "To'g'ridan-to'g'ri savollar", "uz-latn": "Tög'ridan-tög'ri savollar", ru: "Прямые вопросы" },
    tips: [
      {
        en: "Answer each question directly and explicitly in separate clear sections.",
        uz: "Har bir savolga alohida xatboshilarda to'g'ridan-to'g'ri va aniq javob bering.",
        "uz-latn": "Har bir savolga alohida xatbaşilarda tög'ridan-tög'ri va aniq cavob bering.",
        ru: "Отвечайте на каждый вопрос прямо и развернуто в отдельных абзацах.",
      },
      {
        en: "Use topic sentences that mirror the exact wording of the question focus.",
        uz: "Savolning asosiy mazmunini ifodalovchi kirish jumlalaridan foydalaning.",
        "uz-latn": "Savolning asosiy mazmunini ifodalovçi kiriş cumlalaridan foydalaning.",
        ru: "Используйте тематические предложения, отражающие суть вопроса.",
      },
      {
        en: "Keep one coherent argument even when addressing multiple angles.",
        uz: "Bir nechta jihatni yoritishda ham umumiy mantiqiy bog'liqlikni saqlang.",
        "uz-latn": "Bir neçta cihatni yoritişda ham umumiy mantiqiy bog'liqlikni saqlang.",
        ru: "Сохраняйте общую логику рассуждения даже при освещении нескольких аспектов.",
      },
    ],
  },
  two_part_question: {
    title: { en: "Two-Part Questions", uz: "Ikki qismli savollar", "uz-latn": "Ikki qismli savollar", ru: "Двусоставные вопросы" },
    tips: [
      {
        en: "Give equal development to both parts unless the prompt indicates otherwise.",
        uz: "Savol boshqacha talab qilmasa, har ikki qismga teng e'tibor qarating.",
        "uz-latn": "Savol başqaça talab qilmasa, har ikki qismga teng etibor qarating.",
        ru: "Равномерно раскрывайте обе части, если в задании не указано иное.",
      },
      {
        en: "Use paragraphing that makes the two parts easy for the examiner to follow.",
        uz: "Tekshiruvchiga tushunarli bo'lishi uchun har ikki qismni alohida xatboshilarda ajrating.",
        "uz-latn": "Tekşiruvçiga tuşunarli bölişi uçun har ikki qismni alohida xatbaşilarda acrating.",
        ru: "Структурируйте абзацы так, чтобы экзаменатор легко видел ответы на обе части.",
      },
      {
        en: "Check that your conclusion reflects both answers, not just one.",
        uz: "Xulosangiz faqat bitta qismni emas, ikkala javobni ham o'zida aks ettirganligini tekshiring.",
        "uz-latn": "Xulosangiz faqat bitta qismni emas, ikkala cavobni ham özida aks ettirganligini tekşiring.",
        ru: "Убедитесь, что вывод отражает ответы на обе части, а не только на одну.",
      },
    ],
  },
  unknown: {
    title: { en: "Other Task 2", uz: "Boshqa Task 2", "uz-latn": "Başqa Task 2", ru: "Другие Task 2" },
    tips: [
      {
        en: "Identify the core question type first, then choose a matching structure.",
        uz: "Avval savolning asosiy turini aniqlang, so'ngra unga mos insho tuzilishini tanlang.",
        "uz-latn": "Avval savolning asosiy turini aniqlang, söngra unga mos inşo tuzilişini tanlang.",
        ru: "Сначала определите тип вопроса, затем выберите подходящую структуру эссе.",
      },
      {
        en: "Write a clear thesis so your essay stays focused despite mixed wording.",
        uz: "Murakkab savol bo'lganda ham insho chalg'ib ketmasligi uchun aniq tezis yozing.",
        "uz-latn": "Murakkab savol bölganda ham inşo çalg'ib ketmasligi uçun aniq tezis yozing.",
        ru: "Сформулируйте четкий тезис, чтобы эссе оставалось сфокусированным.",
      },
      {
        en: "Prioritize coherence and argument clarity over formulaic templates.",
        uz: "Yodlangan shablonlardan ko'ra mantiqiy izchillik va fikr tiniqligiga ustuvorlik bering.",
        "uz-latn": "Yodlangan şablonlardan köra mantiqiy izçillik va fikr tiniqligiga ustuvorlik bering.",
        ru: "Отдавайте предпочтение логике и ясности аргументов, а не заученным шаблонам.",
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
  return `Writing Task 2${question ? `: ${question}` : ""}`;
}

function getTargetWordsLabel(item, wordsUnit) {
  const words = Number(item?.instruction?.minWords || 250);
  const count = Number.isFinite(words) && words > 0 ? words : 250;
  return `~${count} ${wordsUnit}`;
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

function StudentWritingTask2TypePage() {
  const { t } = useLanguage();
  const tr = studentTranslations.writing.typePage;
  const examTr = studentTranslations.exam.status;

  const { essayType: essayTypeParam = "" } = useParams();
  const essayType = normalizeText(essayTypeParam).toLowerCase();

  const [items, setItems] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const pageSize = 10;

  const sectionMeta = useMemo(
    () =>
      ESSAY_TYPE_META[essayType] || {
        title: { en: toReadableLabel(essayType) || "Writing Task 2", uz: toReadableLabel(essayType) || "Writing Task 2", "uz-latn": toReadableLabel(essayType) || "Writing Task 2", ru: toReadableLabel(essayType) || "Writing Task 2" },
        tips: [
          {
            en: "Read the prompt carefully and identify the exact task requirement before planning.",
            uz: "Reja tuzishdan oldin mavzuni diqqat bilan o'qing va asosiy talabni aniqlang.",
            "uz-latn": "Reca tazişdan oldin mavzuni diqqat bilan öqing va asosiy talabni aniqlang.",
            ru: "Внимательно прочитайте тему и определите точные требования перед планированием.",
          },
        ],
      },
    [essayType],
  );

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
          essayType,
          page: String(currentPage),
          limit: String(pageSize),
        });

        const response = await apiRequest(`/writing-task2/items?${queryParams.toString()}`);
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

    if (essayType) {
      loadTypeItems();
    }

    return () => {
      isMounted = false;
    };
  }, [currentPage, essayType, t, tr.loadError]);

  const wordsUnit = t({ en: "words", uz: "so'z", "uz-latn": "söz", ru: "слов" });

  return (
    <div className="space-y-8 pt-2 sm:pt-4">
      <header>
        <Link
          className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.2em] text-slate-500 transition hover:text-slate-900"
          to="/student/tests/writingTask2"
        >
          <ChevronLeft className="h-4 w-4" />
          {t(tr.backToTask2)}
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
                    <p className="truncate text-base font-semibold text-slate-700">{getTaskTitle(item)}</p>
                    <p className="mt-1 truncate text-xs text-slate-500">
                      {toReadableLabel(item?.essayType)} | {toReadableLabel(item?.status)} | {getTargetWordsLabel(item, wordsUnit)}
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
                to={`/student/tests/writingTask2/${encodeURIComponent(item._id)}`}
                className="group flex min-h-[104px] items-center gap-4 rounded-none border border-slate-200/80 bg-white/90 px-5 py-5 transition hover:border-emerald-200/80 hover:bg-white"
              >
                <span className="flex h-12 w-12 items-center justify-center bg-slate-50 text-slate-600 shadow-sm transition group-hover:text-emerald-600">
                  <PenLine className="h-4 w-4" />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-base font-semibold text-slate-900">{getTaskTitle(item)}</p>
                  <p className="mt-1 truncate text-xs text-slate-500">
                    {toReadableLabel(item?.essayType)} | {toReadableLabel(item?.status)} | {getTargetWordsLabel(item, wordsUnit)}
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

export default StudentWritingTask2TypePage;
