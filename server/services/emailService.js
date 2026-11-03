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
    <div style="font-family:Arial,sans-serif;line-height:1.6;color:#0f172a;max-width:600px;margin:0 auto;padding:24px;border:1px solid #e2e8f0;border-radius:12px;background:#ffffff">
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

  // Priority 1: Use Resend HTTPS API (Reliable across all cloud providers)
  const resend = getResendClient();
  if (resend) {
    try {
      const from = String(process.env.RESEND_FROM || "AVEN <onboarding@resend.dev>").trim();
      const res = await resend.emails.send({
        from,
        to,
        subject,
        text: textContent,
        html: htmlContent,
      });

      if (res.error) {
        console.error("[resend error]", res.error);
        return {
          sent: false,
          reason: res.error.message || "Failed to send via Resend.",
        };
      }

      console.info(`[resend] Password reset email sent to ${to} (id: ${res.data?.id})`);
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

  const transporter = nodemailer.createTransport(smtpConfig);
  await transporter.sendMail({
    from: getMailFrom(),
    to,
    subject,
    text: textContent,
    html: htmlContent,
  });

  return {
    sent: true,
    reason: "",
  };
}

module.exports = {
  isEmailDeliveryConfigured,
  sendPasswordResetEmail,
};
