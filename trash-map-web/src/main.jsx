import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import "./style.css";

// StrictMode는 쓰지 않습니다: 지도 어댑터가 개발 모드에서 두 번 만들어지는 것을 막기 위해서입니다.
createRoot(document.getElementById("root")).render(<App />);
