import { useState, useTransition } from "react";
import { ArrowRight, Sparkles } from "lucide-react";
import clsx from "clsx";
import { askAiSuggestions } from "../../data/siteContent";
import { useLanguage } from "../../context/LanguageContext";
import { landingTranslations } from "../../data/translations";
import MagneticButton from "./MagneticButton";

function getLocalizedAiResponse(question, t, askDict) {
  const normalizedQuestion = (question || "").trim().toLowerCase();

  if (!normalizedQuestion) {
    return t(askDict.defaultResponse);
  }

  if (
    normalizedQuestion.includes("teacher") ||
    normalizedQuestion.includes("monitor") ||
    normalizedQuestion.includes("homework") ||
    normalizedQuestion.includes("o'qituvchi") ||
    normalizedQuestion.includes("öqituvçi") ||
    normalizedQuestion.includes("учител") ||
    normalizedQuestion.includes("преподавател")
  ) {
    return t(askDict.teacherResponse);
  }

  if (
    normalizedQuestion.includes("reading") ||
    normalizedQuestion.includes("listening") ||
    normalizedQuestion.includes("writing") ||
    normalizedQuestion.includes("o'qish") ||
    normalizedQuestion.includes("eshitish") ||
    normalizedQuestion.includes("yozish") ||
    normalizedQuestion.includes("çteti") ||
    normalizedQuestion.includes("чтени") ||
    normalizedQuestion.includes("аудио") ||
    normalizedQuestion.includes("письм")
  ) {
    return t(askDict.skillResponse);
  }

  if (
    normalizedQuestion.includes("6.5") ||
    normalizedQuestion.includes("score") ||
    normalizedQuestion.includes("ball") ||
    normalizedQuestion.includes("improve") ||
    normalizedQuestion.includes("oshir") ||
    normalizedQuestion.includes("oşir") ||
    normalizedQuestion.includes("балл")
  ) {
    return t(askDict.scoreResponse);
  }

  if (
    normalizedQuestion.includes("desktop") ||
    normalizedQuestion.includes("mobile") ||
    normalizedQuestion.includes("phone") ||
    normalizedQuestion.includes("kompyuter") ||
    normalizedQuestion.includes("telefon") ||
    normalizedQuestion.includes("мобил") ||
    normalizedQuestion.includes("компьютер")
  ) {
    return t(askDict.desktopResponse);
  }

  if (
    normalizedQuestion.includes("trial") ||
    normalizedQuestion.includes("pricing") ||
    normalizedQuestion.includes("cost") ||
    normalizedQuestion.includes("narx") ||
    normalizedQuestion.includes("bepul") ||
    normalizedQuestion.includes("цен") ||
    normalizedQuestion.includes("стоимост")
  ) {
    return t(askDict.trialResponse);
  }

  return t(askDict.generalResponse);
}

function AskAIBox({ className, compact = false }) {
  const { t } = useLanguage();
  const askDict = landingTranslations.askAi;

  const [question, setQuestion] = useState("");
  const [selectedKey, setSelectedKey] = useState("");
  const [isPending, startTransition] = useTransition();

  const currentAnswer = getLocalizedAiResponse(selectedKey, t, askDict);

  const updateAnswer = (nextQuestion) => {
    startTransition(() => {
      setSelectedKey(nextQuestion);
    });
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    updateAnswer(question);
  };

  return (
    <div className={clsx("space-y-5", className)}>
      <div className="flex flex-wrap gap-2">
        {askAiSuggestions.map((suggestion) => (
          <button
            className="cursor-pointer border border-slate-200/90 bg-transparent px-4 py-2 text-sm text-slate-600 transition hover:border-emerald-300 hover:text-emerald-700"
            key={suggestion}
            onClick={() => {
              setQuestion(suggestion);
              updateAnswer(suggestion);
            }}
            type="button"
          >
            {suggestion}
          </button>
        ))}
      </div>

      <form className="space-y-4" onSubmit={handleSubmit}>
        <label className="block">
          <span className="mb-3 inline-flex items-center gap-2 text-sm font-medium text-slate-600">
            <Sparkles className="h-4 w-4 text-emerald-500" />
            {t(askDict.instruction)}
          </span>
          <textarea
            className="input-shell min-h-[120px] resize-none rounded-none border-slate-300 bg-transparent shadow-none focus:border-emerald-300 focus:shadow-none"
            onChange={(event) => setQuestion(event.target.value)}
            placeholder={t(askDict.placeholder)}
            rows={compact ? 3 : 5}
            value={question}
          />
        </label>

        <MagneticButton
          innerClassName="group cursor-pointer relative inline-flex items-center justify-center overflow-hidden rounded-full border border-emerald-300/20 bg-emerald-500 px-6 py-3 text-sm font-semibold text-slate-950 shadow-[0_18px_45px_-28px_rgba(16,185,129,0.72)]"
          type="submit"
        >
          <span className="absolute inset-0 flex h-full w-full justify-center [transform:skew(-12deg)_translateX(-150%)] group-hover:duration-1000 group-hover:[transform:skew(-12deg)_translateX(150%)]">
            <span className="h-full w-8 bg-white/35 blur-sm" />
          </span>
          <span className="relative inline-flex items-center gap-2">
            <span>{isPending ? t(askDict.thinking) : t(askDict.button)}</span>
            <ArrowRight className="h-4 w-4" />
          </span>
        </MagneticButton>
      </form>

      <div className="border border-slate-200/90 bg-transparent p-5">
        <p className="mb-2 text-xs font-semibold uppercase tracking-[0.24em] text-emerald-700">
          {t(askDict.responseLabel)}
        </p>
        <p className="text-[0.98rem] leading-8 text-slate-600">{currentAnswer}</p>
      </div>
    </div>
  );
}

export default AskAIBox;
