import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { VitePWA } from "vite-plugin-pwa";

// The built app goes to dist/, which the Python backend serves. During development,
// `npm run dev` forwards /api calls to the backend on port 8010.
export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    VitePWA({
      registerType: "autoUpdate",
      manifest: {
        name: "AgriSaarthi",
        short_name: "AgriSaarthi",
        description: "Crop disease diagnosis and advice in Telugu, Hindi and English",
        theme_color: "#1E5631",
        background_color: "#F5F3EC",
        display: "standalone",
        icons: [{ src: "/icon.svg", sizes: "any", type: "image/svg+xml", purpose: "any maskable" }],
      },
      workbox: { navigateFallbackDenylist: [/^\/api\//], globPatterns: ["**/*.{js,css,html,svg,woff2}"] },
    }),
  ],
  server: { proxy: { "/api": "http://127.0.0.1:8010" } },
  test: { environment: "jsdom", setupFiles: "./src/test-setup.ts" },
});
