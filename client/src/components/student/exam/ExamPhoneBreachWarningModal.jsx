import { useEffect, useRef, useState } from "react";
import { ShieldAlert, AlertTriangle, Smartphone } from "lucide-react";
import ExamPopup from "./ExamPopup";
import { useLanguage } from "../../../context/LanguageContext";

export default function ExamPhoneBreachWarningModal({
  isOpen,
  reason = "",
  breachCount = 1,
  maxBreaches = 2,
  onAutoDisqualify,
}) {
  const { language = "uz" } = useLanguage();
  const [secondsLeft, setSecondsLeft] = useState(30);
  const onTimeoutRef = useRef(onAutoDisqualify);

  useEffect(() => {
    onTimeoutRef.current = onAutoDisqualify;
  }, [onAutoDisqualify]);

  useEffect(() => {
    setSecondsLeft(30);
    if (!isOpen) return;

    const appRoot = document.getElementById("root");
    const wasInert = appRoot?.inert;
    if (appRoot) appRoot.inert = true;

    const deadline = Date.now() + 30_000;
    const interval = window.setInterval(() => {
      setSecondsLeft(Math.max(0, Math.ceil((deadline - Date.now()) / 1000)));
    }, 250);
    const timeout = window.setTimeout(() => onTimeoutRef.current?.(), 30_000);

    return () => {
      window.clearInterval(interval);
      window.clearTimeout(timeout);
      if (appRoot) appRoot.inert = wasInert;
    };
  }, [isOpen]);

  const texts = {
    uz: {
      eyebrow: "XAVFSIZLIK OGOHLANTIRISHI",
      title: "Telefon qulflash holati buzildi!",
      strikeLabel: `Ogohlantirish: ${breachCount} / ${maxBreaches} (Oxirgi ogohlantirish)`,
      desc: "Telefoningiz blokirovka oynasidan chiqdi yoki boshqa ilovaga o'tildi. Test vaqtida telefondan foydalanish qat'iyan taqiqlanadi.",
      warningBold: "OGOHLANTIRISH: Agar bunday holat yana takrorlansa yoki davom etsa, test natijalaringiz AVTOMATIK TO'XTATILADI va yakunlanadi!",
      timerPrefix: "Avtomatik yakunlanishiga:",
      timerSuffix: "soniya",
      resumeInstruction: "Telefoningizda blokirovka oynasiga qayting. Test avtomatik davom etadi.",
    },
    "uz-latn": {
      eyebrow: "XAVFSİZLİK OGOHLANTİRİŞİ",
      title: "Telefon qulflash holati buzildi!",
      strikeLabel: `Ogohlantiriş: ${breachCount} / ${maxBreaches} (Oxirgi ogohlantiriş)`,
      desc: "Telefoningiz blokirovka oynasidan çiqdi yoki başqa ilovaga ötildi. Test vaqtida telefondan foydalaniş qat'iyan taqiqlanadi.",
      warningBold: "OGOHLANTİRİŞ: Agar bunday holat yana takrorlansa yoki davom etsa, test natijalaringiz AVTOMATİK TÖXTATİLADİ va yakunlanadi!",
      timerPrefix: "Avtomatik yakunlanişiga:",
      timerSuffix: "soniya",
      resumeInstruction: "Telefoningizda blokirovka oynasiga qayting. Test avtomatik davom etadi.",
    },
    ru: {
      eyebrow: "ПРЕДУПРЕЖДЕНИЕ БЕЗОПАСНОСТИ",
      title: "Нарушение блокировки телефона!",
      strikeLabel: `Предупреждение: ${breachCount} из ${maxBreaches} (Последнее предупреждение)`,
      desc: "Телефон покинул экран блокировки или было открыто другое приложение. Во время экзамена телефоном пользоваться запрещено.",
      warningBold: "ВНИМАНИЕ: Если подобное повторится или продолжится, ваши результаты теста будут АВТОМАТИЧЕСКИ ОСТАНОВЛЕНЫ!",
      timerPrefix: "До авто-завершения:",
      timerSuffix: "сек",
      resumeInstruction: "Вернитесь на экран блокировки телефона. Тест продолжится автоматически.",
    },
    en: {
      eyebrow: "SECURITY WARNING",
      title: "Phone Lock Breach Detected!",
      strikeLabel: `Warning ${breachCount} of ${maxBreaches} (Final Warning)`,
      desc: "Your phone left the lock screen or switched to another application. Using your phone during the exam is strictly prohibited.",
      warningBold: "WARNING: If you continue in such way or this happens again, your test results will be AUTOMATICALLY STOPPED!",
      timerPrefix: "Auto-terminating in:",
      timerSuffix: "s",
      resumeInstruction: "Return to the lock screen on your phone. The test will resume automatically.",
    },
  };

  const t = texts[language] || texts.uz;

  return (
    <ExamPopup isOpen={isOpen} maxWidthClass="max-w-lg">
      <div
        className="text-center space-y-4"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="phone-breach-title"
        aria-describedby="phone-breach-instructions"
      >
        {/* Animated Warning Icon */}
        <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl border-2 border-rose-500/40 bg-rose-500/10 text-rose-600 shadow-[0_0_30px_-5px_rgba(244,63,94,0.3)] animate-pulse">
          <ShieldAlert className="h-8 w-8 stroke-[2.2]" />
        </div>

        {/* Eyebrow & Title */}
        <div>
          <span className="inline-flex items-center gap-1.5 border border-rose-500/30 bg-rose-50 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-rose-700">
            <Smartphone className="h-3.5 w-3.5" />
            {t.eyebrow}
          </span>
          <h2 id="phone-breach-title" className="mt-2 text-xl font-black tracking-tight text-slate-900">
            {t.title}
          </h2>
          <div className="mt-1.5 inline-flex items-center gap-1.5 rounded-full bg-amber-50 border border-amber-300 px-3 py-0.5 text-[11px] font-bold text-amber-800">
            <AlertTriangle className="h-3 w-3 text-amber-600" />
            {t.strikeLabel}
          </div>
        </div>

        {/* Reason / Explanation */}
        <div className="border border-slate-200 bg-slate-50/80 p-3.5 text-xs text-slate-600 leading-relaxed text-left">
          <p>{reason ? `${t.desc} (${reason})` : t.desc}</p>
        </div>

        {/* Consequence Alert Box */}
        <div className="border border-rose-300 bg-rose-50/90 p-4 text-xs font-semibold leading-relaxed text-rose-800 text-left">
          <p>{t.warningBold}</p>
        </div>

        {/* Timer countdown */}
        <div className="text-xs text-slate-500 font-medium">
          {t.timerPrefix} <span className="font-bold text-rose-600">{secondsLeft}</span> {t.timerSuffix}
        </div>

        <p id="phone-breach-instructions" className="text-sm font-semibold text-slate-700">
          {t.resumeInstruction}
        </p>
      </div>
    </ExamPopup>
  );
}
