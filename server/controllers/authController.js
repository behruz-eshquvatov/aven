const { validateEmailAddress } = require("../utils/emailValidator");
const bcrypt = require("bcrypt");
const crypto = require("crypto");
const mongoose = require("mongoose");
const User = require("../models/userModel");
const { Organization } = require("../models/organizationModel");
const StudentProfile = require("../models/studentProfileModel");
const StudentAnalytics = require("../models/studentAnalyticsModel");
const EmailOtp = require("../models/emailOtpModel");
const { studentAnalyticsSeed } = require("../data/studentSeedData");
const {
  isEmailDeliveryConfigured,
  sendPasswordResetEmail,
  sendOtpVerificationEmail,
  sendPasswordChangedNotificationEmail,
} = require("../services/emailService");
const {
  signAccessToken,
  signRefreshToken,
  verifyRefreshToken,
  getRefreshCookieOptions,
} = require("../utils/authTokens");

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const PASSWORD_REGEX = /^(?=.*[A-Za-z])(?=.*\d).{8,}$/;
const PASSWORD_RESET_TOKEN_BYTES = 32;
const PASSWORD_RESET_TTL_MINUTES = Number.parseInt(process.env.PASSWORD_RESET_TTL_MINUTES || "30", 10);


function generateSixDigitOtp() {
  return String(Math.floor(100000 + Math.random() * 900000));
}

function hashOtpCode(code) {
  return crypto.createHash("sha256").update(String(code).trim()).digest("hex");
}

function sanitizeUser(userDoc) {
  return {
    id: String(userDoc._id),
    fullName: userDoc.fullName,
    email: userDoc.email,
    role: userDoc.role,
    organization: userDoc.organization || "",
    organizationId: userDoc.organizationId ? String(userDoc.organizationId) : "",
    organizationName: userDoc.organizationName || "",
    createdAt: userDoc.createdAt,
  };
}

function setRefreshCookie(res, refreshToken, rememberMe) {
  res.cookie("refreshToken", refreshToken, getRefreshCookieOptions({ rememberMe }));
}

function clearRefreshCookie(res) {
  res.clearCookie("refreshToken", {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    path: "/api/v1/auth",
  });
}

function buildDefaultStudentProfile(userDoc) {
  return {
    studentId: String(userDoc.email).toLowerCase().trim(),
    fullName: userDoc.fullName,
    email: String(userDoc.email).toLowerCase().trim(),
    bio: "",
    memberSince: new Date().toLocaleString("en-US", { month: "long", year: "numeric" }),
    subscription: {
      planName: "Student subscription",
      monthlyPrice: 19,
      teacherMonthlyPrice: 39,
      status: "Active subscription",
      benefits: [
        "Skill-based Listening, Reading, and Writing practice",
        "Structured feedback with weak-pattern visibility",
        "Progress tracking, timing behavior, and retry history",
      ],
    },
    paymentMethod: {
      cardMasked: "**** **** **** 4821",
      label: "Primary payment method",
    },
    security: {
      passwordMasked: "************",
      lastUpdatedLabel: "",
    },
    billingHistory: [],
  };
}

function cloneSeed(value) {
  return JSON.parse(JSON.stringify(value));
}

function hashResetToken(token) {
  return crypto.createHash("sha256").update(String(token)).digest("hex");
}

function buildResetPath(role) {
  return role === "teacher" ? "/teachers/reset-password" : "/student/reset-password";
}

function buildResetUrl({ role, token, origin = "" }) {
  const clientOrigin = String(origin || process.env.CLIENT_ORIGIN || "http://localhost:5173").replace(/\/+$/, "");
  const search = new URLSearchParams({ token }).toString();
  return `${clientOrigin}${buildResetPath(role)}?${search}`;
}

function clearPasswordResetFields(userDoc) {
  userDoc.resetPasswordTokenHash = "";
  userDoc.resetPasswordExpiresAt = null;
}

async function issueSession(res, userDoc, options = {}) {
  const rememberMe = options.rememberMe !== false;
  const accessToken = signAccessToken(userDoc);
  const refreshToken = signRefreshToken(userDoc, { rememberMe });
  const refreshTokenHash = await bcrypt.hash(refreshToken, 10);

  // Compare-and-set update: if userDoc already had a refreshTokenHash, ensure it has not been concurrently cleared or rotated
  const updateFilter = { _id: userDoc._id };
  if (userDoc.refreshTokenHash) {
    updateFilter.refreshTokenHash = userDoc.refreshTokenHash;
  }

  const result = await User.updateOne(
    updateFilter,
    { $set: { refreshTokenHash } },
  );

  if (userDoc.refreshTokenHash && result.matchedCount === 0) {
    throw new Error("Session concurrently modified or revoked.");
  }

  setRefreshCookie(res, refreshToken, rememberMe);

  return {
    accessToken,
    rememberMe,
    user: sanitizeUser(userDoc),
  };
}

