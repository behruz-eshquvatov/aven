import {
  Bell,
  BookOpen,
  ClipboardList,
  Headphones,
  LayoutDashboard,
  LineChart,
  NotebookPen,
  PenLine,
  PencilLine,
  UserCircle,
  LogOut,
  Menu,
  X,
} from "lucide-react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { memo, useEffect, useRef, useState } from "react";
import ConfirmLeaveModal from "../components/student/ConfirmLeaveModal";
import AppBreadcrumbHeader from "../components/layout/AppBreadcrumbHeader";
import MobileDesktopNoticeModal from "../components/layout/MobileDesktopNoticeModal";
import useBodyScrollLock from "../hooks/useBodyScrollLock";
import { authApi } from "../lib/apiClient";
import { clearAuthSession } from "../lib/authSession";
import useStudyHeatmapTracker from "../hooks/useStudyHeatmapTracker";
import { BrandLogo, BrandMark } from "../components/ui/BrandLogo";
import AnimatedBurger from "../components/ui/AnimatedBurger";
import {
  getMyHeatmap,
  getMyNotifications,
  respondToMyClassJoinRequest,
} from "../services/studentService";

const TRACKER_STORAGE_KEY = "student:study-heatmap:tracker";

const navGroups = [
  {
    title: "Workspace",
    items: [
      { label: "Dashboard", to: "/student/dashboard", icon: LayoutDashboard },
      { label: "Daily Tasks", to: "/student/dailytasks", icon: ClipboardList },
    ],
  },
  {
    title: "Resources",
    items: [
      { label: "Listening", to: "/student/tests/listening", icon: Headphones },
      { label: "Reading", to: "/student/tests/reading", icon: BookOpen },
      { label: "Writing T1", to: "/student/tests/writingTask1", icon: PencilLine },
      { label: "Writing T2", to: "/student/tests/writingTask2", icon: PenLine },
    ],
  },
  {
    title: "Personal Info",
    items: [
      { label: "Completed Tasks", to: "/student/results", icon: NotebookPen },
      { label: "Analytics", to: "/student/analytics", icon: LineChart },
      { label: "Profile", to: "/student/profile", icon: UserCircle },
    ],
  },
];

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

function readTrackerMinutes(todayKey) {
  if (typeof window === "undefined") {
    return 0;
  }

  try {
    const raw = window.localStorage.getItem(TRACKER_STORAGE_KEY);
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

function StudentTodayStudyTime() {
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

      if (isActive) {
        setMinutesSpent(Math.max(serverMinutes, readTrackerMinutes(todayKey)));
      }
    }

    void loadTodayMinutes();
    const intervalId = window.setInterval(loadTodayMinutes, 60000);

    return () => {
      isActive = false;
      window.clearInterval(intervalId);
    };
  }, []);

  return (
    <p className="hidden text-sm font-medium text-slate-500 sm:block">
      Today you studied <span className="text-slate-700">{formatMinutes(minutesSpent)} min</span>
    </p>
  );
}

function getStudentRouteTitle(pathname) {
  return navGroups
    .flatMap((group) => group.items)
    .find((item) => item.to === pathname)?.label
    ?? (pathname.startsWith("/student/results")
      ? "Results"
      : pathname.startsWith("/student/analytics/assistant")
        ? "AI Analysis"
        : "Student Portal");
}

