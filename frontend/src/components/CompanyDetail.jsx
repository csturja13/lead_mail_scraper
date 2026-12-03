import { useEffect, useState } from "react";
import { deleteCompany, errorMessage, getCompany } from "../api";
import SafeLink from "./SafeLink";

function Field({ label, children }) {
  return (
    <div className="field">
      <dt>{label}</dt>
      <dd>{children || <span className="muted">—</span>}</dd>
    </div>
  );
}

export default function CompanyDetail({ companyId, onClose, onDeleted }) {
  const [company, setCompany] = useState(null);
  const [error, setError] = useState(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    let ignore = false;
    getCompany(companyId)
      .then((data) => !ignore && setCompany(data))
      .catch((err) => !ignore && setError(errorMessage(err)));
    return () => {
      ignore = true;
    };
  }, [companyId]);

  // Close with the Escape key.
  useEffect(() => {
    const onKey = (event) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  async function handleDelete() {
    if (!window.confirm("Delete this company and all its contacts?")) return;
    setDeleting(true);
    try {
      await deleteCompany(companyId);
      onDeleted();
    } catch (err) {
      setError(errorMessage(err));
      setDeleting(false);
    }
  }

  return (
    <div className="overlay" onClick={onClose}>
      <div
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-label="Company details"
        onClick={(e) => e.stopPropagation()}
      >
        <button className="close" onClick={onClose} aria-label="Close">×</button>
        {error && <p className="error" role="alert">{error}</p>}
        {!company && !error && <p>Loading…</p>}
        {company && (
          <>
            <h2>{company.name || company.domain}</h2>
            <dl>
              <Field label="Website">
                <SafeLink url={company.website_url} />
              </Field>
              <Field label="Description">{company.description}</Field>
              <Field label="Industry">{company.industry}</Field>
              <Field label="Address">{company.address}</Field>
              <Field label="Location">{company.location}</Field>
              <Field label="Contact page">
                <SafeLink url={company.contact_page_url} />
              </Field>
              <Field label="About page">
                <SafeLink url={company.about_page_url} />
              </Field>
              <Field label="Source URL">
                <SafeLink url={company.source_url} />
              </Field>
            </dl>

            <h3>Emails ({company.emails.length})</h3>
            {company.emails.length === 0 && <p className="muted">None found.</p>}
            <ul>
              {company.emails.map((e) => (
                <li key={e.email}>
                  {e.email} <span className="muted">· found on </span>
                  <SafeLink url={e.source_url}>page</SafeLink>
                </li>
              ))}
            </ul>

            <h3>Phone numbers ({company.phones.length})</h3>
            {company.phones.length === 0 && <p className="muted">None found.</p>}
            <ul>
              {company.phones.map((p) => (
                <li key={p.phone}>
                  {p.phone} <span className="muted">· found on </span>
                  <SafeLink url={p.source_url}>page</SafeLink>
                </li>
              ))}
            </ul>

            <h3>Social links ({company.social_links.length})</h3>
            {company.social_links.length === 0 && <p className="muted">None found.</p>}
            <ul>
              {company.social_links.map((s) => (
                <li key={s.url}>
                  <strong>{s.platform}</strong> <SafeLink url={s.url} />
                </li>
              ))}
            </ul>

            <div className="actions">
              <button className="danger" onClick={handleDelete} disabled={deleting}>
                {deleting ? "Deleting…" : "Delete company"}
              </button>
              <button onClick={onClose}>Close</button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
