const mongoose = require("mongoose");

const DEFAULT_MONGO_URI = "mongodb://127.0.0.1:27017/english";

const connectDB = async () => {
  const isProduction =
    String(process.env.NODE_ENV || process.env.ENVIRONMENT || "").toLowerCase() === "production";
  const mongoUri = (process.env.MONGO_URI || "").trim();

  if (isProduction && (!mongoUri || mongoUri === DEFAULT_MONGO_URI)) {
    throw new Error("FATAL CONFIGURATION ERROR: Explicit non-default MONGO_URI is required in production.");
  }

  const targetUri = mongoUri || DEFAULT_MONGO_URI;

  try {
    await mongoose.connect(targetUri);
    const sanitizedUri = targetUri.replace(/\/\/[^:]+:[^@]+@/, "//***:***@");
    console.log(`MongoDB connected at ${sanitizedUri}`);
  } catch (error) {
    console.error("MongoDB connection failed", error);
    process.exit(1);
  }
};

module.exports = connectDB;
