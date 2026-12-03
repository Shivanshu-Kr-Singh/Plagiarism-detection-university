import axios from 'axios';
import { API_BASE } from './config';

const fileNameFrom = (disposition, fallback) => {
  const match = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(disposition || '');
  return match ? decodeURIComponent(match[1]) : fallback;
};

const readText = (blob) => (typeof blob.text === 'function'
  ? blob.text()
  : new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = reject;
    reader.readAsText(blob);
  }));

/** Error responses arrive as a Blob because of responseType 'blob'; turn them back into a message. */
const messageFrom = async (err) => {
  const data = err.response?.data;
  if (data instanceof Blob) {
    try {
      return JSON.parse(await readText(data)).detail || 'Could not open the file.';
    } catch (_) {
      return 'Could not open the file.';
    }
  }
  return data?.detail || 'Could not open the file.';
};

/**
 * Fetches a submitted file (the request carries the JWT) and shows it to the user:
 * text, code and PDF open in a new tab, anything else (Word documents) downloads.
 * Resolves with a short message and rejects with an Error whose message is safe to show.
 */
export async function openSubmissionFile(submissionId) {
  const tab = window.open('', '_blank'); // opened inside the click, so popup blockers allow it
  try {
    const res = await axios.get(`${API_BASE}/api/ta/submission-file/${submissionId}`, { responseType: 'blob' });
    const type = res.headers['content-type'] || '';
    const disposition = res.headers['content-disposition'] || '';
    const url = URL.createObjectURL(new Blob([res.data], { type: type.split(';')[0] }));
    const viewable = !/attachment/i.test(disposition) && (type.startsWith('text/') || type.includes('pdf'));
    if (viewable) {
      if (tab) tab.location.href = url;
      else window.open(url, '_blank');
      return 'File opened in a new tab.';
    }
    if (tab) tab.close();
    const link = document.createElement('a');
    link.href = url;
    link.download = fileNameFrom(disposition, `submission-${submissionId}`);
    document.body.appendChild(link);
    link.click();
    link.remove();
    return 'File downloaded.';
  } catch (err) {
    if (tab) tab.close();
    throw new Error(await messageFrom(err));
  }
}
