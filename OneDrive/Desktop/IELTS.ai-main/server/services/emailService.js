const nodemailer = require("nodemailer");
const dns = require("dns");
const { Resend } = require("resend");

function getResendClient() {
  const apiKey = String(process.env.RESEND_API_KEY || "").trim();
  if (!apiKey) return null;
  return new Resend(apiKey);
}

function getSmtpConfig() {
  const host = String(process.env.SMTP_HOST || "").trim();
  const port = Number.parseInt(String(process.env.SMTP_PORT || ""), 10);
  const user = String(process.env.SMTP_USER || "").trim();
  const pass = String(process.env.SMTP_PASS || "").trim();

  if (!host || !Number.isFinite(port) || !user || !pass) {
    return null;
  }

  return {
    host,
    port,
    secure: String(process.env.SMTP_SECURE || "").toLowerCase() === "true" || port === 465,
    auth: {
      user,
      pass,
    },
    lookup: (hostname, options, callback) => {
      dns.lookup(hostname, { family: 4 }, callback);
    },
    tls: {
      rejectUnauthorized: false,
    },
  };
}

function getMailFrom() {
  if (process.env.RESEND_API_KEY) {
    return String(process.env.MAIL_FROM || "onboarding@resend.dev").trim();
  }
  return String(process.env.MAIL_FROM || process.env.SMTP_USER || "no-reply@example.com").trim();
}

function isEmailDeliveryConfigured() {
  return Boolean(getResendClient() || getSmtpConfig());
}

async function sendEmailMessage({ to, subject, text, html }) {
  // Priority 1: Use Resend HTTPS API (Reliable across cloud providers and residential ISPs)
  const resend = getResendClient();
  if (resend) {
    try {
      const from = String(process.env.RESEND_FROM || "AVEN <onboarding@resend.dev>").trim();
      const res = await resend.emails.send({
        from,
        to,
        subject,
        text,
        html,
      });

      if (res.error) {
        console.error("[resend error]", res.error);
        return {
          sent: false,
          reason: res.error.message || "Failed to send via Resend.",
        };
      }

      console.info(`[resend] Email sent to ${to} (id: ${res.data?.id})`);
      return {
        sent: true,
        reason: "",
      };
    } catch (err) {
      console.error("[resend exception]", err);
      return {
        sent: false,
        reason: err.message,
      };
    }
  }

  // Priority 2: Fallback to SMTP
  const smtpConfig = getSmtpConfig();
  if (!smtpConfig) {
    return {
      sent: false,
      reason: "No email service configured.",
    };
  }

  try {
    const transporter = nodemailer.createTransport(smtpConfig);
    await transporter.sendMail({
      from: getMailFrom(),
      to,
      subject,
      text,
      html,
    });

    return {
      sent: true,
      reason: "",
    };
  } catch (smtpErr) {
    console.error("[smtp error]", smtpErr.message);
    return {
      sent: false,
      reason: smtpErr.message,
    };
  }
}

async function sendOtpVerificationEmail({ to, code, type = "registration", expiresMinutes = 10 }) {
  const isRegistration = type === "registration";
  const subject = isRegistration
    ? `${code} is your AVEN verification code`
    : `${code} is your AVEN email change verification code`;

  const title = isRegistration
    ? "Verify your email to complete registration"
    : "Confirm your email address change";

  const description = isRegistration
    ? "Use the 6-digit verification code below to verify your account on AVEN IELTS platform:"
    : "Use the 6-digit verification code below to confirm updating your account email on AVEN:";

  const textContent = [
    title,
    "",
    `Your verification code is: ${code}`,
    "",
    `This code will expire in ${expiresMinutes} minutes.`,
    "If you did not request this code, you can safely ignore this email.",
  ].join("\n");

  const htmlContent = `
    <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; line-height: 1.6; color: #0f172a; max-width: 520px; margin: 0 auto; padding: 32px 24px; border: 1px solid #e2e8f0; background: #ffffff;">
      <div style="margin-bottom: 24px; text-align: center;">
        <span style="font-size: 20px; font-weight: 800; letter-spacing: 0.18em; color: #0f172a; text-transform: uppercase;">AVEN</span>
      </div>
      <h2 style="font-size: 16px; font-weight: 700; color: #0f172a; text-transform: uppercase; letter-spacing: 0.08em; text-align: center; margin-bottom: 12px;">${title}</h2>
      <p style="font-size: 14px; color: #475569; text-align: center; margin-bottom: 28px;">${description}</p>
      
      <div style="background: #f8fafc; border: 1px dashed #cbd5e1; padding: 20px; text-align: center; margin-bottom: 28px;">
        <span style="font-size: 32px; font-weight: 800; letter-spacing: 0.28em; color: #059669; font-family: monospace;">${code}</span>
      </div>
      
      <p style="font-size: 12px; color: #64748b; text-align: center; margin-bottom: 8px;">This code expires in <strong>${expiresMinutes} minutes</strong>.</p>
      <p style="font-size: 11px; color: #94a3b8; text-align: center; margin-top: 24px; border-top: 1px solid #f1f5f9; padding-top: 16px;">If you did not request this verification code, please ignore this email.</p>
    </div>
  `;

  return sendEmailMessage({
    to,
    subject,
    text: textContent,
    html: htmlContent,
  });
}

