import { useEffect, useState } from "react";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import { authApi } from "../../lib/apiClient";
import {
  clearAuthSession,
  getAccessToken,
  getStoredRole,
  saveAuthSession,
} from "../../lib/authSession";
import { useLanguage } from "../../context/LanguageContext";

function RoleProtectedRoute({ allowedRole, redirectTo }) {
  const location = useLocation();
  const { language } = useLanguage();
  
  // Instant access check: If accessToken exists and role matches, render immediately without blocking 2.5s!
  const hasValidInitialSession = Boolean(getAccessToken() && getStoredRole() === allowedRole);
  const [status, setStatus] = useState(() => (hasValidInitialSession ? "authorized" : "checking"));

  useEffect(() => {
    let isMounted = true;

    async function verifySession() {
      try {
        if (!getAccessToken()) {
          await authApi.refresh();
        }

        const meResponse = await authApi.me();
        const role = meResponse?.user?.role || getStoredRole();

        if (!role || role !== allowedRole) {
          throw new Error("Role mismatch");
        }

        saveAuthSession({
          accessToken: getAccessToken(),
          user: meResponse.user,
        });

        if (isMounted) {
          setStatus("authorized");
        }
      } catch (error) {
        clearAuthSession();
        if (isMounted) {
          setStatus("unauthorized");
        }
      }
    }

    verifySession();

    return () => {
      isMounted = false;
    };
  }, [allowedRole]);

  if (status === "checking") {
    const loadingLabels = {
      uz: "Sessiya tekshirilmoqda...",
      "uz-latn": "Sessiya tekşirilmoqda...",
      ru: "Проверка сессии...",
      en: "Verifying session...",
    };
    const loadingText = loadingLabels[language] || loadingLabels.uz;

    return (
      <div className="flex min-h-screen items-center justify-center bg-[#f7f4ef] text-sm font-semibold text-slate-600">
        <div className="flex flex-col items-center gap-3">
          <div className="h-6 w-6 animate-spin rounded-full border-2 border-emerald-600 border-t-transparent" />
          <span>{loadingText}</span>
        </div>
      </div>
    );
  }

  if (status === "unauthorized") {
    return <Navigate replace state={{ from: location.pathname }} to={redirectTo} />;
  }

  return <Outlet />;
}

export default RoleProtectedRoute;