function StudentSidebar({ isMobileOpen = false, onCloseMobile = () => {} }) {
  const [isSidebarHovered, setIsSidebarHovered] = useState(false);
  const [isLeaveOpen, setIsLeaveOpen] = useState(false);
  const navigate = useNavigate();

  useBodyScrollLock(isMobileOpen);

  const isSidebarExpanded = isSidebarHovered || isMobileOpen;

  const linkBase =
    "grid items-center rounded-none px-1 py-2 text-sm font-medium transition-all duration-300 ease-out";

  return (
    <>
      {/* Mobile Drawer Backdrop */}
      <div
        className={`fixed inset-0 z-40 bg-slate-950/40 backdrop-blur-xs transition-opacity duration-300 ease-out lg:hidden ${
          isMobileOpen ? "opacity-100 pointer-events-auto" : "opacity-0 pointer-events-none"
        }`}
        onClick={onCloseMobile}
        role="presentation"
      />

      <aside
        className={`relative shrink-0 lg:w-20`}
        onMouseEnter={() => setIsSidebarHovered(true)}
        onMouseLeave={() => setIsSidebarHovered(false)}
      >
        <div
          className={`fixed left-0 top-0 z-50 flex h-screen flex-col border-r border-slate-200 bg-[#fbf8f2] will-change-transform transition-[width,transform] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
            isMobileOpen
              ? "translate-x-0 w-64 shadow-[0_24px_64px_-12px_rgba(15,23,42,0.35)]"
              : "-translate-x-full lg:translate-x-0 " + (isSidebarExpanded ? "w-64" : "w-20")
          }`}
        >
          <div className="flex items-center justify-between h-16 px-4 border-b border-slate-100">
            <div className={`flex items-center ${isSidebarExpanded ? "pl-1" : "w-full justify-center"}`}>
              {isSidebarExpanded ? (
                <BrandLogo className="h-4 w-auto" />
              ) : (
                <BrandMark className="h-5 w-auto" />
              )}
            </div>

            {/* Close button for mobile drawer */}
            <button
              type="button"
              onClick={onCloseMobile}
              className="p-2 text-slate-400 hover:text-slate-700 lg:hidden rounded-lg transition-colors"
              aria-label="Close menu"
            >
              <X className="h-5 w-5" />
            </button>
          </div>

          <div className="flex-1 overflow-y-auto overflow-x-hidden py-4 custom-scrollbar">
            <nav className="flex flex-col space-y-4 px-2">
              {navGroups.map((group, groupIndex) => (
                <div key={group.title} className="flex flex-col">
                  <div className="flex flex-col gap-1">
                    {group.items.map((item) => {
                      const Icon = item.icon;
                      return (
                        <NavLink
                          key={item.to}
                          to={item.to}
                          onClick={() => {
                            if (isMobileOpen) onCloseMobile();
                          }}
                          title={!isSidebarExpanded ? item.label : undefined}
                          className={({ isActive }) =>
                            `${linkBase} ${
                              isSidebarExpanded ? "grid-cols-[56px_1fr]" : "grid-cols-[56px_0px]"
                            } ${
                              isActive
                                ? "emerald-gradient-fill text-white shadow-[0_14px_28px_-26px_rgba(16,185,129,0.24)]"
                                : "text-slate-600 hover:bg-emerald-100/70 hover:text-emerald-900"
                            }`
                          }
                        >
                          <span className="flex h-9 w-[56px] items-center justify-center">
                            {Icon && <Icon className="h-5 w-5 shrink-0" />}
                          </span>
                          <span
                            className={`whitespace-nowrap transition-all duration-300 ease-out ${
                              isSidebarExpanded
                                ? "max-w-[180px] opacity-100"
                                : "max-w-0 opacity-0 overflow-hidden"
                            }`}
                          >
                            {item.label}
                          </span>
                        </NavLink>
                      );
                    })}
                  </div>
                  {groupIndex < navGroups.length - 1 ? (
                    <div className="mt-3 h-px bg-slate-200/80" />
                  ) : null}
                </div>
              ))}
            </nav>
          </div>

          <div className="border-t border-slate-100 p-2">
            <button
              className={`${linkBase} ${
                isSidebarExpanded ? "grid-cols-[56px_1fr]" : "grid-cols-[56px_0px]"
              } border border-transparent w-full text-left text-red-600 hover:border-red-300 hover:bg-red-50 hover:text-red-700`}
              onClick={() => setIsLeaveOpen(true)}
              type="button"
            >
              <span className="flex h-9 w-[56px] items-center justify-center">
                <LogOut className="h-5 w-5 shrink-0" />
              </span>
              <span
                className={`whitespace-nowrap transition-all duration-500 ease-out ${
                  isSidebarExpanded
                    ? "max-w-[180px] opacity-100"
                    : "max-w-0 opacity-0 overflow-hidden"
                }`}
              >
                Leave
              </span>
            </button>
          </div>
        </div>

        <ConfirmLeaveModal
          isOpen={isLeaveOpen}
          onCancel={() => setIsLeaveOpen(false)}
          onConfirm={async () => {
            setIsLeaveOpen(false);
            try {
              await authApi.logout();
            } catch {
              // Even if request fails, local logout should still proceed.
            } finally {
              clearAuthSession();
              navigate("/student/auth");
            }
          }}
        />
      </aside>
    </>
  );
}

const StudentMainContent = memo(function StudentMainContent({ onOpenMobileMenu = () => {} }) {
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
  const routeTitle = getStudentRouteTitle(location.pathname);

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
            <AppBreadcrumbHeader segments={["Student", routeTitle]} />
          </div>
        </div>
        <div className="hidden sm:block absolute left-1/2 -translate-x-1/2">
          <StudentTodayStudyTime />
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
              className={`absolute right-0 top-12 w-72 sm:w-80 min-h-[6.5rem] origin-top-right rounded-none border border-slate-200 bg-white p-4 text-sm text-slate-600 shadow-[0_20px_60px_-40px_rgba(15,23,42,0.45)] transition ${isNotificationsOpen
                ? "scale-100 opacity-100"
                : "pointer-events-none scale-95 opacity-0"
                }`}
            >
              <span className="absolute -top-3 left-0 h-3 w-full" />
              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
                Notifications
              </p>
              <div className="mt-2 space-y-2">
                {classJoinNotifications.length === 0 ? (
                  <p className="text-sm text-slate-600">No notifications yet.</p>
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
                        Accept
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
                        Reject
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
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
