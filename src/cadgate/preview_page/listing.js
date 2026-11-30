// The Part listing (parts.json, rewritten by `cadgate view`, every `cadgate check` and `just clean`), shared by the index and the Part page.

/** The listing, fetched fresh: a hand refresh after `just check` must show that check's result. */
export async function fetchListing() {
  const response = await fetch("parts.json", { cache: "no-store" });
  if (!response.ok) throw new Error(`parts.json: HTTP ${response.status}`);
  return response.json();
}

/** Show a Part's Verdict, or "not checked" / "report unreadable", on a badge element; its CSS class follows it. */
export function showGate(badge, gate) {
  badge.textContent = gate.toUpperCase();
  badge.className = `badge ${gate.replace(/\s+/g, "-")}`;
}
