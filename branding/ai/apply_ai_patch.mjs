#!/usr/bin/env node
/**
 * DocSort classifier patch (build-time).
 *
 * Applied inside the classifier image on top of the official
 * clusterzx/paperless-ai dist files. It makes the document-type decision:
 *   - non-empty and limited to the allowed enum at the JSON-schema level;
 *   - independent of the original file name;
 *   - based on a smart excerpt (head + keyword-rich middle + tail) of long
 *     documents instead of a head-only truncation.
 */
import fs from 'node:fs';
import path from 'node:path';

const root = process.argv[2] || '/app/dist';
const promptPath = path.join(root, 'server/processing/prompt.js');
const tokensPath = path.join(root, 'server/ai/tokens.js');

function replaceExact(text, from, to, label, expected = 1) {
  const occurrences = text.split(from).length - 1;
  if (occurrences !== expected) {
    throw new Error(`[docsort-ai] ${label}: expected ${expected} occurrence(s), found ${occurrences}`);
  }
  return text.split(from).join(to);
}

// --- prompt.js -------------------------------------------------------------
let prompt = fs.readFileSync(promptPath, 'utf8');
if (prompt.includes('[docsort-ai] smart excerpt')) {
  console.log('[docsort-ai] already patched');
  process.exit(0);
}

prompt = replaceExact(
  prompt,
  "enum: [...allowed, ''], description: 'Type of the document'",
  "enum: [...allowed], description: 'Type of the document'",
  'document_type enum must not allow an empty string',
);

prompt = replaceExact(
  prompt,
  "'- Use an empty string for values that cannot be determined. Never ask questions.',",
  "'- Use an empty string only for optional text values that cannot be determined (never for document_type). Never ask questions.',",
  'empty-string rule',
);

prompt = replaceExact(
  prompt,
  'lines.push(`- document_type: ONLY use one of: ${joinLimited(types, MAX_LIST_TOKENS / 2)} (empty string if none fits)`);',
  'lines.push(`- document_type: REQUIRED and MUST be exactly one of: ${joinLimited(types, MAX_LIST_TOKENS / 2)}. Never return an empty string, a translated label or a new type: choose the closest allowed type by the document\\u2019s meaning.`);',
  'document_type output instruction',
);

prompt = replaceExact(
  prompt,
  "import { estimateTokens, truncateToTokens } from '../ai/tokens.js';",
  "import { estimateTokens, truncateToTokens, buildSmartExcerpt } from '../ai/tokens.js';",
  'tokens import',
);

prompt = replaceExact(
  prompt,
  "    const header = `Today's date: ${opts.today ?? localDate()}\\n${opts.filename ? `Original file name: ${opts.filename}\\n` : ''}\\n`;",
  "    // [docsort-ai] smart excerpt: file name is intentionally omitted from the prompt.\n    const header = `Today's date: ${opts.today ?? localDate()}\\n`;",
  'header without filename',
);

prompt = replaceExact(
  prompt,
  'const { text, truncated } = truncateToTokens(content, Math.floor(budget * 0.95));',
  'const { text, truncated } = buildSmartExcerpt(content, Math.floor(budget * 0.95)); // [docsort-ai] smart excerpt',
  'analysis prompt truncation',
);

