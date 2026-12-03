import { useCallback, useEffect, useState } from "react";
import { errorMessage, getJobStatus, getStats } from "./api";
import CompanyDetail from "./components/CompanyDetail";
import CompanyTable from "./components/CompanyTable";
import JobStatus from "./components/JobStatus";
import ScrapeForm from "./components/ScrapeForm";
import StatsCards from "./components/StatsCards";

const POLL_MS = 2000;
const DONE = ["completed", "failed"];
const STORAGE_KEY = "lastJobId";

// Browser storage can be blocked, so never let it break the page.
const remember = (id) => {
  try {
    localStorage.setItem(STORAGE_KEY, String(id));
  } catch { /* ignore */ }
};
const recall = () => {
  try {
    return Number(localStorage.getItem(STORAGE_KEY)) || null;
  } catch {
    return null;
  }
};

export default function App() {
  const [jobId, setJobId] = useState(recall);
  const [job, setJob] = useState(null);
  const [jobError, setJobError] = useState(null);
  const [stats, setStats] = useState(undefined);
  const [refreshKey, setRefreshKey] = useState(0);
  const [selectedId, setSelectedId] = useState(null);

  const loadStats = useCallback(() => {
    getStats().then(setStats).catch(() => {});
  }, []);

  const refreshData = useCallback(() => {
    loadStats();
    setRefreshKey((key) => key + 1);
  }, [loadStats]);

  useEffect(loadStats, [loadStats]);

  // Check the job every 2 seconds until it finishes.
  useEffect(() => {
    if (!jobId) return;
    let stopped = false;
    let timer;

    async function poll() {
      try {
        const status = await getJobStatus(jobId);
        if (stopped) return;
        setJob(status);
        setJobError(null);
        if (DONE.includes(status.status)) {
          refreshData();
          return;
        }
      } catch (err) {
        if (stopped) return;
        setJobError(errorMessage(err));
        if (err.response?.status === 404) return; // the job no longer exists
      }
      timer = setTimeout(poll, POLL_MS);
    }

    poll();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [jobId, refreshData]);

  function handleStarted(id) {
    remember(id);
    setJob(null);
    setJobId(id);
  }

  return (
    <div className="container">
      <header>
        <h1>Lead Generation Dashboard</h1>
        <p className="muted">
          Collects publicly listed business contact details from websites you provide.
        </p>
      </header>

      <StatsCards stats={stats} />
      <ScrapeForm onStarted={handleStarted} />
      <JobStatus job={job} error={jobError} />
      <CompanyTable refreshKey={refreshKey} onSelect={setSelectedId} />

      {selectedId && (
        <CompanyDetail
          companyId={selectedId}
          onClose={() => setSelectedId(null)}
          onDeleted={() => {
            setSelectedId(null);
            refreshData();
          }}
        />
      )}
    </div>
  );
}
