import React, { useState } from "react";
import AppInput from "./AppInput";
import ExamPopup from "../student/exam/ExamPopup";
import { requestChangeEmailOtp, verifyChangeEmailOtp } from "../../services/studentService";
import { useLanguage } from "../../context/LanguageContext";

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function ModalHeader({ title, description }) {
  return (
    <div className="space-y-1.5">
      <h3 className="text-xs font-semibold uppercase tracking-[0.22em] text-slate-500">{title}</h3>
      {description ? <p className="text-sm leading-6 text-slate-600">{description}</p> : null}
    </div>
  );
}

export default function ChangeEmailModal({
  isOpen,
  currentEmail,
  onClose,
  onSuccess,
}) {
  const { language = "en" } = useLanguage();
  const [emailInput, setEmailInput] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [isOtpSent, setIsOtpSent] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");

  const labels = {
    en: {
      title: "CHANGE EMAIL ADDRESS",
      desc1: "Enter your new email address and confirm with your current account password to receive a 6-digit verification code.",
      newEmail: "New Email Address",
      emailPlaceholder: "Enter new email address",
      currentPassword: "Current Password",
      passwordPlaceholder: "Enter current password",
      cancel: "Cancel",
      sendCode: "Send Verification Code",
      sending: "Sending Code...",
      verifyTitle: "ENTER VERIFICATION CODE",
      verifyDesc: (email) => `We sent a 6-digit verification code to ${email}. Enter it below to complete updating your email.`,
      codeLabel: "6-Digit Code",
      backToChange: "Change Email",
      verifySave: "Verify & Save",
      verifying: "Verifying...",
      validEmailErr: "Please provide a valid email address.",
      diffEmailErr: "New email must be different from current email.",
      passwordErr: "Please enter your current password to authorize this change.",
      codeLengthErr: "Please enter the complete 6-digit verification code.",
    },
    uz: {
      title: "ELEKTRON POCHTANI O'ZGARTIRISH",
      desc1: "6 xonali tasdiqlash kodini olish uchun yangi email manzilingizni kiriting va joriy parolingiz bilan tasdiqlang.",
      newEmail: "Yangi email manzili",
      emailPlaceholder: "Yangi email manzilini kiriting",
      currentPassword: "Joriy parol",
      passwordPlaceholder: "Joriy parolni kiriting",
      cancel: "Bekor qilish",
      sendCode: "Tasdiqlash kodini yuborish",
      sending: "Yuborilmoqda...",
      verifyTitle: "TASDIQLASH KODINI KIRITING",
      verifyDesc: (email) => `Biz ${email} manziliga 6 xonali tasdiqlash kodini yubordik. Emailni yangilash uchun uni quyida kiriting.`,
      codeLabel: "6 xonali kod",
      backToChange: "Emailni qayta kiritish",
      verifySave: "Tasdiqlash va Saqlash",
      verifying: "Tekshirilmoqda...",
      validEmailErr: "Iltimos, to'g'ri email manzilini kiriting.",
      diffEmailErr: "Yangi email joriy emaildan farq qilishi kerak.",
      passwordErr: "O'zgarishni tasdiqlash uchun joriy parolingizni kiriting.",
      codeLengthErr: "Iltimos, to'liq 6 xonali tasdiqlash kodini kiriting.",
    },
    "uz-latn": {
      title: "ELEKTRON POÇTANİ ÖZGARTİRİŞ",
      desc1: "6 xonali tasdıqlaş kodini oliş uçun yangi email manzilingizni kiriting va joriy parolingiz bilan tasdıqlang.",
      newEmail: "Yangi email manzili",
      emailPlaceholder: "Yangi email manzilini kiriting",
      currentPassword: "Joriy parol",
      passwordPlaceholder: "Joriy parolni kiriting",
      cancel: "Bekor qiliş",
      sendCode: "Tasdıqlaş kodini yuboriş",
      sending: "Yuborilmoqda...",
      verifyTitle: "TASDİQLAŞ KODİNİ KİRİTİNG",
      verifyDesc: (email) => `Biz ${email} manziliga 6 xonali tasdıqlaş kodini yubordik. Emailni yangilaş uçun uni quyida kiriting.`,
      codeLabel: "6 xonali kod",
      backToChange: "Emailni qayta kiritış",
      verifySave: "Tasdıqlaş va Saqlaş",
      verifying: "Tekşirilmoqda...",
      validEmailErr: "İltimos, tög'ri email manzilini kiriting.",
      diffEmailErr: "Yangi email joriy emaildan farq qilişi kerak.",
      passwordErr: "Özgarişni tasdıqlaş uçun joriy parolingizni kiriting.",
      codeLengthErr: "İltimos, töliq 6 xonali tasdıqlaş kodini kiriting.",
    },
    ru: {
      title: "ИЗМЕНЕНИЕ ЭЛЕКТРОННОЙ ПОЧТЫ",
      desc1: "Введите новый адрес электронной почты и подтвердите текущим паролем для получения 6-значного кода подтверждения.",
      newEmail: "Новый адрес электронной почты",
      emailPlaceholder: "Введите новый адрес почты",
      currentPassword: "Текущий пароль",
      passwordPlaceholder: "Введите текущий пароль",
      cancel: "Отмена",
      sendCode: "Отправить код подтверждения",
      sending: "Отправка кода...",
      verifyTitle: "ВВЕДИТЕ КОД ПОДТВЕРЖДЕНИЯ",
      verifyDesc: (email) => `Мы отправили 6-значный код подтверждения на ${email}. Введите его ниже для завершения смены почты.`,
      codeLabel: "6-значный код",
      backToChange: "Изменить email",
      verifySave: "Подтвердить и сохранить",
      verifying: "Проверка...",
      validEmailErr: "Пожалуйста, введите корректный адрес электронной почты.",
      diffEmailErr: "Новый email должен отличаться от текущего.",
      passwordErr: "Пожалуйста, введите текущий пароль для подтверждения смены.",
      codeLengthErr: "Пожалуйста, введите полный 6-значный код подтверждения.",
    },
  };

  const text = labels[language] || labels.en;

  const handleClose = () => {
    setEmailInput("");
    setCurrentPassword("");
    setOtpCode("");
    setIsOtpSent(false);
    setError("");
    setIsLoading(false);
    onClose();
  };

  const handleRequestOtp = async (event) => {
    if (event) event.preventDefault();
    setError("");

    const trimmed = String(emailInput || "").trim().toLowerCase();
    if (!EMAIL_REGEX.test(trimmed)) {
      setError(text.validEmailErr);
      return;
    }

    if (trimmed === String(currentEmail || "").trim().toLowerCase()) {
      setError(text.diffEmailErr);
      return;
    }

    if (!currentPassword) {
      setError(text.passwordErr);
      return;
    }

    setIsLoading(true);
    try {
      await requestChangeEmailOtp({
        nextEmail: trimmed,
        currentPassword,
      });
      setIsOtpSent(true);
    } catch (err) {
      setError(err.message || "Failed to request verification code.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleVerifyOtp = async (event) => {
    if (event) event.preventDefault();
    setError("");

    const trimmed = String(emailInput || "").trim().toLowerCase();
    const cleanCode = String(otpCode || "").trim();

    if (!cleanCode || cleanCode.length !== 6) {
      setError(text.codeLengthErr);
      return;
    }

    setIsLoading(true);
    try {
      const res = await verifyChangeEmailOtp({
        nextEmail: trimmed,
        code: cleanCode,
      });
      handleClose();
      if (typeof onSuccess === "function") {
        onSuccess(trimmed, res?.profile);
      }
    } catch (err) {
      setError(err.message || "Invalid or expired verification code.");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <ExamPopup isOpen={isOpen} maxWidthClass="max-w-lg" onClose={handleClose}>
      {!isOtpSent ? (
        <form className="space-y-4 text-left" onSubmit={handleRequestOtp}>
          <ModalHeader
            title={text.title}
            description={text.desc1}
          />
          <div>
            <label className="block text-[11px] font-bold uppercase tracking-[0.14em] text-slate-700 mb-1.5">
              {text.newEmail}
            </label>
            <AppInput
              autoFocus
              maxLength={160}
              onChange={(event) => setEmailInput(event.target.value)}
              placeholder={text.emailPlaceholder}
              type="email"
              value={emailInput}
              required
            />
          </div>
          <div>
            <label className="block text-[11px] font-bold uppercase tracking-[0.14em] text-slate-700 mb-1.5">
              {text.currentPassword}
            </label>
            <AppInput
              onChange={(event) => setCurrentPassword(event.target.value)}
              placeholder={text.passwordPlaceholder}
              type="password"
              value={currentPassword}
              required
            />
          </div>
          {error ? <p className="text-sm text-rose-600">{error}</p> : null}
          <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-100">
            <button
              type="button"
              onClick={handleClose}
              className="px-5 py-2.5 text-xs font-bold uppercase tracking-[0.14em] text-slate-500 hover:text-slate-800 transition-colors"
            >
              {text.cancel}
            </button>
            <button
              type="submit"
              disabled={isLoading}
              className="emerald-gradient-fill inline-flex items-center justify-center rounded-full px-6 py-2.5 text-xs font-bold uppercase tracking-[0.14em] text-white shadow-sm transition hover:opacity-95 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-60 cursor-pointer"
            >
              <span>{isLoading ? text.sending : text.sendCode}</span>
            </button>
          </div>
        </form>
      ) : (
        <form className="space-y-4 text-left" onSubmit={handleVerifyOtp}>
          <ModalHeader
            title={text.verifyTitle}
            description={text.verifyDesc(emailInput)}
          />
          <div>
            <label className="block text-[11px] font-bold uppercase tracking-[0.14em] text-slate-700 mb-1.5">
              {text.codeLabel}
            </label>
            <input
              autoFocus
              className="w-full text-center text-2xl font-mono tracking-[0.3em] font-bold rounded-none border border-slate-300 bg-white px-4 py-3 text-slate-900 outline-none transition focus:border-emerald-500"
              maxLength={6}
              onChange={(event) => setOtpCode(event.target.value.replace(/\D/g, ""))}
              placeholder="••••••"
              type="text"
              value={otpCode}
              required
            />
          </div>
          {error ? <p className="text-sm text-rose-600">{error}</p> : null}
          <div className="flex items-center justify-between pt-4 border-t border-slate-100">
            <button
              type="button"
              onClick={() => {
                setIsOtpSent(false);
                setError("");
              }}
              className="text-xs font-bold uppercase tracking-[0.14em] text-slate-500 hover:text-slate-800 underline underline-offset-4 cursor-pointer"
            >
              {text.backToChange}
            </button>
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={handleClose}
                className="px-4 py-2 text-xs font-bold uppercase tracking-[0.14em] text-slate-500 hover:text-slate-800"
              >
                {text.cancel}
              </button>
              <button
                type="submit"
                disabled={isLoading}
                className="emerald-gradient-fill inline-flex items-center justify-center rounded-full px-6 py-2.5 text-xs font-bold uppercase tracking-[0.14em] text-white shadow-sm transition hover:opacity-95 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-60 cursor-pointer"
              >
                <span>{isLoading ? text.verifying : text.verifySave}</span>
              </button>
            </div>
          </div>
        </form>
      )}
    </ExamPopup>
  );
}
