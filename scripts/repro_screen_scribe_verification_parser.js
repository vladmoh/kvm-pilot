#!/usr/bin/env node
"use strict";

function parseJsonPayload(raw) {
  if (typeof raw !== "string") {
    return raw;
  }
  const trimmed = raw.trim();
  try {
    return JSON.parse(trimmed);
  } catch (error) {
    const unfenced = trimmed.replace(/^```json\s*/i, "").replace(/^```\s*/i, "").replace(/\s*```$/, "");
    try {
      return JSON.parse(unfenced);
    } catch (nestedError) {
      const firstBrace = unfenced.indexOf("{");
      const lastBrace = unfenced.lastIndexOf("}");
      if (firstBrace >= 0 && lastBrace > firstBrace) {
        return JSON.parse(unfenced.slice(firstBrace, lastBrace + 1));
      }
      throw nestedError;
    }
  }
}

function parseTaggedLines(raw) {
  const lines = String(raw || "").split(/\r?\n/);
  const result = {};
  for (const line of lines) {
    const match = line.match(/^\s*([A-Z_]+)\s*:\s*(.*)\s*$/);
    if (!match) {
      continue;
    }
    result[match[1]] = match[2];
  }
  return result;
}

function salvageVerificationPayload(raw) {
  const text = String(raw || "");
  const tagged = parseTaggedLines(text);
  if (Object.keys(tagged).length) {
    return {
      ok: /^true$/i.test(tagged.OK || ""),
      visible_excerpt: (tagged.VISIBLE_EXCERPT || "").replace(/\\n/g, "\n"),
      reason: tagged.REASON || "No reason returned."
    };
  }
  const okMatch = text.match(/["'\s{,]ok["'\s}]*:\s*(true|false)/i);
  const reasonMatch = text.match(/["'\s{,]reason["'\s}]*:\s*["']?([\s\S]*?)(?:["']\s*(?:,|\}|$)|$)/i);
  const excerptMatch = text.match(/["'\s{,]visible_excerpt["'\s}]*:\s*["']?([\s\S]*?)(?:["']\s*(?:,|\}|$)|$)/i);
  return {
    ok: okMatch ? /^true$/i.test(okMatch[1]) : false,
    visible_excerpt: excerptMatch ? excerptMatch[1].replace(/\\n/g, "\n").trim() : "",
    reason: reasonMatch ? reasonMatch[1].replace(/\\n/g, "\n").trim() : "Failed to parse verification response."
  };
}

function normalizeVerificationResult(payload, details) {
  const visibleExcerpt = payload && payload.visible_excerpt ? String(payload.visible_excerpt) : "";
  const reason = payload && payload.reason ? String(payload.reason) : "No reason returned.";
  let ok = Boolean(payload && payload.ok);
  const stage = details && details.stage ? String(details.stage) : "";
  const expectedLine = details && details.expectedLine ? String(details.expectedLine) : "";
  const evidenceText = `${visibleExcerpt}\n${reason}`.toLowerCase();
  if (!ok && expectedLine) {
    const normalizedExpectedLine = expectedLine.toLowerCase();
    if (
      evidenceText.includes(normalizedExpectedLine) &&
      (
        /exact expected line/.test(evidenceText) ||
        /contains the exact expected line/.test(evidenceText) ||
        /line appears/.test(evidenceText) ||
        /visible editor text contains/.test(evidenceText)
      )
    ) {
      ok = true;
    }
  }
  if (!ok && stage === "blank_editor") {
    if (
      /blank editor/.test(evidenceText) ||
      /completely empty/.test(evidenceText) ||
      /ready to receive typed content/.test(evidenceText) ||
      /new or blank file/.test(evidenceText) ||
      /ready for typing/.test(evidenceText)
    ) {
      ok = true;
    }
  }
  return { ok, visible_excerpt: visibleExcerpt, reason };
}

function normalizeComparableLine(text) {
  return String(text || "").replace(/\s+$/g, "");
}

function levenshteinDistance(left, right) {
  const a = normalizeComparableLine(left);
  const b = normalizeComparableLine(right);
  const rows = a.length + 1;
  const cols = b.length + 1;
  const matrix = Array.from({ length: rows }, () => new Array(cols).fill(0));
  for (let i = 0; i < rows; i += 1) matrix[i][0] = i;
  for (let j = 0; j < cols; j += 1) matrix[0][j] = j;
  for (let i = 1; i < rows; i += 1) {
    for (let j = 1; j < cols; j += 1) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      matrix[i][j] = Math.min(matrix[i - 1][j] + 1, matrix[i][j - 1] + 1, matrix[i - 1][j - 1] + cost);
    }
  }
  return matrix[a.length][b.length];
}

function lineLooksVerified(expectedLine, verification) {
  const expected = normalizeComparableLine(expectedLine);
  const observed = normalizeComparableLine(verification.visible_excerpt);
  if (!expected) return verification.ok;
  if (observed === expected) return true;
  if (!observed) return verification.ok;
  return levenshteinDistance(expected, observed) <= 1;
}

function parseVerification(raw, details) {
  try {
    return normalizeVerificationResult(parseJsonPayload(raw), details);
  } catch (error) {
    return normalizeVerificationResult(salvageVerificationPayload(raw), details);
  }
}

const cases = [
  {
    name: "valid_json",
    payload: "{\"ok\":true,\"visible_excerpt\":\"def main():\",\"reason\":\"Line is visible.\"}"
  },
  {
    name: "tagged_lines",
    payload: "OK: true\nVISIBLE_EXCERPT: def main():\\n    pass\nREASON: Editor looks correct."
  },
  {
    name: "unterminated_json_string",
    payload: "{\"ok\": false, \"visible_excerpt\": \"def main():\", \"reason\": \"The line is partly visible\nand the cursor overlaps it\""
  },
  {
    name: "fenced_but_malformed_json",
    payload: "```json\n{\"ok\":true,\"visible_excerpt\":\"from pathlib import Path\",\"reason\":\"Looks good\nwith a raw newline\"}\n```"
  },
  {
    name: "blank_editor_false_but_positive_reason",
    payload: "OK: false\nVISIBLE_EXCERPT: \nREASON: The editor is completely empty and ready to receive typed content, confirming a new or blank file is open.",
    details: { stage: "blank_editor" }
  },
  {
    name: "line_ocr_off_by_one_but_should_pass",
    payload: "OK: false\nVISIBLE_EXCERPT: class InputDeviceControlle:\nREASON: The visible line is misspelled and missing the final r in Controller.",
    details: { stage: "line_present", expectedLine: "class InputDeviceController:" }
  }
];

for (const testCase of cases) {
  console.log(`CASE ${testCase.name}`);
  try {
    const parsed = parseVerification(testCase.payload, testCase.details || {});
    console.log(JSON.stringify(parsed, null, 2));
    if (testCase.details && testCase.details.expectedLine) {
      console.log(JSON.stringify({ lineLooksVerified: lineLooksVerified(testCase.details.expectedLine, parsed) }, null, 2));
    }
  } catch (error) {
    console.error(`FAILED ${testCase.name}: ${error.message}`);
    process.exitCode = 1;
  }
}
