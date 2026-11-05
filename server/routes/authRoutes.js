const express = require("express");
const {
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
} = require("../controllers/authController");
const { protect } = require("../middleware/authMiddleware");

const router = express.Router();

router.post("/check-email", checkEmail);
router.post("/register", register);
router.post("/register/start", startRegister);
router.post("/register/verify-otp", verifyRegisterOtp);
router.post("/login", login);
router.post("/forgot-password", forgotPassword);
router.post("/reset-password/verify", verifyResetPasswordToken);
router.post("/reset-password", resetPassword);
router.post("/refresh", refreshSession);
router.post("/logout", logout);
router.get("/me", protect, getMe);

module.exports = router;
