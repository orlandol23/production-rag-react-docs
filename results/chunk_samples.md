# Chunk samples: `synchronizing-with-effects`

## fixed (104 chunks for this doc)

**chunk 0** | section: `(intro)` | type: `prose` | tokens: 164 | start_char: 0

> <Intro>  Some components need to synchronize with external systems. For example, you might want to control a non-React component based on the React state, set up a server connection, or send an analytics log when a component appears on the screen. *Effects* let you run some code after rendering so t...

**chunk 1** | section: `(intro)` | type: `prose` | tokens: 186 | start_char: 600

> to fix them  </YouWillLearn>  ## What are Effects and how are they different from events? {/*what-are-effects-and-how-are-they-different-from-events*/}  Before getting to Effects, you need to be familiar with two types of logic inside React components:  - **Rendering code** (introduced in [Describin...

**chunk 2** | section: `What are Effects and how are they different from events?` | type: `prose` | tokens: 170 | start_char: 1200

> the result, but not do anything else.  - **Event handlers** (introduced in [Adding Interactivity](/learn/adding-interactivity)) are nested functions inside your components that *do* things rather than just calculate them. An event handler might update an input field, submit an HTTP POST request to b...

**first chunk containing 'cleanup'** | section: `How to write an Effect` | type: `prose` | tokens: 172 | start_char: 3600

> es.** Most Effects should only re-run *when needed* rather than after every render. For example, a fade-in animation should only trigger when a component appears. Connecting and disconnecting to a chat room should only happen when the component appears and disappears, or when the chat room changes. ...

## recursive (120 chunks for this doc)

**chunk 0** | section: `(intro)` | type: `prose` | tokens: 183 | start_char: 0

> <Intro>  Some components need to synchronize with external systems. For example, you might want to control a non-React component based on the React state, set up a server connection, or send an analytics log when a component appears on the screen. *Effects* let you run some code after rendering so t...

**chunk 1** | section: `What are Effects and how are they different from events?` | type: `prose` | tokens: 119 | start_char: 754

> Before getting to Effects, you need to be familiar with two types of logic inside React components:  - **Rendering code** (introduced in [Describing the UI](/learn/describing-the-ui)) lives at the top level of your component. This is where you take the props and state, transform them, and return the...

**chunk 2** | section: `What are Effects and how are they different from events?` | type: `prose` | tokens: 131 | start_char: 1240

> - **Event handlers** (introduced in [Adding Interactivity](/learn/adding-interactivity)) are nested functions inside your components that *do* things rather than just calculate them. An event handler might update an input field, submit an HTTP POST request to buy a product, or navigate the user to a...

**first chunk containing 'cleanup'** | section: `How to write an Effect` | type: `prose` | tokens: 85 | start_char: 3965

> 3. **Add cleanup if needed.** Some Effects need to specify how to stop, undo, or clean up whatever they were doing. For example, "connect" needs "disconnect", "subscribe" needs "unsubscribe", and "fetch" needs either "cancel" or "ignore". You will learn how to do this by returning a *cleanup functio...

## structure (126 chunks for this doc)

**chunk 0** | section: `(intro)` | type: `prose` | tokens: 145 | start_char: 0

> <Intro>  Some components need to synchronize with external systems. For example, you might want to control a non-React component based on the React state, set up a server connection, or send an analytics log when a component appears on the screen. *Effects* let you run some code after rendering so t...

**chunk 1** | section: `What are Effects and how are they different from events?` | type: `prose` | tokens: 157 | start_char: 631

> ## What are Effects and how are they different from events? {/*what-are-effects-and-how-are-they-different-from-events*/}  Before getting to Effects, you need to be familiar with two types of logic inside React components:  - **Rendering code** (introduced in [Describing the UI](/learn/describing-th...

**chunk 2** | section: `What are Effects and how are they different from events?` | type: `prose` | tokens: 131 | start_char: 1240

> - **Event handlers** (introduced in [Adding Interactivity](/learn/adding-interactivity)) are nested functions inside your components that *do* things rather than just calculate them. An event handler might update an input field, submit an HTTP POST request to buy a product, or navigate the user to a...

**first chunk containing 'cleanup'** | section: `How to write an Effect` | type: `prose` | tokens: 85 | start_char: 3965

> 3. **Add cleanup if needed.** Some Effects need to specify how to stop, undo, or clean up whatever they were doing. For example, "connect" needs "disconnect", "subscribe" needs "unsubscribe", and "fetch" needs either "cancel" or "ignore". You will learn how to do this by returning a *cleanup functio...
