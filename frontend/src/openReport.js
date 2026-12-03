import axios from 'axios';
import { API_BASE } from './config';

/**
 * Fetches the HTML similarity report (the request carries the JWT) and shows it in a new tab.
 * The tab is opened first, inside the click handler, so popup blockers allow it.
 * Resolves with a success message; rejects with the axios error (body parsed to JSON when possible).
 */
export async function openReportInNewTab(newSubmissionId, oldSubmissionId) {
  const tab = window.open('', '_blank');
  try {
    const res = await axios.get(
      `${API_BASE}/api/ta/report/${newSubmissionId}/${oldSubmissionId}`,
      { responseType: 'text', transformResponse: (d) => d }
    );
    const url = URL.createObjectURL(new Blob([res.data], { type: 'text/html' }));
    if (tab) tab.location.href = url;
    else window.open(url, '_blank');
    return 'Report opened in a new tab.';
  } catch (err) {
    if (tab) tab.close();
    try {
      err.response.data = JSON.parse(err.response.data);
    } catch (_) {
      /* body was not JSON */
    }
    throw err;
  }
}
