# Reranking evaluation

32 gold queries. Stage 1: hybrid RRF top-N. Stage 2: `cross-encoder/ms-marco-MiniLM-L-6-v2`, K=5.
Before = hybrid order of the same pool. Latency measured on CPU, after a warm-up call.

## Pool size trade-off

| N | Pool recall | P@5 before | P@5 after | hit@1 before | hit@1 after | MRR@5 before | MRR@5 after | Rerank ms/query | Pairs scored/query |
|---|---|---|---|---|---|---|---|---|---|
| 10 | 29/32 | 0.500 | 0.525 | 18/32 | 17/32 | 0.719 | 0.677 | 267 | 10 |
| 25 | 31/32 | 0.500 | 0.531 | 18/32 | 18/32 | 0.727 | 0.719 | 578 | 25 |
| 50 | 31/32 | 0.500 | 0.537 | 18/32 | 18/32 | 0.727 | 0.719 | 989 | 50 |
| 100 | 31/32 | 0.500 | 0.537 | 18/32 | 18/32 | 0.727 | 0.716 | 1807 | 100 |

Cost model: a local cross-encoder costs CPU time (the ms column). A hosted rerank API
bills by searches or documents scored; pairs scored per query is the unit to price against
the provider's current price list.

## Per query at N=50

| Query | Type | P@5 before | P@5 after | Doc rank before | Doc rank after | Top chunk before | Top chunk after |
|---|---|---|---|---|---|---|---|
| q01 How do I make a component remember a value between renders? | paraphrase | 0.2 | 0.6 | 4 | 1 | referencing-values-with-refs::structure::000 | state-a-components-memory::structure::034 |
| q02 useEffect cleanup function | exact_term | 0.6 | 0.8 | 1 | 1 | synchronizing-with-effects::structure::044 | synchronizing-with-effects::structure::044 |
| q03 Why does my counter only go up by one when I call setCount three times? | paraphrase | 0.0 | 0.6 | MISS | 1 | separating-events-from-effects::structure::062 | queueing-a-series-of-state-updates::structure::001 |
| q04 How do I focus a text input programmatically? | paraphrase | 0.6 | 0.4 | 1 | 1 | manipulating-the-dom-with-refs::structure::003 | manipulating-the-dom-with-refs::structure::003 |
| q05 How to avoid prop drilling? | paraphrase | 1.0 | 0.8 | 1 | 2 | passing-data-deeply-with-context::structure::058 | scaling-up-with-reducer-and-context::structure::011 |
| q06 key prop when rendering an array | exact_term | 0.4 | 0.6 | 2 | 1 | tutorial-tic-tac-toe::structure::152 | rendering-lists::structure::028 |
| q07 Show a button only if the user is logged in | paraphrase | 0.0 | 0.0 | MISS | MISS | index::structure::013 | synchronizing-with-effects::structure::075 |
| q08 Copy an object before changing a nested field in state | paraphrase | 0.4 | 0.4 | 1 | 1 | updating-objects-in-state::structure::000 | updating-objects-in-state::structure::044 |
| q09 Add an item to a list in state without mutating it | paraphrase | 0.6 | 0.8 | 1 | 1 | updating-arrays-in-state::structure::048 | updating-arrays-in-state::structure::030 |
| q10 My effect re-runs on every render because an object is in the dependency array | deep_detail | 0.2 | 0.0 | 2 | 3 | synchronizing-with-effects::structure::034 | synchronizing-with-effects::structure::030 |
| q11 Should I compute derived data inside an effect? | paraphrase | 0.4 | 0.2 | 1 | 3 | you-might-not-need-an-effect::structure::055 | removing-effect-dependencies::structure::033 |
| q12 Two components need to always show the same value | paraphrase | 0.2 | 0.0 | 4 | MISS | index::structure::024 | index::structure::024 |
| q13 useReducer | exact_term | 0.8 | 0.8 | 1 | 2 | extracting-state-logic-into-a-reducer::structure::112 | typescript::structure::014 |
| q14 Share stateful logic between components without copying code | paraphrase | 0.2 | 0.8 | 1 | 1 | reusing-logic-with-custom-hooks::structure::020 | reusing-logic-with-custom-hooks::structure::020 |
| q15 Store a timeout ID without causing a re-render | paraphrase | 0.6 | 0.8 | 1 | 1 | referencing-values-with-refs::structure::029 | referencing-values-with-refs::structure::029 |
| q16 Why does my input lose its value when I switch tabs in the UI? | paraphrase | 0.2 | 0.2 | 2 | 3 | extracting-state-logic-into-a-reducer::structure::096 | extracting-state-logic-into-a-reducer::structure::096 |
| q17 How do I type component props with TypeScript? | paraphrase | 0.8 | 0.6 | 1 | 1 | typescript::structure::007 | typescript::structure::009 |
| q18 Is it okay to change a variable outside the component while rendering? | paraphrase | 0.4 | 0.6 | 1 | 1 | keeping-components-pure::structure::015 | keeping-components-pure::structure::015 |
| q19 useEffectEvent | exact_term | 1.0 | 0.6 | 1 | 2 | separating-events-from-effects::structure::077 | lifecycle-of-reactive-effects::structure::092 |
| q20 When does React actually update the DOM after a state change? | paraphrase | 0.2 | 0.0 | 2 | 4 | manipulating-the-dom-with-refs::structure::025 | you-might-not-need-an-effect::structure::002 |
| q21 How to manage complex state across the whole app | ambiguous | 0.6 | 0.8 | 2 | 2 | passing-data-deeply-with-context::structure::055 | passing-data-deeply-with-context::structure::055 |
| q22 Use React in an existing website without rewriting it | paraphrase | 0.4 | 0.6 | 1 | 2 | add-react-to-an-existing-project::structure::001 | your-first-component::structure::017 |
| q23 flushSync | exact_term | 0.6 | 1.0 | 1 | 1 | manipulating-the-dom-with-refs::structure::031 | manipulating-the-dom-with-refs::structure::031 |
| q24 useImperativeHandle | exact_term | 0.8 | 0.6 | 1 | 1 | manipulating-the-dom-with-refs::structure::023 | manipulating-the-dom-with-refs::structure::024 |
| q25 StrictMode runs my effect twice in development | exact_term | 0.6 | 0.6 | 2 | 1 | keeping-components-pure::structure::014 | synchronizing-with-effects::structure::111 |
| q26 useSyncExternalStore | exact_term | 0.6 | 0.4 | 2 | 1 | lifecycle-of-reactive-effects::structure::050 | you-might-not-need-an-effect::structure::060 |
| q27 useMemo | exact_term | 0.6 | 0.8 | 2 | 2 | typescript::structure::024 | typescript::structure::024 |
| q28 useImmer | exact_term | 0.8 | 0.6 | 1 | 1 | updating-objects-in-state::structure::034 | updating-objects-in-state::structure::065 |
| q29 createContext | exact_term | 0.6 | 0.6 | 2 | 2 | typescript::structure::019 | typescript::structure::019 |
| q30 e.stopPropagation() | exact_term | 1.0 | 1.0 | 1 | 1 | responding-to-events::structure::023 | responding-to-events::structure::032 |
| q31 e.preventDefault() | exact_term | 0.6 | 0.4 | 1 | 1 | responding-to-events::structure::031 | responding-to-events::structure::031 |
| q32 className | exact_term | 0.0 | 0.2 | 4 | 4 | preserving-and-resetting-state::structure::029 | preserving-and-resetting-state::structure::029 |
