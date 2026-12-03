// All communication with the FastAPI backend lives in this file.
import axios from "axios";

const client = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "http://127.0.0.1:8000",
  timeout: 15000,
});

export const startScrape = (payload) =>
  client.post("/api/scrape/start", payload).then((r) => r.data);

export const getJobStatus = (jobId) =>
  client.get(`/api/scrape/status/${jobId}`).then((r) => r.data);

export const getCompanies = (params, signal) =>
  client.get("/api/companies", { params, signal }).then((r) => r.data);

export const getCompany = (id) =>
  client.get(`/api/companies/${id}`).then((r) => r.data);

export const deleteCompany = (id) => client.delete(`/api/companies/${id}`);

// Downloads every company matching the filters (not just the current page).
export const exportCsv = (params) =>
  client
    .get("/api/export/csv", { params, responseType: "blob", timeout: 60000 })
    .then((r) => r.data)
    .catch(async (error) => {
      // A "blob" download also returns error messages as a blob.
      // Read the JSON text out of it so errorMessage() can show it.
      if (error.response?.data instanceof Blob) {
        try {
          error.response.data = JSON.parse(await error.response.data.text());
        } catch {
          /* keep the original error */
        }
      }
      throw error;
    });

export const getStats = () =>
  client.get("/api/dashboard/stats").then((r) => r.data);

// Turns any error into one readable sentence.
export function errorMessage(error) {
  if (axios.isCancel(error)) return null; // we cancelled it ourselves
  if (!error.response) {
    return "Cannot reach the backend. Is it running at http://127.0.0.1:8000?";
  }
  const detail = error.response.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    // FastAPI validation errors: [{ msg: "..." }, ...]
    return detail.map((d) => d.msg.replace(/^Value error, /, "")).join("; ");
  }
  return `Request failed (${error.response.status})`;
}
