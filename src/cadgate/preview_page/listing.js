// The Part listing (parts.json, rewritten by every `cadgate view`, `cadgate check` and `cadgate clean`),
// read by both pages: the list of Parts and each Part's own page.

/**
 * The listing, fetched fresh: a hand refresh after `just check` must show that check's Verdict.
 * Throws an Error whose message is ready to show: "Could not read the Part listing (...)".
 */
export async function fetchListing() {
  try {
    const response = await fetch("parts.json", { cache: "no-store" });
    if (!response.ok) throw new Error(`parts.json: HTTP ${response.status}`);
    return await response.json();
  } catch (error) {
    throw new Error(`Could not read the Part listing (${error.message}).`);
  }
}

/**
 * Show a listing entry's `gate` on a badge element: a Verdict (PASS / FAIL / INCONCLUSIVE), or
 * "not checked" / "report unreadable" when there is none. Its CSS class follows the value.
 */
export function showGateBadge(badge, gate) {
  badge.textContent = gate.toUpperCase();
  badge.className = `badge ${gate.replace(/\s+/g, "-")}`;
}
