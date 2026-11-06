import { useCallback, useEffect, useState } from "react";
import { AlertCircle, Eye, EyeOff, KeyRound, Mail, ShieldCheck, UserCircle, Users } from "lucide-react";
import ExamPopup from "../../components/student/exam/ExamPopup";
import MagneticButton from "../../components/ui/MagneticButton";
import { ProfileSkeleton } from "../../components/ui/Skeleton";
import { getStoredUser, saveAuthSession } from "../../lib/authSession";
import { useLanguage } from "../../context/LanguageContext";
import { studentTranslations } from "../../data/studentTranslations";
import {
  getMyClassMemberships,
  getMyProfile,
  leaveMyClass,
  updateMyPassword,
  updateMyProfile,
  requestChangeEmailOtp,
  verifyChangeEmailOtp,
} from "../../services/studentService";

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const PASSWORD_REGEX = /^(?=.*[A-Za-z])(?=.*\d).{8,}$/;

const defaultProfile = {
  fullName: "Student",
  email: "student@example.com",
  bio: "",
  memberSince: "January 2026",
  createdAt: null,
  subscription: {
    planName: "Student subscription",
    status: "Active subscription",
    benefits: [
      "Skill-based Listening, Reading, and Writing practice",
      "Structured feedback with weak-pattern visibility",
      "Progress tracking, timing behavior, and retry history",
    ],
  },
  security: {
    passwordMasked: "************",
    lastUpdatedLabel: "",
  },
};

function AccountOverviewCard({ fullName, email, memberSince, subscription }) {
  const { t } = useLanguage();
  const overviewDict = studentTranslations.profilePage.accountOverview;

  return (
    <section className="relative grid overflow-hidden rounded-none border border-dashed border-slate-700/90 bg-gradient-to-br from-[#062316] via-[#050505] to-[#061421] lg:grid-cols-2">
      <div className="pointer-events-none absolute inset-0 opacity-35 [background-image:linear-gradient(to_right,rgba(148,163,184,0.2)_1px,transparent_1px),linear-gradient(to_bottom,rgba(148,163,184,0.16)_1px,transparent_1px)] [background-size:28px_28px]" />
      <div className="pointer-events-none absolute -right-16 -top-16 h-40 w-40 rounded-full border border-dashed border-emerald-300/25" />
      <div className="pointer-events-none absolute -bottom-14 left-1/3 h-32 w-32 rounded-full border border-dashed border-cyan-300/20" />

      <article className="relative p-7 lg:border-r lg:border-dashed lg:border-white/10">
        <div className="relative z-10">
          <p className="text-[0.68rem] font-semibold uppercase tracking-[0.18em] text-white/45">
            {t(overviewDict.title)}
          </p>
          <p className="mt-2 text-2xl font-semibold text-white">{fullName}</p>
          <p className="mt-2 text-sm text-white/70">{email}</p>
          <p className="mt-2 text-sm text-white/60">
            {t(overviewDict.memberSince)} {memberSince}
          </p>
        </div>
      </article>

      <article className="relative p-7">
        <div className="relative z-10">
          <p className="text-[0.68rem] font-semibold uppercase tracking-[0.18em] text-white/45">
            {t(overviewDict.subscriptionTitle)}
          </p>
          <p className="mt-2 text-xl font-semibold text-white">
            {(!subscription?.planName || subscription?.planName?.toLowerCase().includes("student subscription"))
              ? t(overviewDict.defaultPlan)
              : subscription?.planName}
          </p>
          <div className="mt-4 inline-flex items-center gap-2 border border-emerald-300/30 bg-emerald-500/10 px-3 py-1.5 text-xs font-semibold uppercase tracking-[0.12em] text-emerald-300">
            {(!subscription?.status || subscription?.status?.toLowerCase().includes("active"))
              ? t(overviewDict.activeStatus)
              : subscription?.status}
          </div>
          <p className="mt-4 text-sm leading-7 text-white/65">
            {t(overviewDict.subscriptionNotice)}
          </p>
        </div>
      </article>
    </section>
  );
}

