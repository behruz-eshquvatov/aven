const mongoose = require("mongoose");

const emailOtpSchema = new mongoose.Schema(
  {
    email: {
      type: String,
      required: true,
      trim: true,
      lowercase: true,
      index: true,
    },
    codeHash: {
      type: String,
      required: true,
    },
    type: {
      type: String,
      enum: ["registration", "email_change"],
      required: true,
    },
    // For registration: temporarily store payload (fullName, passwordHash, role, etc.)
    registrationData: {
      type: mongoose.Schema.Types.Mixed,
      default: null,
    },
    // For email change: store user ID who initiated the change
    userId: {
      type: mongoose.Schema.Types.ObjectId,
      ref: "User",
      default: null,
    },
    expiresAt: {
      type: Date,
      required: true,
      index: { expires: 0 }, // TTL index automatically deletes expired documents
    },
    attempts: {
      type: Number,
      default: 0,
    },
  },
  { timestamps: true }
);

module.exports = mongoose.model("EmailOtp", emailOtpSchema);
