import React from "react";
import { AlertTriangle } from "lucide-react";

/**
 * Renders the fullscreen-required dark overlay ("This assessment requires fullscreen. Click to continue.")
 * and the non-fatal rule-breach warning modal before auto-submission.
 */
export default function ExamProctoringOverlay({
  isFullscreenRequired,
  fullscreenError,
  ruleWarning,
  warningCount,
  maxWarnings = 3,
  handleContinueFullscreen,
  handleDismissRuleWarning,
}) {
  if (isFullscreenRequired) {
    return (
      <button
        type="button"
        onClick={handleContinueFullscreen}
        className="fixed inset-0 z-[120] flex h-full w-full cursor-pointer select-none flex-col items-center justify-center bg-black/90 px-6 text-center text-white backdrop-blur-sm focus:outline-none"
      >
        <span className="max-w-lg text-lg font-medium tracking-wide text-white sm:text-xl">
          This assessment requires fullscreen. Click to continue.
        </span>
        {warningCount > 0 ? (
          <span className="mt-3 text-xs font-semibold uppercase tracking-widest text-amber-400">
            Warning {warningCount} of {maxWarnings} — continuing to break rules will auto-submit your test
          </span>
        ) : (
          <span className="mt-3 text-xs font-medium tracking-wide text-slate-300">
            Click anywhere to enter fullscreen mode and continue
          </span>
        )}
        {fullscreenError ? (
          <span role="status" className="mt-3 text-sm text-amber-300">
            The browser blocked fullscreen. Allow fullscreen or open the exam in a browser tab, then try again.
          </span>
        ) : null}
      </button>
    );
  }

  if (!ruleWarning) {
    return null;
  }

  return (
    <div className="fixed inset-0 z-[115] flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm">
      <div className="w-full max-w-md rounded-2xl border border-amber-400/50 bg-white p-6 text-center shadow-2xl">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-amber-100 text-amber-600">
          <AlertTriangle className="h-7 w-7" />
        </div>
        <p className="mt-4 text-xs font-bold uppercase tracking-widest text-amber-600">
          Warning {ruleWarning.count} of {maxWarnings}
        </p>
        <h3 className="mt-1 text-lg font-bold text-slate-900">Exam Rule Violation</h3>
        <p className="mt-2 text-sm text-slate-600">{ruleWarning.reason}</p>
        <p className="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-800">
          If this continues ({maxWarnings - ruleWarning.count} warning
          {maxWarnings - ruleWarning.count === 1 ? "" : "s"} remaining), your test will be automatically submitted.
        </p>
        <button
          type="button"
          onClick={handleDismissRuleWarning}
          className="mt-5 w-full rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-slate-800"
        >
          Click to Continue
        </button>
      </div>
    </div>
  );
}
