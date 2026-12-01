import React from "react";
import { useRouteError, isRouteErrorResponse, Link } from "react-router-dom";
import { AlertTriangle, RotateCcw, Home } from "lucide-react";

export default function AppErrorBoundary() {
  const error = useRouteError();

  let errorMessage = "An unexpected application error occurred.";
  let errorStatus = "";
  let errorStack = "";

  if (isRouteErrorResponse(error)) {
    errorStatus = `${error.status} ${error.statusText}`;
    errorMessage = error.data?.message || error.statusText || errorMessage;
  } else if (error instanceof Error) {
    errorMessage = error.message;
    errorStack = error.stack || "";
  } else if (typeof error === "string") {
    errorMessage = error;
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center p-6 text-slate-800">
      <div className="w-full max-w-lg bg-white rounded-2xl shadow-xl border border-slate-200/80 p-8 text-center">
        <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-rose-50 text-rose-500 mb-5 border border-rose-100">
          <AlertTriangle className="h-8 w-8" />
        </div>

        <h1 className="text-2xl font-bold tracking-tight text-slate-900 mb-2">
          Something went wrong
        </h1>

        {errorStatus && (
          <p className="text-xs font-semibold uppercase tracking-wider text-rose-500 mb-2">
            {errorStatus}
          </p>
        )}

        <p className="text-sm text-slate-600 mb-6 break-words">
          {errorMessage}
        </p>

        {process.env.NODE_ENV !== "production" && errorStack && (
          <div className="mb-6 max-h-40 overflow-y-auto rounded-lg bg-slate-900 p-3 text-left text-xs font-mono text-rose-300">
            {errorStack}
          </div>
        )}

        <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
          <button
            onClick={() => window.location.reload()}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-emerald-500 transition-colors"
          >
            <RotateCcw className="h-4 w-4" />
            Reload page
          </button>

          <Link
            to="/student/dashboard"
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 shadow-sm hover:bg-slate-50 transition-colors"
          >
            <Home className="h-4 w-4" />
            Go to Dashboard
          </Link>
        </div>
      </div>
    </div>
  );
}
