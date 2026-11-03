# Hybrid search evaluation

`structure` chunks, 32 gold queries, docs ranked by best chunk.

## Main comparison

| Mode | hit@1 | hit@5 | MRR@5 |
|---|---|---|---|
| dense | 16/32 | 29/32 | 0.669 |
| bm25 | 17/32 | 28/32 | 0.660 |
| rrf | 18/32 | 30/32 | 0.727 |
| weighted a=0.8 | 19/32 | 31/32 | 0.754 |

Best alpha by MRR@5: 0.8 (in-sample, optimistic).

## Alpha sweep (weighted)

| Mode | hit@1 | hit@5 | MRR@5 |
|---|---|---|---|
| weighted a=0.0 | 17/32 | 28/32 | 0.660 |
| weighted a=0.1 | 17/32 | 28/32 | 0.668 |
| weighted a=0.2 | 18/32 | 28/32 | 0.689 |
| weighted a=0.3 | 19/32 | 28/32 | 0.707 |
| weighted a=0.4 | 18/32 | 29/32 | 0.697 |
| weighted a=0.5 | 17/32 | 29/32 | 0.696 |
| weighted a=0.6 | 18/32 | 30/32 | 0.720 |
| weighted a=0.7 | 18/32 | 31/32 | 0.732 |
| weighted a=0.8 | 19/32 | 31/32 | 0.754 |
| weighted a=0.9 | 17/32 | 31/32 | 0.722 |
| weighted a=1.0 | 16/32 | 29/32 | 0.669 |

## Per query

| Query | Type | Dense | BM25 | RRF |
|---|---|---|---|---|
| q01 How do I make a component remember a value between renders? | paraphrase | 1 | 5 | 4 |
| q02 useEffect cleanup function | exact_term | 2 | 1 | 1 |
| q03 Why does my counter only go up by one when I call setCount three times? | paraphrase | 2 | MISS | MISS |
| q04 How do I focus a text input programmatically? | paraphrase | 1 | 1 | 1 |
| q05 How to avoid prop drilling? | paraphrase | 1 | 1 | 1 |
| q06 key prop when rendering an array | exact_term | 1 | 2 | 2 |
| q07 Show a button only if the user is logged in | paraphrase | MISS | MISS | MISS |
| q08 Copy an object before changing a nested field in state | paraphrase | 2 | 1 | 1 |
| q09 Add an item to a list in state without mutating it | paraphrase | 3 | 1 | 1 |
| q10 My effect re-runs on every render because an object is in the dependency array | deep_detail | 1 | 3 | 2 |
| q11 Should I compute derived data inside an effect? | paraphrase | 4 | 3 | 1 |
| q12 Two components need to always show the same value | paraphrase | MISS | MISS | 4 |
| q13 useReducer | exact_term | 1 | 1 | 1 |
| q14 Share stateful logic between components without copying code | paraphrase | 1 | 1 | 1 |
| q15 Store a timeout ID without causing a re-render | paraphrase | 1 | 1 | 1 |
| q16 Why does my input lose its value when I switch tabs in the UI? | paraphrase | 3 | 3 | 2 |
| q17 How do I type component props with TypeScript? | paraphrase | 1 | 2 | 1 |
| q18 Is it okay to change a variable outside the component while rendering? | paraphrase | 3 | 1 | 1 |
| q19 useEffectEvent | exact_term | 1 | 1 | 1 |
| q20 When does React actually update the DOM after a state change? | paraphrase | 2 | 4 | 2 |
| q21 How to manage complex state across the whole app | ambiguous | 3 | 2 | 2 |
| q22 Use React in an existing website without rewriting it | paraphrase | 1 | 1 | 1 |
| q23 flushSync | exact_term | 3 | 1 | 1 |
| q24 useImperativeHandle | exact_term | 2 | 1 | 1 |
| q25 StrictMode runs my effect twice in development | exact_term | 1 | 3 | 2 |
| q26 useSyncExternalStore | exact_term | 2 | 2 | 2 |
| q27 useMemo | exact_term | 1 | 1 | 2 |
| q28 useImmer | exact_term | 2 | 1 | 1 |
| q29 createContext | exact_term | 1 | 3 | 2 |
| q30 e.stopPropagation() | exact_term | 1 | 1 | 1 |
| q31 e.preventDefault() | exact_term | 1 | 1 | 1 |
| q32 className | exact_term | MISS | MISS | 4 |

## RRF vs dense

- DEGRADED q01 [paraphrase] `How do I make a component remember a value between renders?`: 1 -> 4
- IMPROVED q02 [exact_term] `useEffect cleanup function`: 2 -> 1
- DEGRADED q03 [paraphrase] `Why does my counter only go up by one when I call setCount three times?`: 2 -> MISS
- DEGRADED q06 [exact_term] `key prop when rendering an array`: 1 -> 2
- IMPROVED q08 [paraphrase] `Copy an object before changing a nested field in state`: 2 -> 1
- IMPROVED q09 [paraphrase] `Add an item to a list in state without mutating it`: 3 -> 1
- DEGRADED q10 [deep_detail] `My effect re-runs on every render because an object is in the dependency array`: 1 -> 2
- IMPROVED q11 [paraphrase] `Should I compute derived data inside an effect?`: 4 -> 1
- IMPROVED q12 [paraphrase] `Two components need to always show the same value`: MISS -> 4
- IMPROVED q16 [paraphrase] `Why does my input lose its value when I switch tabs in the UI?`: 3 -> 2
- IMPROVED q18 [paraphrase] `Is it okay to change a variable outside the component while rendering?`: 3 -> 1
- IMPROVED q21 [ambiguous] `How to manage complex state across the whole app`: 3 -> 2
- IMPROVED q23 [exact_term] `flushSync`: 3 -> 1
- IMPROVED q24 [exact_term] `useImperativeHandle`: 2 -> 1
- DEGRADED q25 [exact_term] `StrictMode runs my effect twice in development`: 1 -> 2
- DEGRADED q27 [exact_term] `useMemo`: 1 -> 2
- IMPROVED q28 [exact_term] `useImmer`: 2 -> 1
- DEGRADED q29 [exact_term] `createContext`: 1 -> 2
- IMPROVED q32 [exact_term] `className`: MISS -> 4