function validateRegisterInput(body) {
  const errors = [];

  if (!body.fullName || body.fullName.trim().length < 2) {
    errors.push("Full name must be at least 2 characters.");
  }

  if (!EMAIL_REGEX.test(body.email || "")) {
    errors.push("Please provide a valid email address.");
  }

  if (!["student", "teacher"].includes(body.role)) {
    errors.push("Role must be either student or teacher.");
  }

  if (!PASSWORD_REGEX.test(body.password || "")) {
    errors.push("Password must be at least 8 characters and include at least one letter and one number.");
  }

  if (body.password !== body.confirmPassword) {
    errors.push("Password confirmation does not match.");
  }

  if (body.role === "teacher") {
    const organizationId = String(body.organizationId || "").trim();
    if (!organizationId) {
      errors.push("Organization is required for teacher accounts.");
    } else if (!mongoose.Types.ObjectId.isValid(organizationId)) {
      errors.push("Organization id is invalid.");
    }
  }

  return errors;
}

async function register(req, res) {
  const body = req.body || {};
  const rememberMe = body.rememberMe !== false;
  const errors = validateRegisterInput(body);

  if (errors.length) {
    return res.status(400).json({
      message: "Validation failed.",
      errors,
    });
  }

  const email = String(body.email).toLowerCase().trim();
  const emailValidation = await validateEmailAddress(email);
  if (!emailValidation.isValid) {
    return res.status(400).json({
      message: emailValidation.error,
      errors: [emailValidation.error],
      suggestion: emailValidation.suggestion || null,
    });
  }

  const existingUser = await User.findOne({ email }).lean();
  if (existingUser) {
    return res.status(409).json({
      message: "This email is already registered.",
    });
  }

  let organizationDoc = null;
  if (body.role === "teacher") {
    const organizationId = String(body.organizationId || "").trim();
    organizationDoc = await Organization.findOne({
      _id: organizationId,
      status: "active",
    }).lean();

    if (!organizationDoc) {
      return res.status(400).json({
        message: "Please select a valid organization from the list.",
        errors: ["Please select a valid organization from the list."],
      });
    }
  }

  const user = await User.create({
    fullName: body.fullName.trim(),
    email,
    password: body.password,
    role: body.role,
    organization: body.role === "teacher" ? String(organizationDoc?.name || "") : "",
    organizationId: body.role === "teacher" ? organizationDoc?._id : null,
    organizationName: body.role === "teacher" ? String(organizationDoc?.name || "") : "",
  });

  if (user.role === "student") {
    const starterProfile = buildDefaultStudentProfile(user);
    const starterAnalytics = {
      studentId: starterProfile.studentId,
      ranges: cloneSeed(studentAnalyticsSeed.ranges),
      heatmap: {
        months: [],
        activityData: [],
      },
      studyActivity: {
        entries: [],
      },
    };

    await StudentProfile.updateOne(
      { studentId: starterProfile.studentId },
      { $setOnInsert: starterProfile },
      { upsert: true },
    );

    await StudentAnalytics.updateOne(
      { studentId: starterProfile.studentId },
      { $setOnInsert: starterAnalytics },
      { upsert: true },
    );
  }

  const session = await issueSession(res, user, { rememberMe });
  return res.status(201).json({
    message: "Account created successfully.",
    ...session,
  });
}

async function login(req, res) {
  const body = req.body || {};
  const rememberMe = body.rememberMe === true;
  const email = String(body.email || "").toLowerCase().trim();
  const password = String(body.password || "");
  const role = body.role;

  if (!EMAIL_REGEX.test(email) || !password) {
    return res.status(400).json({
      message: "Email and password are required.",
    });
  }

  if (!["student", "teacher"].includes(role)) {
    return res.status(400).json({
      message: "Role must be either student or teacher.",
    });
  }

  const user = await User.findOne({ email }).select("+password +refreshTokenHash");
  if (!user || !user.isActive) {
    return res.status(401).json({
      message: "Ushbu email ro'yxatdan o'tmagan. Iltimos, avval ro'yxatdan o'ting / This email is not registered.",
    });
  }

  if (user.role !== role) {
    return res.status(403).json({
      message: `This account is registered as ${user.role}.`,
    });
  }

  const isPasswordValid = await user.comparePassword(password);
  if (!isPasswordValid) {
    return res.status(401).json({
      message: "Parol noto'g'ri kiritildi / Incorrect password.",
    });
  }

  const session = await issueSession(res, user, { rememberMe });
  return res.json({
    message: "Logged in successfully.",
    ...session,
  });
}

