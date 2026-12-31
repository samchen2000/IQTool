/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      // 將前端 /api/news 轉發至本機 Python Google News RSS 代理伺服器
      "/api/news": {
        target: "http://127.0.0.1:5178",
        changeOrigin: true,
      },
      "/api/health": {
        target: "http://127.0.0.1:5178",
        changeOrigin: true,
      },
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./src/test/setup.ts",
  },
});
