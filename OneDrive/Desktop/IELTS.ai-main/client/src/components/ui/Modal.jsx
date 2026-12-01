import React from "react";
import { motion as Motion, AnimatePresence } from "framer-motion";
import { createPortal } from "react-dom";
import { X, AlertCircle } from "lucide-react";
import useBodyScrollLock from "../../hooks/useBodyScrollLock";
import Button from "./Button";

const SIZES = {
  sm: "max-w-sm",
  md: "max-w-lg",
  lg: "max-w-2xl",
  xl: "max-w-4xl",
};

export function Modal({
  children,
  isOpen,
  onClose,
  size = "md",
  showCloseButton = false,
  className = "",
}) {
  useBodyScrollLock(isOpen);

  if (typeof document === "undefined") return null;

  const maxWidthClass = SIZES[size] || SIZES.md;

  return createPortal(
    <AnimatePresence>
      {isOpen ? (
        <Motion.div
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          initial={{ opacity: 0 }}
          transition={{ duration: 0.2, ease: "easeOut" }}
          onClick={() => {
            if (typeof onClose === "function") onClose();
          }}
          className="fixed inset-0 z-[9999] flex items-center justify-center bg-slate-950/40 backdrop-blur-xl p-4"
          role="dialog"
          aria-modal="true"
        >
          <Motion.div
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: 10 }}
            initial={{ opacity: 0, scale: 0.96, y: 15 }}
            transition={{ duration: 0.25, ease: "easeOut" }}
            onClick={(e) => e.stopPropagation()}
            className={`relative w-full ${maxWidthClass} rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl sm:p-7 ${className}`}
          >
            {showCloseButton && (
              <button
                type="button"
                onClick={onClose}
                className="absolute right-4 top-4 rounded-full p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition-colors"
                aria-label="Close"
              >
                <X className="h-5 w-5" />
              </button>
            )}
            {children}
          </Motion.div>
        </Motion.div>
      ) : null}
    </AnimatePresence>,
    document.body
  );
}

export function ModalHeader({
  title,
  description,
  icon: Icon,
  align = "left",
  className = "",
}) {
  const isCentered = align === "center";

  return (
    <div
      className={`space-y-2 ${isCentered ? "text-center" : "text-left"} ${className}`}
    >
      {Icon && (
        <div
          className={`inline-flex h-12 w-12 items-center justify-center rounded-full bg-emerald-50 text-emerald-600 ${
            isCentered ? "mx-auto" : ""
          }`}
        >
          <Icon className="h-6 w-6" />
        </div>
      )}
      {title && (
        <h3 className="text-base sm:text-lg font-semibold text-slate-900">
          {title}
        </h3>
      )}
      {description && (
        <p className="text-xs sm:text-sm leading-6 text-slate-600">
          {description}
        </p>
      )}
    </div>
  );
}

export function ModalActions({
  children,
  onCancel,
  cancelLabel = "Cancel",
  onConfirm,
  confirmLabel = "Confirm",
  confirmVariant = "primary",
  isLoading = false,
  align = "right",
  className = "",
}) {
  const alignClass =
    align === "center"
      ? "justify-center"
      : align === "left"
      ? "justify-start"
      : "justify-end";

  if (children) {
    return (
      <div className={`flex flex-wrap items-center gap-2.5 pt-4 ${alignClass} ${className}`}>
        {children}
      </div>
    );
  }

  return (
    <div className={`flex flex-wrap items-center gap-2.5 pt-4 ${alignClass} ${className}`}>
      {onCancel && (
        <Button
          type="button"
          size="sm"
          variant="secondary"
          onClick={onCancel}
          disabled={isLoading}
        >
          {cancelLabel}
        </Button>
      )}
      {onConfirm && (
        <Button
          type="button"
          size="sm"
          variant={confirmVariant}
          onClick={onConfirm}
          isLoading={isLoading}
          loadingText="Processing..."
        >
          {confirmLabel}
        </Button>
      )}
    </div>
  );
}

export function ConfirmModal({
  isOpen,
  onClose,
  onConfirm,
  title = "Are you sure?",
  message,
  confirmLabel = "Yes, Continue",
  cancelLabel = "Cancel",
  confirmVariant = "primary",
  isLoading = false,
  icon: Icon = AlertCircle,
}) {
  return (
    <Modal isOpen={isOpen} onClose={isLoading ? undefined : onClose} size="sm">
      <div className="space-y-4 text-center">
        {Icon && (
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-50 text-emerald-600">
            <Icon className="h-6 w-6" />
          </div>
        )}
        <div className="space-y-1.5">
          <h3 className="text-base font-semibold text-slate-900">{title}</h3>
          {message && <p className="text-sm leading-6 text-slate-600">{message}</p>}
        </div>
        <ModalActions align="center">
          <Button
            type="button"
            size="sm"
            variant="secondary"
            onClick={onClose}
            disabled={isLoading}
          >
            {cancelLabel}
          </Button>
          <Button
            type="button"
            size="sm"
            variant={confirmVariant}
            onClick={onConfirm}
            isLoading={isLoading}
          >
            {confirmLabel}
          </Button>
        </ModalActions>
      </div>
    </Modal>
  );
}

Modal.Header = ModalHeader;
Modal.Actions = ModalActions;

export default Modal;
