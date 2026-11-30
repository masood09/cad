// The Part listing (parts.json, rewritten by `cadgate view`, every `cadgate check` and `just clean`), shared by the index and the Part page.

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

/** Show a Part's Verdict, or "not checked" / "report unreadable", on a badge element; its CSS class follows it. */
export function showVerdict(badge, verdict) {
  badge.textContent = verdict.toUpperCase();
  badge.className = `badge ${verdict.replace(/\s+/g, "-")}`;
}