function ActionButton({ label, onClick, disabled = false }) {
  return (
    <MagneticButton
      className="self-center rounded-full shrink-0"
      innerClassName="emerald-gradient-fill inline-flex min-w-[78px] sm:w-[106px] items-center justify-center rounded-full border border-emerald-300/20 px-3 py-1.5 sm:px-4 sm:py-2 text-[11px] sm:text-xs font-semibold uppercase tracking-[0.12em] text-white shadow-[0_14px_36px_-28px_rgba(16,185,129,0.8)] transition hover:shadow-[0_18px_44px_-28px_rgba(16,185,129,0.9)] disabled:cursor-not-allowed disabled:opacity-60"
      onClick={onClick}
      type="button"
      disabled={disabled}
      maxShiftX={4}
      maxShiftY={3}
      motionDuration={0.08}
      resetDuration={0.12}
    >
      {label}
    </MagneticButton>
  );
}

function SettingsDisplayCard({
  icon,
  title,
  value,
  actionLabel,
  onAction,
  isActionDisabled = false,
}) {
  const IconComponent = icon;

  return (
    <article className="rounded-none border border-slate-200/80 bg-white/90 p-4 sm:p-6">
      <div className="flex items-center justify-between gap-3 sm:gap-4">
        <div className="flex min-w-0 flex-1 items-center gap-3">
          <span className="inline-flex h-9 w-9 sm:h-10 sm:w-10 shrink-0 items-center justify-center border border-slate-200/80 bg-slate-50 text-slate-600">
            <IconComponent className="h-4 w-4" />
          </span>
          <div className="min-w-0 flex-1">
            <p className="text-[10px] sm:text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">{title}</p>
            <p className="mt-0.5 sm:mt-1 break-all text-sm sm:text-base font-semibold text-slate-900 leading-snug">
              {value}
            </p>
          </div>
        </div>
        <ActionButton label={actionLabel} onClick={onAction} disabled={isActionDisabled} />
      </div>
    </article>
  );
}

function ModalHeader({ title, description }) {
  return (
    <div className="space-y-2 text-left">
      <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-500">{title}</p>
      {description ? <p className="text-sm leading-6 text-slate-600">{description}</p> : null}
    </div>
  );
}

function ModalActions({ isSaving, saveLabel, onCancel }) {
  const { t } = useLanguage();
  const actionsDict = studentTranslations.profilePage.actions;

  return (
    <div className="flex flex-wrap justify-end gap-2 pt-2">
      <button
        className="rounded-full border border-slate-300 bg-white px-4 py-2 text-xs font-semibold uppercase tracking-[0.14em] text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
        disabled={isSaving}
        onClick={onCancel}
        type="button"
      >
        {t(actionsDict.cancel)}
      </button>
      <button
        className="emerald-gradient-fill rounded-full border border-emerald-300/20 px-4 py-2 text-xs font-semibold uppercase tracking-[0.14em] text-white disabled:cursor-not-allowed disabled:opacity-60"
        disabled={isSaving}
        type="submit"
      >
        {isSaving ? t(actionsDict.saving) : saveLabel || t(actionsDict.save)}
      </button>
    </div>
  );
}

