import { useEffect, useState } from "react";
import { api, type SyncStatusData } from "../api";

export default function SyncStatus() {
  const [status, setStatus] = useState<SyncStatusData | null>(null);
  const [busy, setBusy] = useState(false);

  const refresh = () => api.syncStatus().then(setStatus).catch(() => {});

  useEffect(() => {
    refresh();
    const id = setInterval(refresh, 5000);
    return () => clearInterval(id);
  }, []);

  const running = busy || status?.running;

  const onSync = async () => {
    setBusy(true);
    try {
      await api.triggerSync();
      await refresh();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="sync-status" data-testid="sync-status">
      <span className="sync-time">
        {status?.last_synced_at
          ? `Синхронизация: ${new Date(status.last_synced_at).toLocaleString()}`
          : "Ещё не синхронизировано"}
      </span>
      <button data-testid="sync-now" disabled={running} onClick={onSync}>
        {running ? "Синхронизация…" : "Синхронизировать сейчас"}
      </button>
    </div>
  );
}
