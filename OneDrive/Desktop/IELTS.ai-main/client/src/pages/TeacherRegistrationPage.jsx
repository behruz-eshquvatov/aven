import { useCallback, useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { ChevronLeft, Eye, EyeOff, Building2, Check, Search } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import InteractiveGridBackground from "../components/layout/InteractiveGridBackground";
import MagneticButton from "../components/ui/MagneticButton";
import { LanguageSelector } from "../components/ui/LanguageSelector";
import { useLanguage } from "../context/LanguageContext";
import { authTranslations } from "../data/authTranslations";
import { authApi, organizationsApi } from "../lib/apiClient";
import {
  clearAuthSession,
  getAccessToken,
  getStoredRole,
  saveAuthSession,
} from "../lib/authSession";
import {
  TEACHER_AUTH_IMAGE_URL,
  authBackButtonInnerClass,
  authInlineLinkClass,
  authPrimaryButtonClass,
  authInputBaseClass,
} from "../lib/authUi";
import { markRegisteredOnMobile } from "../components/layout/MobileDesktopNoticeModal";

const MotionDiv = motion.div;
const MotionSection = motion.section;
const MotionSpan = motion.span;

function normalizeOrganizationName(value) {
  return String(value || "").trim().replace(/\s+/g, " ").toLowerCase();
}

const teacherModes = {
  login: {
    label: "Teacher log in",
    title: "Return to your teacher workflow.",
    submitLabel: "Enter teacher view",
    successMessage: "Teacher login UI is ready for your real endpoint.",
    pageClass: "bg-[#050505] text-white",
    panelClass: "bg-[#0b0b0b]",
    panelShadowClass: "shadow-[0_28px_82px_-56px_rgba(255,255,255,0.14)]",
    autofillBgRgb: "11, 11, 11",
    autofillTextRgb: "255, 255, 255",
    gridClass: "opacity-35",
    glowPrimaryClass: "bg-white/8",
    glowAccentClass: "bg-emerald-500/12",
    dividerClass: "border-white/12",
    switcherIdleClass: "text-white/45",
    switcherActiveClass:
      "emerald-gradient-fill text-white shadow-[0_14px_28px_-26px_rgba(16,185,129,0.24)]",
    inputClass:
      "border-white/12 bg-transparent text-white placeholder:text-white/30 focus:border-white/30",
    eyeClass: "text-white/42",
    bodyClass: "text-white/68",
    checkboxClass: "border-white/20 accent-emerald-500",
    statusClass: "border border-emerald-400/16 bg-emerald-500/10 text-emerald-200",
    imageOverlayClass:
      "bg-[linear-gradient(180deg,rgba(5,5,5,0.1),rgba(5,5,5,0.16)_40%,rgba(5,5,5,0.78)_100%)]",
    imageMetaClass: "text-white/72",
    scrollTrackClass: "bg-white/10",
    scrollThumbClass: "bg-white/40 hover:bg-white/60",
  },
  signup: {
    label: "Teacher sign up",
    title: "Request access for your classroom.",
    submitLabel: "Create teacher account",
    successMessage: "Teacher signup UI is ready for your real onboarding flow.",
    pageClass: "bg-[#f7f4ef] text-slate-950",
    panelClass: "bg-[#f7f4ef]",
    panelShadowClass: "shadow-[0_36px_110px_-52px_rgba(15,23,42,0.34)]",
    autofillBgRgb: "247, 244, 239",
    autofillTextRgb: "15, 23, 42",
    gridClass: "opacity-60",
    glowPrimaryClass: "bg-white/75",
    glowAccentClass: "bg-emerald-500/8",
    dividerClass: "border-black/12",
    switcherIdleClass: "text-slate-500",
    switcherActiveClass:
      "emerald-gradient-fill text-white shadow-[0_14px_28px_-26px_rgba(16,185,129,0.24)]",
    inputClass:
      "border-black/10 bg-transparent text-slate-900 placeholder:text-slate-400 focus:border-slate-950/25",
    eyeClass: "text-slate-500",
    bodyClass: "text-slate-600",
    checkboxClass: "border-black/20 accent-emerald-500",
    statusClass: "border border-emerald-500/18 bg-emerald-500/8 text-emerald-700",
    imageOverlayClass:
      "bg-[linear-gradient(180deg,rgba(247,244,239,0.08),rgba(15,23,42,0.08)_38%,rgba(15,23,42,0.72)_100%)]",
    imageMetaClass: "text-white/76",
    scrollTrackClass: "bg-slate-200/70",
    scrollThumbClass: "bg-slate-500/50 hover:bg-slate-500/70",
  },
};

function TeacherField({
  label,
  value,
  onChange,
  placeholder,
  type = "text",
  autoComplete,
  action,
  inputClassName,
}) {
  return (
    <label className="block space-y-2.5">
      <span className="text-[0.68rem] font-semibold uppercase tracking-[0.22em]">{label}</span>
      <div className="relative">
        <input
          autoComplete={autoComplete}
          className={`auth-input ${authInputBaseClass} ${inputClassName} ${action ? "pr-14" : ""}`}
          onChange={onChange}
          placeholder={placeholder}
          type={type}
          value={value}
        />
        {action ? (
          <button
            className="absolute right-3 top-1/2 inline-flex -translate-y-1/2 items-center justify-center p-2 transition"
            type="button"
            {...action}
          />
        ) : null}
      </div>
    </label>
  );
}

function TeacherRegistrationPage() {
  const { t } = useLanguage();
  const [mode, setMode] = useState("login");
  const [formData, setFormData] = useState({
    fullName: "",
    workEmail: "",
    organization: "",
    organizationId: "",
    password: "",
    confirmPassword: "",
  });
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [keepSignedIn, setKeepSignedIn] = useState(true);
  const [sendOnboardingUpdates, setSendOnboardingUpdates] = useState(false);
  const [status, setStatus] = useState(null);
  const [organizationOptions, setOrganizationOptions] = useState([]);
  const [isOrganizationLoading, setIsOrganizationLoading] = useState(false);
  const [organizationTouched, setOrganizationTouched] = useState(false);
  const [isOrganizationDropdownOpen, setIsOrganizationDropdownOpen] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [signupOtpPending, setSignupOtpPending] = useState(false);
  const [signupOtpCode, setSignupOtpCode] = useState("");
  const [devOtpCode, setDevOtpCode] = useState("");
  const [isCheckingSession, setIsCheckingSession] = useState(true);
  const [scrollbar, setScrollbar] = useState({
    thumbHeight: 40,
    thumbTop: 0,
    visible: false,
  });
  const scrollContainerRef = useRef(null);
  const scrollTrackRef = useRef(null);
  const organizationDropdownRef = useRef(null);
  const dragStateRef = useRef({
    isDragging: false,
    startY: 0,
    startScrollTop: 0,
  });
  const navigate = useNavigate();

  const theme = teacherModes[mode];
  const hasValidOrganizationSelection = Boolean(formData.organizationId);
  const organizationError =
    mode === "signup" && organizationTouched && !hasValidOrganizationSelection
      ? "Please select a valid organization from the list."
      : "";

  useEffect(() => {
    let isMounted = true;

    async function redirectIfAuthenticated() {
      const role = getStoredRole();
      if (role !== "teacher") {
        if (isMounted) {
          setIsCheckingSession(false);
        }
        return;
      }

      try {
        if (!getAccessToken()) {
          const refreshed = await authApi.refresh();
          saveAuthSession(refreshed);
        }

        await authApi.me();
        navigate("/teacher/classes", { replace: true });
      } catch {
        clearAuthSession();
      } finally {
        if (isMounted) {
          setIsCheckingSession(false);
        }
      }
    }

    redirectIfAuthenticated();

    return () => {
      isMounted = false;
    };
  }, [navigate]);

  const getScrollMetrics = useCallback(() => {
    const container = scrollContainerRef.current;
    const track = scrollTrackRef.current;
    if (!container || !track) {
      return null;
    }

    const scrollHeight = container.scrollHeight;
    const clientHeight = container.clientHeight;
    const trackHeight = track.clientHeight;
    const thumbHeight = Math.max((clientHeight / scrollHeight) * trackHeight, 36);
    const maxThumbTop = Math.max(trackHeight - thumbHeight, 0);
    const maxScrollTop = Math.max(scrollHeight - clientHeight, 0);

    return {
      scrollHeight,
      clientHeight,
      trackHeight,
      thumbHeight,
      maxThumbTop,
      maxScrollTop,
    };
  }, []);

  const updateScrollbar = useCallback(() => {
    const container = scrollContainerRef.current;
    const metrics = getScrollMetrics();
    if (!container || !metrics) {
      return;
    }

    const { scrollHeight, clientHeight, thumbHeight, maxThumbTop, maxScrollTop } = metrics;
    const scrollTop = container.scrollTop;
    const thumbTop = maxScrollTop ? (scrollTop / maxScrollTop) * maxThumbTop : 0;
    const visible = scrollHeight > clientHeight + 1;

    setScrollbar({
      thumbHeight,
      thumbTop,
      visible,
    });
  }, [getScrollMetrics]);

  const handleInputChange = (field) => (event) => {
    if (field === "organization") {
      const nextValue = event.target.value;
      setOrganizationTouched(true);
      setIsOrganizationDropdownOpen(true);
      setFormData((current) => ({
        ...current,
        organization: nextValue,
        organizationId: "",
      }));
      return;
    }

    setFormData((current) => ({
      ...current,
      [field]: event.target.value,
    }));
  };

  const handleOrganizationSelect = useCallback((organization) => {
    setFormData((current) => ({
      ...current,
      organization: String(organization?.name || ""),
      organizationId: String(organization?._id || ""),
    }));
    setOrganizationTouched(true);
    setIsOrganizationDropdownOpen(false);
  }, []);

  const handleModeChange = (nextMode) => {
    if (nextMode === mode) {
      return;
    }

    setMode(nextMode);
    setStatus(null);
    setOrganizationTouched(false);
    setOrganizationOptions([]);
    setIsOrganizationDropdownOpen(false);
    setShowPassword(false);
    setShowConfirmPassword(false);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (isSubmitting) {
      return;
    }

    const trimmedEmail = formData.workEmail.trim().toLowerCase();
    let resolvedOrganizationId = formData.organizationId;

    setOrganizationTouched(true);
    if (!trimmedEmail || !formData.password) {
      setStatus({
        type: "error",
        message: t(authTranslations.common.errors.allFieldsRequired),
      });
      return;
    }

    if (mode === "signup") {
      if (!formData.fullName.trim()) {
        setStatus({
          type: "error",
          message: t(authTranslations.common.errors.nameMinLength),
        });
        return;
      }

      if (!formData.organization.trim()) {
        setStatus({
          type: "error",
          message: t(authTranslations.teacherAuth.fields.organization.requiredError),
        });
        return;
      }

      if (formData.password !== formData.confirmPassword) {
        setStatus({
          type: "error",
          message: t(authTranslations.common.errors.passwordMismatch),
        });
        return;
      }

      if (!resolvedOrganizationId) {
        try {
          const response = await organizationsApi.search(formData.organization);
          const normalizedInput = normalizeOrganizationName(formData.organization);
          const matchingOrganization = (Array.isArray(response?.organizations) ? response.organizations : [])
            .find((organization) => normalizeOrganizationName(organization?.name) === normalizedInput);

          if (matchingOrganization?._id) {
            resolvedOrganizationId = String(matchingOrganization._id);
            setFormData((current) => ({
              ...current,
              organization: String(matchingOrganization.name || current.organization),
              organizationId: resolvedOrganizationId,
            }));
          }
        } catch {
          resolvedOrganizationId = "";
        }
      }

      if (!resolvedOrganizationId) {
        setStatus({
          type: "error",
          message: t(authTranslations.teacherAuth.fields.organization.requiredError),
        });
        setIsOrganizationDropdownOpen(true);
        return;
      }
    }

    setIsSubmitting(true);
    setStatus(null);

    try {
      if (mode === "signup") {
        if (!signupOtpPending) {
          const payload = {
            fullName: formData.fullName.trim(),
            email: trimmedEmail,
            password: formData.password,
            confirmPassword: formData.confirmPassword,
            role: "teacher",
            organizationId: resolvedOrganizationId,
            rememberMe: true,
          };

          const res = await authApi.startRegister(payload);
          setSignupOtpPending(true);
          if (res.devOtpCode) {
            setDevOtpCode(res.devOtpCode);
          }
          setStatus({
            type: "success",
            message: `Verification code sent to ${trimmedEmail}. Please enter the 6-digit code below.`,
          });
          setIsSubmitting(false);
          return;
        }

        // Second step: verify OTP code
        const code = String(signupOtpCode || "").trim();
        if (!code || code.length !== 6) {
          setStatus({
            type: "error",
            message: "Please enter the complete 6-digit verification code.",
          });
          setIsSubmitting(false);
          return;
        }

        const response = await authApi.verifyRegisterOtp({
          email: trimmedEmail,
          code,
        });

        saveAuthSession({
          ...response,
          rememberMe: true,
        });
        markRegisteredOnMobile();
        setStatus({
          type: "success",
          message: t(authTranslations.teacherAuth.modes.signup.success),
        });
        navigate("/teacher/classes");
        return;
      }

      const payload = {
        email: trimmedEmail,
        password: formData.password,
        role: "teacher",
        rememberMe: keepSignedIn,
      };

      const response = await authApi.login(payload);

      saveAuthSession({
        ...response,
        rememberMe: keepSignedIn,
      });
      if (mode === "signup") {
        markRegisteredOnMobile();
      }

      setStatus({
        type: "success",
        message:
          mode === "signup"
            ? t(authTranslations.teacherAuth.modes.signup.success)
            : t(authTranslations.teacherAuth.modes.login.success),
      });
      navigate("/teacher/classes");
    } catch (error) {
      const backendErrors = Array.isArray(error.errors) && error.errors.length
        ? error.errors.join(" ")
        : "";

      setStatus({
        type: "error",
        message: backendErrors || error.message || "Authentication failed.",
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleThumbMouseMove = useCallback(
    (event) => {
      if (!dragStateRef.current.isDragging) {
        return;
      }

      const container = scrollContainerRef.current;
      const metrics = getScrollMetrics();
      if (!container || !metrics || metrics.maxThumbTop === 0) {
        return;
      }

      const deltaY = event.clientY - dragStateRef.current.startY;
      const scrollRatio = metrics.maxScrollTop / metrics.maxThumbTop;
      container.scrollTop = dragStateRef.current.startScrollTop + deltaY * scrollRatio;
    },
    [getScrollMetrics],
  );

  const handleThumbMouseUp = useCallback(() => {
    dragStateRef.current.isDragging = false;
    window.removeEventListener("mousemove", handleThumbMouseMove);
    window.removeEventListener("mouseup", handleThumbMouseUp);
  }, [handleThumbMouseMove]);

  const handleThumbMouseDown = useCallback(
    (event) => {
      event.preventDefault();
      event.stopPropagation();

      const container = scrollContainerRef.current;
      if (!container) {
        return;
      }

      dragStateRef.current = {
        isDragging: true,
        startY: event.clientY,
        startScrollTop: container.scrollTop,
      };

      window.addEventListener("mousemove", handleThumbMouseMove);
      window.addEventListener("mouseup", handleThumbMouseUp);
    },
    [handleThumbMouseMove, handleThumbMouseUp],
  );

  const handleTrackMouseDown = useCallback(
    (event) => {
      const container = scrollContainerRef.current;
      const track = scrollTrackRef.current;
      const metrics = getScrollMetrics();
      if (!container || !track || !metrics || metrics.maxThumbTop === 0) {
        return;
      }

      const rect = track.getBoundingClientRect();
      const clickOffset = event.clientY - rect.top;
      const targetTop = Math.min(
        Math.max(clickOffset - metrics.thumbHeight / 2, 0),
        metrics.maxThumbTop,
      );

      const scrollRatio = metrics.maxScrollTop / metrics.maxThumbTop;
      container.scrollTop = targetTop * scrollRatio;
    },
    [getScrollMetrics],
  );

  useEffect(() => {
    updateScrollbar();
    const handleResize = () => updateScrollbar();

    window.addEventListener("resize", handleResize);
    return () => {
      window.removeEventListener("resize", handleResize);
      window.removeEventListener("mousemove", handleThumbMouseMove);
      window.removeEventListener("mouseup", handleThumbMouseUp);
    };
  }, [handleThumbMouseMove, handleThumbMouseUp, mode, status, updateScrollbar]);

  useEffect(() => {
    if (mode !== "signup") {
      return undefined;
    }

    const query = String(formData.organization || "").trim();
    let isCancelled = false;

    // Fast responsive search (150ms debounce) or instant load for empty focus
    const delay = query.length === 0 ? 0 : 150;
    const timeoutId = window.setTimeout(async () => {
      setIsOrganizationLoading(true);
      try {
        const response = await organizationsApi.search(query);
        if (isCancelled) {
          return;
        }
        const nextOptions = Array.isArray(response?.organizations) ? response.organizations : [];
        setOrganizationOptions(nextOptions);
      } catch {
        if (!isCancelled) {
          setOrganizationOptions([]);
        }
      } finally {
        if (!isCancelled) {
          setIsOrganizationLoading(false);
        }
      }
    }, delay);

    return () => {
      isCancelled = true;
      window.clearTimeout(timeoutId);
    };
  }, [formData.organization, mode]);

  useEffect(() => {
    if (mode !== "signup") {
      return undefined;
    }

    const handleOutsideClick = (event) => {
      if (!organizationDropdownRef.current?.contains(event.target)) {
        setIsOrganizationDropdownOpen(false);
      }
    };

    window.addEventListener("mousedown", handleOutsideClick);
    return () => {
      window.removeEventListener("mousedown", handleOutsideClick);
    };
  }, [mode]);

  const statusClassName =
    status?.type === "error"
      ? mode === "login"
        ? "border border-rose-400/30 bg-rose-500/10 text-rose-200"
        : "border border-rose-300/70 bg-rose-50 text-rose-700"
      : theme.statusClass;

  if (isCheckingSession) {
    return (
      <section className="flex min-h-screen items-center justify-center bg-[#f7f4ef] text-sm font-semibold text-slate-600">
        {t(authTranslations.common.checkingSession)}
      </section>
    );
  }

  return (
    <section
      className={`font-manrope relative min-h-screen xl:h-screen xl:overflow-hidden ${theme.pageClass}`}
      style={{
        "--page-accent-rgb": "16, 185, 129",
        "--auth-autofill-bg-rgb": theme.autofillBgRgb,
        "--auth-autofill-text-rgb": theme.autofillTextRgb,
      }}
    >
      <div className="pointer-events-none absolute inset-0 z-0 overflow-hidden">
        <InteractiveGridBackground
          className={theme.gridClass}
          style={{
            "--grid-default-y": "28%",
            "--grid-mask-size": "760px",
          }}
        />
        <div className={`absolute left-[-10%] top-[-12%] h-[22rem] w-[22rem] blur-3xl ${theme.glowPrimaryClass}`} />
        <div className={`absolute bottom-[-16%] right-[-8%] h-[26rem] w-[26rem] blur-3xl ${theme.glowAccentClass}`} />
      </div>

      <div className="relative z-10 mx-auto flex min-h-screen max-w-7xl items-stretch px-0 sm:px-8 lg:px-10 xl:items-center xl:py-10">
        <MotionSection
          animate={{ opacity: 1, y: 0 }}
          className={`w-full overflow-hidden ${theme.panelClass} ${theme.panelShadowClass} min-h-screen xl:min-h-0 xl:h-[calc(100vh-5rem)]`}
          initial={{ opacity: 0, y: 26 }}
          transition={{ duration: 0.65, ease: [0.22, 1, 0.36, 1] }}
        >
          <div className="grid h-full w-full xl:grid-cols-[1.04fr_0.96fr]">
            <div className={`relative min-h-[18rem] overflow-hidden border-b xl:h-full xl:border-b-0 xl:border-r ${theme.dividerClass}`}>
              <img
                alt="Minimal architectural light and shadow composition"
                className="absolute inset-0 h-full w-full object-cover"
                src={TEACHER_AUTH_IMAGE_URL}
              />
              <div className={`absolute inset-0 ${theme.imageOverlayClass}`} />

              <div className="relative flex h-full flex-col justify-between p-6 sm:p-8 lg:p-10">
                <div className="flex items-center justify-between gap-4">
                  <MagneticButton
                    disableMagnetic
                    disableGlow
                    innerClassName={authBackButtonInnerClass}
                    to="/"
                  >
                    <ChevronLeft className="h-4 w-4" />
                    <span>{t(authTranslations.common.backHome)}</span>
                  </MagneticButton>
                  <LanguageSelector tone="overlay" />
                </div>

                <div className="max-w-xl space-y-4 text-white">
                  <AnimatePresence mode="wait">
                    <MotionDiv
                      animate={{ opacity: 1, y: 0 }}
                      initial={{ opacity: 0, y: 14 }}
                      key={mode}
                      transition={{ duration: 0.35, ease: "easeOut" }}
                      onAnimationStart={updateScrollbar}
                      onAnimationComplete={updateScrollbar}
                    >
                      <div className="mb-4 inline-flex flex-col items-start">
                        <span className="block h-px w-full bg-white/76" />
                        <p className={`mt-1 text-[1rem] leading-8 sm:text-[1.08rem] ${theme.imageMetaClass}`}>
                          {t(authTranslations.teacherAuth.modes[mode].label)}
                        </p>
                      </div>
                      <h1 className="max-w-xl text-4xl font-semibold leading-[0.96] tracking-[-0.04em] sm:text-5xl lg:text-6xl">
                        {t(authTranslations.teacherAuth.modes[mode].title)}
                      </h1>
                    </MotionDiv>
                  </AnimatePresence>
                </div>
              </div>
            </div>

            <div
              className={`relative flex flex-col ${mode === "signup" ? "text-slate-950" : "text-white"} xl:h-full xl:overflow-hidden`}
            >
              <div
                className="flex min-h-0 flex-1 p-6 sm:p-8 lg:p-10  flex-col overflow-y-auto pr-6 xl:pr-8 [&::-webkit-scrollbar]:hidden"
                onScroll={updateScrollbar}
                ref={scrollContainerRef}
                style={{ scrollbarWidth: "none", msOverflowStyle: "none" }}
              >
                <div className={`mt-0 border-b ${theme.dividerClass}`}>
                  <div className={`grid w-full grid-cols-2 border-b ${theme.dividerClass}`}>
                    {["login", "signup"].map((item) => {
                      const isActive = mode === item;
                      const label = t(authTranslations.teacherAuth.modes[item].label);

                      return (
                        <button
                          className={`relative min-w-[8rem] cursor-pointer px-4 py-3 text-sm font-semibold transition ${isActive ? "text-white" : theme.switcherIdleClass}`}
                          key={item}
                          onClick={() => handleModeChange(item)}
                          type="button"
                        >
                          {isActive ? (
                            <MotionSpan
                              className={`absolute inset-0 ${theme.switcherActiveClass}`}
                              layoutId="teacher-auth-switch-pill"
                              transition={{ type: "spring", stiffness: 360, damping: 28 }}
                            />
                          ) : null}
                          <span className="relative z-10">{label}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="flex-1 pt-8">
                  <AnimatePresence mode="wait">
                    <MotionDiv
                      animate={{ opacity: 1, y: 0 }}
                      initial={{ opacity: 0, y: 16 }}
                      key={mode}
                      transition={{ duration: 0.35, ease: "easeOut" }}
                    >
                      <form className="space-y-5" onSubmit={handleSubmit}>
                        {mode === "signup" && signupOtpPending ? (
                          <div className="space-y-4">
                            <div className="rounded-none border border-emerald-500/30 bg-emerald-500/10 p-4 text-left">
                              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-emerald-400">
                                Verification Required
                              </p>
                              <p className="mt-1 text-xs text-white/70">
                                We sent a 6-digit verification code to <span className="font-semibold text-white">{formData.workEmail}</span>.
                              </p>
                            </div>

                            <TeacherField
                              inputClassName={`${theme.inputClass} text-center tracking-[0.3em] font-mono text-xl font-bold`}
                              label="6-Digit Verification Code"
                              maxLength={6}
                              onChange={(e) => setSignupOtpCode(e.target.value.replace(/\D/g, ""))}
                              placeholder="••••••"
                              type="text"
                              value={signupOtpCode}
                              autoFocus
                            />
                          </div>
                        ) : null}

                        {!(mode === "signup" && signupOtpPending) ? (
                          <>
                            {mode === "signup" ? (
                              <TeacherField
                                autoComplete="name"
                                inputClassName={theme.inputClass}
                                label={t(authTranslations.teacherAuth.fields.fullName.label)}
                                onChange={handleInputChange("fullName")}
                                placeholder={t(authTranslations.teacherAuth.fields.fullName.placeholder)}
                                value={formData.fullName}
                              />
                            ) : null}

                            <TeacherField
                              autoComplete="email"
                              inputClassName={theme.inputClass}
                              label={t(authTranslations.teacherAuth.fields.workEmail.label)}
                              onChange={handleInputChange("workEmail")}
                              placeholder={t(authTranslations.teacherAuth.fields.workEmail.placeholder)}
                              type="email"
                              value={formData.workEmail}
                            />

                            {mode === "signup" ? (
                              <label className="block space-y-2.5" ref={organizationDropdownRef}>
                                <span className="text-[0.68rem] font-semibold uppercase tracking-[0.22em]">
                                  {t(authTranslations.teacherAuth.fields.organization.label)}
                                </span>
                                <div className="relative">
                                  <input
                                    autoComplete="off"
                                    className={`auth-input ${authInputBaseClass} ${theme.inputClass}`}
                                    onChange={handleInputChange("organization")}
                                    onFocus={() => setIsOrganizationDropdownOpen(true)}
                                    placeholder={t(authTranslations.teacherAuth.fields.organization.placeholder)}
                                    type="text"
                                    value={formData.organization}
                                  />
                                  {isOrganizationDropdownOpen ? (
                                    <div className="absolute z-30 mt-1 max-h-64 w-full overflow-y-auto border border-slate-200 bg-white shadow-xl text-left">
                                      {/* LinkedIn-style section header */}
                                      <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50/80 px-3 py-1.5 text-[10px] font-bold uppercase tracking-wider text-slate-500">
                                        <span>
                                          {formData.organization.trim()
                                            ? (t(authTranslations.teacherAuth.fields.organization.existingOrgs) || "Matching Organizations")
                                            : (t(authTranslations.teacherAuth.fields.organization.allOrgs) || "Existing Organizations")}
                                        </span>
                                        {isOrganizationLoading ? (
                                          <span className="text-emerald-600 font-semibold lowercase tracking-normal">
                                            {t(authTranslations.teacherAuth.fields.organization.searching)}
                                          </span>
                                        ) : null}
                                      </div>

                                      {!isOrganizationLoading && organizationOptions.length === 0 ? (
                                        <div className="p-4 text-center">
                                          <p className="text-xs text-slate-500">
                                            {t(authTranslations.teacherAuth.fields.organization.notFound)}
                                          </p>
                                          <p className="mt-1 text-[11px] text-slate-400">
                                            Contact administrator to register your school or learning center.
                                          </p>
                                        </div>
                                      ) : (
                                        <ul className="divide-y divide-slate-100">
                                          {organizationOptions.map((organization) => {
                                            const isSelected = formData.organizationId === organization._id || formData.organization === organization.name;
                                            return (
                                              <li key={organization._id}>
                                                <button
                                                  className={`group flex w-full items-center justify-between px-3.5 py-2.5 text-left transition-colors ${
                                                    isSelected ? "bg-emerald-50/70" : "hover:bg-slate-50"
                                                  }`}
                                                  onClick={() => handleOrganizationSelect(organization)}
                                                  type="button"
                                                >
                                                  <div className="flex items-center gap-3">
                                                    <div className="flex h-8 w-8 items-center justify-center border border-slate-200 bg-white text-slate-600 shadow-xs group-hover:border-emerald-500 group-hover:text-emerald-600 transition-colors">
                                                      <Building2 className="h-4 w-4" />
                                                    </div>
                                                    <div>
                                                      <p className="text-xs font-semibold text-slate-900 group-hover:text-emerald-700 transition-colors">
                                                        {organization.name}
                                                      </p>
                                                      <p className="text-[10px] text-slate-400">
                                                        {t(authTranslations.teacherAuth.fields.organization.verifiedBadge) || "Educational Partner"}
                                                      </p>
                                                    </div>
                                                  </div>
                                                  {isSelected ? (
                                                    <Check className="h-4 w-4 text-emerald-600 shrink-0" />
                                                  ) : null}
                                                </button>
                                              </li>
                                            );
                                          })}
                                        </ul>
                                      )}
                                    </div>
                                  ) : null}
                                </div>
                                {organizationError ? (
                                  <p className="text-xs text-rose-600">{organizationError}</p>
                                ) : null}
                              </label>
                            ) : null}

                            <TeacherField
                              action={{
                                "aria-label": showPassword
                                  ? t(authTranslations.common.hidePassword)
                                  : t(authTranslations.common.showPassword),
                                children: showPassword ? (
                                  <EyeOff className={`h-4.5 w-4.5 ${theme.eyeClass}`} />
                                ) : (
                                  <Eye className={`h-4.5 w-4.5 ${theme.eyeClass}`} />
                                ),
                                onClick: () => setShowPassword((current) => !current),
                              }}
                              autoComplete={mode === "login" ? "current-password" : "new-password"}
                              inputClassName={theme.inputClass}
                              label={t(authTranslations.teacherAuth.fields.password.label)}
                              onChange={handleInputChange("password")}
                              placeholder={t(authTranslations.teacherAuth.fields.password.placeholder)}
                              type={showPassword ? "text" : "password"}
                              value={formData.password}
                            />

                            {mode === "signup" ? (
                              <TeacherField
                                action={{
                                  "aria-label": showConfirmPassword
                                    ? t(authTranslations.common.hideConfirmPassword)
                                    : t(authTranslations.common.showConfirmPassword),
                                  children: showConfirmPassword ? (
                                    <EyeOff className={`h-4.5 w-4.5 ${theme.eyeClass}`} />
                                  ) : (
                                    <Eye className={`h-4.5 w-4.5 ${theme.eyeClass}`} />
                                  ),
                                  onClick: () => setShowConfirmPassword((current) => !current),
                                }}
                                autoComplete="new-password"
                                inputClassName={theme.inputClass}
                                label={t(authTranslations.teacherAuth.fields.confirmPassword.label)}
                                onChange={handleInputChange("confirmPassword")}
                                placeholder={t(authTranslations.teacherAuth.fields.confirmPassword.placeholder)}
                                type={showConfirmPassword ? "text" : "password"}
                                value={formData.confirmPassword}
                              />
                            ) : null}
                          </>
                        ) : null}

                        <div className="flex flex-col items-start gap-4 pt-4 sm:flex-row sm:items-center sm:justify-between">
                          <label className={`inline-flex items-center gap-3 text-sm ${theme.bodyClass}`}>
                            <input
                              className={`h-4 w-4 ${theme.checkboxClass}`}
                              checked={mode === "login" ? keepSignedIn : sendOnboardingUpdates}
                              onChange={(event) => {
                                if (mode === "login") {
                                  setKeepSignedIn(event.target.checked);
                                  return;
                                }
                                setSendOnboardingUpdates(event.target.checked);
                              }}
                              type="checkbox"
                            />
                            {mode === "login"
                              ? t(authTranslations.teacherAuth.fields.keepSignedIn)
                              : t(authTranslations.teacherAuth.fields.sendOnboardingUpdates)}
                          </label>

                          <MagneticButton
                            className="self-start rounded-full sm:self-auto"
                            innerClassName={authPrimaryButtonClass}
                            disabled={isSubmitting}
                            type="submit"
                          >
                            <span className="absolute inset-0 flex h-full w-full justify-center [transform:skew(-12deg)_translateX(-150%)] group-hover:duration-1000 group-hover:[transform:skew(-12deg)_translateX(150%)]">
                              <span className="h-full w-8 bg-white/30 blur-sm" />
                            </span>
                            <span className="relative">
                              {isSubmitting
                                ? t(authTranslations.common.processing)
                                : t(authTranslations.teacherAuth.modes[mode].submitLabel)}
                            </span>
                          </MagneticButton>
                        </div>

                        <div className="flex flex-col gap-2 pt-2">
                          <div className={`text-sm leading-7 ${theme.bodyClass}`}>
                            <span>{t(authTranslations.teacherAuth.links.lookingForStudent)}</span>{" "}
                            <Link className={authInlineLinkClass} to="/student/auth">
                              {t(authTranslations.teacherAuth.links.studentAuthLink)}
                            </Link>
                          </div>

                          {mode === "login" ? (
                            <div className={`text-sm leading-7 ${theme.bodyClass}`}>
                              <span>{t(authTranslations.teacherAuth.links.forgotPassword)}</span>{" "}
                              <Link className={authInlineLinkClass} to="/teachers/forgot-password">
                                {t(authTranslations.teacherAuth.links.clickHere)}
                              </Link>
                            </div>
                          ) : null}
                        </div>

                        {status?.message ? (
                          <MotionDiv
                            animate={{ opacity: 1, y: 0 }}
                            className={`${statusClassName} px-4 py-4 text-sm leading-7`}
                            initial={{ opacity: 0, y: 10 }}
                          >
                            {status.message}
                          </MotionDiv>
                        ) : null}
                      </form>
                    </MotionDiv>
                  </AnimatePresence>
                </div>
              </div>
            </div>
          </div>
        </MotionSection>

        <div
          className={`scroll-bar pointer-events-auto fixed right-0 top-0 bottom-0 w-1.5 rounded-full transition-opacity ${theme.scrollTrackClass} ${scrollbar.visible ? "opacity-100" : "opacity-0"}`}
          onMouseDown={handleTrackMouseDown}
          ref={scrollTrackRef}
        >
          <div
            className={`scroll-thumb absolute left-0 w-full rounded-full transition-colors ${theme.scrollThumbClass}`}
            onMouseDown={handleThumbMouseDown}
            style={{
              height: `${scrollbar.thumbHeight}px`,
              transform: `translateY(${scrollbar.thumbTop}px)`,
            }}
          />
        </div>
      </div>
    </section>
  );
}

export default TeacherRegistrationPage;