function StudentProfilePage() {
  const { t } = useLanguage();
  const profileDict = studentTranslations.profilePage;
  const [profile, setProfile] = useState(defaultProfile);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState("");
  const [successMessage, setSuccessMessage] = useState("");
  const [memberships, setMemberships] = useState([]);

  const [activeModal, setActiveModal] = useState("");
  const [modalError, setModalError] = useState("");
  const [savingField, setSavingField] = useState("");

  const [nameInput, setNameInput] = useState(defaultProfile.fullName);
  const [emailInput, setEmailInput] = useState(defaultProfile.email);
  const [emailPasswordInput, setEmailPasswordInput] = useState("");
  const [emailOtpCode, setEmailOtpCode] = useState("");
  const [emailOtpSent, setEmailOtpSent] = useState(false);
  const [devOtpCode, setDevOtpCode] = useState("");
  const [passwordForm, setPasswordForm] = useState({
    currentPassword: "",
    newPassword: "",
    confirmNewPassword: "",
  });
  const [leaveForm, setLeaveForm] = useState({ classId: "", className: "", confirmName: "", reason: "" });
  const [confirmUpdateState, setConfirmUpdateState] = useState(null);
  const [showPasswords, setShowPasswords] = useState({ current: false, next: false, confirm: false });

  const syncStoredUser = useCallback((nextProfile) => {
    const storedUser = getStoredUser();
    if (!storedUser) {
      return;
    }

    saveAuthSession({
      user: {
        ...storedUser,
        fullName: nextProfile?.fullName || storedUser.fullName,
        email: nextProfile?.email || storedUser.email,
      },
    });
  }, []);

  const loadProfile = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage("");

    try {
      const response = await getMyProfile({ swr: true });
      const nextProfile = response?.profile
        ? { ...defaultProfile, ...response.profile }
        : defaultProfile;
      const membershipsResponse = await getMyClassMemberships();
      setProfile(nextProfile);
      setMemberships(Array.isArray(membershipsResponse?.memberships) ? membershipsResponse.memberships : []);
      setNameInput(nextProfile.fullName || "");
      setEmailInput(nextProfile.email || "");
    } catch (error) {
      setErrorMessage(error.message || "Failed to load profile.");
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadProfile();
  }, [loadProfile]);

  const closeModal = useCallback(() => {
    if (savingField) {
      return;
    }

    setActiveModal("");
    setModalError("");
    setPasswordForm({
      currentPassword: "",
      newPassword: "",
      confirmNewPassword: "",
    });
  }, [savingField]);

  const openModal = useCallback((fieldKey) => {
    setErrorMessage("");
    setSuccessMessage("");
    setModalError("");
    setActiveModal(fieldKey);

    if (fieldKey === "fullName") {
      setNameInput(profile.fullName || "");
      return;
    }

    if (fieldKey === "email") {
      setEmailInput(profile.email || "");
      return;
    }

    if (fieldKey === "password") {
      setPasswordForm({
        currentPassword: "",
        newPassword: "",
        confirmNewPassword: "",
      });
      return;
    }

    if (fieldKey === "leaveClass") {
      const activeMembership = memberships[0];
      setLeaveForm({
        classId: String(activeMembership?.classId || ""),
        className: String(activeMembership?.className || ""),
        confirmName: "",
        reason: "",
      });
    }
  }, [memberships, profile.email, profile.fullName]);

  const saveField = useCallback(async (fieldKey) => {
    setModalError("");
    setSuccessMessage("");
    setErrorMessage("");

    const payload = {};
    if (fieldKey === "fullName") {
      const trimmedName = String(nameInput || "").trim();
      if (trimmedName.length < 2) {
        setModalError("Name must be at least 2 characters.");
        return;
      }
      payload.fullName = trimmedName;
    } else if (fieldKey === "email") {
      return;
    } else {
      return;
    }

    setSavingField(fieldKey);
    try {
      const response = await updateMyProfile(payload);
      const nextProfile = response?.profile
        ? { ...defaultProfile, ...response.profile }
        : profile;
      setProfile(nextProfile);
      setActiveModal("");
      setSuccessMessage("Profile updated successfully.");
      syncStoredUser(nextProfile);
    } catch (error) {
      setModalError(error.message || "Profile update failed.");
    } finally {
      setSavingField("");
    }
  }, [emailInput, nameInput, profile, syncStoredUser]);

  const savePassword = useCallback(async () => {
    setModalError("");
    setSuccessMessage("");
    setErrorMessage("");

    const currentPassword = String(passwordForm.currentPassword || "");
    const newPassword = String(passwordForm.newPassword || "");
    const confirmNewPassword = String(passwordForm.confirmNewPassword || "");

    if (!currentPassword || !newPassword || !confirmNewPassword) {
      setModalError("Fill in current password, new password, and confirmation.");
      return;
    }
    if (!PASSWORD_REGEX.test(newPassword)) {
      setModalError("Password must be at least 8 characters with at least one letter and one number.");
      return;
    }
    if (newPassword !== confirmNewPassword) {
      setModalError("New password confirmation does not match.");
      return;
    }

    setSavingField("password");
    try {
      await updateMyPassword({
        currentPassword,
        newPassword,
        confirmNewPassword,
      });
      setPasswordForm({
        currentPassword: "",
        newPassword: "",
        confirmNewPassword: "",
      });
      setActiveModal("");
      setSuccessMessage("Password updated successfully.");
      await loadProfile();
    } catch (error) {
      setModalError(error.message || "Password update failed.");
    } finally {
      setSavingField("");
    }
  }, [loadProfile, passwordForm.confirmNewPassword, passwordForm.currentPassword, passwordForm.newPassword]);


  const handleRequestEmailOtp = useCallback(async (event) => {
    if (event) event.preventDefault();
    setModalError("");
    const trimmedEmail = String(emailInput || "").trim().toLowerCase();
    if (!EMAIL_REGEX.test(trimmedEmail)) {
      setModalError("Please provide a valid email address.");
      return;
    }
    if (trimmedEmail === String(profile.email || "").trim().toLowerCase()) {
      setModalError("New email must be different from current email.");
      return;
    }
    if (!emailPasswordInput) {
      setModalError("Please enter your current password to authorize this change.");
      return;
    }

    setSavingField("email");
    try {
      const res = await requestChangeEmailOtp({
        nextEmail: trimmedEmail,
        currentPassword: emailPasswordInput,
      });
      setEmailOtpSent(true);
      if (res.devOtpCode) {
        setDevOtpCode(res.devOtpCode);
      }
      setSuccessMessage("Verification code sent to your new email address.");
    } catch (err) {
      setModalError(err.message || "Failed to request email change code.");
    } finally {
      setSavingField("");
    }
  }, [emailInput, emailPasswordInput, profile.email]);

  const handleVerifyEmailOtp = useCallback(async (event) => {
    if (event) event.preventDefault();
    setModalError("");
    const trimmedEmail = String(emailInput || "").trim().toLowerCase();
    const code = String(emailOtpCode || "").trim();

    if (!code || code.length !== 6) {
      setModalError("Please enter the complete 6-digit verification code.");
      return;
    }

    setSavingField("email");
    try {
      const res = await verifyChangeEmailOtp({
        nextEmail: trimmedEmail,
        code,
      });
      const nextProfile = res?.profile ? { ...defaultProfile, ...res.profile } : profile;
      setProfile(nextProfile);
      syncStoredUser(nextProfile);
      closeModal();
      setSuccessMessage("Email address successfully updated and verified.");
    } catch (err) {
      setModalError(err.message || "Invalid or expired verification code.");
    } finally {
      setSavingField("");
    }
  }, [closeModal, emailInput, emailOtpCode, profile, syncStoredUser]);

  const handleRequestSaveField = useCallback((fieldKey) => {
    setModalError("");
    if (fieldKey === "fullName") {
      const trimmedName = String(nameInput || "").trim();
      if (trimmedName.length < 2) {
        setModalError("Name must be at least 2 characters.");
        return;
      }
      if (trimmedName === String(profile.fullName || "").trim()) {
        closeModal();
        return;
      }
      setConfirmUpdateState({
        type: "fullName",
        title: t(profileDict.confirmModals.updateName.title),
        message: `${t(profileDict.confirmModals.updateName.message)} ("${trimmedName}")`,
      });
      return;
    }

    if (fieldKey === "email") {
      handleRequestEmailOtp();
      return;
    }
  }, [closeModal, emailInput, nameInput, profile.email, profile.fullName, profileDict, t]);

  const handleRequestSavePassword = useCallback(() => {
    setModalError("");
    const currentPassword = String(passwordForm.currentPassword || "");
    const newPassword = String(passwordForm.newPassword || "");
    const confirmNewPassword = String(passwordForm.confirmNewPassword || "");

    if (!currentPassword || !newPassword || !confirmNewPassword) {
      setModalError("Fill in current password, new password, and confirmation.");
      return;
    }
    if (!PASSWORD_REGEX.test(newPassword)) {
      setModalError("Password must be at least 8 characters with at least one letter and one number.");
      return;
    }
    if (newPassword !== confirmNewPassword) {
      setModalError("New password confirmation does not match.");
      return;
    }

    setConfirmUpdateState({
      type: "password",
      title: t(profileDict.confirmModals.updatePassword.title),
      message: t(profileDict.confirmModals.updatePassword.message),
    });
  }, [passwordForm.confirmNewPassword, passwordForm.currentPassword, passwordForm.newPassword, profileDict, t]);

  const executeConfirmedUpdate = useCallback(async () => {
    if (!confirmUpdateState) return;
    const { type } = confirmUpdateState;
    setConfirmUpdateState(null);

    if (type === "fullName" || type === "email") {
      await saveField(type);
    } else if (type === "password") {
      await savePassword();
    }
  }, [confirmUpdateState, saveField, savePassword]);

  const submitLeaveClass = useCallback(async () => {
    const classId = String(leaveForm.classId || "").trim();
    const className = String(leaveForm.className || "").trim();
    const confirmName = String(leaveForm.confirmName || "").trim();
    const reason = String(leaveForm.reason || "").trim();
    if (!classId || !className) {
      setModalError("Class is not available.");
      return;
    }
    if (!confirmName || confirmName.toLowerCase() !== className.toLowerCase()) {
      setModalError("Please retype the class name exactly.");
      return;
    }
    if (reason.length < 3) {
      setModalError("Please provide a reason.");
      return;
    }

    setSavingField("leaveClass");
    setModalError("");
    try {
      await leaveMyClass(classId, { className: confirmName, reason });
      setSuccessMessage("You left the class.");
      setActiveModal("");
      const membershipsResponse = await getMyClassMemberships();
      setMemberships(Array.isArray(membershipsResponse?.memberships) ? membershipsResponse.memberships : []);
    } catch (error) {
      setModalError(error?.message || "Failed to leave class.");
    } finally {
      setSavingField("");
    }
  }, [leaveForm.classId, leaveForm.className, leaveForm.confirmName, leaveForm.reason]);

  if (isLoading) {
    return <ProfileSkeleton />;
  }

  return (
    <div className="space-y-8 pb-16 pt-4">
      <header className="space-y-3">
        <p className="text-xs font-semibold uppercase tracking-[0.26em] text-slate-600">
          {t(profileDict.sections.accountSettings)}
        </p>
      </header>

      <AccountOverviewCard
        email={profile.email}
        fullName={profile.fullName}
        memberSince={profile.memberSince}
        subscription={profile.subscription}
      />

      <section className="space-y-4">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-500">
          {t(profileDict.sections.personalInfo)}
        </p>
        {memberships.length > 0 ? (
          <article className="rounded-none border border-slate-200/80 bg-white/90 p-4 sm:p-6">
            <div className="flex items-center justify-between gap-3 sm:gap-4">
              <div className="flex min-w-0 flex-1 items-start gap-3">
                <span className="inline-flex h-9 w-9 sm:h-10 sm:w-10 shrink-0 items-center justify-center border border-slate-200/80 bg-slate-50 text-slate-600">
                  <Users className="h-4 w-4" />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="text-[10px] sm:text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
                    {t(profileDict.fields.classMembership.title)}
                  </p>
                  <div className="mt-1 space-y-1">
                    {memberships.map((membership) => (
                      <p className="break-words text-sm sm:text-base font-semibold text-slate-900" key={membership.membershipId || membership.classId}>
                        {membership.className}
                      </p>
                    ))}
                  </div>
                </div>
              </div>
              <button
                className="inline-flex min-w-[78px] sm:w-[106px] shrink-0 items-center justify-center rounded-full border border-rose-200 bg-white px-3 py-1.5 sm:px-4 sm:py-2 text-[11px] sm:text-xs font-semibold uppercase tracking-[0.12em] text-rose-600 transition hover:bg-rose-50"
                onClick={() => {
                  const membership = memberships[0] || {};
                  setLeaveForm({
                    classId: String(membership.classId || ""),
                    className: String(membership.className || ""),
                    confirmName: "",
                    reason: "",
                  });
                  openModal("leaveClass");
                }}
                type="button"
              >
                {t(profileDict.fields.classMembership.leaveClassBtn)}
              </button>
            </div>
            {memberships.length > 1 ? (
              <p className="mt-3 text-xs text-slate-500">
                Leaving will apply to the first listed class.
              </p>
            ) : null}
          </article>
        ) : null}
        <div className="grid gap-4">
          <SettingsDisplayCard
            actionLabel={t(profileDict.actions.change)}
            icon={UserCircle}
            title={t(profileDict.fields.name.label)}
            value={profile.fullName || t(studentTranslations.header.studentRole)}
            onAction={() => openModal("fullName")}
            isActionDisabled={Boolean(savingField)}
          />

          <SettingsDisplayCard
            actionLabel={t(profileDict.actions.change)}
            icon={Mail}
            title={t(profileDict.fields.email.label)}
            value={profile.email || "student@example.com"}
            onAction={() => openModal("email")}
            isActionDisabled={Boolean(savingField)}
          />

        </div>
      </section>

      <section className="space-y-4">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-500">
          {t(profileDict.sections.security)}
        </p>
        <div className="grid gap-4">
          <SettingsDisplayCard
            actionLabel={t(profileDict.actions.change)}
            icon={KeyRound}
            title={t(profileDict.fields.password.label)}
            value={profile.security?.passwordMasked || "************"}
            onAction={() => openModal("password")}
            isActionDisabled={Boolean(savingField)}
          />

          <article className="rounded-none border border-slate-200/80 bg-white/90 p-6">
            <div className="flex items-start gap-3">
              <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center border border-slate-200/80 bg-slate-50 text-slate-600">
                <ShieldCheck className="h-4 w-4" />
              </span>
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
                  {t(profileDict.accountOverview.subscriptionTitle)}
                </p>
                <p className="mt-2 text-base font-semibold text-slate-900">
                  Billing controls are not enabled in this version.
                </p>
                <p className="mt-1 text-sm text-slate-500">
                  Your account and learning progress are active. Subscription management UI will be added later.
                </p>
              </div>
            </div>
          </article>
        </div>
      </section>

      {errorMessage ? <p className="text-sm text-rose-600">{errorMessage}</p> : null}
      {successMessage ? <p className="text-sm text-emerald-700">{successMessage}</p> : null}

      <ExamPopup isOpen={activeModal === "fullName"} maxWidthClass="max-w-lg" onClose={closeModal}>
        <form
          className="space-y-4 text-left"
          onSubmit={(event) => {
            event.preventDefault();
            handleRequestSaveField("fullName");
          }}
        >
          <ModalHeader
            title={t(profileDict.fields.name.changeModalTitle)}
            description={t(profileDict.fields.name.changeModalDesc)}
          />
          <input
            autoFocus
            className="w-full rounded-none border border-slate-200 bg-white px-4 py-3 text-sm text-slate-900 outline-none transition focus:border-emerald-300"
            maxLength={80}
            onChange={(event) => setNameInput(event.target.value)}
            placeholder={t(profileDict.fields.name.placeholder)}
            value={nameInput}
          />
          {modalError ? <p className="text-sm text-rose-600">{modalError}</p> : null}
          <ModalActions
            isSaving={savingField === "fullName"}
            onCancel={closeModal}
          />
        </form>
      </ExamPopup>

      <ExamPopup isOpen={activeModal === "email"} maxWidthClass="max-w-lg" onClose={closeModal}>
        {!emailOtpSent ? (
          <form className="space-y-4 text-left" onSubmit={handleRequestEmailOtp}>
            <ModalHeader
              title={t(profileDict.fields.email.changeModalTitle)}
              description="Enter your new email address and confirm with your current account password to receive a 6-digit verification code."
            />
            <div>
              <label className="block text-[11px] font-bold uppercase tracking-[0.14em] text-slate-700 mb-1.5">
                New Email Address
              </label>
              <input
                autoFocus
                className="w-full rounded-none border border-slate-200 bg-white px-4 py-3 text-sm text-slate-900 outline-none transition focus:border-emerald-400"
                maxLength={160}
                onChange={(event) => setEmailInput(event.target.value)}
                placeholder={t(profileDict.fields.email.placeholder)}
                type="email"
                value={emailInput}
                required
              />
            </div>
            <div>
              <label className="block text-[11px] font-bold uppercase tracking-[0.14em] text-slate-700 mb-1.5">
                Current Password
              </label>
              <input
                className="w-full rounded-none border border-slate-200 bg-white px-4 py-3 text-sm text-slate-900 outline-none transition focus:border-emerald-400"
                onChange={(event) => setEmailPasswordInput(event.target.value)}
                placeholder="Enter current password"
                type="password"
                value={emailPasswordInput}
                required
              />
            </div>
            {modalError ? <p className="text-sm text-rose-600">{modalError}</p> : null}
            <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-100">
              <button
                type="button"
                onClick={closeModal}
                className="px-5 py-2.5 text-xs font-bold uppercase tracking-[0.14em] text-slate-500 hover:text-slate-800 transition-colors"
              >
                Cancel
              </button>
              <MagneticButton
                type="submit"
                className="rounded-full"
                innerClassName="emerald-gradient-fill inline-flex items-center justify-center rounded-full px-6 py-2.5 text-xs font-bold uppercase tracking-[0.14em] text-white shadow-sm"
              >
                <span>{savingField === "email" ? "Sending Code..." : "Send Verification Code"}</span>
              </MagneticButton>
            </div>
          </form>
        ) : (
          <form className="space-y-4 text-left" onSubmit={handleVerifyEmailOtp}>
            <ModalHeader
              title="Enter Verification Code"
              description={`We sent a 6-digit verification code to ${emailInput}. Enter it below to complete updating your email.`}
            />
            <div>
              <label className="block text-[11px] font-bold uppercase tracking-[0.14em] text-slate-700 mb-1.5">
                6-Digit Code
              </label>
              <input
                autoFocus
                className="w-full text-center text-2xl font-mono tracking-[0.3em] font-bold rounded-none border border-slate-300 bg-white px-4 py-3 text-slate-900 outline-none transition focus:border-emerald-500"
                maxLength={6}
                onChange={(event) => setEmailOtpCode(event.target.value.replace(/\D/g, ""))}
                placeholder="••••••"
                type="text"
                value={emailOtpCode}
                required
              />
            </div>
            {modalError ? <p className="text-sm text-rose-600">{modalError}</p> : null}
            <div className="flex items-center justify-between pt-4 border-t border-slate-100">
              <button
                type="button"
                onClick={() => {
                  setEmailOtpSent(false);
                  setModalError("");
                }}
                className="text-xs font-bold uppercase tracking-[0.14em] text-slate-500 hover:text-slate-800 underline underline-offset-4 cursor-pointer"
              >
                Change Email
              </button>
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={closeModal}
                  className="px-4 py-2 text-xs font-bold uppercase tracking-[0.14em] text-slate-500 hover:text-slate-800"
                >
                  Cancel
                </button>
                <MagneticButton
                  type="submit"
                  className="rounded-full"
                  innerClassName="emerald-gradient-fill inline-flex items-center justify-center rounded-full px-6 py-2.5 text-xs font-bold uppercase tracking-[0.14em] text-white shadow-sm"
                >
                  <span>{savingField === "email" ? "Verifying..." : "Verify & Save"}</span>
                </MagneticButton>
              </div>
            </div>
          </form>
        )}
      </ExamPopup>

      <ExamPopup isOpen={activeModal === "password"} maxWidthClass="max-w-2xl" onClose={closeModal}>
        <form
          className="space-y-4 text-left"
          onSubmit={(event) => {
            event.preventDefault();
            handleRequestSavePassword();
          }}
        >
          <ModalHeader
            title={t(profileDict.fields.password.changeModalTitle)}
            description={t(profileDict.fields.password.changeModalDesc)}
          />
          <div className="relative">
            <input
              autoFocus
              className="w-full rounded-none border border-slate-200 bg-white px-4 py-3 pr-11 text-sm text-slate-900 outline-none transition focus:border-emerald-300"
              onChange={(event) =>
                setPasswordForm((previous) => ({ ...previous, currentPassword: event.target.value }))
              }
              placeholder={t(profileDict.fields.password.currentPlaceholder)}
              type={showPasswords.current ? "text" : "password"}
              value={passwordForm.currentPassword}
            />
            <button
              type="button"
              onClick={() => setShowPasswords((prev) => ({ ...prev, current: !prev.current }))}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 transition-colors p-1"
              aria-label={showPasswords.current ? "Hide current password" : "Show current password"}
            >
              {showPasswords.current ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>

          <div className="relative">
            <input
              className="w-full rounded-none border border-slate-200 bg-white px-4 py-3 pr-11 text-sm text-slate-900 outline-none transition focus:border-emerald-300"
              onChange={(event) =>
                setPasswordForm((previous) => ({ ...previous, newPassword: event.target.value }))
              }
              placeholder={t(profileDict.fields.password.newPlaceholder)}
              type={showPasswords.next ? "text" : "password"}
              value={passwordForm.newPassword}
            />
            <button
              type="button"
              onClick={() => setShowPasswords((prev) => ({ ...prev, next: !prev.next }))}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 transition-colors p-1"
              aria-label={showPasswords.next ? "Hide new password" : "Show new password"}
            >
              {showPasswords.next ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>

          <div className="relative">
            <input
              className="w-full rounded-none border border-slate-200 bg-white px-4 py-3 pr-11 text-sm text-slate-900 outline-none transition focus:border-emerald-300"
              onChange={(event) =>
                setPasswordForm((previous) => ({ ...previous, confirmNewPassword: event.target.value }))
              }
              placeholder={t(profileDict.fields.password.confirmPlaceholder)}
              type={showPasswords.confirm ? "text" : "password"}
              value={passwordForm.confirmNewPassword}
            />
            <button
              type="button"
              onClick={() => setShowPasswords((prev) => ({ ...prev, confirm: !prev.confirm }))}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 transition-colors p-1"
              aria-label={showPasswords.confirm ? "Hide confirmation password" : "Show confirmation password"}
            >
              {showPasswords.confirm ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
          {modalError ? <p className="text-sm text-rose-600">{modalError}</p> : null}
          <ModalActions
            isSaving={savingField === "password"}
            onCancel={closeModal}
          />
        </form>
      </ExamPopup>

      <ExamPopup isOpen={activeModal === "leaveClass"} maxWidthClass="max-w-2xl" onClose={closeModal}>
        <form
          className="space-y-4 text-left"
          onSubmit={(event) => {
            event.preventDefault();
            void submitLeaveClass();
          }}
        >
          <ModalHeader
            title={t(profileDict.fields.classMembership.leaveModalTitle)}
            description={`Retype "${leaveForm.className}" and tell why you are leaving.`}
          />
          <input
            autoFocus
            className="w-full rounded-none border border-slate-200 bg-white px-4 py-3 text-sm text-slate-900 outline-none transition focus:border-emerald-300"
            onChange={(event) => setLeaveForm((previous) => ({ ...previous, confirmName: event.target.value }))}
            placeholder={t(profileDict.fields.classMembership.retypePlaceholder)}
            value={leaveForm.confirmName}
          />
          <textarea
            className="h-32 w-full resize-none rounded-none border border-slate-200 bg-white px-4 py-3 text-sm leading-6 text-slate-900 outline-none transition focus:border-emerald-300"
            onChange={(event) => setLeaveForm((previous) => ({ ...previous, reason: event.target.value }))}
            placeholder={t(profileDict.fields.classMembership.reasonPlaceholder)}
            value={leaveForm.reason}
          />
          {modalError ? <p className="text-sm text-rose-600">{modalError}</p> : null}
          <div className="flex flex-wrap justify-end gap-2 pt-2">
            <button
              className="rounded-full border border-slate-300 bg-white px-4 py-2 text-xs font-semibold uppercase tracking-[0.14em] text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
              disabled={savingField === "leaveClass"}
              onClick={closeModal}
              type="button"
            >
              {t(profileDict.actions.cancel)}
            </button>
            <button
              className="rounded-full border border-rose-300 bg-rose-50 px-4 py-2 text-xs font-semibold uppercase tracking-[0.14em] text-rose-700 disabled:cursor-not-allowed disabled:opacity-60"
              disabled={savingField === "leaveClass"}
              type="submit"
            >
              {savingField === "leaveClass" ? t(profileDict.actions.leaving) : t(profileDict.actions.leaveClass)}
            </button>
          </div>
        </form>
      </ExamPopup>

      {/* Confirmation Modal */}
      <ExamPopup
        isOpen={Boolean(confirmUpdateState)}
        maxWidthClass="max-w-md"
        onClose={() => {
          if (!savingField) setConfirmUpdateState(null);
        }}
      >
        <div className="space-y-4 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-50 text-emerald-600">
            <AlertCircle className="h-6 w-6" />
          </div>
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              {confirmUpdateState?.title || "Confirm Update"}
            </h3>
            <p className="mt-2 text-sm text-slate-600">
              {confirmUpdateState?.message || "Are you sure that you want to update?"}
            </p>
          </div>
          <div className="flex flex-wrap justify-center gap-3 pt-2">
            <button
              type="button"
              disabled={Boolean(savingField)}
              onClick={() => setConfirmUpdateState(null)}
              className="rounded-full border border-slate-300 bg-white px-5 py-2 text-xs font-semibold uppercase tracking-[0.14em] text-slate-700 transition hover:bg-slate-50 disabled:opacity-60"
            >
              {t(profileDict.actions.cancel)}
            </button>
            <button
              type="button"
              disabled={Boolean(savingField)}
              onClick={executeConfirmedUpdate}
              className="emerald-gradient-fill rounded-full border border-emerald-300/20 px-5 py-2 text-xs font-semibold uppercase tracking-[0.14em] text-white transition hover:brightness-105 disabled:opacity-60 shadow-sm"
            >
              {savingField ? t(profileDict.actions.updating) : t(profileDict.actions.yesUpdate)}
            </button>
          </div>
        </div>
      </ExamPopup>
    </div>
  );
}

export default StudentProfilePage;
