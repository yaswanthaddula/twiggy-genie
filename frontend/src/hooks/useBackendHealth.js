import { useEffect, useState } from "react";
import { checkBackendHealth } from "../services/api";

/**
 * Polls GET /health once on mount and exposes a manual refresh trigger.
 */
export function useBackendHealth() {
  const [status, setStatus] = useState("checking"); // "checking" | "online" | "offline"
  const [details, setDetails] = useState(null);

  const refresh = async () => {
    setStatus("checking");
    const result = await checkBackendHealth();
    if (result.ok) {
      setStatus("online");
      setDetails(result.data);
    } else {
      setStatus("offline");
      setDetails(null);
    }
  };

  useEffect(() => {
    refresh();
  }, []);

  return { status, details, refresh };
}
