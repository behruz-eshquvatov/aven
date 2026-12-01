import {
  Bell,
  GraduationCap,
  LogOut,
  Users,
  UserCircle,
  Menu,
  X,
} from "lucide-react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useEffect, useRef, useState } from "react";
import { authApi } from "../lib/apiClient";
import { clearAuthSession, getStoredUser } from "../lib/authSession";
import { getTeacherNotifications, markTeacherNotificationRead } from "../services/teacherService";
import ConfirmLeaveModal from "../components/student/ConfirmLeaveModal";
import AppBreadcrumbHeader from "../components/layout/AppBreadcrumbHeader";
import MobileDesktopNoticeModal from "../components/layout/MobileDesktopNoticeModal";
import useBodyScrollLock from "../hooks/useBodyScrollLock";
import { BrandLogo, BrandMark } from "../components/ui/BrandLogo";
import AnimatedBurger from "../components/ui/AnimatedBurger";
import LanguageSelector from "../components/ui/LanguageSelector";
import { useLanguage } from "../context/LanguageContext";
import { teacherTranslations } from "../data/teacherTranslations";

function getTeacherBreadcrumbs(pathname, language = "en") {
  const t = (key) => teacherTranslations.layout.routeTitles[key]?.[language] || teacherTranslations.layout.routeTitles[key]?.en;
  const rootItem = {
    label: teacherTranslations.layout.teacher?.[language] || teacherTranslations.layout.teacher?.en || "Teacher",
    to: "/teacher/classes",
  };

  if (pathname === "/teacher" || pathname === "/teacher/classes") {
    return [rootItem, { label: t("classes") || "Classes" }];
  }
  if (pathname.startsWith("/teacher/classes/")) {
    return [
      rootItem,
      { label: t("classes") || "Classes", to: "/teacher/classes" },
      { label: t("liveClassroom") || "Live Classroom" },
    ];
  }
  if (pathname === "/teacher/students") {
    return [rootItem, { label: t("studentDirectory") || "Student Directory" }];
  }
  if (pathname.startsWith("/teacher/students/")) {
    return [
      rootItem,
      { label: t("studentDirectory") || "Student Directory", to: "/teacher/students" },
      { label: t("studentDetail") || "Student Detail" },
    ];
  }
  if (pathname === "/teacher/profile") {
    return [rootItem, { label: t("teacherProfile") || "Teacher Profile" }];
  }
  const last = pathname.split("/").filter(Boolean).pop();
  return [
    rootItem,
    { label: last ? `${last.charAt(0).toUpperCase()}${last.slice(1)}` : (t("teacherPanel") || "Teacher Panel") },
  ];
}

