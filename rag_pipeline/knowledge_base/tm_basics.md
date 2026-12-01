# Turing Machine Basics

Add foundational Turing Machine concepts here.
# Turing Machine Basics

## Formal components

A deterministic Turing Machine has a finite set of states, an input alphabet, a tape alphabet, a blank symbol, a start state, accept states, reject states, and a transition function. The tape is conceptually unbounded in both directions. The input is placed on the tape and the head starts at the first input cell. If the input is empty, the head starts on a blank cell.

The input alphabet contains symbols allowed in the user input. The tape alphabet also contains the blank symbol and may contain working symbols. In the first release, binary examples use input alphabet `{0, 1}` and tape alphabet `{0, 1, B}`, where `B` is blank.

## Deterministic execution

At each step, the machine uses exactly one pair: current state and symbol under the head. A transition writes one tape symbol, moves left, right, or stays in place, and changes the state. A deterministic machine cannot have two different transitions for the same current-state/read-symbol pair.

The simulator should stop in an accept state or reject state. In this project, a missing transition is reported as rejection with reason `missing_transition`. A configurable maximum-step limit produces `STEP_LIMIT`, which is separate from rejection.

## Safety and explainability

The natural-language interpreter and RAG pipeline help select a construction pattern. They do not make the final decision. The machine builder creates a complete specification, the validator checks it, and the deterministic execution engine produces the final status and trace.
