import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Our security header only allows files from our own address, so none may be written into the CSS.
  build: { assetsInlineLimit: 0 },
  server: { port: 5173, strictPort: true },
  test: { environment: "jsdom", setupFiles: "./src/test-setup.ts", testTimeout: 15_000 },
});
