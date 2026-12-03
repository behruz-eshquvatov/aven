import ExamPhoneLockPairing from "../../components/student/exam/ExamPhoneLockPairing";
import { useExamPhoneLockMonitor } from "../../components/student/exam/useExamPhoneLockMonitor";
import ExamResolutionBlocker, { useExamScreenResolutionCheck } from "../../components/student/exam/ExamResolutionBlocker";
import { useExamDevToolsProtection } from "../../components/student/exam/useExamDevToolsProtection";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { AlertTriangle, ShieldBan, X } from "lucide-react";
import WritingAttemptTimerCard from "../../components/student/WritingAttemptTimerCard";
import { apiRequest } from "../../lib/apiClient";
import ExamPopup from "../../components/student/exam/ExamPopup";
import ExamLeaveWarningModal from "../../components/student/exam/ExamLeaveWarningModal";
import ExamPhoneBreachWarningModal from "../../components/student/exam/ExamPhoneBreachWarningModal";
import ExamProctoringOverlay from "../../components/student/exam/ExamProctoringOverlay";
import { useExamProctoringWarnings } from "../../components/student/exam/useExamProctoringWarnings";
import useBodyScrollLock from "../../hooks/useBodyScrollLock";
import useExamCopyBlocker from "../../hooks/useExamCopyBlocker";
import useExamLeaveProtection from "../../hooks/useExamLeaveProtection";
import { SkeletonText } from "../../components/ui/Skeleton";
import { useLanguage } from "../../context/LanguageContext";
import { studentTranslations } from "../../data/studentTranslations";
import { enterExamFullscreen, exitExamFullscreen, isExamFullscreen } from "../../utils/fullscreen";
import { isMobileDevice } from "../../utils/device";

const DEFAULT_DURATION_SECONDS = 40 * 60;
const FALLBACK_MINIMUM_WORDS = 250;
const START_COUNTDOWN_SECONDS = 3;

function countWords(text) {
  const trimmed = String(text || "").trim();
  if (!trimmed) {
    return 0;
  }

  return trimmed.split(/\s+/).length;
}

function normalizeText(value) {
  return String(value || "").trim();
}

function normalizeInstructionDisplayText(value, minimumWords = FALLBACK_MINIMUM_WORDS) {
  const safe = normalizeText(value).replace(/\s+/g, " ");
  if (!safe) {
    return `Write around ${minimumWords} words.`;
  }

  if (/write\s+at\s+least\s+\d+\s+words?\.?/i.test(safe)) {
    return safe.replace(/write\s+at\s+least\s+(\d+)\s+words?\.?/i, "Write around $1 words.");
  }

  return safe;
}

function getSubmissionReasonLabel(source, t, trReasons) {
  const safeSource = normalizeText(source).toLowerCase();
  if (safeSource === "auto") return t(trReasons.auto);
  if (safeSource === "focus-lost") return t(trReasons.focusLost);
  if (safeSource === "tab-hidden") return t(trReasons.tabHidden);
  if (safeSource === "browser-blur") return t(trReasons.browserBlur);
  if (safeSource === "page-hide") return t(trReasons.pageHide);
  if (safeSource === "before-unload") return t(trReasons.beforeUnload);
  if (safeSource === "leave-page") return t(trReasons.leavePage);
  if (safeSource === "phone-lock-breach") return t(trReasons.phoneLockBreach);
  if (safeSource === "devtools") return t(trReasons.devtoolsOpen);
  if (safeSource === "manual") return t(trReasons.manual);
  return t(trReasons.default);
}

function parseDurationSecondsFromItem(item) {
  const explicitMinutesCandidates = [
    item?.durationMinutes,
    item?.timeLimitMinutes,
    item?.instruction?.durationMinutes,
    item?.instruction?.timeLimitMinutes,
  ];

  for (const candidate of explicitMinutesCandidates) {
    const parsed = Number.parseInt(String(candidate ?? ""), 10);
    if (Number.isFinite(parsed) && parsed > 0) {
      return parsed * 60;
    }
  }

  const combinedText = `${normalizeText(item?.instruction?.text)} ${normalizeText(
    item?.questionTopic,
  )}`;
  const minuteMatch = combinedText.match(/(\d+)\s*minutes?/i);
  const parsedFromText = Number.parseInt(minuteMatch?.[1] ?? "", 10);
  if (Number.isFinite(parsedFromText) && parsedFromText > 0) {
    return parsedFromText * 60;
  }

  return DEFAULT_DURATION_SECONDS;
}