async function refreshSession(req, res) {
  const refreshToken = req.cookies?.refreshToken;

  if (!refreshToken) {
    return res.status(401).json({
      message: "Refresh token is missing.",
    });
  }

  try {
    const payload = verifyRefreshToken(refreshToken);
    const user = await User.findById(payload.sub).select("+refreshTokenHash");

    if (!user || !user.isActive || !user.refreshTokenHash) {
      clearRefreshCookie(res);
      return res.status(401).json({
        message: "Session is no longer valid.",
      });
    }

    const matches = await bcrypt.compare(refreshToken, user.refreshTokenHash);
    if (!matches) {
      clearRefreshCookie(res);
      return res.status(401).json({
        message: "Refresh token mismatch.",
      });
    }

    const rememberMe = payload?.rmb !== false;
    const session = await issueSession(res, user, { rememberMe });
    return res.json({
      message: "Session refreshed.",
      ...session,
    });
  } catch (error) {
    clearRefreshCookie(res);
    return res.status(401).json({
      message: "Refresh token is invalid or expired.",
    });
  }
}

async function logout(req, res) {
  const refreshToken = req.cookies?.refreshToken;

  if (refreshToken) {
    try {
      const payload = verifyRefreshToken(refreshToken);
      await User.updateOne(
        { _id: payload.sub },
        { $set: { refreshTokenHash: "" } },
      );

      // Cross-backend invalidation: revoke any active FastAPI refresh_sessions for this user
      if (payload.sub && mongoose.connection?.collection) {
        try {
          const userQuery = mongoose.Types.ObjectId.isValid(payload.sub)
            ? { $in: [String(payload.sub), new mongoose.Types.ObjectId(payload.sub)] }
            : String(payload.sub);
          await mongoose.connection.collection("refresh_sessions").updateMany(
            { user_id: userQuery, is_revoked: { $ne: true } },
            {
              $set: {
                is_revoked: true,
                revoked_reason: "express_logout",
                updated_at: new Date(),
              },
            }
          );
        } catch (dbErr) {
          // Non-blocking: collection might not exist yet or connection closed
        }
      }
    } catch (error) {
      // Silent: cookie may already be invalid, but logout should still succeed.
    }
  }

  clearRefreshCookie(res);
  return res.json({
    message: "Logged out successfully.",
  });
}

async function forgotPassword(req, res) {
  const email = String(req.body?.email || "").toLowerCase().trim();
  const role = req.body?.role;

  if (!EMAIL_REGEX.test(email)) {
    return res.status(400).json({
      message: "Please provide a valid email address.",
    });
  }

  if (role && !["student", "teacher"].includes(role)) {
    return res.status(400).json({
      message: "Role must be either student or teacher.",
    });
  }

  const query = role ? { email, role } : { email };
  const user = await User.findOne(query).select("+resetPasswordTokenHash +resetPasswordExpiresAt");
  if (!user || !user.isActive) {
    const isDev = process.env.NODE_ENV !== "production";
    const userWithOtherRole = isDev && role
      ? await User.findOne({ email }).select("role isActive").lean()
      : null;

    return res.json({
      message: "If that email exists, a password reset link has been sent.",
      ...(isDev && userWithOtherRole?.isActive
        ? {
            debugMessage: `This email exists as a ${userWithOtherRole.role} account, not a ${role} account.`,
          }
        : {}),
    });
  }

  const token = crypto.randomBytes(PASSWORD_RESET_TOKEN_BYTES).toString("hex");
  const tokenHash = hashResetToken(token);
  const expiresAt = new Date(Date.now() + PASSWORD_RESET_TTL_MINUTES * 60 * 1000);
  const resetUrl = buildResetUrl({ role: user.role, token, origin: req.headers.origin });

  user.resetPasswordTokenHash = tokenHash;
  user.resetPasswordExpiresAt = expiresAt;
  await user.save();

  const isDev = process.env.NODE_ENV !== "production";
  const delivery = await sendPasswordResetEmail({
    to: user.email,
    resetUrl,
    role: user.role,
    expiresAt,
  });

  if (!delivery.sent) {
    console.info(`[auth] Password reset link for ${user.email}: ${resetUrl}`);
  }
  const shouldExposeResetUrl = !delivery.sent;

  return res.json({
    message: "If that email exists, a password reset link has been sent.",
    ...(shouldExposeResetUrl
      ? {
          resetUrl,
          expiresAt: expiresAt.toISOString(),
          emailDeliveryConfigured: isEmailDeliveryConfigured(),
          emailDeliveryMessage: delivery.sent
            ? "Reset email sent."
            : "SMTP is not configured, so use the development reset link below.",
        }
      : {}),
  });
}

