// Scraped data is untrusted. A link such as "javascript:..." could run code,
// so only http(s) addresses become clickable. Anything else is plain text.
export default function SafeLink({ url, children }) {
  if (!url) return <span className="muted">—</span>;

  let safe = false;
  try {
    safe = ["http:", "https:"].includes(new URL(url).protocol);
  } catch {
    safe = false;
  }
  if (!safe) return <span>{children || url}</span>;

  return (
    <a href={url} target="_blank" rel="noopener noreferrer">
      {children || url}
    </a>
  );
}
