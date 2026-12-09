import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const apiProxyTarget =
  process.env.ATLAS_API_PROXY_TARGET ?? "http://localhost:8000";
const streamProxyTarget =
  process.env.ATLAS_STREAM_PROXY_TARGET ?? "http://localhost:8001";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/stream-demo": {
        target: streamProxyTarget,
        rewrite: (path) => path.replace(/^\/stream-demo/, ""),
      },
      "/api": {
        target: apiProxyTarget,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