async function verifyResetPasswordToken(req, res) {
  const token = String(req.body?.token || "").trim();

  if (!token) {
    return res.status(400).json({
      message: "Reset token is required.",
    });
  }

  const tokenHash = hashResetToken(token);
  const user = await User.findOne({
    resetPasswordTokenHash: tokenHash,
    resetPasswordExpiresAt: { $gt: new Date() },
    isActive: true,
  }).select("email role");

  if (!user) {
    return res.status(400).json({
      message: "Reset link is invalid or expired.",
    });
  }

  return res.json({
    valid: true,
    role: user.role,
  });
}

async function resetPassword(req, res) {
  const token = String(req.body?.token || "").trim();
  const password = String(req.body?.password || "");
  const confirmPassword = String(req.body?.confirmPassword || "");

  if (!token) {
    return res.status(400).json({
      message: "Reset token is required.",
    });
  }

  if (!PASSWORD_REGEX.test(password)) {
    return res.status(400).json({
      message: "Password must be at least 8 characters and include at least one letter and one number.",
    });
  }

  if (password !== confirmPassword) {
    return res.status(400).json({
      message: "Password confirmation does not match.",
    });
  }

  const tokenHash = hashResetToken(token);
  const user = await User.findOne({
    resetPasswordTokenHash: tokenHash,
    resetPasswordExpiresAt: { $gt: new Date() },
    isActive: true,
  }).select("+password +refreshTokenHash +resetPasswordTokenHash +resetPasswordExpiresAt");

  if (!user) {
    return res.status(400).json({
      message: "Reset link is invalid or expired.",
    });
  }

  user.password = password;
  user.refreshTokenHash = "";
  clearPasswordResetFields(user);
  await user.save();

  try {
    sendPasswordChangedNotificationEmail({
      to: user.email,
      role: user.role,
      changedAt: new Date(),
    }).catch((err) => {
      console.error("[authController] Failed to send reset password confirmation email:", err);
    });
  } catch (err) {
    console.error("[authController] Error initiating reset password confirmation email:", err);
  }

  clearRefreshCookie(res);
  return res.json({
    message: "Password has been reset successfully. Please log in again.",
  });
}

async function getMe(req, res) {
  const user = await User.findById(req.auth.userId).lean();

  if (!user || !user.isActive) {
    return res.status(401).json({
      message: "User not found.",
    });
  }

  return res.json({
    user: sanitizeUser(user),
  });
}


async function checkEmail(req, res) {
  const email = String(req.body?.email || req.query?.email || '').trim().toLowerCase();
  if (!email) {
    return res.status(400).json({
      isValid: false,
      message: 'Email address is required.',
      exists: false,
    });
  }

  const validation = await validateEmailAddress(email);
  if (!validation.isValid) {
    return res.status(200).json({
      isValid: false,
      error: validation.error,
      suggestion: validation.suggestion || null,
      exists: false,
    });
  }

  const existingUser = await User.findOne({ email }).select('role fullName').lean();

  return res.status(200).json({
    isValid: true,
    exists: Boolean(existingUser),
    suggestion: validation.suggestion || null,
    role: existingUser?.role || null,
    message: existingUser ? 'An account with this email already exists.' : 'Email is valid and available.',
  });
}


