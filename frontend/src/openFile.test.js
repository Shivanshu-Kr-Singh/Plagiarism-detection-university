import axios from 'axios';
import { openSubmissionFile } from './openFile';

jest.mock('axios');

let tab;
beforeEach(() => {
  tab = { location: { href: '' }, close: jest.fn() };
  window.open = jest.fn(() => tab);
  URL.createObjectURL = jest.fn(() => 'blob:fake-url');
});

const reply = (type, disposition, data = 'content') => ({
  data: new Blob([data], { type }),
  headers: { 'content-type': type, 'content-disposition': disposition },
});

test('text files open in the tab that was opened during the click', async () => {
  axios.get.mockResolvedValue(reply('text/plain; charset=utf-8', 'inline; filename="paper.txt"'));

  await expect(openSubmissionFile(7)).resolves.toMatch(/new tab/);

  expect(axios.get).toHaveBeenCalledWith(expect.stringContaining('/api/ta/submission-file/7'), { responseType: 'blob' });
  expect(window.open).toHaveBeenCalledTimes(1);
  expect(tab.location.href).toBe('blob:fake-url');
});

test('PDFs open in a tab too', async () => {
  axios.get.mockResolvedValue(reply('application/pdf', 'inline; filename="paper.pdf"'));
  await openSubmissionFile(7);
  expect(tab.location.href).toBe('blob:fake-url');
});

test('Word documents are downloaded with their own file name and the spare tab is closed', async () => {
  axios.get.mockResolvedValue(reply('application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'attachment; filename="essay.docx"'));
  const click = jest.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});

  await expect(openSubmissionFile(7)).resolves.toMatch(/downloaded/);

  expect(click).toHaveBeenCalled();
  expect(tab.close).toHaveBeenCalled();
  click.mockRestore();
});

test('a server error becomes a readable message instead of failing silently', async () => {
  const body = new Blob([JSON.stringify({ detail: 'The file is no longer available on the server.' })], { type: 'application/json' });
  axios.get.mockRejectedValue({ response: { data: body } });

  await expect(openSubmissionFile(7)).rejects.toThrow('The file is no longer available on the server.');
  expect(tab.close).toHaveBeenCalled();
});

test('an access error is passed on', async () => {
  const body = new Blob([JSON.stringify({ detail: 'You do not have access to this course.' })], { type: 'application/json' });
  axios.get.mockRejectedValue({ response: { data: body } });
  await expect(openSubmissionFile(7)).rejects.toThrow('You do not have access to this course.');
});

test('a network failure still gives a message', async () => {
  axios.get.mockRejectedValue(new Error('Network Error'));
  await expect(openSubmissionFile(7)).rejects.toThrow('Could not open the file.');
});