function TeacherLayout() {
  const { language = "en" } = useLanguage();
  const t = (section, key) => teacherTranslations[section]?.[key]?.[language] || teacherTranslations[section]?.[key]?.en;

  const navGroups = [
    {
      title: t("layout", "workspace") || "Workspace",
      items: [
        { label: t("layout", "classes") || "Classes", to: "/teacher/classes", icon: Users },
        { label: t("layout", "students") || "Students", to: "/teacher/students", icon: GraduationCap },
        { label: t("layout", "profile") || "Profile", to: "/teacher/profile", icon: UserCircle },
      ],
    },
  ];

  const [isSidebarHovered, setIsSidebarHovered] = useState(false);
  const [isMobileNavOpen, setIsMobileNavOpen] = useState(false);
  const [isAddClassModalOpen, setIsAddClassModalOpen] = useState(false);
  const [isNotificationsOpen, setIsNotificationsOpen] = useState(false);
  const [isLeaveOpen, setIsLeaveOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const notificationsRef = useRef(null);
  const location = useLocation();
  const navigate = useNavigate();
  const breadcrumbs = getTeacherBreadcrumbs(location.pathname, language);

  useBodyScrollLock(isMobileNavOpen);

  const linkBase =
    "grid items-center rounded-none px-1 py-2 text-sm font-medium transition-all duration-300 ease-out";

  const isSidebarExpanded = isSidebarHovered || isMobileNavOpen;
  const unreadNotifications = notifications.filter((item) => !item.read);

  useEffect(() => {
    const load = async () => {
      try {
        const response = await getTeacherNotifications();
        setNotifications(Array.isArray(response?.notifications) ? response.notifications : []);
      } catch {
        setNotifications([]);
      }
    };
    void load();
  }, [location.pathname]);

  useEffect(() => {
    function handleOutsideClick(event) {
      if (!notificationsRef.current?.contains(event.target)) {
        setIsNotificationsOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, []);

  const handleLogout = async () => {
    try {
      await authApi.logout();
    } catch {
      // Local session clear should still happen.
    } finally {
      clearAuthSession();
      navigate("/teachers/auth");
    }
  };

  return (
    <div className="teacher-side min-h-screen bg-[#f7f4ef] text-slate-900 font-sans flex flex-col lg:flex-row">
      <MobileDesktopNoticeModal />

      {/* Mobile Drawer Backdrop */}
      <div
        className={`fixed inset-0 z-40 bg-slate-950/40 backdrop-blur-xs transition-opacity duration-300 ease-out lg:hidden ${
          isMobileNavOpen ? "opacity-100 pointer-events-auto" : "opacity-0 pointer-events-none"
        }`}
        onClick={() => setIsMobileNavOpen(false)}
        role="presentation"
      />

      <aside
        className={`relative shrink-0 lg:w-20`}
        onMouseEnter={() => setIsSidebarHovered(true)}
        onMouseLeave={() => setIsSidebarHovered(false)}
      >
        <div
          className={`fixed left-0 top-0 z-50 flex h-screen flex-col border-r border-slate-200 bg-[#fbf8f2] will-change-transform transition-[width,transform] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
            isMobileNavOpen
              ? "translate-x-0 w-64 shadow-[0_24px_64px_-12px_rgba(15,23,42,0.35)]"
              : "-translate-x-full lg:translate-x-0 " + (isSidebarExpanded ? "w-64" : "w-20")
          }`}
        >
          <div className="flex items-center justify-between h-16 px-4 border-b border-slate-100">
            <div className={`flex items-center ${isSidebarExpanded ? "pl-1" : "w-full justify-center"}`}>
              {isSidebarExpanded ? (
                <BrandLogo className="h-6 w-auto" />
              ) : (
                <BrandMark className="h-8 w-auto" />
              )}
            </div>

            <button
              type="button"
              onClick={() => setIsMobileNavOpen(false)}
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
                          onClick={() => setIsMobileNavOpen(false)}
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
              } w-full border border-transparent text-left text-red-600 hover:border-red-300 hover:bg-red-50 hover:text-red-700`}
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
                {t("layout", "leave") || "Leave"}
              </span>
            </button>
          </div>
        </div>
      </aside>

      <ConfirmLeaveModal
        isOpen={isLeaveOpen}
        onCancel={() => setIsLeaveOpen(false)}
        onConfirm={async () => {
          setIsLeaveOpen(false);
          await handleLogout();
        }}
      />

      <main className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-40 flex h-16 items-center justify-between border-b border-slate-200 bg-[#fbf8f2] px-4 sm:px-6 lg:pl-8 lg:pr-0">
          <div className="flex items-center gap-3 min-w-0 pr-2">
            <button
              type="button"
              onClick={() => setIsMobileNavOpen(true)}
              className="relative inline-flex h-10 w-10 items-center justify-center rounded-full text-slate-900 transition-colors hover:bg-slate-200/60 active:scale-95 lg:hidden"
              aria-label="Open navigation menu"
            >
              <AnimatedBurger isOpen={false} />
            </button>
            <div className="min-w-0">
              <AppBreadcrumbHeader items={breadcrumbs} />
            </div>
          </div>
          <div className="flex h-full items-center gap-3 pr-4">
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
                aria-label={t("layout", "notifications") || "Notifications"}
                aria-haspopup="dialog"
                aria-expanded={isNotificationsOpen}
                onClick={() => setIsNotificationsOpen((current) => !current)}
                className="group relative flex h-9 w-9 items-center justify-center overflow-visible rounded-none border border-slate-200 bg-white text-slate-600 transition hover:border-emerald-300/40 hover:text-white hover:shadow-[0_14px_28px_-26px_rgba(16,185,129,0.24)]"
              >
                <span className="pointer-events-none absolute inset-0 opacity-0 transition group-hover:opacity-100 emerald-gradient-fill" />
                <Bell className="relative h-5 w-5" />
                {unreadNotifications.length > 0 ? (
                  <span className="absolute right-0 top-0 z-10 inline-flex h-[18px] min-w-[18px] translate-x-1/3 -translate-y-1/3 items-center justify-center rounded-full border border-white bg-rose-500 px-1 text-[10px] font-semibold leading-none text-white">
                    {unreadNotifications.length > 99 ? "99+" : unreadNotifications.length}
                  </span>
                ) : null}
              </button>
              <div
                role="dialog"
                aria-label={t("layout", "notifications") || "Notifications"}
                className={`fixed inset-x-3 top-16 sm:inset-x-auto sm:absolute sm:right-0 sm:top-12 sm:w-80 z-50 min-h-[6.5rem] origin-top-right rounded-none border border-slate-200 bg-white p-4 text-sm text-slate-600 shadow-[0_20px_60px_-40px_rgba(15,23,42,0.45)] transition ${isNotificationsOpen ? "scale-100 opacity-100" : "pointer-events-none scale-95 opacity-0"}`}
              >
                <span className="absolute -top-3 left-0 h-3 w-full" />
                <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
                  {t("layout", "notifications") || "Notifications"}
                </p>
                <div className="mt-2 max-h-80 space-y-2 overflow-y-auto">
                  {notifications.length === 0 ? (
                    <p className="text-sm text-slate-600">{t("layout", "noNotifications") || "No notifications yet."}</p>
                  ) : notifications.map((item) => (
                    <button
                      className={`w-full rounded-none border p-2.5 text-left shadow-sm transition hover:border-emerald-200 hover:bg-emerald-50/40 ${item.read ? "border-slate-100 bg-white" : "border-emerald-200 bg-emerald-50/40"}`}
                      key={item._id}
                      onClick={async () => {
                        if (item.read) {
                          return;
                        }
                        try {
                          await markTeacherNotificationRead(item._id);
                          setNotifications((current) => current.map((row) => (row._id === item._id ? { ...row, read: true } : row)));
                        } catch {
                          // keep UI stable
                        }
                      }}
                      type="button"
                    >
                      <p className="text-sm font-semibold text-slate-800">{item.title}</p>
                      <p className="mt-1 text-xs text-slate-600">{item.message}</p>
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <LanguageSelector />

            <div className="h-5 w-px bg-slate-200" />

            {/* Profile Header Link */}
            <NavLink
              to="/teacher/profile"
              className={`group flex items-center sm:gap-2.5 p-0 sm:py-1 sm:px-2 rounded-full border transition-all duration-200 ${
                location.pathname === "/teacher/profile"
                  ? "border-transparent sm:border-slate-200 sm:bg-slate-100/70 text-emerald-950 sm:shadow-sm"
                  : "border-transparent sm:border-slate-200 sm:bg-slate-100/70 text-slate-700"
              }`}
              title={t("layout", "profile") || "Profile"}
            >
              <span
                className={`flex h-8 w-8 items-center justify-center rounded-full text-xs font-semibold uppercase transition-transform group-hover:scale-105 ${
                  location.pathname === "/teacher/profile"
                    ? "emerald-gradient-fill text-white shadow-sm"
                    : "bg-slate-400/80 text-slate-700 group-hover:bg-emerald-600 group-hover:text-white"
                }`}
              >
                {(() => {
                  const currentUser = getStoredUser();
                  const name = currentUser?.name || currentUser?.fullName || "T";
                  return name.trim().charAt(0).toUpperCase() || "T";
                })()}
              </span>
              <span className="hidden sm:inline-block max-w-[120px] truncate text-xs font-medium">
                {(() => {
                  const currentUser = getStoredUser();
                  return currentUser?.name || currentUser?.fullName || t("layout", "teacher") || "Teacher";
                })()}
              </span>
            </NavLink>
          </div>
        </header>

        <div className="relative z-0 flex-1 overflow-hidden p-4 lg:p-8">
          <div className="relative z-10 mx-auto max-w-6xl">
            <Outlet
              context={{
                isAddClassModalOpen,
                onOpenAddClassModal: () => setIsAddClassModalOpen(true),
                onCloseAddClassModal: () => setIsAddClassModalOpen(false),
              }}
            />
          </div>
        </div>
      </main>
    </div>
  );
}

export default TeacherLayout;
