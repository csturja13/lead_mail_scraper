import { useEffect, useRef, useState } from "react";
import { errorMessage, exportCsv, getCompanies } from "../api";
import SafeLink from "./SafeLink";

const PAGE_SIZE = 20;
const SEARCH_DELAY_MS = 400;

export default function CompanyTable({ refreshKey, onSelect }) {
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [emailFilter, setEmailFilter] = useState(""); // "", "true" or "false"
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ items: [], total: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [exporting, setExporting] = useState(false);
  const lastKey = useRef(refreshKey);

  // Wait until the user stops typing before searching.
  useEffect(() => {
    const timer = setTimeout(() => {
      setSearch(searchInput.trim());
      setPage(1);
    }, SEARCH_DELAY_MS);
    return () => clearTimeout(timer);
  }, [searchInput]);

  useEffect(() => {
    // A new request cancels the previous one, so old answers cannot
    // overwrite newer ones.
    const controller = new AbortController();
    const params = { page, page_size: PAGE_SIZE };
    if (search) params.search = search;
    if (emailFilter) params.has_email = emailFilter;

    setLoading(true);
    getCompanies(params, controller.signal)
      .then((result) => {
        const lastPage = Math.max(1, Math.ceil(result.total / PAGE_SIZE));
        if (page > lastPage) {
          setPage(lastPage); // e.g. the last row of the last page was deleted
          return;
        }
        setData(result);
        setError(null);
        setLoading(false);
      })
      .catch((err) => {
        const message = errorMessage(err);
        if (message) {
          setError(message);
          setLoading(false);
        }
      });
    return () => controller.abort();
  }, [search, emailFilter, page, refreshKey]);

  // A changed refreshKey means new data exists: show it from page 1.
  useEffect(() => {
    if (lastKey.current !== refreshKey) {
      lastKey.current = refreshKey;
      setPage(1);
    }
  }, [refreshKey]);

  const totalPages = Math.max(1, Math.ceil(data.total / PAGE_SIZE));

  // Download the CSV for the companies matching the current filters.
  async function handleExport() {
    setExporting(true);
    setError(null);
    try {
      const params = {};
      if (search) params.search = search;
      if (emailFilter) params.has_email = emailFilter;
      const blob = await exportCsv(params);

      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      // "en-CA" prints the local date as YYYY-MM-DD.
      link.download = `companies_${new Date().toLocaleDateString("en-CA")}.csv`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setExporting(false);
    }
  }

  return (
    <div className="card">
      <h2>Companies</h2>
      <div className="filters">
        <input
          type="search"
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
          placeholder="Search name, domain, industry, location or email"
          aria-label="Search companies"
          maxLength={100}
        />
        <select
          value={emailFilter}
          onChange={(e) => {
            setEmailFilter(e.target.value);
            setPage(1);
          }}
          aria-label="Filter by email"
        >
          <option value="">All companies</option>
          <option value="true">With email</option>
          <option value="false">Without email</option>
        </select>
        <button
          onClick={handleExport}
          disabled={exporting || data.total === 0}
          title="Downloads all companies matching the search and filter, not only this page"
        >
          {exporting ? "Exporting…" : "Export CSV"}
        </button>
      </div>

      {error && <p className="error" role="alert">{error}</p>}

      <div className="table-wrap" aria-busy={loading}>
        <table>
          <thead>
            <tr>
              <th>Company</th>
              <th>Website</th>
              <th>Emails</th>
              <th>Phones</th>
              <th>Added</th>
            </tr>
          </thead>
          <tbody>
            {data.items.map((company) => (
              <tr key={company.id}>
                <td>
                  <button className="link" onClick={() => onSelect(company.id)}>
                    {company.name || company.domain || `Company ${company.id}`}
                  </button>
                </td>
                <td>
                  <SafeLink url={company.website_url}>{company.domain}</SafeLink>
                </td>
                <td>{company.email_count}</td>
                <td>{company.phone_count}</td>
                <td>{new Date(company.created_at).toLocaleDateString()}</td>
              </tr>
            ))}
            {!loading && data.items.length === 0 && (
              <tr>
                <td colSpan={5} className="empty">
                  {search || emailFilter
                    ? "No companies match your filters."
                    : "No companies yet. Start a scraping job above."}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="pager">
        <button disabled={page <= 1} onClick={() => setPage(page - 1)}>
          ← Previous
        </button>
        <span>
          Page {page} of {totalPages} · {data.total.toLocaleString()}{" "}
          {data.total === 1 ? "company" : "companies"}
        </span>
        <button disabled={page >= totalPages} onClick={() => setPage(page + 1)}>
          Next →
        </button>
      </div>
    </div>
  );
}
