import {
  Bell,
  User,
} from "lucide-react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { memo, useEffect, useRef, useState } from "react";
import AppBreadcrumbHeader from "../components/layout/AppBreadcrumbHeader";
import MobileDesktopNoticeModal from "../components/layout/MobileDesktopNoticeModal";
import StudentSidebar from "../components/layout/StudentSidebar";
import LanguageSelector from "../components/ui/LanguageSelector";
import useStudyHeatmapTracker from "../hooks/useStudyHeatmapTracker";
import AnimatedBurger from "../components/ui/AnimatedBurger";
import { getStoredUser } from "../lib/authSession";
import { useLanguage } from "../context/LanguageContext";
import { studentTranslations } from "../data/studentTranslations";
import {
  getMyHeatmap,
  getMyNotifications,
  respondToMyClassJoinRequest,
} from "../services/studentService";

function getTrackerStorageKey(userId) {
  const safeId = String(userId || "").trim();
  return safeId ? `student:study-heatmap:tracker:${safeId}` : "student:study-heatmap:tracker";
}

function getDateKey(dateInput = new Date()) {
  const date = new Date(dateInput);
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function formatMinutes(minutesSpent) {
  const numeric = Number(minutesSpent);
  return String(Number.isFinite(numeric) ? Math.floor(Math.max(numeric, 0)) : 0);
}

function readTrackerMinutes(todayKey, userId) {
  if (typeof window === "undefined") {
    return 0;
  }

  try {
    const key = getTrackerStorageKey(userId);
    const raw = window.localStorage.getItem(key);
    if (!raw) {
      return 0;
    }

    const parsed = JSON.parse(raw);
    if (String(parsed?.date || "") !== todayKey) {
      return 0;
    }

    const minutesSpent = Number(parsed?.minutesSpent);
    return Number.isFinite(minutesSpent) && minutesSpent > 0 ? minutesSpent : 0;
  } catch {
    return 0;
  }
}

function isStudyTrackingRoute(pathname = "") {
  const segments = String(pathname || "")
    .split("/")
    .map((segment) => segment.trim())
    .filter(Boolean);

  if (segments[0] !== "student" || segments[1] !== "tests") {
    return false;
  }

  const section = segments[2];
  const mode = segments[3];
  const itemId = segments[4];

  if (section === "listening") {
    return (
      (mode === "full" && Boolean(itemId))
      || (mode === "by-part" && Boolean(itemId) && Boolean(segments[5]))
      || (mode === "block" && Boolean(itemId))
      || (Boolean(mode) && Boolean(itemId) && !["full", "by-part", "block"].includes(mode))
    );
  }

  if (section === "reading") {
    return (
      (mode === "full" && Boolean(itemId))
      || (mode === "by-passage" && Boolean(itemId))
      || (Boolean(mode) && Boolean(itemId) && !["full", "by-passage"].includes(mode))
    );
  }

  if (section === "writingTask1" || section === "writingTask2") {
    return Boolean(mode) && !["type", "result"].includes(mode);
  }

  return Boolean(section) && mode === "start";
}

function StudentTodayStudyTime({ userId }) {
  const { t } = useLanguage();
  const [minutesSpent, setMinutesSpent] = useState(0);

  useEffect(() => {
    let isActive = true;

    async function loadTodayMinutes() {
      const todayKey = getDateKey();
      let serverMinutes = 0;

      try {
        const response = await getMyHeatmap({ swr: true });
        const entries = Array.isArray(response?.entries) ? response.entries : [];
        const todayEntry = entries.find((entry) => String(entry?.date || "") === todayKey);
        serverMinutes = Number(todayEntry?.minutesSpent || 0);
      } catch {
        serverMinutes = 0;
      }

      if (!isActive) return;

      const localMinutes = readTrackerMinutes(todayKey, userId);
      setMinutesSpent(Math.max(serverMinutes, localMinutes));
    }

    void loadTodayMinutes();

    function handleTrackerUpdate(event) {
      const todayKey = getDateKey();
      const updatedDate = String(event?.detail?.date || "");
      if (updatedDate && updatedDate !== todayKey) {
        return;
      }

      const eventUserId = String(event?.detail?.userId || "");
      if (eventUserId && userId && eventUserId !== String(userId)) {
        return;
      }

      const incomingMinutes = Number(event?.detail?.minutesSpent);
      if (Number.isFinite(incomingMinutes)) {
        setMinutesSpent((previous) => Math.max(previous, Math.floor(Math.max(incomingMinutes, 0))));
      }
    }

    window.addEventListener("study-heatmap:updated", handleTrackerUpdate);

    return () => {
      isActive = false;
      window.removeEventListener("study-heatmap:updated", handleTrackerUpdate);
    };
  }, [userId]);

  return (
    <div className="flex items-center gap-2 text-xs text-slate-500">
      <span>{t(studentTranslations.header.todayStudied)}</span>
      <span className="font-semibold text-slate-700">
        {formatMinutes(minutesSpent)} {t(studentTranslations.header.min)}
      </span>
    </div>
  );
}

function getStudentBreadcrumbs(pathname, t) {
  const routes = studentTranslations.header.routes;
  const rootItem = {
    label: t(studentTranslations.header.studentRole) || "Student",
    to: "/student/dashboard",
  };

  // Dashboard
  if (pathname === "/student" || pathname === "/student/dashboard") {
    return [rootItem, { label: t(routes.dashboard) }];
  }

  // Daily Tasks
  if (pathname === "/student/dailytasks") {
    return [rootItem, { label: t(routes.dailyTasks) }];
  }
  if (pathname.startsWith("/student/dailytasks/unit/")) {
    return [
      rootItem,
      { label: t(routes.dailyTasks), to: "/student/dailytasks" },
      { label: t(routes.dailyTaskAttempt) },
    ];
  }

  // Listening
  if (pathname === "/student/tests/listening") {
    return [rootItem, { label: t(routes.listening) }];
  }
  if (pathname === "/student/tests/listening/full") {
    return [
      rootItem,
      { label: t(routes.listening), to: "/student/tests/listening" },
      { label: t(routes.listeningFullTests) },
    ];
  }
  if (pathname.startsWith("/student/tests/listening/full/")) {
    return [
      rootItem,
      { label: t(routes.listening), to: "/student/tests/listening" },
      { label: t(routes.listeningFullTests), to: "/student/tests/listening/full" },
      { label: t(routes.listeningTest) },
    ];
  }
  if (pathname === "/student/tests/listening/by-part") {
    return [
      rootItem,
      { label: t(routes.listening), to: "/student/tests/listening" },
      { label: t(routes.listeningByPart) },
    ];
  }
  if (pathname.startsWith("/student/tests/listening/by-part/")) {
    return [
      rootItem,
      { label: t(routes.listening), to: "/student/tests/listening" },
      { label: t(routes.listeningByPart), to: "/student/tests/listening/by-part" },
      { label: t(routes.listeningPractice) },
    ];
  }
  if (pathname.startsWith("/student/tests/listening/block/")) {
    return [
      rootItem,
      { label: t(routes.listening), to: "/student/tests/listening" },
      { label: t(routes.listeningBlock) },
    ];
  }
  // Listening practice types (e.g. /student/tests/listening/multiple_choice, etc.)
  if (pathname.startsWith("/student/tests/listening/")) {
    const parts = pathname.split("/").filter(Boolean);
    // e.g. ["student", "tests", "listening", ":practiceKey", ":blockId"?]
    const practiceKey = parts[3];
    const isBlock = parts.length > 4;
    const readablePractice = practiceKey
      ? practiceKey.replace(/[_-]+/g, " ").replace(/\b\w/g, (c) => c.toUpperCase())
      : t(routes.listeningPractice);

    if (isBlock) {
      return [
        rootItem,
        { label: t(routes.listening), to: "/student/tests/listening" },
        { label: readablePractice, to: `/student/tests/listening/${practiceKey}` },
        { label: t(routes.listeningBlock) },
      ];
    }

    return [
      rootItem,
      { label: t(routes.listening), to: "/student/tests/listening" },
      { label: readablePractice },
    ];
  }

  // Reading
  if (pathname === "/student/tests/reading") {
    return [rootItem, { label: t(routes.reading) }];
  }
  if (pathname === "/student/tests/reading/full") {
    return [
      rootItem,
      { label: t(routes.reading), to: "/student/tests/reading" },
      { label: t(routes.readingFullTests) },
    ];
  }
  if (pathname.startsWith("/student/tests/reading/full/")) {
    return [
      rootItem,
      { label: t(routes.reading), to: "/student/tests/reading" },
      { label: t(routes.readingFullTests), to: "/student/tests/reading/full" },
      { label: t(routes.readingTest) },
    ];
  }
  if (pathname === "/student/tests/reading/by-passage") {
    return [
      rootItem,
      { label: t(routes.reading), to: "/student/tests/reading" },
      { label: t(routes.readingByPassage) },
    ];
  }
  if (pathname.startsWith("/student/tests/reading/by-passage/")) {
    return [
      rootItem,
      { label: t(routes.reading), to: "/student/tests/reading" },
      { label: t(routes.readingByPassage), to: "/student/tests/reading/by-passage" },
      { label: t(routes.readingPractice) },
    ];
  }
  if (pathname.startsWith("/student/tests/reading/")) {
    const parts = pathname.split("/").filter(Boolean);
    const practiceKey = parts[3];
    const isPassage = parts.length > 4;
    const readablePractice = practiceKey
      ? practiceKey.replace(/[_-]+/g, " ").replace(/\b\w/g, (c) => c.toUpperCase())
      : t(routes.readingPractice);

    if (isPassage) {
      return [
        rootItem,
        { label: t(routes.reading), to: "/student/tests/reading" },
        { label: readablePractice, to: `/student/tests/reading/${practiceKey}` },
        { label: t(routes.readingPractice) },
      ];
    }

    return [
      rootItem,
      { label: t(routes.reading), to: "/student/tests/reading" },
      { label: readablePractice },
    ];
  }

  // Writing Task 1
  if (pathname === "/student/tests/writingTask1") {
    return [rootItem, { label: t(routes.writingTask1) }];
  }
  if (pathname.startsWith("/student/tests/writingTask1/type/")) {
    return [
      rootItem,
      { label: t(routes.writingTask1), to: "/student/tests/writingTask1" },
      { label: t(routes.writingTask1Types) },
    ];
  }
  if (pathname.startsWith("/student/tests/writingTask1/")) {
    return [
      rootItem,
      { label: t(routes.writingTask1), to: "/student/tests/writingTask1" },
      { label: t(routes.writingTask1Attempt) },
    ];
  }

  // Writing Task 2
  if (pathname === "/student/tests/writingTask2") {
    return [rootItem, { label: t(routes.writingTask2) }];
  }
  if (pathname.startsWith("/student/tests/writingTask2/type/")) {
    return [
      rootItem,
      { label: t(routes.writingTask2), to: "/student/tests/writingTask2" },
      { label: t(routes.writingTask2Types) },
    ];
  }
  if (pathname.startsWith("/student/tests/writingTask2/result/")) {
    return [
      rootItem,
      { label: t(routes.writingTask2), to: "/student/tests/writingTask2" },
      { label: t(routes.writingTask2Result) },
    ];
  }
  if (pathname.startsWith("/student/tests/writingTask2/")) {
    return [
      rootItem,
      { label: t(routes.writingTask2), to: "/student/tests/writingTask2" },
      { label: t(routes.writingTask2Attempt) },
    ];
  }

  // General Tests fallback (/student/tests/:testId/...)
  if (pathname.startsWith("/student/tests/")) {
    return [
      rootItem,
      { label: t(routes.overview) || "Tests" },
    ];
  }

  // Analytics
  if (pathname === "/student/analytics") {
    return [rootItem, { label: t(routes.analytics) }];
  }
  if (pathname === "/student/analytics/assistant") {
    return [
      rootItem,
      { label: t(routes.analytics), to: "/student/analytics" },
      { label: t(routes.studyAssistant) },
    ];
  }

  // Results
  if (pathname === "/student/results") {
    return [rootItem, { label: t(routes.completedTasks) }];
  }
  if (pathname.startsWith("/student/results/")) {
    return [
      rootItem,
      { label: t(routes.completedTasks), to: "/student/results" },
      { label: t(routes.taskResult) },
    ];
  }

  // Profile
  if (pathname === "/student/profile") {
    return [rootItem, { label: t(routes.profile) }];
  }

  return [rootItem, { label: t(routes.overview) }];
}

const StudentMainContent = memo(function StudentMainContent({ onOpenMobileMenu = () => { } }) {
  const { t } = useLanguage();
  const location = useLocation();
  const [isNotificationsOpen, setIsNotificationsOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [isNotificationActionLoading, setIsNotificationActionLoading] = useState("");
  const notificationsRef = useRef(null);
  const mainRef = useRef(null);
  const topAnchorRef = useRef(null);

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      topAnchorRef.current?.scrollIntoView({ block: "start" });
      mainRef.current?.scrollTo({ top: 0, left: 0, behavior: "auto" });
      window.scrollTo({ top: 0, left: 0, behavior: "auto" });
    });

    return () => window.cancelAnimationFrame(frame);
  }, [location.pathname, location.search]);

  useEffect(() => {
    function handleOutsideClick(event) {
      if (!notificationsRef.current?.contains(event.target)) {
        setIsNotificationsOpen(false);
      }
    }

    function handleEscape(event) {
      if (event.key === "Escape") {
        setIsNotificationsOpen(false);
      }
    }

    document.addEventListener("mousedown", handleOutsideClick);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleOutsideClick);
      document.removeEventListener("keydown", handleEscape);
    };
  }, []);

  useEffect(() => {
    const load = async () => {
      try {
        const notificationsResponse = await getMyNotifications();
        setNotifications(Array.isArray(notificationsResponse?.notifications) ? notificationsResponse.notifications : []);
      } catch {
        setNotifications([]);
      }
    };

    void load();
  }, [location.pathname]);

  const classJoinNotifications = notifications.filter((item) => item.type === "class_join_request" && !item.read);
  const breadcrumbItems = getStudentBreadcrumbs(location.pathname, t);
  const currentUser = getStoredUser();
  const userName = currentUser?.name || currentUser?.fullName || t(studentTranslations.header.studentRole);
  const userInitial = userName.trim().charAt(0).toUpperCase() || "S";
  const isProfileActive = location.pathname === "/student/profile";

  return (
    <main className="flex-1 flex flex-col min-w-0" ref={mainRef}>
      <div ref={topAnchorRef} />
      <header className="relative flex h-16 items-center justify-between border-b border-slate-200 bg-[#fbf8f2] px-4 sm:px-6 lg:px-10 z-40 sticky top-0">
        <div className="flex items-center gap-3 min-w-0 pr-2">
          {/* Mobile hamburger menu toggle */}
          <button
            type="button"
            onClick={onOpenMobileMenu}
            className="relative inline-flex h-10 w-10 items-center justify-center rounded-full text-slate-900 transition-colors hover:bg-slate-200/60 active:scale-95 lg:hidden"
            aria-label="Open navigation menu"
          >
            <AnimatedBurger isOpen={false} />
          </button>
          <div className="min-w-0">
            <AppBreadcrumbHeader items={breadcrumbItems} />
          </div>
        </div>
        <div className="hidden sm:block absolute left-1/2 -translate-x-1/2">
          <StudentTodayStudyTime userId={currentUser?.id || currentUser?._id} />
        </div>
        <div className="flex items-center gap-3">
          <div
            className="relative flex items-center"
            ref={notificationsRef}
            onMouseEnter={() => setIsNotificationsOpen(true)}
            onMouseLeave={(event) => {
              if (!notificationsRef.current?.contains(event.relatedTarget)) {
                setIsNotificationsOpen(false);
              }
            }}
          >
            <button
              type="button"
              aria-label="Notifications"
              aria-haspopup="dialog"
              aria-expanded={isNotificationsOpen}
              onClick={() => setIsNotificationsOpen((prev) => !prev)}
              className="group relative flex h-9 w-9 items-center justify-center overflow-visible rounded-none text-slate-600 transition hover:text-emerald-700"
            >
              <Bell className="relative h-5 w-5" />
              {classJoinNotifications.length > 0 ? (
                <span className="absolute right-0 top-0 z-10 inline-flex h-[18px] min-w-[18px] translate-x-1/3 -translate-y-1/3 items-center justify-center rounded-full border border-white bg-rose-500 px-1 text-[10px] font-semibold leading-none text-white">
                  {classJoinNotifications.length > 99 ? "99+" : classJoinNotifications.length}
                </span>
              ) : null}
            </button>
            <div
              role="dialog"
              aria-label="Notifications"
              className={`fixed inset-x-3 top-16 sm:inset-x-auto sm:absolute sm:right-0 sm:top-12 sm:w-80 min-h-[6.5rem] origin-top-right rounded-none border border-slate-200 bg-white p-4 text-sm text-slate-600 shadow-[0_20px_60px_-40px_rgba(15,23,42,0.45)] z-50 transition ${isNotificationsOpen
                ? "scale-100 opacity-100"
                : "pointer-events-none scale-95 opacity-0"
                }`}
            >
              <span className="absolute -top-3 left-0 h-3 w-full" />
              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
                {t(studentTranslations.header.notifications.title)}
              </p>
              <div className="mt-2 space-y-2">
                {classJoinNotifications.length === 0 ? (
                  <p className="text-sm text-slate-600">
                    {t(studentTranslations.header.notifications.empty)}
                  </p>
                ) : classJoinNotifications.map((item) => (
                  <div className="rounded-none border border-slate-100 shadow p-2.5" key={item._id}>
                    <p className="text-sm font-semibold text-slate-800">{item.title}</p>
                    <p className="mt-1 text-xs text-slate-600">{item.message}</p>
                    <div className="mt-2 flex gap-2">
                      <button
                        className="rounded-full border border-emerald-500 bg-emerald-500 px-3 py-1 text-[12px] font-semibold uppercase tracking-[0.12em] text-white disabled:opacity-60"
                        disabled={isNotificationActionLoading === item._id}
                        onClick={async () => {
                          const requestId = item?.data?.requestId;
                          if (!requestId) {
                            return;
                          }
                          setIsNotificationActionLoading(item._id);
                          try {
                            await respondToMyClassJoinRequest(requestId, "accept");
                            setNotifications((current) => current.map((row) => (row._id === item._id ? { ...row, read: true } : row)));
                          } finally {
                            setIsNotificationActionLoading("");
                          }
                        }}
                        type="button"
                      >
                        {t(studentTranslations.header.notifications.accept)}
                      </button>
                      <button
                        className="rounded-full bg-white px-2 py-1 text-[12px] font-semibold uppercase tracking-[0.12em] text-rose-600 disabled:opacity-60"
                        disabled={isNotificationActionLoading === item._id}
                        onClick={async () => {
                          const requestId = item?.data?.requestId;
                          if (!requestId) {
                            return;
                          }
                          setIsNotificationActionLoading(item._id);
                          try {
                            await respondToMyClassJoinRequest(requestId, "reject");
                            setNotifications((current) => current.map((row) => (row._id === item._id ? { ...row, read: true } : row)));
                          } finally {
                            setIsNotificationActionLoading("");
                          }
                        }}
                        type="button"
                      >
                        {t(studentTranslations.header.notifications.reject)}
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Language Selector */}
          <LanguageSelector />

          <div className="h-5 w-px bg-slate-200" />

          {/* Profile Header Link */}
          <NavLink
            to="/student/profile"
            className={`group flex items-center sm:gap-2.5 p-0 sm:py-1 sm:px-2 rounded-full border transition-all duration-200 ${isProfileActive
              ? "border-transparent sm:border-slate-200 sm:bg-slate-100/70 text-emerald-950 sm:shadow-sm"
              : "border-transparent sm:border-slate-200 sm:bg-slate-100/70 text-slate-700"
              }`}
            title={t(studentTranslations.header.profileTooltip)}
          >
            <span
              className={`flex h-8 w-8 items-center justify-center rounded-full text-xs font-semibold uppercase transition-transform group-hover:scale-105 ${isProfileActive
                ? "emerald-gradient-fill text-white shadow-sm"
                : "bg-slate-400/80 text-slate-700 group-hover:bg-emerald-600 group-hover:text-white"
                }`}
            >
              {userInitial}
            </span>
            <span className="hidden sm:inline-block max-w-[120px] truncate text-xs font-medium">
              {userName}
            </span>
          </NavLink>
        </div>
      </header>

      <div className="flex-1 px-4 py-6 sm:px-6 sm:py-8 lg:px-10 lg:py-10">
        <div className="mx-auto w-full max-w-7xl">
          <Outlet />
        </div>
      </div>
    </main>
  );
});

function StudentLayout() {
  const location = useLocation();
  const [isMobileNavOpen, setIsMobileNavOpen] = useState(false);
  useStudyHeatmapTracker(true, isStudyTrackingRoute(location.pathname));

  return (
    <div className="min-h-screen bg-[#f7f4ef] text-slate-900 font-sans flex flex-col lg:flex-row">
      <MobileDesktopNoticeModal />

      {/* Sidebar (Desktop sticky & Mobile drawer) */}
      <StudentSidebar
        isMobileOpen={isMobileNavOpen}
        onCloseMobile={() => setIsMobileNavOpen(false)}
      />

      {/* Main Content Area */}
      <StudentMainContent onOpenMobileMenu={() => setIsMobileNavOpen(true)} />
    </div>
  );
}

export default StudentLayout;
