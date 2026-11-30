const jwt = require("jsonwebtoken");
const { validateJwtSecrets } = require("../config/jwtValidation");

const ACCESS_TOKEN_EXPIRES_IN = process.env.JWT_ACCESS_EXPIRES_IN || "15m";
const REFRESH_TOKEN_EXPIRES_IN = process.env.JWT_REFRESH_EXPIRES_IN || "7d";
const REFRESH_TOKEN_EXPIRES_IN_SESSION = process.env.JWT_REFRESH_EXPIRES_IN_SESSION || "12h";

function getActiveSecrets() {
  return validateJwtSecrets(process.env);
}

function createTokenPayload(user, options = {}) {
  const rememberMe = options.rememberMe !== false;

  return {
    sub: String(user._id),
    role: user.role,
    email: user.email,
    rmb: rememberMe,
  };
}

function signAccessToken(user) {
  const { accessSecret } = getActiveSecrets();
  return jwt.sign(createTokenPayload(user), accessSecret, {
    expiresIn: ACCESS_TOKEN_EXPIRES_IN,
  });
}

function signRefreshToken(user, options = {}) {
  const { refreshSecret } = getActiveSecrets();
  const rememberMe = options.rememberMe !== false;

  return jwt.sign(createTokenPayload(user, { rememberMe }), refreshSecret, {
    expiresIn: rememberMe ? REFRESH_TOKEN_EXPIRES_IN : REFRESH_TOKEN_EXPIRES_IN_SESSION,
  });
}

function verifyAccessToken(token) {
  const { accessSecret } = getActiveSecrets();
  return jwt.verify(token, accessSecret);
}

function verifyRefreshToken(token) {
  const { refreshSecret } = getActiveSecrets();
  return jwt.verify(token, refreshSecret);
}

function getRefreshCookieOptions(options = {}) {
  const rememberMe = options.rememberMe !== false;
  const cookieOptions = {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    path: "/api/v1/auth",
  };

  if (rememberMe) {
    cookieOptions.maxAge = 7 * 24 * 60 * 60 * 1000;
  }

  return cookieOptions;
}

module.exports = {
  signAccessToken,
  signRefreshToken,
  verifyAccessToken,
  verifyRefreshToken,
  getRefreshCookieOptions,
};
