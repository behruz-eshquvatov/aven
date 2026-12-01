import React, { useMemo, useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  BookOpen,
  ClipboardList,
  Headphones,
  LayoutDashboard,
  LineChart,
  NotebookPen,
  PenLine,
  PencilLine,
  LogOut,
  X,
} from "lucide-react";
import { BrandLogo, BrandMark } from "../ui/BrandLogo";
import ConfirmLeaveModal from "../student/ConfirmLeaveModal";
import { authApi } from "../../lib/apiClient";
import { clearAuthSession } from "../../lib/authSession";
import { useLanguage } from "../../context/LanguageContext";
import { studentTranslations } from "../../data/studentTranslations";

export function StudentSidebar({ isMobileOpen = false, onCloseMobile = () => {} }) {
  const { t } = useLanguage();
  const [isSidebarHovered, setIsSidebarHovered] = useState(false);
  const [isLeaveOpen, setIsLeaveOpen] = useState(false);
  const navigate = useNavigate();

  const isSidebarExpanded = isSidebarHovered || isMobileOpen;

  const navGroups = useMemo(
    () => [
      {
        title: t(studentTranslations.sidebar.groups.workspace),
        items: [
          {
            label: t(studentTranslations.sidebar.nav.dashboard),
            to: "/student/dashboard",
            icon: LayoutDashboard,
          },
          {
            label: t(studentTranslations.sidebar.nav.dailyTasks),
            to: "/student/dailytasks",
            icon: ClipboardList,
          },
        ],
      },
      {
        title: t(studentTranslations.sidebar.groups.resources),
        items: [
          {
            label: t(studentTranslations.sidebar.nav.listening),
            to: "/student/tests/listening",
            icon: Headphones,
          },
          {
            label: t(studentTranslations.sidebar.nav.reading),
            to: "/student/tests/reading",
            icon: BookOpen,
          },
          {
            label: t(studentTranslations.sidebar.nav.writingT1),
            to: "/student/tests/writingTask1",
            icon: PencilLine,
          },
          {
            label: t(studentTranslations.sidebar.nav.writingT2),
            to: "/student/tests/writingTask2",
            icon: PenLine,
          },
        ],
      },
      {
        title: t(studentTranslations.sidebar.groups.personalInfo),
        items: [
          {
            label: t(studentTranslations.sidebar.nav.completedTasks),
            to: "/student/results",
            icon: NotebookPen,
          },
          {
            label: t(studentTranslations.sidebar.nav.analytics),
            to: "/student/analytics",
            icon: LineChart,
          },
        ],
      },
    ],
    [t]
  );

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
        className="relative shrink-0 lg:w-20"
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
          {/* Logo Bar */}
          <div className="flex items-center justify-between h-16 px-4 border-b border-slate-100">
            <div className={`flex items-center ${isSidebarExpanded ? "pl-1" : "w-full justify-center"}`}>
              {isSidebarExpanded ? (
                <BrandLogo className="h-6 w-auto" />
              ) : (
                <BrandMark className="h-8 w-auto" />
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

          {/* Scrollable Navigation Links */}
          <div className="relative flex-1 min-h-0">
            <div className="h-full overflow-y-auto no-scrollbar overflow-x-hidden py-4">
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

            {/* Bottom scroll fade gradient */}
            <div
              className="pointer-events-none absolute bottom-0 left-0 right-0 h-10 bg-gradient-to-t from-[#fbf8f2] to-transparent z-10"
              aria-hidden="true"
            />
          </div>

          {/* Footer Leave Action */}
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
                {t(studentTranslations.sidebar.nav.leave)}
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
              // local logout continues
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

export default StudentSidebar;
