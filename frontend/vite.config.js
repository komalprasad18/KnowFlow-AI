import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import path from "node:path";

export default defineConfig(({ mode, command }) => {
  if (command !== "serve") {
    return {
      plugins: [react()],
    };
  }

  const rootDir = path.resolve(process.cwd(), "..");

  const env = loadEnv(mode, rootDir, "");

  const roleKeys = JSON.parse(
    env.KNOWFLOW_API_KEYS || "{}"
  );

  const employeeKey = roleKeys.employee;

  if (!employeeKey) {
    throw new Error(
      "Employee API key is missing from the project .env file."
    );
  }

  return {
    plugins: [react()],

    server: {
      host: "127.0.0.1",
      port: 5173,
      strictPort: true,

      proxy: {
        "/api": {
          target: "http://127.0.0.1:8000",
          changeOrigin: true,

          rewrite: (path) =>
            path.replace(/^\/api/, ""),

          configure: (proxy) => {
            proxy.on("proxyReq", (proxyReq) => {
              proxyReq.setHeader(
                "X-API-Key",
                employeeKey
              );
            });
          },
        },
      },
    },
  };
});