import { useState, useEffect, useRef } from "react";
import { QRCodeSVG } from "qrcode.react";
import { HelpCircle, ChevronDown, Check, ThumbsUp, ThumbsDown, QrCode, AlertTriangle, ShieldAlert, Maximize2, Clock, Smartphone, FileText } from "lucide-react";
import { useLanguage } from "../../../context/LanguageContext";
import { getMyProfile } from "../../../services/studentService";
import { ShieldCheck } from "lucide-react";
import { isMobileDevice } from "../../../utils/device";

/**
 * Clean, sharp, angular (no rounded corners) QR Pairing Component.
 * Fully localized to whichever language is currently selected (uz, uz-latn, ru, en).
 */
export default function ExamPhoneLockPairing({
  sessionId,
  examType = "Exam",
  durationLabel = "",
  onPhoneConfirmed,
  onBreach,
  externalSocket,
}) {
  const { language = "uz" } = useLanguage();
  const [activeFaq, setActiveFaq] = useState(null); // 'no_phone' | 'why_scan' | null
  const [feedbackGiven, setFeedbackGiven] = useState(null); // 'yes' | 'no' | null
  const [isExempt, setIsExempt] = useState(false);
  const [isCheckingExemption, setIsCheckingExemption] = useState(true);
  const [isPhoneConfirmed, setIsPhoneConfirmed] = useState(false);
  const [isMobile, setIsMobile] = useState(() => isMobileDevice());
  const socketRef = useRef(null);

  useEffect(() => {
    const handleResize = () => {
      setIsMobile(isMobileDevice());
    };
    window.addEventListener("resize", handleResize);
    window.addEventListener("orientationchange", handleResize);
    return () => {
      window.removeEventListener("resize", handleResize);
      window.removeEventListener("orientationchange", handleResize);
    };
  }, []);

  useEffect(() => {
    let isMounted = true;
    getMyProfile({ force: true })
      .then((res) => {
        if (!isMounted) return;
        const exemption = res?.profile?.phoneExemption;
        if (exemption?.isExempt && exemption?.exemptUntil && new Date(exemption.exemptUntil) > new Date()) {
          setIsExempt(true);
        } else {
          setIsExempt(false);
        }
      })
      .catch((err) => {
        console.warn("Could not check student phone exemption:", err);
      })
      .finally(() => {
        if (isMounted) setIsCheckingExemption(false);
      });

    return () => {
      isMounted = false;
    };
  }, []);

  const origin = typeof window !== "undefined" ? window.location.origin : "http://localhost:5173";
  const phoneLockUrl = `${origin}/exam/phone-lock/${sessionId}?type=${encodeURIComponent(
    examType
  )}&duration=${encodeURIComponent(durationLabel)}&lang=${language}`;

  useEffect(() => {
    // When opened from phone or when managed by external socket, skip internal socket
    if (isMobile || externalSocket) {
      return;
    }

    let isMounted = true;
    let reconnectTimeout = null;

    function getWsUrl() {
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      const host = window.location.hostname;
      if (window.location.port === "5173") {
        return `${protocol}//${host}:5000/ws/exam-phone-lock`;
      }
      const port = window.location.port ? `:${window.location.port}` : "";
      return `${protocol}//${host}${port}/ws/exam-phone-lock`;
    }

    function connect() {
      if (!isMounted) return;
      let ws;
      try {
        ws = new WebSocket(getWsUrl());
      } catch (err) {
        console.warn("[pairing] ws error:", err);
        scheduleReconnect();
        return;
      }

      socketRef.current = ws;

      ws.onopen = () => {
        if (!isMounted) return;
        ws.send(
          JSON.stringify({
            type: "REGISTER",
            sessionId,
            role: "pc",
          })
        );
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data.type === "START_EXAM_NOW") {
            setIsPhoneConfirmed(true);
          } else if (data.type === "PHONE_BREACH") {
            if (typeof onBreach === "function") {
              onBreach(data.reason);
            }
          }
        } catch (err) {
          console.error("ws parse error", err);
        }
      };

      ws.onclose = () => {
        if (!isMounted) return;
        scheduleReconnect();
      };
    }

    function scheduleReconnect() {
      if (!isMounted) return;
      if (reconnectTimeout) window.clearTimeout(reconnectTimeout);
      reconnectTimeout = window.setTimeout(connect, 3000);
    }

    connect();

    return () => {
      isMounted = false;
      if (reconnectTimeout) window.clearTimeout(reconnectTimeout);
      if (socketRef.current) {
        socketRef.current.close();
        socketRef.current = null;
      }
    };
  }, [sessionId, onBreach, isMobile, externalSocket]);

  const faqs = {
    uz: {
      beforeYouStart: "BOSHLASHDAN OLDIN",
      scanTitle: "Telefoningiz orqali QR kodni skanerlang",
      scanPrompt: "QOIDALARNI O'QISH VA TESTNI BOSHLASH UCHUN TELEFON BILAN SKANERLANG",
      noPhoneQ: "Telefoningiz yo'qmi?",
      noPhoneA:
        "Agar shaxsiy telefoningiz bo'lmasa, ota-onangiz telefonidan foydalanishingiz yoki o'qituvchingizga aytib sizni 'telefonsiz' deb belgilashini so'rashingiz mumkin. O'qituvchi sizga vaqtincha (4 soat) yoki 7 kunga telefonsiz topshirishga ruxsat bera oladi.",
      whyScanQ: "Nega telefon orqali skanerlash kerak?",
      whyScanA:
        "IELTS imtihoni shaffofligini ta'minlash uchun. Telefon orqali qoidalar tasdiqlanadi va test vaqtida chetdan yordam (ChatGPT, Telegram) olinmasligi uchun telefon band qilinadi.",
      wasHelpful: "Bu ma'lumot yordam berdimi?",
      yes: "Ha",
      no: "Yo'q",
      thankYou: "Rahmat!",
      mobileNotice: "Imtihon xavfsizlik qoidalari",
      mobileSubtitle: "Imtihon qoidalari bilan tanishing va testni boshlang",
      exemptNotice: "O'qituvchi tomonidan telefonsiz topshirishga ruxsat berilgan",
      exemptSubtitle: "Imtihon qoidalari bilan tanishing va testni boshlang",
      rulesDocumentTitle: "RASMIY IMTIHON XAVFSIZLIK QOIDALARI",
      ruleFull: "Test faqat to'liq ekran (F11) rejimida o'tadi. Esc yoki to'liq ekrandan chiqish tugmasini bosmang.",
      ruleFullMobile: "Test to'liq ekran rejimida o'tadi. Sahifadan yoki brauzerdan chiqmang.",
      ruleDevTools: "F12, Ctrl+Shift+I yoki DevTools (kod tekshirish) ochish qat'iyan taqiqlanadi — test bekor qilinadi.",
      rulePrintScreen: "PrtSc (Print Screen) yoki skrinshot/video yozish taqiqlanadi.",
      ruleLeave: "Boshqa sahifaga o'tmang, brauzerni minimallashtirmang. Aks holda test avtomatik topshiriladi.",
      ruleSplit: "Split-screen (ekranni bo'lish) yoki brauzer sun'iy intellekt yon panellari (Gemini, Copilot) taqiqlanadi.",
      ruleSplitMobile: "Split-screen (ekranni bo'lish), suzuvchi oynalar yoki boshqa ilovalarga o'tish taqiqlanadi.",
      iUnderstand: "Tushundim va Testni boshlash",
    },
    "uz-latn": {
      beforeYouStart: "BAŞLASHDAN OLDIN",
      scanTitle: "Telefoningiz orqali QR kodni skanerlang",
      scanPrompt: "QOIDALARNI ÖQIŞ VA TESTNI BAŞLAŞ UÇUN TELEFON BILAN SKANERLANG",
      noPhoneQ: "Telefoningiz yöqmi?",
      noPhoneA:
        "Agar şaxsiy telefoningiz bölmasa, ota-onangiz telefonidan foydalanişingiz yoki öqituvçingizga aytib sizni 'telefonsiz' deb belgilaşini söraşingiz mumkin. Öqituvçi sizga vaqtinça (4 soat) yoki 7 kunga telefonsiz topşirişga ruxsat bera oladi.",
      whyScanQ: "Nega telefon orqali skanerlaş kerak?",
      whyScanA:
        "IELTS imtihoni şaffofligini ta'minlaş uçun. Telefoningiz orqali qoidalar tasdiqlanadi va test vaqtida çetdan yordam (ChatGPT, Telegram) olinmasligi uçun telefon band qilinadi.",
      wasHelpful: "Bu ma'lumot yordam berdimi?",
      yes: "Ha",
      no: "Yöq",
      thankYou: "Rahmat!",
      mobileNotice: "İmtihon xavfsizlik qoidaları",
      mobileSubtitle: "İmtihon qoidalari bilan tanişing va testni başlang",
      exemptNotice: "Öqituvçi tomonidan telefonsiz topşirişga ruxsat berilgan",
      exemptSubtitle: "İmtihon qoidalari bilan tanişing va testni başlang",
      rulesDocumentTitle: "RASMİY İMTİHON XAVFSİZLİK QOİDALARİ",
      ruleFull: "Test faqat töliq ekran (F11) rejimida ötadi. Esc yoki töliq ekrandan çıqış tugmasini bosmang.",
      ruleFullMobile: "Test töliq ekran rejimida ötadi. Sahifadan yoki brauzerdan çiqmang.",
      ruleDevTools: "F12, Ctrl+Shift+I yoki DevTools (kod tekşiriş) oçiş qat'iyan taqiqlanadi — test bekor qilinadi.",
      rulePrintScreen: "PrtSc (Print Screen) yoki skrinşot/video yoziş taqiqlanadi.",
      ruleLeave: "Başqa sahifaga ötmang, brauzerni minimallaştirmang. Aks holda test avtomatik topşiriladi.",
      ruleSplit: "Split-screen (ekranni böliş) yoki brauzer sun'iy intellekt yon panellari (Gemini, Copilot) taqiqlanadi.",
      ruleSplitMobile: "Split-screen (ekranni böliş), suzuvçi oynalar yoki başqa ilovalarga ötiş taqiqlanadi.",
      iUnderstand: "Tuşundim va Testni başlaş",
    },
    ru: {
      beforeYouStart: "ПЕРЕД НАЧАЛОМ",
      scanTitle: "Отсканируйте QR-код своим телефоном",
      scanPrompt: "ОТСКАНИРУЙТЕ ТЕЛЕФОНОМ, ЧТОБЫ ПРОЧИТАТЬ ПРАВИЛА И НАЧАТЬ ТЕСТ",
      noPhoneQ: "Нет телефона с собой?",
      noPhoneA:
        "Если у вас нет личного телефона, вы можете воспользоваться телефоном родителей или попросить преподавателя отметить вас 'без телефона'. Преподаватель может открыть допуск на 4 часа или на 7 дней.",
      whyScanQ: "Зачем нужно сканировать телефон?",
      whyScanA:
        "Для гарантии честности экзамена IELTS. Телефон подтверждает правила и блокируется на столе, предотвращая подсказки через сторонние мессенджеры и ИИ.",
      wasHelpful: "Было ли это полезно?",
      yes: "Да",
      no: "Нет",
      thankYou: "Спасибо!",
      mobileNotice: "Регламент безопасности экзамена",
      mobileSubtitle: "Ознакомьтесь с правилами экзамена перед началом",
      exemptNotice: "Преподаватель предоставил допуск без телефона",
      exemptSubtitle: "Ознакомьтесь с правилами экзамена перед началом",
      rulesDocumentTitle: "ОФИЦИАЛЬНЫЙ РЕГЛАМЕНТ БЕЗОПАСНОСТИ ЭКЗАМЕНА",
      ruleFull: "Тест проходит строго в полноэкранном режиме (F11). Не нажимайте Esc и не выходите из полноэкранного режима.",
      ruleFullMobile: "Тест проходит в полноэкранном режиме. Не сворачивайте браузер и не переключайте приложения.",
      ruleDevTools: "НЕ нажимайте F12, Ctrl+Shift+I и не открывайте средства разработчика — тест будет аннулирован.",
      rulePrintScreen: "НЕ нажимайте PrtSc (Print Screen) и не делайте снимки экрана или запись видео.",
      ruleLeave: "НЕ переключайте вкладки и не сворачивайте браузер — задание будет автоматически завершено.",
      ruleSplit: "Режим разделения экрана (Split-Screen) и боковые панели ИИ (Gemini, Copilot) строго запрещены.",
      ruleSplitMobile: "Разделение экрана (Split-Screen), всплывающие окна и переключение приложений строго запрещены.",
      iUnderstand: "Я ознакомился(лась) и начать тест",
    },
    en: {
      beforeYouStart: "BEFORE YOU START",
      scanTitle: "Scan with your phone QR code",
      scanPrompt: "SCAN WITH YOUR PHONE TO VIEW EXAM RULES & START",
      noPhoneQ: "Don't have a phone?",
      noPhoneA:
        "If you don't have a personal phone, you can borrow a parent's phone or inform your teacher to mark you as 'without phone'. Your teacher can grant phone exemption for the next 4 hours or for 7 days.",
      whyScanQ: "Why scan with your phone?",
      whyScanA:
        "To preserve IELTS exam authenticity. Scanning verifies the exam rules on your secondary device and prevents unauthorized mobile apps (Telegram, ChatGPT) while taking the test on your PC.",
      wasHelpful: "Was this helpful?",
      yes: "Yes",
      no: "No",
      thankYou: "Thank you!",
      mobileNotice: "Exam Security Protocol",
      mobileSubtitle: "Review the exam security protocol to begin",
      exemptNotice: "Exempted from phone requirement by your teacher",
      exemptSubtitle: "Review the exam security protocol to begin",
      rulesDocumentTitle: "OFFICIAL EXAM SECURITY PROTOCOL",
      ruleFull: "The test runs strictly in Full Screen (F11). Do not press Esc or attempt to exit full screen.",
      ruleFullMobile: "The test runs in full screen mode. Do not leave the browser or switch applications.",
      ruleDevTools: "Do NOT press F12, Ctrl+Shift+I, or open Developer Tools — the exam will be auto-submitted.",
      rulePrintScreen: "Do NOT press PrtSc (Print Screen) or attempt screen captures / recordings.",
      ruleLeave: "Do NOT switch tabs or minimize the browser window. Doing so immediately completes the task.",
      ruleSplit: "Split-screen modes, dual windows, and browser AI sidebars (Gemini, Copilot) are strictly blocked.",
      ruleSplitMobile: "Split-screen mode, floating windows, and app switching are strictly prohibited.",
      iUnderstand: "I Understand & Start Exam",
    },
  };

  const f = faqs[language] || faqs.uz;

  return (
    <div className="w-full text-center">
      {isMobile || isExempt ? (
        <div className="py-2 text-left space-y-4 max-w-lg mx-auto">
          {/* Header */}
          <div className="text-center space-y-1">
            <div className="mx-auto inline-flex items-center gap-1.5 border border-emerald-600/30 bg-emerald-50 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-emerald-700">
              {isMobile ? (
                <Smartphone className="h-4 w-4 text-emerald-600" />
              ) : (
                <ShieldCheck className="h-4 w-4 text-emerald-600" />
              )}
              <span>{isMobile ? f.mobileNotice : f.exemptNotice}</span>
            </div>
            <h2 className="text-lg font-black tracking-tight text-slate-900 pt-1">
              {f.rulesDocumentTitle}
            </h2>
            <p className="text-xs text-slate-500">
              {isMobile ? f.mobileSubtitle : f.exemptSubtitle}
            </p>
          </div>

          {/* Document of Rules */}
          <div className="border border-slate-200 bg-slate-50/80 p-4 space-y-3 text-xs leading-relaxed text-slate-700 shadow-inner max-h-[280px] sm:max-h-[300px] overflow-y-auto">
            <div className="flex items-start gap-2.5">
              <Maximize2 className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
              <p>{isMobile ? f.ruleFullMobile : f.ruleFull}</p>
            </div>
            <div className="flex items-start gap-2.5">
              <ShieldAlert className="h-4 w-4 text-rose-600 shrink-0 mt-0.5" />
              <p>{f.ruleDevTools}</p>
            </div>
            <div className="flex items-start gap-2.5">
              <ShieldAlert className="h-4 w-4 text-rose-600 shrink-0 mt-0.5" />
              <p>{f.rulePrintScreen}</p>
            </div>
            <div className="flex items-start gap-2.5">
              <Clock className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
              <p>{f.ruleLeave}</p>
            </div>
            <div className="flex items-start gap-2.5">
              <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
              <p>{isMobile ? f.ruleSplitMobile : f.ruleSplit}</p>
            </div>
          </div>

          {/* I Understand & Start Button */}
          <div className="pt-2 text-center">
            <button
              type="button"
              onClick={() => {
                if (typeof onPhoneConfirmed === "function") {
                  onPhoneConfirmed();
                }
              }}
              className="inline-flex w-full items-center justify-center border border-emerald-600 bg-emerald-600 py-3 text-xs font-black uppercase tracking-[0.18em] text-white transition-colors hover:bg-emerald-700 shadow-sm cursor-pointer active:scale-[0.99]"
            >
              {f.iUnderstand}
            </button>
          </div>
        </div>
      ) : isPhoneConfirmed ? (
        <div className="py-6 text-center space-y-4">
          <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-emerald-500/10 border-2 border-emerald-500 text-emerald-600 animate-pulse">
            <Check className="h-8 w-8 stroke-[3]" />
          </div>
          <div>
            <p className="text-sm font-bold uppercase tracking-wider text-slate-900">
              {language === "ru"
                ? "Телефон успешно заблокирован!"
                : language === "uz-latn"
                ? "Telefon muvaffaqiyatli band qilindi!"
                : language === "en"
                ? "Phone Locked Successfully!"
                : "Telefon muvaffaqiyatli band qilindi!"}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              {language === "ru"
                ? "Нажмите кнопку ниже, чтобы войти в полноэкранный режим (F11) и начать тест"
                : language === "uz-latn"
                ? "To'liq ekran (F11) rejimiga o'tish va testni boshlash uchun quyidagi tugmani bosing"
                : language === "en"
                ? "Click the button below to enter Fullscreen (F11) and begin the test"
                : "To'liq ekran (F11) rejimiga o'tish va testni boshlash uchun quyidagi tugmani bosing"}
            </p>
          </div>

          <button
            type="button"
            onClick={() => {
              if (typeof onPhoneConfirmed === "function") {
                onPhoneConfirmed();
              }
            }}
            className="mt-2 inline-flex w-full items-center justify-center gap-2 border border-emerald-600 bg-emerald-600 px-6 py-3.5 text-xs font-black uppercase tracking-[0.18em] text-white shadow-lg transition-all hover:bg-emerald-700 active:scale-[0.99] cursor-pointer"
          >
            <Maximize2 className="h-4 w-4" />
            {language === "ru"
              ? "Войти в полный экран и начать (F11)"
              : language === "uz-latn"
              ? "To'liq ekranda boshlash (F11)"
              : language === "en"
              ? "Start in Fullscreen (F11)"
              : "To'liq ekranda boshlash (F11)"}
          </button>
        </div>
      ) : (
        <>
          {/* Top side text - matches original design */}
          <div className="mb-4 space-y-1.5">
            <p className="text-[11px] font-semibold uppercase tracking-[0.24em] text-slate-400">
              {f.beforeYouStart}
            </p>
            <div className="inline-flex items-center justify-center gap-1.5 text-[11px] font-bold uppercase tracking-[0.14em] text-slate-500 pt-1">
              <QrCode className="h-3.5 w-3.5 text-emerald-500 shrink-0" />
              <span>{f.scanPrompt}</span>
            </div>
          </div>

          {/* Crisp Square QR Frame (No round borders) */}
          <div className="mx-auto inline-block border-2 border-slate-900 bg-white p-4 shadow-sm">
            <QRCodeSVG value={phoneLockUrl} size={180} level="M" />
          </div>
        </>
      )}

      {/* Interactive FAQ Links (Only shown on desktop when scanning is needed) */}
      {!isMobile && !isExempt && !isPhoneConfirmed ? (
        <div className="mx-auto mt-6 max-w-md space-y-2 text-left">
          {/* Item 1: Don't have a phone? */}
          <div className="border border-slate-200 bg-slate-50/70">
            <button
              type="button"
              onClick={() => setActiveFaq(activeFaq === "no_phone" ? null : "no_phone")}
              className="flex w-full items-center justify-between px-4 py-2.5 text-xs font-semibold text-slate-800 hover:text-emerald-700 transition-colors"
            >
              <span className="flex items-center gap-2">
                <HelpCircle className="h-3.5 w-3.5 text-slate-500" />
                {f.noPhoneQ}
              </span>
              <ChevronDown
                className={`h-4 w-4 text-slate-400 transition-transform ${
                  activeFaq === "no_phone" ? "rotate-180" : ""
                }`}
              />
            </button>
            {activeFaq === "no_phone" ? (
              <div className="border-t border-slate-200 bg-white px-4 py-3 text-xs leading-relaxed text-slate-600">
                <p>{f.noPhoneA}</p>
                <div className="mt-3 flex items-center gap-2 pt-2 border-t border-slate-100 text-[11px] text-slate-500">
                  <span>{f.wasHelpful}</span>
                  {feedbackGiven ? (
                    <span className="font-semibold text-emerald-600 flex items-center gap-1">
                      <Check className="h-3 w-3" /> {f.thankYou}
                    </span>
                  ) : (
                    <div className="flex gap-1.5">
                      <button
                        type="button"
                        onClick={() => setFeedbackGiven("yes")}
                        className="inline-flex items-center gap-1 border border-slate-300 px-2 py-0.5 hover:bg-slate-100 hover:text-slate-800"
                      >
                        <ThumbsUp className="h-3 w-3" /> {f.yes}
                      </button>
                      <button
                        type="button"
                        onClick={() => setFeedbackGiven("no")}
                        className="inline-flex items-center gap-1 border border-slate-300 px-2 py-0.5 hover:bg-slate-100 hover:text-slate-800"
                      >
                        <ThumbsDown className="h-3 w-3" /> {f.no}
                      </button>
                    </div>
                  )}
                </div>
              </div>
            ) : null}
          </div>

          {/* Item 2: Why scanning? */}
          <div className="border border-slate-200 bg-slate-50/70">
            <button
              type="button"
              onClick={() => setActiveFaq(activeFaq === "why_scan" ? null : "why_scan")}
              className="flex w-full items-center justify-between px-4 py-2.5 text-xs font-semibold text-slate-800 hover:text-emerald-700 transition-colors"
            >
              <span className="flex items-center gap-2">
                <HelpCircle className="h-3.5 w-3.5 text-slate-500" />
                {f.whyScanQ}
              </span>
              <ChevronDown
                className={`h-4 w-4 text-slate-400 transition-transform ${
                  activeFaq === "why_scan" ? "rotate-180" : ""
                }`}
              />
            </button>
            {activeFaq === "why_scan" ? (
              <div className="border-t border-slate-200 bg-white px-4 py-3 text-xs leading-relaxed text-slate-600">
                <p>{f.whyScanA}</p>
                <div className="mt-3 flex items-center gap-2 pt-2 border-t border-slate-100 text-[11px] text-slate-500">
                  <span>{f.wasHelpful}</span>
                  {feedbackGiven ? (
                    <span className="font-semibold text-emerald-600 flex items-center gap-1">
                      <Check className="h-3 w-3" /> {f.thankYou}
                    </span>
                  ) : (
                    <div className="flex gap-1.5">
                      <button
                        type="button"
                        onClick={() => setFeedbackGiven("yes")}
                        className="inline-flex items-center gap-1 border border-slate-300 px-2 py-0.5 hover:bg-slate-100 hover:text-slate-800"
                      >
                        <ThumbsUp className="h-3 w-3" /> {f.yes}
                      </button>
                      <button
                        type="button"
                        onClick={() => setFeedbackGiven("no")}
                        className="inline-flex items-center gap-1 border border-slate-300 px-2 py-0.5 hover:bg-slate-100 hover:text-slate-800"
                      >
                        <ThumbsDown className="h-3 w-3" /> {f.no}
                      </button>
                    </div>
                  )}
                </div>
              </div>
            ) : null}
          </div>
        </div>
      ) : null}
    </div>
  );
}
