# Support check report

Rule: supported when content-token coverage >= 0.6.

## PASS: How do I clean up an effect?

- [ok] Some Effects need to specify how to stop, undo, or clean up whatever they were doing. For example, 'connect' needs 'disc
- [ok] Many Effects also 'clean up' after themselves. For example, an Effect that sets up a connection to a chat server should 

## PASS: Why does my counter only go up by one when I call setCount three times?

- [ok] You might expect that clicking the "+3" button will increment the counter three times because it calls `setNumber(number

## PASS: How do I focus a text input programmatically?

- [ok] In this example, clicking the button will focus the input:
- [ok] To implement this, declare `inputRef` with the `useRef` Hook.
- [ok] Pass it as `<input ref={inputRef}>`. This tells React to put this `<input>`'s DOM node into `inputRef.current`.
- [ok] In the `handleClick` function, read the input DOM node from `inputRef.current` and call `focus()` on it with `inputRef.c

## PASS: How can I avoid passing props through many levels of components?

- [ok] Start by [passing props.](/learn/passing-props-to-a-component) If your components are not trivial, it's not unusual to p
- [ok] If you pass some data through many layers of intermediate components that don't use that data (and only pass it further 

## PASS: What does flushSync do?

- [ok] To fix this issue, you can force React to update ('flush') the DOM synchronously. To do this, import `flushSync` from `r
- [ok] This will instruct React to update the DOM synchronously right after the code wrapped in `flushSync` executes. As a resu

## PASS: How do I write a GraphQL resolver in Apollo Server?

