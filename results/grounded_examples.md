# Grounded answer examples

### How do I clean up an effect?

- Some Effects need to specify how to stop, undo, or clean up whatever they were doing. For example, 'connect' needs 'disconnect', 'subscribe' needs 'unsubscribe', and 'fetch' needs either 'cancel' or 'ignore'. You will learn how to do this by returning a *cleanup function*. [S1]
- Many Effects also 'clean up' after themselves. For example, an Effect that sets up a connection to a chat server should return a *cleanup function* that tells React how to disconnect your component from that server: [S3]

Sources:
- S1: `synchronizing-with-effects::structure::008` (How to write an Effect)
- S2: `synchronizing-with-effects::structure::076` (Putting it all together)
- S3: `escape-hatches::structure::012` (Synchronizing with Effects)
- S4: `synchronizing-with-effects::structure::048` (How to handle the Effect firing twice in development?)
- S5: `lifecycle-of-reactive-effects::structure::009` (Why synchronization may need to happen more than once)

### Why does my counter only go up by one when I call setCount three times?

- You might expect that clicking the "+3" button will increment the counter three times because it calls `setNumber(number + 1)` three times: [S1]

Sources:
- S1: `queueing-a-series-of-state-updates::structure::001` (React batches state updates)
- S2: `removing-effect-dependencies::structure::024` (To change the dependencies, change the code)
- S3: `separating-events-from-effects::structure::062` (Limitations of Effect Events)
- S4: `queueing-a-series-of-state-updates::structure::022` (Naming conventions)
- S5: `index::structure::019` (Updating the screen)

### How do I focus a text input programmatically?

- In this example, clicking the button will focus the input: [S1]
- To implement this, declare `inputRef` with the `useRef` Hook. [S3]
- Pass it as `<input ref={inputRef}>`. This tells React to put this `<input>`'s DOM node into `inputRef.current`. [S3]
- In the `handleClick` function, read the input DOM node from `inputRef.current` and call `focus()` on it with `inputRef.current.focus()`. [S3]

Sources:
- S1: `manipulating-the-dom-with-refs::structure::003` (Example: Focusing a text input)
- S2: `synchronizing-with-effects::structure::089` (Putting it all together)
- S3: `manipulating-the-dom-with-refs::structure::004` (Example: Focusing a text input)
- S4: `synchronizing-with-effects::structure::093` (Putting it all together)
- S5: `synchronizing-with-effects::structure::098` (Putting it all together)

### How can I avoid passing props through many levels of components?

- Start by [passing props.](/learn/passing-props-to-a-component) If your components are not trivial, it's not unusual to pass a dozen props down through a dozen components. It may feel like a slog, but it makes it very clear which components use which data! The person maintaining your code will be glad you've made the data flow explicit with props. [S4]
- If you pass some data through many layers of intermediate components that don't use that data (and only pass it further down), this often means that you forgot to extract some components along the way. For example, maybe you pass data props like `posts` to visual components that don't use them directly, like `<Layout posts={posts} />`. Instead, make `Layout` take `children` as a prop, and render `<Layout><Posts posts={posts} /></Layout>`. This reduces the number of layers between the component specifying the data and the one that needs it. [S5]

Sources:
- S1: `managing-state::structure::035` (Passing data deeply with context)
- S2: `passing-data-deeply-with-context::structure::001` (The problem with passing props)
- S3: `passing-data-deeply-with-context::structure::000` ((intro))
- S4: `passing-data-deeply-with-context::structure::050` (Before you use context)
- S5: `passing-data-deeply-with-context::structure::051` (Before you use context)

### What does flushSync do?

- To fix this issue, you can force React to update ('flush') the DOM synchronously. To do this, import `flushSync` from `react-dom` and **wrap the state update** into a `flushSync` call: (S2) [S2]
- This will instruct React to update the DOM synchronously right after the code wrapped in `flushSync` executes. As a result, the last todo will already be in the DOM by the time you try to scroll to it: (S2) [S2]

Sources:
- S1: `manipulating-the-dom-with-refs::structure::047` (Best practices for DOM manipulation with refs)
- S2: `manipulating-the-dom-with-refs::structure::031` (When React attaches the refs)
- S3: `manipulating-the-dom-with-refs::structure::027` (When React attaches the refs)
- S4: `manipulating-the-dom-with-refs::structure::051` (Best practices for DOM manipulation with refs)
- S5: `manipulating-the-dom-with-refs::structure::032` (When React attaches the refs)

### How do I write a GraphQL resolver in Apollo Server?

**Abstained.** The provided sources do not contain any information about writing a GraphQL resolver in Apollo Server.


Sources:
- S1: `build-a-react-app-from-scratch::structure::013` (Data Fetching)
- S2: `lifecycle-of-reactive-effects::structure::135` (What to do when you don't want to re-synchronize)
- S3: `lifecycle-of-reactive-effects::structure::145` (What to do when you don't want to re-synchronize)
- S4: `lifecycle-of-reactive-effects::structure::126` (What to do when you don't want to re-synchronize)
- S5: `removing-effect-dependencies::structure::001` (Dependencies should match the code)
