import { useCallback, useState, useEffect, useRef } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import {
  Smartphone,
  ShieldCheck,
  ShieldAlert,
  AlertTriangle,
  WifiOff,
  Clock,
  RotateCcw,
} from "lucide-react";

function getExamPhoneLockWsUrl() {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const host = window.location.hostname;
  if (window.location.port === "5173") {
    return `${protocol}//${host}:5000/ws/exam-phone-lock`;
  }
  const port = window.location.port ? `:${window.location.port}` : "";
  return `${protocol}//${host}${port}/ws/exam-phone-lock`;
}

export default function ExamPhoneLockPage() {
  const { sessionId: paramSessionId } = useParams();
  const [searchParams] = useSearchParams();
  const sessionId = paramSessionId || searchParams.get("sessionId") || "exam-session";
  const examType = searchParams.get("type") || "Reading / Listening / Writing";
  const durationLabel = searchParams.get("duration") || "timed";
  const language = searchParams.get("lang") || "uz";

  // States: "reading_rules" | "counting" | "locked" | "breached" | "disconnected" | "expired"
  const [pageState, setPageState] = useState("reading_rules");
  const [expiredReason, setExpiredReason] = useState("");
  const [isOnline, setIsOnline] = useState(typeof navigator !== "undefined" ? navigator.onLine : true);
  const [isWsConnected, setIsWsConnected] = useState(false);
  const [countdown, setCountdown] = useState(3);
  const [breachCount, setBreachCount] = useState(0);
  const [lastBreachReason, setLastBreachReason] = useState("");

  const socketRef = useRef(null);
  const resumeTokenRef = useRef("");
  const isAwayRef = useRef(false);
  const isPairedSocketRef = useRef(false);
  const wakeLockRef = useRef(null);
  const countdownIntervalRef = useRef(null);
  const reconnectTimeoutRef = useRef(null);

  const resumeIfForeground = useCallback(() => {
    const socket = socketRef.current;
    if (
      !isAwayRef.current || !isPairedSocketRef.current || document.hidden || !document.hasFocus()
      || socket?.readyState !== WebSocket.OPEN
    ) {
      return;
    }
    socket.send(JSON.stringify({ type: "PHONE_RESUMED", sessionId }));
    isAwayRef.current = false;
    setPageState("locked");
  }, [sessionId]);

  // Online / Offline Detection
  useEffect(() => {
    const handleOnline = () => setIsOnline(true);
    const handleOffline = () => setIsOnline(false);

    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);

    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
    };
  }, []);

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

  // Connect WebSocket to Server with Auto-Reconnect
  useEffect(() => {
    let isMounted = true;

    function connect() {
      if (!isMounted) return;

      const wsUrl = getExamPhoneLockWsUrl();
      let ws;
      try {
        ws = new WebSocket(wsUrl);
      } catch (err) {
        console.warn("[phone-lock] WebSocket error:", err);
        scheduleReconnect();
        return;
      }

      socketRef.current = ws;

      ws.onopen = () => {
        if (!isMounted) return;
        setIsWsConnected(true);
        ws.send(
          JSON.stringify({
            type: "REGISTER",
            sessionId,
            role: "phone",
            resumeToken: resumeTokenRef.current,
          })
        );
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data.type === "PHONE_LOCK_ACTIVE") {
            isPairedSocketRef.current = true;
            resumeTokenRef.current = data.resumeToken || "";
            setPageState((prev) => (prev === "counting" ? prev : "locked"));
          } else if (data.type === "PHONE_RECONNECTED") {
            isPairedSocketRef.current = true;
            setPageState("breached");
            resumeIfForeground();
          } else if (data.type === "SESSION_EXPIRED") {
            setPageState("expired");
            setExpiredReason(data.reason || "Ushbu QR-kodning muddati tugagan yoki allaqachon ishlatilgan.");
          }
        } catch (err) {
          console.error("ws message parse error", err);
        }
      };

      ws.onclose = () => {
        if (!isMounted) return;
        setIsWsConnected(false);
        isPairedSocketRef.current = false;
        if (resumeTokenRef.current) isAwayRef.current = true;
        setPageState((prev) =>
          prev === "locked" || prev === "breached" ? "disconnected" : prev,
        );
        scheduleReconnect();
      };
    }

    function scheduleReconnect() {
      if (!isMounted) return;
      if (reconnectTimeoutRef.current) {
        window.clearTimeout(reconnectTimeoutRef.current);
      }
      reconnectTimeoutRef.current = window.setTimeout(() => {
        connect();
      }, 3000);
    }

    connect();

    return () => {
      isMounted = false;
      if (reconnectTimeoutRef.current) {
        window.clearTimeout(reconnectTimeoutRef.current);
        reconnectTimeoutRef.current = null;
      }
      if (socketRef.current) {
        socketRef.current.close();
        socketRef.current = null;
      }
      if (countdownIntervalRef.current) {
        window.clearInterval(countdownIntervalRef.current);
      }
    };
  }, [resumeIfForeground, sessionId]);

  const isMonitoring = pageState === "locked" || pageState === "breached";

  useEffect(() => {
    if (!isMonitoring) return;

    const sendBreach = (reason) => {
      if (isAwayRef.current) return;
      isAwayRef.current = true;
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
      if (document.hidden) {
        sendBreach("Screen was minimized or another app was opened.");
      } else {
        resumeIfForeground();
      }
    };

    const handleWindowBlur = () => {
      sendBreach("Phone left the active browser view or opened split-screen.");
    };

    document.addEventListener("visibilitychange", handleVisibilityChange);
    window.addEventListener("blur", handleWindowBlur);
    window.addEventListener("focus", resumeIfForeground);

    return () => {
      document.removeEventListener("visibilitychange", handleVisibilityChange);
      window.removeEventListener("blur", handleWindowBlur);
      window.removeEventListener("focus", resumeIfForeground);
    };
  }, [isMonitoring, resumeIfForeground, sessionId]);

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
    } catch {
      // Fullscreen not supported or blocked
    }
  };

  const handleUnderstandClick = () => {
    if (!isOnline || !isWsConnected) {
      return;
    }

    enterFullscreen();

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
    uz: {
      attention: "IMTIHON XAVFSIZLIK QOIDALARI",
      ruleFull: "1. Test faqat to'liq ekran (F11) rejimida o'tadi. Esc yoki to'liq ekrandan chiqish tugmasini bosmang.",
      ruleDevTools: "2. F12 yoki DevTools (kod tekshirish) ochish qat'iyan taqiqlanadi.",
      rulePrintScreen: "3. PrtSc (Print Screen) yoki skrinshot/video yozish taqiqlanadi.",
      ruleLeave: "4. Boshqa sahifaga o'tmang, brauzerni minimallashtirmang — test avtomatik topshiriladi.",
      rulePhone: "5. Telefoningiz partada ekranni ochiq qoldirilishi shart. Test oxirigacha tegmang.",
      ruleSplit: "6. Split-screen (ekranni bo'lish) yoki AI yordamchilari taqiqlanadi.",
      iUnderstand: "Qoidalarni tushundim va boshlash",
      noInternetNotice: "Internetga ulanmagan yoki server bilan aloqa yo'q. Iltimos internetni yoqing.",
      connectingNotice: "Server bilan aloqa o'rnatilmoqda...",
      startingIn: "Boshlanadi:",
      phoneLockedTitle: "Telefon Band Qilindi",
      phoneLockedSubtitle: "Test kompyuteringizda davom etmoqda",
      deskNotice: "Test tugagunga qadar telefoningizni partada ekranni ochiq qoldiring.",
      breachTitle: "Ilova almashtirildi!",
      breachDesc: "Siz telefon qulflash oynasidan chiqdingiz. Kompyuteringizga ogohlantirish yuborildi.",
      expiredTitle: "QR Kod Eskirgan",
    },
    "uz-latn": {
      attention: "İMTİHON XAVFSİZLİK QOİDALARİ",
      ruleFull: "1. Test faqat töliq ekran (F11) rejimida ötadi. Esc yoki töliq ekrandan çıqış tugmasini bosmang.",
      ruleDevTools: "2. F12 yoki DevTools (kod tekşiriş) oçiş qat'iyan taqiqlanadi.",
      rulePrintScreen: "3. PrtSc (Print Screen) yoki skrinşot/video yoziş taqiqlanadi.",
      ruleLeave: "4. Başqa sahifaga ötmang, brauzerni minimallaştirmang — test avtomatik topşiriladi.",
      rulePhone: "5. Telefoningiz partada ekranni oçiq qoldirilişi şart. Test oxirigacha tegmang.",
      ruleSplit: "6. Split-screen (ekranni böliş) yoki AI yordamçilari taqiqlanadi.",
      iUnderstand: "Qoidalarni tuşundim va başlaş",
      noInternetNotice: "İnternetga ulanmagan yoki server bilan aloqa yöq. İltimos internetni yoqing.",
      connectingNotice: "Server bilan aloqa örnatilmoqda...",
      startingIn: "Başlanadi:",
      phoneLockedTitle: "Telefon Band Qilindi",
      phoneLockedSubtitle: "Test kompyuteringizda davom etmoqda",
      deskNotice: "Test tugagunga qadar telefoningizni partada ekranni oçiq qoldiring.",
      breachTitle: "İlova almaştırıldı!",
      breachDesc: "Siz telefon qulflaş oynasidan çıqdınız. Kompyuteringizga ogohlantiriş yuborildi.",
      expiredTitle: "QR Kod Eskirgan",
    },
    ru: {
      attention: "ПРАВИЛА БЕЗОПАСНОСТИ ЭКЗАМЕНА",
      ruleFull: "1. Тест проходит строго в полноэкранном режиме (F11). Не нажимайте Esc.",
      ruleDevTools: "2. НЕ нажимайте F12 и не открывайте средства разработчика (DevTools).",
      rulePrintScreen: "3. НЕ нажимайте PrtSc и не делайте снимки экрана или запись видео.",
      ruleLeave: "4. НЕ переключайте вкладки и не сворачивайте окно браузера.",
      rulePhone: "5. Телефон должен оставаться экраном вверх на столе.",
      ruleSplit: "6. Режим разделения экрана (Split-Screen) и боковые панели ИИ запрещены.",
      iUnderstand: "Я ознакомился(лась) и начать тест",
      noInternetNotice: "Нет подключения к интернету или нет связи с сервером.",
      connectingNotice: "Подключение к серверу...",
      startingIn: "Начало через:",
      phoneLockedTitle: "Телефон заблокирован",
      phoneLockedSubtitle: "Экзамен идет на компьютере",
      deskNotice: "Держите экран телефона открытым на столе до завершения теста.",
      breachTitle: "Переключение приложения!",
      breachDesc: "Вы свернули экран блокировки. Сигнал тревоги отправлен на компьютер.",
      expiredTitle: "QR-код устарел",
    },
    en: {
      attention: "EXAM SECURITY RULES",
      ruleFull: "1. Exam runs strictly in Fullscreen (F11) mode. Do not press Esc.",
      ruleDevTools: "2. Do NOT open Developer Tools (F12, Inspect).",
      rulePrintScreen: "3. Do NOT take screenshots or screen recordings.",
      ruleLeave: "4. Do NOT leave this tab or minimize the browser window.",
      rulePhone: "5. Keep your phone facing up on the desk throughout the exam.",
      ruleSplit: "6. Split-screen and browser AI side panels are prohibited.",
      iUnderstand: "I Understand & Start Exam",
      noInternetNotice: "No internet connection or disconnected from server.",
      connectingNotice: "Connecting to server...",
      startingIn: "Starting in:",
      phoneLockedTitle: "Phone Locked",
      phoneLockedSubtitle: "Exam is in progress on your computer",
      deskNotice: "Keep your phone screen open on your desk until the exam is finished.",
      breachTitle: "App Switched!",
      breachDesc: "You minimized or left the lock screen. An alert was sent to your computer.",
      expiredTitle: "QR Code Expired",
    },
  };

  const text = tr[language] || tr.uz;
  const canStart = isOnline && isWsConnected;

  return (
    <main className="flex min-h-screen w-full flex-col justify-between bg-slate-950 p-5 text-white select-none">
      {/* Top Header */}
      <header className="flex w-full items-center justify-between border-b border-slate-800/80 pb-3">
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-slate-200">AVEN EXAM MONITOR</p>
          <p className="text-[10px] text-slate-500">{examType}</p>
        </div>

        {pageState !== "reading_rules" && pageState !== "expired" ? (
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
      {pageState === "expired" ? (
        <div className="my-auto flex flex-col items-center text-center max-w-sm mx-auto">
          <div className="mb-6 flex h-24 w-24 items-center justify-center rounded-3xl bg-amber-500/10 border border-amber-500/30 shadow-[0_0_50px_-12px_rgba(245,158,11,0.4)]">
            <Clock className="h-12 w-12 text-amber-400" />
          </div>

          <h2 className="text-2xl font-bold tracking-tight text-white">{text.expiredTitle}</h2>
          <p className="mt-4 text-xs leading-relaxed text-slate-400">
            {expiredReason || "Ushbu QR-kod allaqachon ishlatilgan yoki muddati tugagan. Iltimos, kompyuterdan yangi test boshlang."}
          </p>
        </div>
      ) : pageState === "reading_rules" ? (
        <div className="flex flex-col items-center w-full max-w-sm mx-auto pt-2 pb-4">
          <h1 className="text-xl font-bold tracking-tight text-white">{text.attention}</h1>

          {/* Connection warning banner if offline or socket disconnected */}
          {!isOnline ? (
            <div className="mt-3 w-full flex items-center gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300">
              <WifiOff className="h-5 w-5 shrink-0 text-rose-400" />
              <span>{text.noInternetNotice}</span>
            </div>
          ) : !isWsConnected ? (
            <div className="mt-3 w-full flex items-center gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-300">
              <RotateCcw className="h-4 w-4 shrink-0 text-amber-400 animate-spin" />
              <span>{text.connectingNotice}</span>
            </div>
          ) : null}

          {/* Rules List */}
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
            disabled={!canStart}
            onClick={handleUnderstandClick}
            className={`mt-6 w-full rounded-full py-3.5 text-xs font-black uppercase tracking-[0.18em] text-white shadow-[0_16px_40px_-20px_rgba(16,185,129,0.7)] transition active:scale-[0.98] ${
              canStart
                ? "bg-gradient-to-r from-emerald-400 via-emerald-500 to-teal-500 cursor-pointer"
                : "bg-slate-800 text-slate-500 cursor-not-allowed opacity-60"
            }`}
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
