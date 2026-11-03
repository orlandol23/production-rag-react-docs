# Chunk validation report

Reject: breaks grounding or exceeds 254 tokens. Flag: under 8 tokens.

| Strategy | Records | Rejected | Flagged | Issue codes |
|---|---|---|---|---|
| fixed | 2374 | 65 | 0 | over_model_limit=65 |
| recursive | 2770 | 0 | 3 | too_small=3 |
| structure | 2889 | 0 | 5 | too_small=5 |

## Examples from the real corpus

- `conditional-rendering::fixed::002` (259 tokens): reject over_model_limit: 259 tokens > 254: would be silently truncated
- `escape-hatches::fixed::038` (272 tokens): reject over_model_limit: 272 tokens > 254: would be silently truncated
- `referencing-values-with-refs::recursive::011` (6 tokens): flag too_small: 6 tokens: likely a heading with no content
- `describing-the-ui::structure::028` (5 tokens): flag too_small: 5 tokens: likely a heading with no content
