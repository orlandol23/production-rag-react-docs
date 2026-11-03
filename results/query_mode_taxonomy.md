# Query taxonomy by retrieval mode

32 queries, `structure` chunks. Best mode = highest MRR@5 within the class.
`weighted_0.8` uses an alpha tuned on these same queries (in-sample).

## Classes

| Class | Definition | Queries |
|---|---|---|
| identifier | Bare API name or code token, little or no natural language | 11 |
| identifier_in_context | Natural-language question built around an identifier | 3 |
| shared_vocabulary | Natural language that reuses the key terms of the answering page | 12 |
| user_wording | Describes a goal or symptom in the user's own words; the page uses different terms | 5 |
| broad_topic | Asks about a whole area; several pages are partly relevant | 1 |

## Mode performance per class (MRR@5, hit@1/n)

| Class | n | dense | bm25 | rrf | weighted_0.8 | Best mode |
|---|---|---|---|---|---|---|
| identifier | 11 | 0.712 (6/11) | 0.803 (8/11) | 0.795 (7/11) | 0.795 (7/11) | bm25 |
| identifier_in_context | 3 | 0.833 (2/3) | 0.611 (1/3) | 0.667 (1/3) | 0.833 (2/3) | dense, weighted_0.8 |
| shared_vocabulary | 12 | 0.743 (7/12) | 0.785 (8/12) | 0.917 (10/12) | 0.903 (10/12) | rrf |
| user_wording | 5 | 0.367 (1/5) | 0.107 (0/5) | 0.200 (0/5) | 0.307 (0/5) | dense |
| broad_topic | 1 | 0.333 (0/1) | 0.500 (0/1) | 0.500 (0/1) | 0.500 (0/1) | bm25, rrf, weighted_0.8 |

## Per query

| Query | Class | dense | bm25 | rrf | weighted_0.8 |
|---|---|---|---|---|---|
| q01 How do I make a component remember a value between renders? | user_wording | 1 | 5 | 4 | 3 |
| q02 useEffect cleanup function | identifier_in_context | 2 | 1 | 1 | 1 |
| q03 Why does my counter only go up by one when I call setCount three times? | user_wording | 2 | MISS | MISS | 2 |
| q04 How do I focus a text input programmatically? | shared_vocabulary | 1 | 1 | 1 | 1 |
| q05 How to avoid prop drilling? | shared_vocabulary | 1 | 1 | 1 | 1 |
| q06 key prop when rendering an array | identifier_in_context | 1 | 2 | 2 | 1 |
| q07 Show a button only if the user is logged in | user_wording | MISS | MISS | MISS | MISS |
| q08 Copy an object before changing a nested field in state | shared_vocabulary | 2 | 1 | 1 | 1 |
| q09 Add an item to a list in state without mutating it | shared_vocabulary | 3 | 1 | 1 | 1 |
| q10 My effect re-runs on every render because an object is in the dependency array | shared_vocabulary | 1 | 3 | 2 | 1 |
| q11 Should I compute derived data inside an effect? | shared_vocabulary | 4 | 3 | 1 | 2 |
| q12 Two components need to always show the same value | user_wording | MISS | MISS | 4 | 5 |
| q13 useReducer | identifier | 1 | 1 | 1 | 1 |
| q14 Share stateful logic between components without copying code | shared_vocabulary | 1 | 1 | 1 | 1 |
| q15 Store a timeout ID without causing a re-render | shared_vocabulary | 1 | 1 | 1 | 1 |
| q16 Why does my input lose its value when I switch tabs in the UI? | user_wording | 3 | 3 | 2 | 2 |
| q17 How do I type component props with TypeScript? | shared_vocabulary | 1 | 2 | 1 | 1 |
| q18 Is it okay to change a variable outside the component while rendering? | shared_vocabulary | 3 | 1 | 1 | 1 |
| q19 useEffectEvent | identifier | 1 | 1 | 1 | 1 |
| q20 When does React actually update the DOM after a state change? | shared_vocabulary | 2 | 4 | 2 | 3 |
| q21 How to manage complex state across the whole app | broad_topic | 3 | 2 | 2 | 2 |
| q22 Use React in an existing website without rewriting it | shared_vocabulary | 1 | 1 | 1 | 1 |
| q23 flushSync | identifier | 3 | 1 | 1 | 1 |
| q24 useImperativeHandle | identifier | 2 | 1 | 1 | 1 |
| q25 StrictMode runs my effect twice in development | identifier_in_context | 1 | 3 | 2 | 2 |
| q26 useSyncExternalStore | identifier | 2 | 2 | 2 | 2 |
| q27 useMemo | identifier | 1 | 1 | 2 | 2 |
| q28 useImmer | identifier | 2 | 1 | 1 | 1 |
| q29 createContext | identifier | 1 | 3 | 2 | 2 |
| q30 e.stopPropagation() | identifier | 1 | 1 | 1 | 1 |
| q31 e.preventDefault() | identifier | 1 | 1 | 1 | 1 |
| q32 className | identifier | MISS | MISS | 4 | 4 |