// --- tokens.js -------------------------------------------------------------
let tokens = fs.readFileSync(tokensPath, 'utf8');
if (!tokens.includes('function suffixToTokens')) {
  const appendix = `

/** [docsort-ai] smart excerpt support ------------------------------------- */
const EXCERPT_MARK = '\\n[…\\n';
const EXCERPT_KEYWORDS = /(итог|всего|сумм|стоимост|стоим|цена|ндс|оплат|счёт|счет|инвойс|invoice|total|amount|subtotal|vat|период|выручк|прибыл|расход|результат|вывод|заключен|показател|предмет|договор|соглашен|обяз|подпис|срок|банк|бик|инн|кпп|расч[её]тн|фактур|report|отч[её]т|statement|balance|приложение|спецификац|agreement|contract)/gi;

/** Last roughly maxTokens tokens, starting at a word boundary. */
function suffixToTokens(text, maxTokens) {
  if (maxTokens <= 0)
    return { text: '', start: text.length };
  let sum = 0;
  let start = text.length;
  for (let i = text.length - 1; i >= 0; i--) {
    sum += cost(text.charCodeAt(i));
    if (round(sum) > maxTokens) {
      start = i + 1;
      break;
    }
    start = i;
  }
  if (start === 0)
    return { text, start: 0 };
  if (start >= text.length)
    return { text: '', start: text.length };
  let c = text.charCodeAt(start);
  if (c >= 0xdc00 && c < 0xe000)
    start++;
  // Move to the next whitespace so words are not cut in half.
  let j = start;
  const limit = Math.min(text.length, start + 160);
  while (j < limit && !/\\s/.test(text[j]))
    j++;
  if (j < limit)
    start = j + 1;
  return { text: text.slice(start), start };
}

function scoreExcerptLine(line) {
  const keys = line.match(EXCERPT_KEYWORDS);
  const digits = (line.match(/\\d/g) || []).length;
  return (keys ? keys.length : 0) * 5 + Math.min(digits, 12);
}

/**
 * Fit text into maxTokens. Short texts pass through untouched.
 * Long texts keep the head (~50%), the tail (~28%) and, from the omitted
 * middle, the most informative lines (~22%, totals/amounts/parties/etc.).
 */
export function buildSmartExcerpt(text, maxTokens) {
  if (maxTokens <= 0)
    return { text: '', truncated: text.length > 0 };
  const whole = truncateToTokens(text, maxTokens);
  if (!whole.truncated)
    return whole;

  const markerCost = estimateTokens(EXCERPT_MARK);
  // Safety margin for rounding and separators.
  const available = maxTokens - markerCost * 2 - 24;
  if (available < 96)
    return whole;

  const headBudget = Math.max(32, Math.floor(available * 0.50));
  const midBudget = Math.floor(available * 0.22);
  const tailBudget = Math.max(16, available - headBudget - midBudget);

  const head = truncateToTokens(text, headBudget).text.trimEnd();
  const tailInfo = suffixToTokens(text, tailBudget);
  const tail = tailInfo.text.trimStart();

  let middle = '';
  const headEnd = head.length;
  if (midBudget > 24 && tailInfo.start > headEnd + 16) {
    const slice = text.slice(headEnd, tailInfo.start);
    const lines = slice.split('\\n');
    const candidates = [];
    lines.forEach((raw, idx) => {
      const line = raw.trim();
      if (line.length < 2)
        return;
      candidates.push({ idx, line, score: scoreExcerptLine(line) });
    });
    const informative = candidates.filter((c) => c.score > 0);
    if (informative.length)
      informative.sort((a, b) => (b.score - a.score) || (a.idx - b.idx));

    const picked = [];
    let remaining = midBudget;
    const pool = [...informative, ...candidates.filter((c) => c.score === 0)];
    for (const item of pool) {
      if (remaining < 8)
        break;
      let line = item.line;
      const costOf = estimateTokens(line) + 1;
      if (costOf > remaining) {
        if (!informative.length && picked.length === 0) {
          line = truncateToTokens(line, Math.max(1, remaining - 1)).text.trimEnd();
        } else {
          continue;
        }
      }
      const used = estimateTokens(line) + 1;
      if (used > remaining || used < 3)
        continue;
      picked.push({ idx: item.idx, text: line });
      remaining -= used;
      // Informative lines alone are enough once the budget is used; if there
      // are very few informative lines, allow a little plain context around.
      if (!informative.length && picked.length >= 3)
        break;
    }
    picked.sort((a, b) => a.idx - b.idx);
    middle = picked.map((p) => p.text).join('\\n');
  }

  const compose = () => head + (middle ? EXCERPT_MARK + middle : '') + (tail ? EXCERPT_MARK + tail : '');
  let out = compose();
  // Very rare rounding overshoot: trim the middle first, then the tail.
  for (let attempt = 0; attempt < 3 && estimateTokens(out) > maxTokens; attempt++) {
    const over = estimateTokens(out) - maxTokens + 2;
    if (middle) {
      middle = truncateToTokens(middle, Math.max(0, estimateTokens(middle) - over)).text.trimEnd();
      out = compose();
    } else if (tail) {
      const shrunk = suffixToTokens(text, Math.max(0, estimateTokens(tail) - over));
      out = head + EXCERPT_MARK + shrunk.text.trimStart();
    } else {
      out = truncateToTokens(out, maxTokens).text;
    }
  }
  return { text: out, truncated: true };
}
`;
  tokens = tokens.replace(/\n?\/\/# sourceMappingURL=tokens\.js\.map\s*$/, '') + appendix + '\n//# sourceMappingURL=tokens.js.map\n';
}

fs.writeFileSync(promptPath, prompt, 'utf8');
fs.writeFileSync(tokensPath, tokens, 'utf8');
console.log('[docsort-ai] patched prompt.js and tokens.js');
