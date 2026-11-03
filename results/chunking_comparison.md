# Chunking comparison

Model `all-MiniLM-L6-v2`, 22 gold queries, docs ranked by best chunk.

| Strategy | hit@1 | hit@5 | MRR@5 |
|---|---|---|---|
| whole_doc | 13/22 | 19/22 | 0.716 |
| fixed | 11/22 | 19/22 | 0.644 |
| recursive | 11/22 | 20/22 | 0.661 |
| structure | 11/22 | 20/22 | 0.663 |

## Rank of the first relevant doc per query

| Query | Type | whole_doc | fixed | recursive | structure | Top section (structure) |
|---|---|---|---|---|---|---|
| q01 How do I make a component remember a value between renders? | paraphrase | 1 | 4 | 3 | 1 | When a regular variable isn’t enough |
| q02 useEffect cleanup function | exact_term | MISS | 1 | 1 | 2 | The lifecycle of an Effect |
| q03 Why does my counter only go up by one when I call setCount three times? | paraphrase | 1 | 2 | 1 | 2 | Limitations of Effect Events |
| q04 How do I focus a text input programmatically? | paraphrase | 1 | 2 | 1 | 1 | Example: Focusing a text input |
| q05 How to avoid prop drilling? | paraphrase | 1 | 1 | 1 | 1 | The problem with passing props |
| q06 key prop when rendering an array | exact_term | 1 | 1 | 1 | 1 | (intro) |
| q07 Show a button only if the user is logged in | paraphrase | 2 | MISS | MISS | MISS | Conditional rendering |
| q08 Copy an object before changing a nested field in state | paraphrase | 1 | 1 | 2 | 2 | Updating objects inside arrays |
| q09 Add an item to a list in state without mutating it | paraphrase | 2 | 1 | 1 | 3 | Updating arrays in state |
| q10 My effect re-runs on every render because an object is in the dependency array | deep_detail | 1 | 2 | 1 | 1 | Removing unnecessary dependencies |
| q11 Should I compute derived data inside an effect? | paraphrase | 1 | 1 | 2 | 4 | Fetching data |
| q12 Two components need to always show the same value | paraphrase | 1 | 3 | 2 | MISS | Option 1: Rendering a component in different positions |
| q13 useReducer | exact_term | 2 | 2 | 1 | 1 | Writing concise reducers with Immer |
| q14 Share stateful logic between components without copying code | paraphrase | 2 | MISS | MISS | 1 | Custom Hooks let you share stateful logic, not state itself |
| q15 Store a timeout ID without causing a re-render | paraphrase | 2 | 1 | 1 | 1 | Refs and the DOM |
| q16 Why does my input lose its value when I switch tabs in the UI? | paraphrase | 4 | 3 | 3 | 3 | Writing concise reducers with Immer |
| q17 How do I type component props with TypeScript? | paraphrase | 1 | 1 | 1 | 1 | TypeScript with React Components |
| q18 Is it okay to change a variable outside the component while rendering? | paraphrase | MISS | 1 | 5 | 3 | When a regular variable isn’t enough |
| q19 useEffectEvent | exact_term | 1 | 1 | 2 | 1 | Reading latest props and state with Effect Events |
| q20 When does React actually update the DOM after a state change? | paraphrase | MISS | MISS | 3 | 2 | Adjusting some state when a prop changes |
| q21 How to manage complex state across the whole app | ambiguous | 1 | 4 | 3 | 3 | Use cases for context |
| q22 Use React in an existing website without rewriting it | paraphrase | 1 | 1 | 1 | 1 | Using React for an entire subroute of your existing website |

## Changes vs whole_doc (structure strategy)

- IMPROVED q02: MISS -> 2 | top doc now `lifecycle-of-reactive-effects`
- DEGRADED q03: 1 -> 2 | top doc now `separating-events-from-effects`
- DEGRADED q07: 2 -> MISS | top doc now `index`
- DEGRADED q08: 1 -> 2 | top doc now `updating-arrays-in-state`
- DEGRADED q09: 2 -> 3 | top doc now `adding-interactivity`
- DEGRADED q11: 1 -> 4 | top doc now `synchronizing-with-effects`
- DEGRADED q12: 1 -> MISS | top doc now `preserving-and-resetting-state`
- IMPROVED q13: 2 -> 1 | top doc now `extracting-state-logic-into-a-reducer`
- IMPROVED q14: 2 -> 1 | top doc now `reusing-logic-with-custom-hooks`
- IMPROVED q15: 2 -> 1 | top doc now `referencing-values-with-refs`
- IMPROVED q16: 4 -> 3 | top doc now `extracting-state-logic-into-a-reducer`
- IMPROVED q18: MISS -> 3 | top doc now `state-a-components-memory`
- IMPROVED q20: MISS -> 2 | top doc now `you-might-not-need-an-effect`
- DEGRADED q21: 1 -> 3 | top doc now `passing-data-deeply-with-context`
