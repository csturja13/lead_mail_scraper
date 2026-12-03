import { useState } from "react";
import { errorMessage, startScrape } from "../api";

const MAX_URLS = 20;

export default function ScrapeForm({ onStarted }) {
  const [urlText, setUrlText] = useState("");
  const [keyword, setKeyword] = useState("");
  const [location, setLocation] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function handleSubmit(event) {
    event.preventDefault();
    const urls = urlText.split(/\r?\n/).map((u) => u.trim()).filter(Boolean);
    if (urls.length === 0) return setError("Enter at least one URL.");
    if (urls.length > MAX_URLS) {
      return setError(`Enter at most ${MAX_URLS} URLs (you entered ${urls.length}).`);
    }

    setBusy(true);
    setError(null);
    try {
      const job = await startScrape({ urls, keyword, location });
      onStarted(job.job_id);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card" onSubmit={handleSubmit}>
      <h2>Start scraping</h2>
      <label>
        Website or directory URLs <span className="muted">(one per line, max {MAX_URLS})</span>
        <textarea
          rows={5}
          value={urlText}
          onChange={(e) => setUrlText(e.target.value)}
          placeholder={"https://example-company.com\nhttps://another-company.com/contact"}
        />
      </label>
      <div className="row">
        <label>
          Keyword <span className="muted">(optional, saved with the job)</span>
          <input
            value={keyword}
            maxLength={200}
            onChange={(e) => setKeyword(e.target.value)}
            placeholder="software development"
          />
        </label>
        <label>
          Country / location <span className="muted">(optional)</span>
          <input
            value={location}
            maxLength={200}
            onChange={(e) => setLocation(e.target.value)}
            placeholder="Bangladesh"
          />
        </label>
      </div>
      <p className="hint">
        Only scrape sites whose terms allow automated access. The scraper obeys
        robots.txt, but it cannot read a site's terms for you.
      </p>
      {error && <p className="error" role="alert">{error}</p>}
      <button type="submit" disabled={busy}>
        {busy ? "Starting…" : "Start scraping"}
      </button>
    </form>
  );
}
