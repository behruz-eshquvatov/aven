import { createRoot } from "react-dom/client";
import "./index.css";
import App from "./App.jsx";

// Handle Vite dynamic import chunk preload failures after new deployments
window.addEventListener("vite:preloadError", (event) => {
  event.preventDefault();
  const storageKey = "vite_preload_retry";
  const lastRetry = sessionStorage.getItem(storageKey);
  const now = Date.now();
  // Prevent infinite reload loops if network is permanently down
  if (!lastRetry || now - Number(lastRetry) > 10000) {
    sessionStorage.setItem(storageKey, String(now));
    window.location.reload();
  }
});

// Register Service Worker for PWA
if ("serviceWorker" in navigator && import.meta.env.PROD) {
  window.addEventListener("load", () => {
    navigator.serviceWorker
      .register("/sw.js")
      .catch((err) => {
        console.debug("Service Worker registration optional failure:", err);
      });
  });
}

createRoot(document.getElementById("root")).render(<App />);
