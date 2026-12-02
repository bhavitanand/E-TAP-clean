/** The file name for a downloaded report. Kept apart from the PDF code so the download button can use it without loading that code. */
export function getReportFilename(data) {
  const base =
    (data && (data.email_id || data.email?.message_id || data.email?.subject)) || 'report';
  const cleaned = String(base)
    .replace(/^urn:uuid:/i, '')
    .replace(/[^a-zA-Z0-9-_]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .slice(0, 48);
  return `threat-report-${cleaned || 'unknown'}.pdf`;
}
