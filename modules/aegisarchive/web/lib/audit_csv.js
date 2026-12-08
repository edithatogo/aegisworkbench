/* Shared audit CSV serialization. Licensed under Apache-2.0. */
(function(root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.AuditCSV = factory();
}(typeof self !== 'undefined' ? self : this, function() {
  'use strict';
  function cell(value) {
    const data = typeof value === 'string' && /^\s*[=+\-@]/.test(value) ? "'" + value : value;
    return '"' + String(data ?? '').replaceAll('"', '""') + '"';
  }
  function serialize(events) {
    const fields = ['timestamp', 'status', 'latency_ms', 'size_bytes', 'mimeType', 'digest', 'isRevisit', 'url'];
    const output = ['Timestamp,Status,LatencyMs,SizeBytes,MimeType,Digest,IsRevisit,URI'];
    for (const event of events) output.push(fields.map(field => cell(event[field])).join(','));
    return output.join('\r\n') + '\r\n';
  }
  return {serialize};
}));
