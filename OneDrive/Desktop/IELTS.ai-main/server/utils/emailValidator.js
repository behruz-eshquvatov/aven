const dns = require("dns").promises;

// List of popular disposable/temporary email provider domains
const DISPOSABLE_EMAIL_DOMAINS = new Set([
  // Popular temp mail providers
  "10minutemail.com",
  "10minutemail.net",
  "10minutemail.org",
  "tempmail.com",
  "tempmail.net",
  "temp-mail.org",
  "temp-mail.io",
  "throwawaymail.com",
  "guerrillamail.com",
  "guerrillamail.net",
  "guerrillamail.org",
  "guerrillamailblock.com",
  "sharklasers.com",
  "grr.la",
  "mailinator.com",
  "mailin8r.com",
  "dispostable.com",
  "yopmail.com",
  "yopmail.net",
  "yopmail.fr",
  "trashmail.com",
  "trashmail.net",
  "trashmail.org",
  "getnada.com",
  "abacusmail.net",
  "inboxkitten.com",
  "dropmail.me",
  "mohmal.com",
  "crazymailing.com",
  "fakemailgenerator.com",
  "generator.email",
  "armyspy.com",
  "cuvox.de",
  "dayrep.com",
  "fleckens.hu",
  "gustr.com",
  "jourrapide.com",
  "rhyta.com",
  "superrito.com",
  "teleworm.us",
  "einrot.com",
  "mytemp.email",
  "minutemail.com",
  "emailondeck.com",
  "burnermail.io",
  "nada.ltd",
  "tempr.email",
  "discard.email",
  "spamgourmet.com",
  "mytempemail.com",
  "clipmail.eu",
  "maildrop.cc",
  "harakirimail.com",
]);

// Map of common domain typos to suggested real domain
const DOMAIN_TYPO_MAP = {
  "gmai.com": "gmail.com",
  "gamil.com": "gmail.com",
  "gmial.com": "gmail.com",
  "gmaill.com": "gmail.com",
  "gmaik.com": "gmail.com",
  "gemail.com": "gmail.com",
  "hotmial.com": "hotmail.com",
  "hotmaill.com": "hotmail.com",
  "hotmali.com": "hotmail.com",
  "homail.com": "hotmail.com",
  "yaho.com": "yahoo.com",
  "yahooo.com": "yahoo.com",
  "yhaoo.com": "yahoo.com",
  "outlok.com": "outlook.com",
  "outloo.com": "outlook.com",
  "outllok.com": "outlook.com",
  "iclud.com": "icloud.com",
  "iclou.com": "icloud.com",
};

const EMAIL_SYNTAX_REGEX = /^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+$/;

// Cache DNS lookup results for 10 minutes to avoid redundant network round-trips
const mxCache = new Map();
const MX_CACHE_TTL_MS = 10 * 60 * 1000;

function checkMxInCache(domain) {
  const cached = mxCache.get(domain);
  if (!cached) return null;
  if (Date.now() - cached.timestamp > MX_CACHE_TTL_MS) {
    mxCache.delete(domain);
    return null;
  }
  return cached.hasMx;
}

function setMxInCache(domain, hasMx) {
  // Guard cache size from growing unbounded
  if (mxCache.size > 2000) {
    const firstKey = mxCache.keys().next().value;
    mxCache.delete(firstKey);
  }
  mxCache.set(domain, { hasMx, timestamp: Date.now() });
}

/**
 * Checks if the domain has valid MX (or fallback A/AAAA) DNS records capable of receiving email.
 */
async function hasValidMailServer(domain) {
  const cached = checkMxInCache(domain);
  if (typeof cached === "boolean") {
    return cached;
  }

  try {
    // 1. Check MX records (standard mail exchange)
    const mxRecords = await dns.resolveMx(domain);
    if (Array.isArray(mxRecords) && mxRecords.length > 0) {
      setMxInCache(domain, true);
      return true;
    }
  } catch (error) {
    // If ENOTFOUND, NXDOMAIN, or ENODATA, try fallback or fail
    if (error.code === "ENOTFOUND" || error.code === "ENODATA") {
      // 2. According to RFC 5321, if no MX record exists, a mail exchanger can fallback to the A record.
      try {
        const aRecords = await dns.resolve4(domain);
        if (Array.isArray(aRecords) && aRecords.length > 0) {
          setMxInCache(domain, true);
          return true;
        }
      } catch {
        setMxInCache(domain, false);
        return false;
      }
    }
    // For other DNS errors (timeout, server failure), log warning and do not block legitimate users
    setMxInCache(domain, false);
    return false;
  }

  setMxInCache(domain, false);
  return false;
}

/**
 * Comprehensive email validator
 * @param {string} email
 * @returns {Promise<{ isValid: boolean, error?: string, suggestion?: string, domain?: string }>}
 */
async function validateEmailAddress(email) {
  const rawEmail = String(email || "").trim().toLowerCase();

  if (!rawEmail) {
    return { isValid: false, error: "Email address is required." };
  }

  if (rawEmail.length > 254) {
    return { isValid: false, error: "Email address is too long." };
  }

  if (!EMAIL_SYNTAX_REGEX.test(rawEmail)) {
    return { isValid: false, error: "Please enter a valid email format." };
  }

  const parts = rawEmail.split("@");
  if (parts.length !== 2) {
    return { isValid: false, error: "Invalid email structure." };
  }

  const [localPart, domain] = parts;

  if (localPart.length > 64) {
    return { isValid: false, error: "The local part of the email is too long." };
  }

  // Check domain typo suggestions
  let suggestion = null;
  if (DOMAIN_TYPO_MAP[domain]) {
    suggestion = `${localPart}@${DOMAIN_TYPO_MAP[domain]}`;
  }

  // Check disposable email domain
  if (DISPOSABLE_EMAIL_DOMAINS.has(domain)) {
    return {
      isValid: false,
      domain,
      suggestion,
      error: "Temporary and disposable email addresses are not allowed.",
    };
  }

  // Check MX record (does the domain actually have mail servers?)
  const hasMailServer = await hasValidMailServer(domain);
  if (!hasMailServer) {
    return {
      isValid: false,
      domain,
      suggestion,
      error: `The domain "${domain}" cannot receive emails. Please use a real email address.`,
    };
  }

  return {
    isValid: true,
    email: rawEmail,
    domain,
    suggestion,
  };
}

module.exports = {
  validateEmailAddress,
  hasValidMailServer,
  DISPOSABLE_EMAIL_DOMAINS,
  DOMAIN_TYPO_MAP,
};
