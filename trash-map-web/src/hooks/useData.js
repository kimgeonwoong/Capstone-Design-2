import { useCallback, useEffect, useRef, useState } from "react";
import { api, normalize } from "../lib/api.js";
import { CONFIG } from "../config.js";

// 서버 데이터를 불러오고 주기적으로 갱신합니다. 탭이 숨겨져 있으면 쉽니다.
export function useData() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [updatedAt, setUpdatedAt] = useState(null);
  const busy = useRef(false);

  const refresh = useCallback(async () => {
    if (busy.current) return;
    busy.current = true;
    try {
      setData(normalize(await api.overview()));
      setUpdatedAt(new Date());
      setError("");
    } catch (e) {
      setError(e.message);
    } finally {
      busy.current = false;
    }
  }, []);

  useEffect(() => {
    refresh();
    const t = setInterval(() => { if (!document.hidden) refresh(); }, CONFIG.POLL_MS);
    const onVis = () => { if (!document.hidden) refresh(); };
    document.addEventListener("visibilitychange", onVis);
    return () => { clearInterval(t); document.removeEventListener("visibilitychange", onVis); };
  }, [refresh]);

  return { data, error, updatedAt, refresh };
}
