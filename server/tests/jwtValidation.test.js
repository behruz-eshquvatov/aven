const test = require("node:test");
const assert = require("node:assert/strict");
const { validateJwtSecrets } = require("../config/jwtValidation");

const VALID_ACCESS_SECRET = "abcdefghijklmnopqrstuvwxyz1234567890_access"; // 43 bytes
const VALID_REFRESH_SECRET = "abcdefghijklmnopqrstuvwxyz1234567890_refresh"; // 44 bytes

test("JWT Configuration Validation Suite", async (t) => {
  await t.test("1. Production with missing access secret throws error", () => {
    assert.throws(
      () => {
        validateJwtSecrets({
          NODE_ENV: "production",
          JWT_REFRESH_SECRET: VALID_REFRESH_SECRET,
        });
      },
      /JWT_ACCESS_SECRET \(or JWT_SECRET\) is required in production/
    );
  });

  await t.test("2. Production with missing refresh secret throws error", () => {
    assert.throws(
      () => {
        validateJwtSecrets({
          NODE_ENV: "production",
          JWT_ACCESS_SECRET: VALID_ACCESS_SECRET,
        });
      },
      /JWT_REFRESH_SECRET is required in production/
    );
  });

  await t.test("3. Production with empty secret throws error", () => {
    assert.throws(
      () => {
        validateJwtSecrets({
          NODE_ENV: "production",
          JWT_ACCESS_SECRET: "   ",
          JWT_REFRESH_SECRET: VALID_REFRESH_SECRET,
        });
      },
      /JWT_ACCESS_SECRET \(or JWT_SECRET\) is required in production/
    );
  });

  await t.test("4. Production with known placeholder secret throws error", () => {
    assert.throws(
      () => {
        validateJwtSecrets({
          NODE_ENV: "production",
          JWT_ACCESS_SECRET: "dev-access-secret-change-me",
          JWT_REFRESH_SECRET: VALID_REFRESH_SECRET,
        });
      },
      /cannot use an insecure placeholder or development default in production/
    );

    assert.throws(
      () => {
        validateJwtSecrets({
          NODE_ENV: "production",
          JWT_ACCESS_SECRET: VALID_ACCESS_SECRET,
          JWT_REFRESH_SECRET: "dev-refresh-secret-change-me",
        });
      },
      /cannot use an insecure placeholder or development default in production/
    );
  });

  await t.test("5. Production with secret shorter than 32 bytes throws error", () => {
    assert.throws(
      () => {
        validateJwtSecrets({
          NODE_ENV: "production",
          JWT_ACCESS_SECRET: "short-secret-under-32-bytes",
          JWT_REFRESH_SECRET: VALID_REFRESH_SECRET,
        });
      },
      /JWT_ACCESS_SECRET must be at least 32 bytes in production/
    );

    assert.throws(
      () => {
        validateJwtSecrets({
          NODE_ENV: "production",
          JWT_ACCESS_SECRET: VALID_ACCESS_SECRET,
          JWT_REFRESH_SECRET: "short-refresh-under-32-bytes",
        });
      },
      /JWT_REFRESH_SECRET must be at least 32 bytes in production/
    );
  });

  await t.test("6. Production with identical access and refresh secrets throws error", () => {
    assert.throws(
      () => {
        validateJwtSecrets({
          NODE_ENV: "production",
          JWT_ACCESS_SECRET: VALID_ACCESS_SECRET,
          JWT_REFRESH_SECRET: VALID_ACCESS_SECRET,
        });
      },
      /JWT_ACCESS_SECRET and JWT_REFRESH_SECRET must be distinct in production/
    );
  });

  await t.test("7. Production with valid distinct secrets succeeds", () => {
    const config = validateJwtSecrets({
      NODE_ENV: "production",
      JWT_ACCESS_SECRET: VALID_ACCESS_SECRET,
      JWT_REFRESH_SECRET: VALID_REFRESH_SECRET,
    });
    assert.equal(config.accessSecret, VALID_ACCESS_SECRET);
    assert.equal(config.refreshSecret, VALID_REFRESH_SECRET);
  });

  await t.test("8. Development behavior retains permitted defaults when NODE_ENV is not production", () => {
    const devConfig = validateJwtSecrets({
      NODE_ENV: "development",
    });
    assert.equal(devConfig.accessSecret, "dev-access-secret-change-me");
    assert.equal(devConfig.refreshSecret, "dev-refresh-secret-change-me");

    const testConfig = validateJwtSecrets({
      NODE_ENV: "test",
    });
    assert.equal(testConfig.accessSecret, "dev-access-secret-change-me");
    assert.equal(testConfig.refreshSecret, "dev-refresh-secret-change-me");
  });
});
