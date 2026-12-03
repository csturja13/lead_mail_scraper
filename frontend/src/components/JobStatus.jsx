const LABELS = {
  pending: "Waiting to start",
  running: "Running",
  completed: "Completed",
  failed: "Failed",
};

export default function JobStatus({ job, error }) {
  if (!job && !error) return null;

  return (
    <div className="card">
      <h2>Scraping job {job && `#${job.id}`}</h2>
      {error && <p className="error" role="alert">{error}</p>}
      {job && (
        <>
          <p>
            <span className={`badge badge-${job.status}`}>
              {LABELS[job.status] || job.status}
            </span>{" "}
            <span className="muted">
              {job.finished_sources} of {job.total_sources} websites done
              {job.failed_sources > 0 && ` · ${job.failed_sources} failed`}
            </span>
          </p>
          {job.error_message && <p className="error">{job.error_message}</p>}
          <ul className="sources">
            {job.sources.map((source) => (
              <li key={source.id}>
                <span className={`badge badge-${source.status}`}>{source.status}</span>{" "}
                <span className="url">{source.url}</span>
                {source.error_message && (
                  <span className="muted"> — {source.error_message}</span>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
