import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// 개발 서버(npm run dev)도 같은 네트워크의 다른 기기에서 열리도록 0.0.0.0으로 엽니다.
// /api 요청은 Express 서버(8080)로 넘깁니다.
export default defineConfig({
  plugins: [react()],
  server: { host: "0.0.0.0", port: 5173, proxy: { "/api": "http://localhost:8080" } }
});