async function sendPasswordResetEmail({ to, resetUrl, role, expiresAt }) {
  const roleLabel = role === "teacher" ? "teacher" : "student";
  const expiresLabel = expiresAt ? new Date(expiresAt).toLocaleString("en-US") : "soon";
  const subject = "Reset your IELTS Platform password";
  const textContent = [
    `Use this link to reset your ${roleLabel} password:`,
    resetUrl,
    "",
    `This link expires at ${expiresLabel}.`,
    "If you did not request this reset, you can ignore this email.",
  ].join("\n");
  const htmlContent = `
    <div style="font-family:Arial,sans-serif;line-height:1.6;color:#0f172a;max-width:600px;margin:0 auto;padding:24px;border:1px solid #e2e8f0;background:#ffffff">
      <h2 style="font-size:20px;font-weight:700;color:#0f172a;margin-bottom:16px">Reset your password</h2>
      <p style="font-size:15px;color:#334155;margin-bottom:24px">Use the button below to reset your ${roleLabel} password on AVEN:</p>
      <div style="margin:24px 0">
        <a href="${resetUrl}" style="background:#10b981;color:#ffffff;padding:12px 24px;border-radius:8px;text-decoration:none;font-weight:600;font-size:14px;display:inline-block">Reset Password</a>
      </div>
      <p style="font-size:13px;color:#64748b;margin-top:24px;word-break:break-all">Or copy and paste this URL into your browser:<br><a href="${resetUrl}" style="color:#10b981">${resetUrl}</a></p>
      <hr style="border:none;border-top:1px solid #f1f5f9;margin:24px 0">
      <p style="font-size:12px;color:#94a3b8">This link expires at ${expiresLabel}. If you did not request this reset, you can safely ignore this email.</p>
    </div>
  `;

  return sendEmailMessage({
    to,
    subject,
    text: textContent,
    html: htmlContent,
  });
}

async function sendPasswordChangedNotificationEmail({ to, role = "student", changedAt = new Date() }) {
  const roleLabel = role === "teacher" ? "teacher" : "student";
  const formattedTime = new Date(changedAt).toUTCString();
  const subject = "Security Alert: Your AVEN password was changed";

  const textContent = [
    `Your AVEN ${roleLabel} account password was successfully changed.`,
    "",
    `Time: ${formattedTime}`,
    `Account: ${to}`,
    "",
    "If you made this change, you can safely disregard this email.",
    "If you did NOT make this change, please contact AVEN support or immediately reset your password to protect your account.",
  ].join("\n");

  const htmlContent = `
    <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; line-height: 1.6; color: #0f172a; max-width: 520px; margin: 0 auto; padding: 32px 24px; border: 1px solid #e2e8f0; background: #ffffff;">
      <div style="margin-bottom: 24px; text-align: center;">
        <span style="font-size: 20px; font-weight: 800; letter-spacing: 0.18em; color: #0f172a; text-transform: uppercase;">AVEN</span>
      </div>
      <div style="background: #ecfdf5; border: 1px solid #a7f3d0; border-radius: 8px; padding: 16px; margin-bottom: 24px; text-align: center;">
        <h2 style="font-size: 16px; font-weight: 700; color: #065f46; margin: 0 0 6px 0;">Password Changed Successfully</h2>
        <p style="font-size: 13px; color: #047857; margin: 0;">Your ${roleLabel} account password has been updated.</p>
      </div>
      <p style="font-size: 14px; color: #334155; margin-bottom: 12px;">Hello,</p>
      <p style="font-size: 14px; color: #334155; margin-bottom: 20px;">
        This email confirms that the password for your AVEN account (<strong>${to}</strong>) was changed on <strong>${formattedTime}</strong>.
      </p>
      <div style="background: #f8fafc; border-left: 4px solid #10b981; padding: 12px 16px; margin-bottom: 24px;">
        <p style="font-size: 13px; color: #475569; margin: 0;">
          If you performed this action, no further steps are needed.
        </p>
      </div>
      <div style="background: #fff1f2; border-left: 4px solid #f43f5e; padding: 12px 16px; margin-bottom: 24px;">
        <p style="font-size: 13px; color: #9f1239; margin: 0; font-weight: 600;">
          Didn't make this change?
        </p>
        <p style="font-size: 12px; color: #be123c; margin: 4px 0 0 0;">
          If you did not change your password, someone else may have accessed your account. Please reset your password immediately or contact our support team.
        </p>
      </div>
      <p style="font-size: 11px; color: #94a3b8; text-align: center; margin-top: 24px; border-top: 1px solid #f1f5f9; padding-top: 16px;">
        AVEN Security Automated Notification • Please do not reply to this email.
      </p>
    </div>
  `;

  return sendEmailMessage({
    to,
    subject,
    text: textContent,
    html: htmlContent,
  });
}

module.exports = {
  isEmailDeliveryConfigured,
  sendOtpVerificationEmail,
  sendPasswordResetEmail,
  sendPasswordChangedNotificationEmail,
};
