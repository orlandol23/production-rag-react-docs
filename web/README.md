# Trace viewer

Follow one recorded question through the pipeline: how each search ranked every candidate, what the
reranker kept, whether the confidence gate let the question through, what the model wrote and what
the support check said about each sentence.

React 19, strict TypeScript and Vite. The page is static: it needs no server, model or login.

```bash
npm ci
npm run dev        # http://localhost:5173
npm test           # component and data tests
npm run build && npm run e2e   # layout, accessibility, keyboard and load time, in Chrome
```

## Where the data comes from

`src/traces/` is generated from the recordings in `results/answers/`:

```bash
python -m evals.export_traces --variant neighbours_eight --questions v2-20 v2-39 v1-q03 v2-16 v2-36 v2-28 \
  v2-27 v1-oos1 v1-oos2 v2-22 v2-45 v2-48
```

`neighbours_eight` is the default configuration. The export runs the project's own support check, so
the page never holds a second implementation of a rule. The questions were chosen to show each outcome, failures included, not the best answers.
Question set v2 is still pending human review; the page shows what the system did, not a grade.
