/**
 * Express JWT Configuration & Startup Validation
 * 
 * Enforces fail-closed security for JWT signing and verification keys.
 * In production, startup halts immediately if secrets are missing,
 * placeholders, or shorter than 32 bytes.
 */

const INSECURE_DEFAULTS = new Set([
  "dev-access-secret-change-me",
  "dev-refresh-secret-change-me",
  "mysecretkey",
  "myrefreshkey",
  "dev-jwt-secret-do-not-use-in-production",
  "dev-refresh-secret-do-not-use-in-production",
  "secret",
  "changeme",
  "password",
  "defaultsecret",
]);

function validateJwtSecrets(env = process.env) {
  const isProduction = String(env.NODE_ENV || "").toLowerCase() === "production";
  const accessSecret = String(env.JWT_ACCESS_SECRET || env.JWT_SECRET || "").trim();
  const refreshSecret = String(env.JWT_REFRESH_SECRET || "").trim();

  if (isProduction) {
    if (!accessSecret) {
      throw new Error("FATAL CONFIGURATION ERROR: JWT_ACCESS_SECRET (or JWT_SECRET) is required in production.");
    }
    if (!refreshSecret) {
      throw new Error("FATAL CONFIGURATION ERROR: JWT_REFRESH_SECRET is required in production.");
    }

    if (INSECURE_DEFAULTS.has(accessSecret.toLowerCase())) {
      throw new Error("FATAL CONFIGURATION ERROR: JWT_ACCESS_SECRET cannot use an insecure placeholder or development default in production.");
    }
    if (INSECURE_DEFAULTS.has(refreshSecret.toLowerCase())) {
      throw new Error("FATAL CONFIGURATION ERROR: JWT_REFRESH_SECRET cannot use an insecure placeholder or development default in production.");
    }

    if (Buffer.byteLength(accessSecret, "utf8") < 32) {
      throw new Error("FATAL CONFIGURATION ERROR: JWT_ACCESS_SECRET must be at least 32 bytes in production.");
    }
    if (Buffer.byteLength(refreshSecret, "utf8") < 32) {
      throw new Error("FATAL CONFIGURATION ERROR: JWT_REFRESH_SECRET must be at least 32 bytes in production.");
    }

    if (accessSecret === refreshSecret) {
      throw new Error("FATAL CONFIGURATION ERROR: JWT_ACCESS_SECRET and JWT_REFRESH_SECRET must be distinct in production.");
    }

    return {
      accessSecret,
      refreshSecret,
    };
  }

  // Permitted development / test fallback
  return {
    accessSecret: accessSecret || "dev-access-secret-change-me",
    refreshSecret: refreshSecret || "dev-refresh-secret-change-me",
  };
}

module.exports = {
  validateJwtSecrets,
  INSECURE_DEFAULTS,
};