function resolveMinimumWords(item) {
  const parsed = Number.parseInt(String(item?.instruction?.minWords ?? ""), 10);
  if (Number.isFinite(parsed) && parsed > 0) {
    return parsed;
  }

  return FALLBACK_MINIMUM_WORDS;
}

function toReadableLabel(value) {
  return normalizeText(value)
    .replace(/[_-]+/g, " ")
    .replace(/\s+/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function readSubmissionMeta(storageKey) {
  if (typeof window === "undefined") {
    return null;
  }

  const rawSubmission = localStorage.getItem(storageKey);
  if (!rawSubmission) {
    return null;
  }

  try {
    const parsedSubmission = JSON.parse(rawSubmission);
    return parsedSubmission && typeof parsedSubmission === "object" ? parsedSubmission : null;
  } catch {
    return null;
  }
}

function StudentWritingTask2TaskPage() {
  const { t } = useLanguage();
  const isResolutionInvalid = useExamScreenResolutionCheck();
  const runnerTr = studentTranslations.exam.runner;
  const navigate = useNavigate();
  const { itemId = "" } = useParams();
  const [searchParams] = useSearchParams();
  const safeItemId = normalizeText(itemId);
  const isDailyMode = String(searchParams.get("mode") || "").trim().toLowerCase() === "daily";
  const attemptCategory = isDailyMode ? "daily" : "additional";
  const sourceType = isDailyMode ? "daily_unit" : "writing_task2_extra";

  const feedbackPagePath = useMemo(
    () =>
      `/student/tests/writingTask2/result${
        safeItemId ? `?set=${encodeURIComponent(safeItemId)}` : ""
      }`,
    [safeItemId],
  );

  const attemptStartStorageKey = useMemo(
    () => `student:writing-task2-opinion:attempt:start:${safeItemId || "unknown"}`,
    [safeItemId],
  );
  const draftStorageKey = useMemo(
    () => `student:writing-task2-opinion:attempt:draft:${safeItemId || "unknown"}`,
    [safeItemId],
  );
  const submitStorageKey = useMemo(
    () => `student:writing-task2-opinion:attempt:submit:${safeItemId || "unknown"}`,
    [safeItemId],
  );
  const analysisStorageKey = useMemo(
    () => `student:writing-task2-opinion:attempt:analysis:${safeItemId || "unknown"}`,
    [safeItemId],
  );

  const [examSessionId] = useState(() => `writing2-${Math.random().toString(36).substring(2, 10)}`);
  const [item, setItem] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [essayText, setEssayText] = useState("");
  const [durationSeconds, setDurationSeconds] = useState(DEFAULT_DURATION_SECONDS);
  const [remainingSeconds, setRemainingSeconds] = useState(DEFAULT_DURATION_SECONDS);
  const [isDraftHydrated, setIsDraftHydrated] = useState(false);
  const [submissionMeta, setSubmissionMeta] = useState(null);
  const [isSubmitted, setIsSubmitted] = useState(false);
  const [isSubmissionHydrated, setIsSubmissionHydrated] = useState(false);
  const [isAttemptStarted, setIsAttemptStarted] = useState(false);
  const [isCheckingEssay, setIsCheckingEssay] = useState(false);
  const [isResultModalOpen, setIsResultModalOpen] = useState(false);
  const [resultPayload, setResultPayload] = useState(null);
  const [isRouteLeaveSubmitting, setIsRouteLeaveSubmitting] = useState(false);
  const [shouldProceedAfterResult, setShouldProceedAfterResult] = useState(false);
  const [isCountdownRunning, setIsCountdownRunning] = useState(false);
  const [countdownValue, setCountdownValue] = useState(null);
  const [phoneBreachCount, setPhoneBreachCount] = useState(0);
  const [isPhoneBreachModalOpen, setIsPhoneBreachModalOpen] = useState(false);
  const [phoneBreachReason, setPhoneBreachReason] = useState("");
  const countdownIntervalRef = useRef(null);

  const clearCountdownInterval = useCallback(() => {
    if (countdownIntervalRef.current) {
      window.clearInterval(countdownIntervalRef.current);
      countdownIntervalRef.current = null;
    }
  }, []);

  useEffect(
    () => () => {
      clearCountdownInterval();
    },
    [clearCountdownInterval],
  );

  useEffect(() => {
    if (!safeItemId) {
      return;
    }

    setIsDraftHydrated(false);
    const savedDraft = localStorage.getItem(draftStorageKey);
    setEssayText(typeof savedDraft === "string" ? savedDraft : "");
    setIsDraftHydrated(true);
  }, [draftStorageKey, safeItemId]);

  useEffect(() => {
    if (!safeItemId || !isDraftHydrated || isSubmitted) {
      return;
    }

    localStorage.setItem(draftStorageKey, essayText);
  }, [draftStorageKey, essayText, isDraftHydrated, isSubmitted, safeItemId]);

  useEffect(() => {
    if (!safeItemId) {
      return;
    }

    setIsSubmissionHydrated(false);
    const parsedSubmission = readSubmissionMeta(submitStorageKey);
    setIsSubmitted(Boolean(parsedSubmission));
    setSubmissionMeta(parsedSubmission);
    setResultPayload(
      parsedSubmission
        ? {
          submission: parsedSubmission,
          analysis: readSubmissionMeta(analysisStorageKey) || null,
          analysisError: "",
        }
        : null,
    );
    setIsResultModalOpen(Boolean(parsedSubmission));

    if (parsedSubmission) {
      const submittedRemaining = Number.parseInt(
        String(parsedSubmission.remainingSecondsAtSubmit ?? ""),
        10,
      );
      setRemainingSeconds(
        Number.isFinite(submittedRemaining) && submittedRemaining >= 0 ? submittedRemaining : 0,
      );
    }

    setIsSubmissionHydrated(true);
  }, [analysisStorageKey, safeItemId, submitStorageKey]);

  useEffect(() => {
    if (!safeItemId || isSubmitted) {
      setIsAttemptStarted(false);
      return;
    }

    const startedAtRaw = localStorage.getItem(attemptStartStorageKey);
    const startedAt = Number.parseInt(startedAtRaw || "", 10);
    setIsAttemptStarted(Number.isFinite(startedAt) && startedAt > 0);
  }, [attemptStartStorageKey, isSubmitted, safeItemId]);

  useEffect(() => {
    let isMounted = true;

    async function loadItem() {
      if (!safeItemId) {
        setError("Task id is missing.");
        return;
      }

      setIsLoading(true);
      setError("");
      try {
        const response = await apiRequest(
          `/writing-task2/items/${encodeURIComponent(safeItemId)}?status=published`,
        );

        if (!isMounted) {
          return;
        }

        const nextItem = response?.item || null;
        const progressStatus = normalizeText(nextItem?.progressStatus || nextItem?.progression?.status)
          .toLowerCase();
        if (!isDailyMode && progressStatus === "locked") {
          setItem(null);
          setError("This task is locked. Complete the previous additional task first.");
          return;
        }

        setItem(nextItem);
        setDurationSeconds(parseDurationSecondsFromItem(nextItem));
      } catch (nextError) {
        if (!isMounted) {
          return;
        }

        setError(nextError.message || "Failed to load Writing Task 2 task.");
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    }

    loadItem();

    return () => {
      isMounted = false;
    };
  }, [isDailyMode, safeItemId]);

  useEffect(() => {
    if (!safeItemId || isSubmitted || !isSubmissionHydrated || !isAttemptStarted) {
      return undefined;
    }

    const startedAtRaw = localStorage.getItem(attemptStartStorageKey);
    let startedAt = Number.parseInt(startedAtRaw || "", 10);

    if (!Number.isFinite(startedAt) || startedAt <= 0) {
      startedAt = Date.now();
      localStorage.setItem(attemptStartStorageKey, String(startedAt));
    }

    const tick = () => {
      const elapsedSeconds = Math.floor((Date.now() - startedAt) / 1000);
      const nextRemainingSeconds = Math.max(durationSeconds - elapsedSeconds, 0);
      setRemainingSeconds(nextRemainingSeconds);
    };

    tick();
    const intervalId = window.setInterval(tick, 1000);

    return () => window.clearInterval(intervalId);
  }, [attemptStartStorageKey, durationSeconds, isAttemptStarted, isSubmissionHydrated, isSubmitted, safeItemId]);

  useEffect(() => {
    if (isSubmitted || isAttemptStarted) {
      return;
    }

    setRemainingSeconds(durationSeconds);
  }, [durationSeconds, isAttemptStarted, isSubmitted]);

  const minimumWords = useMemo(() => resolveMinimumWords(item), [item]);
  const wordsCount = useMemo(() => countWords(essayText), [essayText]);
  const isTimeOver = remainingSeconds <= 0;
  const wordsGuideText =
    wordsCount >= minimumWords
      ? t(runnerTr.targetReachedT2)
      : `${t(runnerTr.writeAroundWords)} ${minimumWords} ${t(runnerTr.wordsSuffix)}`;
  const isStartGateModalOpen =
    !isSubmitted && !isAttemptStarted && isSubmissionHydrated && !isLoading && !error && item;

  useBodyScrollLock(isStartGateModalOpen);

  const buildSubmissionPayload = useCallback(
    (source) => {
      const submittedAt = new Date().toISOString();
      const question = normalizeText(item?.questionTopic) || "Question not available.";
      const instructionText = normalizeInstructionDisplayText(item?.instruction?.text, minimumWords);

      return {
        setId: safeItemId,
        taskType: "writing_task2",
        attemptCategory,
        sourceType,
        source,
        submittedAt,
        wordsCount,
        essayText,
        question,
        questionTopic: question,
        questionMeta: [
          instructionText,
          `Target length: around ${minimumWords} words`,
          `Essay type: ${toReadableLabel(item?.essayType || "unknown")}`,
        ],
        durationSeconds,
        remainingSecondsAtSubmit: remainingSeconds,
        timeSpentSeconds: Math.max(durationSeconds - remainingSeconds, 0),
      };
    },
    [
      attemptCategory,
      durationSeconds,
      essayText,
      item?.essayType,
      item?.instruction?.text,
      item?.questionTopic,
      minimumWords,
      remainingSeconds,
      safeItemId,
      sourceType,
      wordsCount,
    ],
  );

  const persistDailyTaskAttempt = useCallback((
    submissionPayload,
    analysisPayload = null,
    analysisErrorMessage = "",
  ) => {
    if (!safeItemId) {
      return;
    }

    const source = normalizeText(submissionPayload?.source).toLowerCase() || "manual";
    const resolvedBand = Number(analysisPayload?.overallBand);

    return apiRequest("/students/me/daily-tasks/attempts", {
      method: "POST",
      body: {
        taskType: "writing_task2",
        taskRefId: safeItemId,
        attemptCategory,
        sourceType,
        taskLabel: normalizeText(item?.questionTopic) || safeItemId,
        submitReason: source || "manual",
        forceReason: source === "manual" ? "" : getSubmissionReasonLabel(source),
        isAutoSubmitted: source !== "manual",
        submittedAt: submissionPayload?.submittedAt || new Date().toISOString(),
        totalTimeSpentSeconds: Math.max(0, Number(submissionPayload?.timeSpentSeconds) || 0),
        score: {
          band: Number.isFinite(resolvedBand) ? resolvedBand : null,
        },
        payload: {
          submission: submissionPayload,
          analysis: analysisPayload,
          analysisError: normalizeText(analysisErrorMessage),
        },
        sourceRefs: {
          writingTask2AnalysisId: normalizeText(analysisPayload?.id),
        },
      },
    }).catch(() => {
      // Do not block writing flow if completion sync fails.
    });
  }, [attemptCategory, item?.questionTopic, safeItemId, sourceType]);

  const handleSubmitAttempt = useCallback(
    async (source, options = {}) => {
      if (isSubmitted || !safeItemId || isCheckingEssay || !item) {
        return;
      }

      if (source !== "leave-page") {
        setShouldProceedAfterResult(false);
      }

      setIsCheckingEssay(true);
      const payload = buildSubmissionPayload(source);

      localStorage.setItem(submitStorageKey, JSON.stringify(payload));
      localStorage.removeItem(attemptStartStorageKey);
      setSubmissionMeta(payload);
      setIsSubmitted(true);
      setIsAttemptStarted(false);

      let analysis = null;
      let analysisError = "";

      try {
        const response = await apiRequest("/writing-task2/analyses", {
          method: "POST",
          body: payload,
        });
        analysis = response?.analysis ?? null;
      } catch (nextError) {
        analysis = nextError?.body?.analysis ?? null;
        analysisError =
          nextError?.body?.message || nextError.message || "AI analysis request failed.";
      } finally {
        if (analysis && typeof analysis === "object") {
          localStorage.setItem(analysisStorageKey, JSON.stringify(analysis));
        }
        setIsCheckingEssay(false);
      }

      const submissionWithAnalysisId =
        analysis && typeof analysis === "object" && analysis.id
          ? { ...payload, analysisId: analysis.id }
          : payload;

      localStorage.setItem(submitStorageKey, JSON.stringify(submissionWithAnalysisId));
      setSubmissionMeta(submissionWithAnalysisId);
      const nextResultPayload = {
        submission: submissionWithAnalysisId,
        analysis,
        analysisError: analysisError || "",
      };
      setResultPayload(nextResultPayload);
      void exitExamFullscreen();
      setIsResultModalOpen(true);
      await persistDailyTaskAttempt(submissionWithAnalysisId, analysis, analysisError);

      if (options.navigateAfterSubmit) {
        navigate(feedbackPagePath, {
          replace: true,
          state: {
            submission: submissionWithAnalysisId,
            analysis,
            analysisError: analysisError || undefined,
          },
        });
      }
    },
    [
      analysisStorageKey,
      attemptStartStorageKey,
      feedbackPagePath,
      buildSubmissionPayload,
      isCheckingEssay,
      isSubmitted,
      item,
      navigate,
      persistDailyTaskAttempt,
      safeItemId,
      submitStorageKey,
    ],
  );

  const handleStartAttempt = useCallback(() => {
    if (!safeItemId || isSubmitted || isAttemptStarted) {
      return;
    }

    clearCountdownInterval();
    setIsCountdownRunning(false);
    setCountdownValue(null);
    const startedAt = Date.now();
    localStorage.setItem(attemptStartStorageKey, String(startedAt));
    setIsResultModalOpen(false);
    setResultPayload(null);
    setShouldProceedAfterResult(false);
    setIsRouteLeaveSubmitting(false);
    setIsAttemptStarted(true);
  }, [attemptStartStorageKey, clearCountdownInterval, isAttemptStarted, isSubmitted, safeItemId]);

  const handleUnderstandStart = useCallback(() => {
    if (isCountdownRunning || !item || isSubmitted || isAttemptStarted) {
      return;
    }

    void enterExamFullscreen();

    setIsCountdownRunning(true);
    setCountdownValue(START_COUNTDOWN_SECONDS);

    clearCountdownInterval();
    countdownIntervalRef.current = window.setInterval(() => {
      setCountdownValue((previousValue) => {
        if (previousValue === null) {
          return null;
        }

        if (previousValue <= 1) {
          clearCountdownInterval();
          setIsCountdownRunning(false);
          setCountdownValue(null);
          handleStartAttempt();
          return null;
        }

        return previousValue - 1;
      });
    }, 1000);
  }, [
    clearCountdownInterval,
    handleStartAttempt,
    isAttemptStarted,
    isCountdownRunning,
    isSubmitted,
    item,
  ]);

  const handleStartOverlayClose = useCallback(() => {
    if (typeof window !== "undefined" && window.history.length > 1) {
      navigate(-1);
      return;
    }

    navigate("/student/tests/writingTask2");
  }, [navigate]);

  useEffect(() => {
    if (!isSubmitted && remainingSeconds <= 0) {
      handleSubmitAttempt("auto");
    }
  }, [handleSubmitAttempt, isSubmitted, remainingSeconds]);

  const isExamSessionActive = isAttemptStarted && !isSubmitted && !isCheckingEssay;
  const persistBeforeUnloadSubmission = useCallback(() => {
    if (!isExamSessionActive || !item || !safeItemId) {
      return;
    }

    const payload = buildSubmissionPayload("before-unload");
    localStorage.setItem(submitStorageKey, JSON.stringify(payload));
    localStorage.removeItem(attemptStartStorageKey);
  }, [attemptStartStorageKey, buildSubmissionPayload, isExamSessionActive, item, safeItemId, submitStorageKey]);
  const leaveProtection = useExamLeaveProtection({
    isEnabled: isExamSessionActive,
    onBeforeUnload: persistBeforeUnloadSubmission,
  });
  useExamCopyBlocker(isExamSessionActive);

  useExamDevToolsProtection({
    isActive: isExamSessionActive,
    onDisqualify: (reason) => {
      handleSubmitAttempt("devtools");
    },
  });

  const isMobile = isMobileDevice();
  const isExamPhoneLockActive = !isSubmitted && !isMobile;

  const phoneBreachCountRef = useRef(0);

  const handlePhoneBreach = useCallback(
    (reason) => {
      if (!isAttemptStarted || isSubmitted) {
        return;
      }

      const nextCount = phoneBreachCountRef.current + 1;
      phoneBreachCountRef.current = nextCount;
      setPhoneBreachCount(nextCount);

      if (nextCount >= 2) {
        setIsPhoneBreachModalOpen(false);
        handleSubmitAttempt("phone-lock-breach");
        return;
      }

      setPhoneBreachReason(reason || "Phone switched or left lock screen.");
      setIsPhoneBreachModalOpen(true);
    },
    [handleSubmitAttempt, isAttemptStarted, isSubmitted],
  );

  const handleDismissPhoneBreach = useCallback(() => {
    setIsPhoneBreachModalOpen(false);
  }, []);

  const handlePhoneResumed = useCallback(() => {
    if (isPhoneBreachModalOpen) {
      setIsPhoneBreachModalOpen(false);
    }
  }, [isPhoneBreachModalOpen]);

  const handlePhoneBreachAutoDisqualify = useCallback(() => {
    setIsPhoneBreachModalOpen(false);
    handleSubmitAttempt("phone-lock-breach");
  }, [handleSubmitAttempt]);

  useExamPhoneLockMonitor({
    sessionId: examSessionId,
    isActive: isExamPhoneLockActive,
    onPhoneConfirmed: handleUnderstandStart,
    onBreach: handlePhoneBreach,
    onPhoneResumed: handlePhoneResumed,
  });

  const proctoring = useExamProctoringWarnings({
    isActive: !isSubmitted && isAttemptStarted,
    isMobile,
    maxWarnings: 3,
    onAutoComplete: (_msg, trigger) => handleSubmitAttempt(trigger),
  });

  const handleStayOnExamPage = useCallback(() => {
    setIsRouteLeaveSubmitting(false);
    setShouldProceedAfterResult(false);
    leaveProtection.cancelNavigation();
  }, [leaveProtection]);

  const handleConfirmLeavePage = useCallback(async () => {
    if (isRouteLeaveSubmitting) {
      return;
    }

    setIsRouteLeaveSubmitting(true);
    leaveProtection.hideWarning();
    setShouldProceedAfterResult(true);
    await handleSubmitAttempt("leave-page");

    const persistedSubmission = readSubmissionMeta(submitStorageKey);
    if (!persistedSubmission) {
      setShouldProceedAfterResult(false);
      leaveProtection.cancelNavigation();
    }

    setIsRouteLeaveSubmitting(false);
  }, [handleSubmitAttempt, isRouteLeaveSubmitting, leaveProtection, submitStorageKey]);

  const handleOpenFeedback = useCallback(() => {
    if (!resultPayload?.submission) {
      return;
    }

    navigate(feedbackPagePath, {
      replace: true,
      state: {
        submission: resultPayload.submission,
        analysis: resultPayload.analysis || undefined,
        analysisError: resultPayload.analysisError || undefined,
      },
    });
  }, [feedbackPagePath, navigate, resultPayload]);

  const handleResultPrimaryAction = useCallback(() => {
    if (shouldProceedAfterResult && leaveProtection.hasBlockedNavigation) {
      leaveProtection.proceedNavigation();
      return;
    }

    handleOpenFeedback();
  }, [handleOpenFeedback, leaveProtection, shouldProceedAfterResult]);

  const handleWriteAgain = useCallback(() => {
    clearCountdownInterval();
    setIsCountdownRunning(false);
    setCountdownValue(null);
    localStorage.removeItem(submitStorageKey);
    localStorage.removeItem(analysisStorageKey);
    localStorage.removeItem(attemptStartStorageKey);
    localStorage.removeItem(draftStorageKey);
    setEssayText("");
    setSubmissionMeta(null);
    setResultPayload(null);
    setIsSubmitted(false);
    setIsAttemptStarted(false);
    setRemainingSeconds(durationSeconds);
    setIsResultModalOpen(false);
    setShouldProceedAfterResult(false);
    setIsRouteLeaveSubmitting(false);
  }, [
    analysisStorageKey,
    attemptStartStorageKey,
    clearCountdownInterval,
    draftStorageKey,
    durationSeconds,
    submitStorageKey,
  ]);

  return (
    <div className="relative space-y-6 select-none">
      <header className="space-y-3">
        <p className="text-xs font-semibold uppercase tracking-[0.26em] text-slate-600">
          {t(runnerTr.writingLiveAttempt)}
        </p>
      </header>

      {(isAttemptStarted || isSubmitted) ? (
      <div className="grid gap-4 lg:grid-cols-[1.5fr_0.5fr]">
        <div className="space-y-4">
          <section className="relative overflow-hidden rounded-none border border-slate-800 bg-slate-950 p-6 sm:p-8">
            <div className="pointer-events-none absolute inset-0 bg-gradient-to-br from-emerald-500/20 via-slate-900/85 to-slate-950" />
            <div className="pointer-events-none absolute inset-0 opacity-30 [background-image:linear-gradient(to_right,rgba(148,163,184,0.25)_1px,transparent_1px),linear-gradient(to_bottom,rgba(148,163,184,0.25)_1px,transparent_1px)] [background-size:34px_34px]" />

            <div className="relative z-10">
              <p className="text-xs font-semibold uppercase tracking-[0.22em] text-slate-300">
                {t(runnerTr.essayQuestion)}
              </p>
              {isLoading ? <SkeletonText className="mt-5 max-w-2xl" lines={4} widths={["88%", "72%", "94%", "54%"]} /> : null}
              {error ? <p className="mt-4 text-sm text-rose-300">{error}</p> : null}
              {!isLoading && !error ? (
                <>
                  <p className="mt-4 whitespace-pre-line text-lg leading-9 text-slate-100">
                    {normalizeText(item?.questionTopic) || t(runnerTr.questionUnavailable)}
                  </p>
                  <p className="mt-5 text-sm leading-7 text-slate-300">
                    {normalizeInstructionDisplayText(item?.instruction?.text, minimumWords)}
                  </p>
                  <p className="mt-2 text-xs uppercase tracking-[0.12em] text-slate-400">
                    {t(runnerTr.essayTypeLabel)}: {toReadableLabel(item?.essayType || "unknown")}
                  </p>
                </>
              ) : null}
            </div>
          </section>

          <section className="rounded-none border border-slate-200/80 bg-white/95 p-4 sm:p-5">
            <div className="mb-3 flex items-center justify-between">
              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-600">
                {t(runnerTr.yourEssay)}
              </p>
              <p className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-500">
                {wordsCount} {t(runnerTr.words).toLowerCase()}
              </p>
            </div>
            <textarea
              className="h-[54vh] min-h-[380px] w-full resize-none border border-slate-200 bg-white px-4 py-4 text-base leading-7 text-slate-900 outline-none transition focus:border-emerald-300 select-text"
              disabled={!isAttemptStarted || isTimeOver || isSubmitted || isCheckingEssay}
              onChange={(event) => setEssayText(event.target.value)}
              onCopy={(event) => event.preventDefault()}
              onCut={(event) => event.preventDefault()}
              onDrop={(event) => event.preventDefault()}
              onKeyDown={(event) => {
                if ((event.metaKey || event.ctrlKey) && ["c", "x", "v"].includes(event.key.toLowerCase())) {
                  event.preventDefault();
                }
              }}
              onPaste={(event) => event.preventDefault()}
              placeholder="Write your full response here..."
              spellCheck={false}
              value={essayText}
            />
          </section>
        </div>

        <aside className="space-y-4 lg:sticky lg:top-20 lg:self-start">
          <WritingAttemptTimerCard remainingSeconds={remainingSeconds} />

          <section className="rounded-none border border-slate-200/80 bg-white/95 p-5">
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-500">
              {t(runnerTr.wordCount)}
            </p>
            <p className="mt-2 text-2xl font-semibold text-slate-900">{wordsCount}</p>
            <p className="mt-1 text-sm text-slate-600">{wordsGuideText}</p>
            <div className="mt-3 h-1.5 w-full bg-slate-200">
              <div
                className="h-full bg-emerald-500 transition-all"
                style={{ width: `${Math.min((wordsCount / minimumWords) * 100, 100)}%` }}
              />
            </div>
          </section>

          <section className="rounded-none border border-amber-200 bg-amber-50 p-5 text-sm text-amber-900">
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-amber-700">{t(runnerTr.rules)}</p>
            <div className="mt-3 space-y-2">
              <p className="flex items-start gap-2">
                <ShieldBan className="mt-0.5 h-4 w-4 shrink-0" />
                {t(runnerTr.ruleCopyBlocked)}
              </p>
              <p className="flex items-start gap-2">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                {t(runnerTr.ruleRefreshLeave)}
              </p>
              <p className="flex items-start gap-2">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                {t(runnerTr.ruleTimerZero)}
              </p>
            </div>
          </section>

          <button
            className="emerald-gradient-fill inline-flex w-full items-center justify-center rounded-full border border-emerald-300/20 px-5 py-3 text-sm font-black uppercase tracking-[0.15em] text-white shadow-[0_18px_45px_-28px_rgba(16,185,129,0.72)] transition disabled:cursor-not-allowed disabled:opacity-50"
            onClick={() => handleSubmitAttempt("manual")}
            type="button"
            disabled={
              !isAttemptStarted || isSubmitted || isCheckingEssay || isLoading || Boolean(error) || !item
            }
          >
            {isCheckingEssay ? t(runnerTr.submitting) : isSubmitted ? t(runnerTr.submitted) : t(runnerTr.submitMyEssay)}
          </button>
          {submissionMeta ? (
            <p className="text-xs text-slate-600">
              Submitted {submissionMeta.source === "auto" ? "automatically" : "manually"} at{" "}
              {new Date(submissionMeta.submittedAt).toLocaleTimeString()}.
            </p>
          ) : null}

          {isTimeOver ? (
            <section className="rounded-none border border-rose-300 bg-rose-50 p-5 text-rose-800">
              <p className="text-xs font-semibold uppercase tracking-[0.2em]">{t(runnerTr.timeIsUp)}</p>
              <p className="mt-2 text-sm">{t(runnerTr.editingLocked)}</p>
            </section>
          ) : null}
        </aside>
      </div>
      ) : (
        <div className="flex min-h-[500px] items-center justify-center rounded-none border border-dashed border-slate-200 bg-slate-50/50 p-12 text-center text-slate-400">
          <div className="max-w-md space-y-3">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 text-slate-400">
              <AlertTriangle className="h-6 w-6" />
            </div>
            <p className="text-sm font-semibold uppercase tracking-wider text-slate-600">
              Exam environment locked
            </p>
            <p className="text-xs text-slate-400 leading-relaxed">
              Task prompt and workspace are strictly protected and will unlock immediately after phone pairing confirmation and timer start.
            </p>
          </div>
        </div>
      )}

      <ExamPopup
        isOpen={isResultModalOpen}
        maxWidthClass="max-w-xl"
        onClose={() => setIsResultModalOpen(false)}
      >
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-500">{t(runnerTr.taskSubmitted)}</p>
        <p className="mt-4 text-xl font-semibold text-slate-900">
          {t(runnerTr.taskSubmittedDescT2)}
        </p>
        <p className="mt-2 text-sm text-slate-600">
          {t(runnerTr.words)}: {resultPayload?.submission?.wordsCount || 0}
        </p>
        <p className="text-sm text-slate-600">
          {t(runnerTr.reason)}: {getSubmissionReasonLabel(resultPayload?.submission?.source || "manual", t, runnerTr.submissionReasons)}
        </p>
        {resultPayload?.analysisError ? (
          <p className="mx-auto mt-4 max-w-md rounded-none border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
            {resultPayload.analysisError}
          </p>
        ) : null}

        <div className="mt-6 grid gap-3 sm:grid-cols-2">
          {shouldProceedAfterResult ? null : (
            <button
              className="inline-flex items-center justify-center rounded-full border border-slate-300 px-6 py-3 text-xs font-semibold uppercase tracking-[0.18em] text-slate-700 transition hover:bg-slate-50"
              onClick={handleWriteAgain}
              type="button"
            >
              {t(runnerTr.writeAgain)}
            </button>
          )}
          <button
            className="inline-flex items-center justify-center rounded-full bg-gradient-to-r from-emerald-400 via-emerald-500 to-teal-500 px-6 py-3 text-xs font-semibold uppercase tracking-[0.18em] text-white transition hover:brightness-105"
            onClick={handleResultPrimaryAction}
            type="button"
          >
            {shouldProceedAfterResult ? t(runnerTr.leavePage) : t(runnerTr.viewFeedback)}
          </button>
        </div>
      </ExamPopup>

      {isStartGateModalOpen ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/40 backdrop-blur-xl px-4"
          onClick={handleStartOverlayClose}
        >
          <div
            className="relative w-full max-w-xl border border-slate-200 bg-white p-6 text-center shadow-2xl sm:p-7 max-h-[92vh] overflow-y-auto"
            onClick={(event) => event.stopPropagation()}
          >
            <button
              aria-label="Close and go back"
              className="absolute right-4 top-4 inline-flex h-8 w-8 items-center justify-center rounded-full text-sm font-semibold text-slate-500 transition hover:bg-slate-100 hover:text-slate-700"
              onClick={handleStartOverlayClose}
              type="button"
            >
              <X className="h-4 w-4" />
            </button>
            <div className="pt-2"></div>

            <ExamPhoneLockPairing
              sessionId={examSessionId}
              examType="Writing Task 2"
              durationLabel="40 min"
              onPhoneConfirmed={handleUnderstandStart}
              externalSocket={true}
              onBreach={handlePhoneBreach}
            />

            {isCountdownRunning && Number.isFinite(countdownValue) ? (
              <div className="mt-4 text-center">
                <span className="inline-flex items-center gap-2 rounded-full bg-emerald-500 px-6 py-2.5 text-xs font-black uppercase tracking-wider text-white animate-pulse">
                  {t(runnerTr.startingIn)} {countdownValue}
                </span>
              </div>
            ) : null}
          </div>
        </div>
      ) : null}

      {isResolutionInvalid ? <ExamResolutionBlocker /> : null}
      <ExamLeaveWarningModal
        isOpen={leaveProtection.isWarningOpen}
        isSubmitting={isRouteLeaveSubmitting}
        onLeave={handleConfirmLeavePage}
        onStay={handleStayOnExamPage}
      />
      <ExamPhoneBreachWarningModal
        isOpen={isPhoneBreachModalOpen}
        reason={phoneBreachReason}
        breachCount={phoneBreachCount}
        maxBreaches={2}
        onDismiss={handleDismissPhoneBreach}
        onAutoDisqualify={handlePhoneBreachAutoDisqualify}
      />
      <ExamProctoringOverlay {...proctoring} />
    </div>
  );
}

export default StudentWritingTask2TaskPage;
