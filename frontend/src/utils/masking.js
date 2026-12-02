/**
 * Mask sensitive financial identifiers for graph node display (rules.md §19).
 * - phone: keep first 2 and last 3 digits
 * - upi: keep first 2 characters of local part plus @handle
 * - bank_account: keep last 4 characters
 */
export function maskIdentifier(type, value) {
  if (value === null || value === undefined) return '';
  const str = String(value).trim();
  if (!str) return '';

  const kind = String(type || '').toLowerCase();

  if (kind === 'phone') {
    if (str.length <= 5) return str;
    const maskedLen = Math.max(3, str.length - 5);
    return `${str.slice(0, 2)}${'*'.repeat(maskedLen)}${str.slice(-3)}`;
  }

  if (kind === 'upi') {
    const atIdx = str.indexOf('@');
    if (atIdx === -1) {
      return str.length > 2 ? `${str.slice(0, 2)}***` : str;
    }
    const local = str.slice(0, atIdx);
    const handle = str.slice(atIdx);
    return `${local.slice(0, 2)}***${handle}`;
  }

  if (kind === 'bank_account') {
    if (str.length <= 4) return str;
    const maskedLen = Math.max(4, str.length - 4);
    return `${'*'.repeat(maskedLen)}${str.slice(-4)}`;
  }

  return str;
}

export function extractNodeRawValue(node) {
  if (!node) return '';
  if (node.value) return String(node.value);
  if (node.label) {
    const rawLabel = String(node.label);
    const colonIdx = rawLabel.indexOf(':');
    if (colonIdx !== -1) {
      return rawLabel.slice(colonIdx + 1).trim();
    }
    return rawLabel;
  }
  return node.id ? String(node.id) : '';
}

export function getMaskedNodeLabel(node) {
  if (!node) return '';
  if (node.type === 'case') {
    return node.label || `Case #${String(node.id || '').slice(0, 8)}`;
  }
  const entType = node.entity_type || node.type || 'entity';
  const rawVal = extractNodeRawValue(node);
  return `${String(entType).toUpperCase()}: ${maskIdentifier(entType, rawVal)}`;
}