async function startRegister(req, res) {
  const body = req.body || {};
  const errors = validateRegisterInput(body);

  if (errors.length) {
    return res.status(400).json({
      message: "Validation failed.",
      errors,
    });
  }

  const email = String(body.email).toLowerCase().trim();
  const emailValidation = await validateEmailAddress(email);
  if (!emailValidation.isValid) {
    return res.status(400).json({
      message: emailValidation.error,
      errors: [emailValidation.error],
      suggestion: emailValidation.suggestion || null,
    });
  }

  const existingUser = await User.findOne({ email }).lean();
  if (existingUser) {
    return res.status(409).json({
      message: "This email is already registered.",
    });
  }

  let organizationDoc = null;
  if (body.role === "teacher") {
    const organizationId = String(body.organizationId || "").trim();
    organizationDoc = await Organization.findOne({
      _id: organizationId,
      status: "active",
    }).lean();

    if (!organizationDoc) {
      return res.status(400).json({
        message: "Please select a valid organization from the list.",
        errors: ["Please select a valid organization from the list."],
      });
    }
  }

  const otpCode = generateSixDigitOtp();
  const codeHash = hashOtpCode(otpCode);
  const expiresAt = new Date(Date.now() + 10 * 60 * 1000); // 10 minutes

  // Hash password before storing temporarily in pending registration
  const passwordHash = await bcrypt.hash(body.password, 12);

  await EmailOtp.deleteMany({ email, type: "registration" });
  await EmailOtp.create({
    email,
    codeHash,
    type: "registration",
    registrationData: {
      fullName: body.fullName.trim(),
      email,
      passwordHash,
      role: body.role,
      organization: body.role === "teacher" ? String(organizationDoc?.name || "") : "",
      organizationId: body.role === "teacher" ? organizationDoc?._id : null,
      organizationName: body.role === "teacher" ? String(organizationDoc?.name || "") : "",
      rememberMe: body.rememberMe !== false,
    },
    expiresAt,
  });

  const delivery = await sendOtpVerificationEmail({
    to: email,
    code: otpCode,
    type: "registration",
    expiresMinutes: 10,
  });

  console.info(`[auth] Registration OTP generated for ${email}: ${otpCode}`);

  return res.status(200).json({
    message: "Verification code sent to your email.",
    email,
    deliverySent: delivery.sent,
    ...(!delivery.sent || process.env.NODE_ENV !== "production" ? { devOtpCode: otpCode } : {}),
  });
}

async function verifyRegisterOtp(req, res) {
  const body = req.body || {};
  const email = String(body.email || "").toLowerCase().trim();
  const code = String(body.code || "").trim();

  if (!email || !code) {
    return res.status(400).json({
      message: "Provide both email and 6-digit verification code.",
    });
  }

  const otpRecord = await EmailOtp.findOne({
    email,
    type: "registration",
    expiresAt: { $gt: new Date() },
  });

  if (!otpRecord) {
    return res.status(400).json({
      message: "Verification code has expired or was not requested. Please try again.",
    });
  }

  if (otpRecord.attempts >= 5) {
    await EmailOtp.deleteOne({ _id: otpRecord._id });
    return res.status(429).json({
      message: "Too many failed attempts. Please request a new code.",
    });
  }

  const codeHash = hashOtpCode(code);
  if (codeHash !== otpRecord.codeHash) {
    otpRecord.attempts += 1;
    await otpRecord.save();
    return res.status(400).json({
      message: "Invalid verification code. Please check and try again.",
    });
  }

  const regData = otpRecord.registrationData;
  if (!regData) {
    return res.status(400).json({
      message: "Registration data missing. Please start registration again.",
    });
  }

  // Create real user
  const user = new User({
    fullName: regData.fullName,
    email: regData.email,
    password: "temporary-prehashed",
    role: regData.role,
    organization: regData.organization || "",
    organizationId: regData.organizationId || null,
    organizationName: regData.organizationName || "",
  });

  // Assign pre-hashed password directly without rehashing
  user.password = regData.passwordHash;
  await user.save();

  if (user.role === "student") {
    const starterProfile = buildDefaultStudentProfile(user);
    const starterAnalytics = {
      studentId: starterProfile.studentId,
      ranges: cloneSeed(studentAnalyticsSeed.ranges),
      heatmap: {
        months: [],
        activityData: [],
      },
      studyActivity: {
        entries: [],
      },
    };

    await StudentProfile.updateOne(
      { studentId: starterProfile.studentId },
      { $setOnInsert: starterProfile },
      { upsert: true },
    );

    await StudentAnalytics.updateOne(
      { studentId: starterProfile.studentId },
      { $setOnInsert: starterAnalytics },
      { upsert: true },
    );
  }

  // Clean up used OTP
  await EmailOtp.deleteOne({ _id: otpRecord._id });

  const session = await issueSession(res, user, { rememberMe: regData.rememberMe });
  return res.status(201).json({
    message: "Account created and verified successfully.",
    ...session,
  });
}

module.exports = {
  register,
  startRegister,
  verifyRegisterOtp,
  login,
  forgotPassword,
  verifyResetPasswordToken,
  resetPassword,
  refreshSession,
  logout,
  getMe,
  checkEmail,
};
