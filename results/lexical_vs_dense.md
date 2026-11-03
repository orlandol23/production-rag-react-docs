# Lexical (BM25) vs dense retrieval

Same `structure` chunks, docs ranked by best chunk, 32 gold queries.

| Mode | Query type | hit@1 | hit@5 | MRR@5 |
|---|---|---|---|---|
| dense | all | 16/32 | 29/32 | 0.669 |
| bm25 | all | 17/32 | 28/32 | 0.660 |
| dense | ambiguous | 0/1 | 1/1 | 0.333 |
| bm25 | ambiguous | 0/1 | 1/1 | 0.500 |
| dense | deep_detail | 1/1 | 1/1 | 1.000 |
| bm25 | deep_detail | 0/1 | 1/1 | 0.333 |
| dense | exact_term | 8/14 | 13/14 | 0.738 |
| bm25 | exact_term | 9/14 | 13/14 | 0.762 |
| dense | paraphrase | 7/16 | 14/16 | 0.609 |
| bm25 | paraphrase | 8/16 | 13/16 | 0.601 |

## Per query

| Query | Type | Dense | BM25 | Dense top doc | BM25 top doc |
|---|---|---|---|---|---|
| q01 How do I make a component remember a value between renders? | paraphrase | 1 | 5 | state-a-components-memory | referencing-values-with-refs |
| q02 useEffect cleanup function | exact_term | 2 | 1 | lifecycle-of-reactive-effects | synchronizing-with-effects |
| q03 Why does my counter only go up by one when I call setCount three times? | paraphrase | 2 | MISS | separating-events-from-effects | index |
| q04 How do I focus a text input programmatically? | paraphrase | 1 | 1 | manipulating-the-dom-with-refs | manipulating-the-dom-with-refs |
| q05 How to avoid prop drilling? | paraphrase | 1 | 1 | passing-data-deeply-with-context | passing-data-deeply-with-context |
| q06 key prop when rendering an array | exact_term | 1 | 2 | rendering-lists | describing-the-ui |
| q07 Show a button only if the user is logged in | paraphrase | MISS | MISS | index | passing-data-deeply-with-context |
| q08 Copy an object before changing a nested field in state | paraphrase | 2 | 1 | updating-arrays-in-state | updating-objects-in-state |
| q09 Add an item to a list in state without mutating it | paraphrase | 3 | 1 | adding-interactivity | updating-arrays-in-state |
| q10 My effect re-runs on every render because an object is in the dependency array | deep_detail | 1 | 3 | removing-effect-dependencies | synchronizing-with-effects |
| q11 Should I compute derived data inside an effect? | paraphrase | 4 | 3 | synchronizing-with-effects | removing-effect-dependencies |
| q12 Two components need to always show the same value | paraphrase | MISS | MISS | preserving-and-resetting-state | index |
| q13 useReducer | exact_term | 1 | 1 | extracting-state-logic-into-a-reducer | extracting-state-logic-into-a-reducer |
| q14 Share stateful logic between components without copying code | paraphrase | 1 | 1 | reusing-logic-with-custom-hooks | reusing-logic-with-custom-hooks |
| q15 Store a timeout ID without causing a re-render | paraphrase | 1 | 1 | referencing-values-with-refs | referencing-values-with-refs |
| q16 Why does my input lose its value when I switch tabs in the UI? | paraphrase | 3 | 3 | extracting-state-logic-into-a-reducer | extracting-state-logic-into-a-reducer |
| q17 How do I type component props with TypeScript? | paraphrase | 1 | 2 | typescript | setup |
| q18 Is it okay to change a variable outside the component while rendering? | paraphrase | 3 | 1 | state-a-components-memory | keeping-components-pure |
| q19 useEffectEvent | exact_term | 1 | 1 | separating-events-from-effects | separating-events-from-effects |
| q20 When does React actually update the DOM after a state change? | paraphrase | 2 | 4 | you-might-not-need-an-effect | reacting-to-input-with-state |
| q21 How to manage complex state across the whole app | ambiguous | 3 | 2 | passing-data-deeply-with-context | passing-data-deeply-with-context |
| q22 Use React in an existing website without rewriting it | paraphrase | 1 | 1 | add-react-to-an-existing-project | add-react-to-an-existing-project |
| q23 flushSync | exact_term | 3 | 1 | synchronizing-with-effects | manipulating-the-dom-with-refs |
| q24 useImperativeHandle | exact_term | 2 | 1 | passing-data-deeply-with-context | manipulating-the-dom-with-refs |
| q25 StrictMode runs my effect twice in development | exact_term | 1 | 3 | synchronizing-with-effects | keeping-components-pure |
| q26 useSyncExternalStore | exact_term | 2 | 2 | lifecycle-of-reactive-effects | lifecycle-of-reactive-effects |
| q27 useMemo | exact_term | 1 | 1 | you-might-not-need-an-effect | you-might-not-need-an-effect |
| q28 useImmer | exact_term | 2 | 1 | extracting-state-logic-into-a-reducer | updating-objects-in-state |
| q29 createContext | exact_term | 1 | 3 | passing-data-deeply-with-context | scaling-up-with-reducer-and-context |
| q30 e.stopPropagation() | exact_term | 1 | 1 | responding-to-events | responding-to-events |
| q31 e.preventDefault() | exact_term | 1 | 1 | responding-to-events | responding-to-events |
| q32 className | exact_term | MISS | MISS | conditional-rendering | tutorial-tic-tac-toe |

## BM25 ranked the relevant doc higher

- q02 `useEffect cleanup function`: dense 2 -> bm25 1
- q08 `Copy an object before changing a nested field in state`: dense 2 -> bm25 1
- q09 `Add an item to a list in state without mutating it`: dense 3 -> bm25 1
- q11 `Should I compute derived data inside an effect?`: dense 4 -> bm25 3
- q18 `Is it okay to change a variable outside the component while rendering?`: dense 3 -> bm25 1
- q21 `How to manage complex state across the whole app`: dense 3 -> bm25 2
- q23 `flushSync`: dense 3 -> bm25 1
- q24 `useImperativeHandle`: dense 2 -> bm25 1
- q28 `useImmer`: dense 2 -> bm25 1

## Dense ranked the relevant doc higher

- q01 `How do I make a component remember a value between renders?`: bm25 5 -> dense 1
- q03 `Why does my counter only go up by one when I call setCount three times?`: bm25 MISS -> dense 2
- q06 `key prop when rendering an array`: bm25 2 -> dense 1
- q10 `My effect re-runs on every render because an object is in the dependency array`: bm25 3 -> dense 1
- q17 `How do I type component props with TypeScript?`: bm25 2 -> dense 1
- q20 `When does React actually update the DOM after a state change?`: bm25 4 -> dense 2
- q25 `StrictMode runs my effect twice in development`: bm25 3 -> dense 1
- q29 `createContext`: bm25 3 -> dense 1
