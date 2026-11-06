import { useState, useEffect, useRef } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import {
  Smartphone,
  ShieldCheck,
  ShieldAlert,
  AlertTriangle,
  Lock,
  CheckCircle2,
  Maximize2,
  Clock,
  ArrowDownCircle,
} from "lucide-react";

export default function ExamPhoneLockPage() {
  const { sessionId: paramSessionId } = useParams();
  const [searchParams] = useSearchParams();
  const sessionId = paramSessionId || searchParams.get("sessionId") || "exam-session";
  const examType = searchParams.get("type") || "Reading / Listening / Writing";
  const durationLabel = searchParams.get("duration") || "timed";
  const language = searchParams.get("lang") || "uz";

  // States: "reading_rules" | "counting" | "locked" | "breached" | "disconnected"
  const [pageState, setPageState] = useState("reading_rules");
  const [countdown, setCountdown] = useState(3);
  const [breachCount, setBreachCount] = useState(0);
  const [lastBreachReason, setLastBreachReason] = useState("");
  const [hasScrolledToBottom, setHasScrolledToBottom] = useState(false);
  const rulesContainerRef = useRef(null);
  const socketRef = useRef(null);
  const wakeLockRef = useRef(null);
  const countdownIntervalRef = useRef(null);

  // Screen Wake Lock so phone doesn't sleep
  useEffect(() => {
    let released = false;

    async function requestWakeLock() {
      try {
        if ("wakeLock" in navigator && !released) {
          wakeLockRef.current = await navigator.wakeLock.request("screen");
        }
      } catch (err) {
        console.warn("WakeLock request error", err);
      }
    }

    requestWakeLock();

    const handleReacquire = () => {
      if (document.visibilityState === "visible") {
        requestWakeLock();
      }
    };
    document.addEventListener("visibilitychange", handleReacquire);

    return () => {
      released = true;
      document.removeEventListener("visibilitychange", handleReacquire);
      if (wakeLockRef.current) {
        wakeLockRef.current.release().catch(() => {});
        wakeLockRef.current = null;
      }
    };
  }, []);

  // Connect WebSocket to Server
  useEffect(() => {
    let wsUrl = "";
    if (window.location.hostname === "aven.courses" || window.location.hostname.includes("railway.app")) {
      wsUrl = "wss://aven-server-production.up.railway.app/ws/exam-phone-lock";
    } else {
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      const host = window.location.hostname;
      const port = window.location.port === "5173" ? "5000" : window.location.port;
      wsUrl = `${protocol}//${host}:${port}/ws/exam-phone-lock`;
    }

    const ws = new WebSocket(wsUrl);
    socketRef.current = ws;

    ws.onopen = () => {
      ws.send(
        JSON.stringify({
          type: "REGISTER",
          sessionId,
          role: "phone",
        })
      );
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === "PHONE_LOCK_ACTIVE") {
          // Keep state locked if not counting
          setPageState((prev) => (prev === "counting" ? prev : "locked"));
        }
      } catch (err) {
        console.error("ws message parse error", err);
      }
    };

    ws.onclose = () => {
      setPageState((prev) => (prev === "locked" ? "disconnected" : prev));
    };

    return () => {
      ws.close();
      if (countdownIntervalRef.current) {
        window.clearInterval(countdownIntervalRef.current);
      }
    };
  }, [sessionId]);

  // Monitor visibility, blur, fullscreen and window resize events on the phone once locked
  useEffect(() => {
    if (pageState !== "locked") return;

    let hasBreached = false;

    const sendBreach = (reason) => {
      if (hasBreached) return;
      hasBreached = true;
      setPageState("breached");
      setBreachCount((prev) => prev + 1);
      setLastBreachReason(reason);

      if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
        socketRef.current.send(
          JSON.stringify({
            type: "PHONE_BREACH",
            sessionId,
            reason,
          })
        );
      }
    };

    const handleVisibilityChange = () => {
      if (document.hidden || document.visibilityState === "hidden") {
        sendBreach("Phone minimized, switched away, or screen closed");
      }
    };

    const handleWindowBlur = () => {
      // Any blur means user tapped outside the browser window (e.g. Floating window, Split-screen, or Gemini app)
      sendBreach("Screen lost focus (floating window or notification opened)");
    };

    const handleFullscreenChange = () => {
      const isFullscreen = !!(
        document.fullscreenElement ||
        document.webkitFullscreenElement ||
        document.mozFullScreenElement ||
        document.msFullscreenElement
      );
      if (!isFullscreen) {
        sendBreach("Full screen mode exited or floating window activated");
      }
    };

    // Detect floating windows or split screen by comparing window dimension against screen
    const checkWindowDimensions = () => {
      const screenW = window.screen.availWidth || window.screen.width;
      const screenH = window.screen.availHeight || window.screen.height;
      const winW = window.innerWidth;
      const winH = window.innerHeight;

      // If browser width or height drops below 75% of available screen size, it's floating or split
      if (screenW && winW && winW < screenW * 0.75) {
        sendBreach("Floating window or split screen detected");
      } else if (screenH && winH && winH < screenH * 0.55) {
        sendBreach("Split screen mode detected");
      }
    };

    document.addEventListener("visibilitychange", handleVisibilityChange);
    window.addEventListener("blur", handleWindowBlur);
    document.addEventListener("fullscreenchange", handleFullscreenChange);
    document.addEventListener("webkitfullscreenchange", handleFullscreenChange);
    window.addEventListener("resize", checkWindowDimensions);

    // Initial dimension check
    checkWindowDimensions();

    return () => {
      document.removeEventListener("visibilitychange", handleVisibilityChange);
      window.removeEventListener("blur", handleWindowBlur);
      document.removeEventListener("fullscreenchange", handleFullscreenChange);
      document.removeEventListener("webkitfullscreenchange", handleFullscreenChange);
      window.removeEventListener("resize", checkWindowDimensions);
    };
  }, [pageState, sessionId]);

  const handleScroll = (e) => {
    const el = e.target;
    if (el.scrollHeight - el.scrollTop - el.clientHeight < 40) {
      setHasScrolledToBottom(true);
    }
  };

  const enterFullscreen = () => {
    try {
      const elem = document.documentElement;
      if (elem.requestFullscreen) {
        elem.requestFullscreen().catch(() => {});
      } else if (elem.webkitRequestFullscreen) {
        elem.webkitRequestFullscreen().catch(() => {});
      } else if (elem.msRequestFullscreen) {
        elem.msRequestFullscreen().catch(() => {});
      }
    } catch (e) {
      // Fullscreen not supported or blocked
    }
  };

  const handleUnderstandClick = () => {
    // Attempt fullscreen on user gesture
    enterFullscreen();

    // Notify server & PC that the user read the rules and agreed
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(
        JSON.stringify({
          type: "PHONE_UNDERSTAND_CONFIRMED",
          sessionId,
        })
      );
    }
    setPageState("counting");
    setCountdown(3);

    if (countdownIntervalRef.current) {
      window.clearInterval(countdownIntervalRef.current);
    }
    countdownIntervalRef.current = window.setInterval(() => {
      setCountdown((prev) => {
        if (prev <= 1) {
          if (countdownIntervalRef.current) {
            window.clearInterval(countdownIntervalRef.current);
            countdownIntervalRef.current = null;
          }
          enterFullscreen();
          setPageState("locked");
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
  };

  const tr = {
    en: {
      attention: "EXAM SECURITY RULES",
      subtitle: "Official Anti-Cheating Protocol",
      ruleFull: "1. The test runs strictly in Full Screen (F11). Do not press Esc or attempt to exit full screen.",
      ruleDevTools: "2. Do NOT press F12, Ctrl+Shift+I, or open Developer Tools / Inspect Element.",
      rulePrintScreen: "3. Do NOT press PrtSc (Print Screen) or attempt screen recording / captures.",
      ruleLeave: "4. Do NOT switch tabs, minimize, or open other applications. Doing so triggers instant auto-completion.",
      rulePhone: "5. This phone must remain face-up on your desk. Do not touch or leave this lock screen.",
      ruleSplit: "6. Dual-app, split-screen, and browser AI sidebars (Gemini, Copilot) are strictly blocked.",
      scrollToConfirm: "Scroll down to confirm all rules",
      iUnderstand: "I Understand & Start Exam",
      startingIn: "Starting in",
      phoneLockedTitle: "Phone is Locked",
      phoneLockedSubtitle: "Exam active on your computer",
      deskNotice: "Keep your phone screen open on your desk until your test finishes.",
      breachTitle: "App Switch Detected!",
      breachDesc: "You left the lock screen. Security alert was sent to your computer exam.",
    },
    uz: {
      attention: "IMTIHON XAVFSIZLIK QOIDALARI",
      subtitle: "Rasmiy Qat'iy Qoidalar",
      ruleFull: "1. Test faqat to'liq ekran (F11) rejimida o'tadi. Esc yoki to'liq ekrandan chiqish tugmasini bosmang.",
      ruleDevTools: "2. F12, Ctrl+Shift+I yoki DevTools (kodni tekshirish) ochish qat'iyan taqiqlanadi.",
      rulePrintScreen: "3. PrtSc (Print Screen) yoki skrinshot/video yozish tugmalarini bosmang.",
      ruleLeave: "4. Boshqa sahifaga o'tmang, brauzerni minimallashtirmang. Aks holda test avtomatik topshiriladi.",
      rulePhone: "5. Ushbu telefon partada ekrani ochiq holda qolishi shart. Telefonga tegmang va ilovadan chiqmang.",
      ruleSplit: "6. Split-screen (ekranni bo'lish) yoki sun'iy intellekt yon panellari (Gemini, Copilot) qat'iyan taqiqlangan.",
      scrollToConfirm: "Barcha qoidalarni o'qish uchun pastga tushing",
      iUnderstand: "Qoidalarni tushundim va boshlash",
      startingIn: "Boshlanadi:",
      phoneLockedTitle: "Telefon Band Qilindi",
      phoneLockedSubtitle: "Test kompyuteringizda davom etmoqda",
      deskNotice: "Test tugagunga qadar telefoningizni partada ekranni ochiq qoldiring.",
      breachTitle: "Ilova almashtirildi!",
      breachDesc: "Siz telefon qulflash oynasidan chiqdingiz. Kompyuteringizga ogohlantirish yuborildi.",
    },
    "uz-latn": {
      attention: "İMTİHON XAVFSİZLİK QOİDALARİ",
      subtitle: "Rasmiy Qat'iy Qoidalar",
      ruleFull: "1. Test faqat töliq ekran (F11) rejimida ötadi. Esc yoki töliq ekrandan çıqış tugmasini bosmang.",
      ruleDevTools: "2. F12, Ctrl+Shift+I yoki DevTools (kodni tekşiriş) oçiş qat'iyan taqiqlanadi.",
      rulePrintScreen: "3. PrtSc (Print Screen) yoki skrinşot/video yoziş tugmalarini bosmang.",
      ruleLeave: "4. Başqa sahifaga ötmang, brauzerni minimallaştirmang. Aks holda test avtomatik topşiriladi.",
      rulePhone: "5. Uşbu telefon partada ekrani oçiq holda qolişi şart. Telefonga tegmang va ilovadan çıqmang.",
      ruleSplit: "6. Split-screen (ekranni böliş) yoki sun'iy intellekt yon panellari (Gemini, Copilot) qat'iyan taqiqlangan.",
      scrollToConfirm: "Barça qoidalarni öqiş uçun pastga tuşing",
      iUnderstand: "Qoidalarni tuşundim va başlaş",
      startingIn: "Başlanadi:",
      phoneLockedTitle: "Telefon Band Qilindi",
      phoneLockedSubtitle: "Test kompyuteringizda davom etmoqda",
      deskNotice: "Test tugagunga qadar telefoningizni partada ekranni oçiq qoldiring.",
      breachTitle: "İlova almaştırıldı!",
      breachDesc: "Siz telefon qulflaş oynasidan çıqdınız. Kompyuteringizga ogohlantiriş yuborildi.",
    },
    ru: {
      attention: "ПРАВИЛА БЕЗОПАСНОСТИ ЭКЗАМЕНА",
      subtitle: "Официальный регламент сдачи",
      ruleFull: "1. Тест проходит строго в полноэкранном режиме (F11). Не нажимайте Esc и не выходите из полноэкранного режима.",
      ruleDevTools: "2. НЕ нажимайте F12, Ctrl+Shift+I и не открывайте средства разработчика (DevTools).",
      rulePrintScreen: "3. НЕ нажимайте PrtSc (Print Screen) и не делайте снимки экрана или запись видео.",
      ruleLeave: "4. НЕ переключайте вкладки и не сворачивайте окно браузера — задание будет немедленно завершено.",
      rulePhone: "5. Телефон должен оставаться экраном вверх на столе. Не трогайте его до завершения теста.",
      ruleSplit: "6. Режим разделения экрана (Split-Screen) и боковые панели ИИ (Gemini, Copilot) строго запрещены.",
      scrollToConfirm: "Прокрутите вниз для ознакомления со всеми правилами",
      iUnderstand: "Я ознакомился(лась) и начать тест",
      startingIn: "Начало через",
      phoneLockedTitle: "Телефон заблокирован",
      phoneLockedSubtitle: "Экзамен идет на компьютере",
      deskNotice: "Держите экран телефона открытым на столе до завершения теста.",
      breachTitle: "Переключение приложения!",
      breachDesc: "Вы свернули экран блокировки. Сигнал тревоги отправлен на ваш компьютер.",
    },
  };

  const text = tr[language] || tr.uz;

  return (
    <main className="flex min-h-screen w-full flex-col justify-between bg-slate-950 p-5 text-white select-none">
      {/* Top Header */}
      <header className="flex w-full items-center justify-between border-b border-slate-800/80 pb-3">
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-slate-200">AVEN EXAM MONITOR</p>
          <p className="text-[10px] text-slate-500">{examType}</p>
        </div>

        {pageState !== "reading_rules" ? (
          <span
            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider ${
              pageState === "locked"
                ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                : "bg-rose-500/20 text-rose-400 border border-rose-500/30 animate-pulse"
            }`}
          >
            {pageState === "locked" ? "LOCKED & ACTIVE" : "BREACH"}
          </span>
        ) : null}
      </header>

      {/* Main Body */}
      {pageState === "reading_rules" ? (
        <div className="flex flex-col items-center w-full max-w-sm mx-auto pt-2 pb-4">
          <h1 className="text-xl font-bold tracking-tight text-white">{text.attention}</h1>

          {/* Rules List - Full height, no inner scroll */}
          <div className="mt-4 w-full divide-y divide-slate-800/60 border-y border-slate-800/80 text-xs leading-relaxed text-slate-300 text-left">
            <p className="py-2.5">{text.ruleFull}</p>
            <p className="py-2.5">{text.ruleDevTools}</p>
            <p className="py-2.5">{text.rulePrintScreen}</p>
            <p className="py-2.5">{text.ruleLeave}</p>
            <p className="py-2.5">{text.rulePhone}</p>
            <p className="py-2.5">{text.ruleSplit}</p>
          </div>

          {/* I Understand & Start Exam Button */}
          <button
            type="button"
            onClick={handleUnderstandClick}
            className="mt-6 w-full rounded-full bg-gradient-to-r from-emerald-400 via-emerald-500 to-teal-500 py-3.5 text-xs font-black uppercase tracking-[0.18em] text-white shadow-[0_16px_40px_-20px_rgba(16,185,129,0.7)] transition active:scale-[0.98]"
          >
            {text.iUnderstand}
          </button>
        </div>
      ) : pageState === "counting" ? (
        <div className="my-auto flex flex-col items-center text-center max-w-sm mx-auto">
          <div className="mb-6 flex h-28 w-28 items-center justify-center rounded-full bg-emerald-500/10 border-2 border-emerald-500/40 shadow-[0_0_60px_-10px_rgba(16,185,129,0.5)]">
            <span className="text-5xl font-black text-emerald-400 animate-pulse">{countdown}</span>
          </div>

          <h2 className="text-xl font-bold tracking-tight text-white">{text.startingIn} {countdown}...</h2>
          <p className="mt-2 text-xs leading-relaxed text-slate-400">
            {text.deskNotice}
          </p>
        </div>
      ) : pageState === "locked" ? (
        <div className="my-auto flex flex-col items-center text-center max-w-sm mx-auto">
          <div className="mb-6 flex h-24 w-24 items-center justify-center rounded-3xl bg-emerald-500/10 border border-emerald-500/30 shadow-[0_0_50px_-12px_rgba(16,185,129,0.4)]">
            <ShieldCheck className="h-12 w-12 text-emerald-400" />
          </div>

          <h2 className="text-2xl font-bold tracking-tight text-white">{text.phoneLockedTitle}</h2>
          <p className="mt-2 text-xs font-semibold uppercase tracking-[0.16em] text-emerald-400">
            {text.phoneLockedSubtitle}
          </p>

          <div className="mt-6 rounded-2xl border border-slate-800 bg-slate-900/60 p-4 text-xs leading-relaxed text-slate-400 text-left">
            <p className="text-slate-300 font-semibold mb-1">Status:</p>
            <p>{text.deskNotice}</p>
          </div>
        </div>
      ) : pageState === "breached" ? (
        <div className="my-auto flex flex-col items-center text-center max-w-sm mx-auto">
          <div className="mb-6 flex h-24 w-24 items-center justify-center rounded-3xl bg-rose-500/10 border border-rose-500/30 shadow-[0_0_50px_-12px_rgba(244,63,94,0.4)] animate-bounce">
            <ShieldAlert className="h-12 w-12 text-rose-400" />
          </div>

          <h2 className="text-2xl font-bold tracking-tight text-white">{text.breachTitle}</h2>
          <p className="mt-2 text-xs font-semibold uppercase tracking-[0.16em] text-rose-400">
            {text.breachDesc}
          </p>

          <p className="mt-4 text-xs leading-relaxed text-slate-400">
            {lastBreachReason || "You minimized the lock screen or switched to another app."}
          </p>

          <div className="mt-6 inline-flex items-center gap-2 rounded-xl border border-rose-500/20 bg-rose-500/10 px-4 py-2 text-xs font-semibold text-rose-300">
            <AlertTriangle className="h-4 w-4" />
            Incidents: {breachCount}
          </div>
        </div>
      ) : (
        <div className="my-auto flex flex-col items-center text-center">
          <Smartphone className="h-12 w-12 text-slate-600 animate-pulse mb-3" />
          <p className="text-sm font-semibold text-slate-300">Connection lost with exam session</p>
        </div>
      )}

      {/* Footer */}
      <footer className="w-full text-center text-[10px] text-slate-600">
        AVEN Anti-Cheating System • Screen WakeLock Active
      </footer>
    </main>
  );
}
