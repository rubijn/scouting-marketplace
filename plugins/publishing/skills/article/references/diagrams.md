# Diagrams

In the vault, a diagram is usually a ```` ```mermaid ```` block, so it renders in Obsidian. On
the site, what a diagram becomes is the site's choice, told by the site contract:

| Contract | What the skill does |
| --- | --- |
| `articles.diagrams` and `articles.diagrams_guide` set | one static HTML file per diagram and language at `articles.diagrams` (`{n}` = the position of the mermaid block in the article, from 1), written exactly as the project's guide says (its classes, its vocabulary). The mermaid block stays in the article; the site swaps it at build time |
| not set | keep the mermaid block if the site renders mermaid (its check command says so); otherwise replace the diagram with a table or a numbered list |

Rules that hold either way:

- Every language carries the same diagrams in the same order, with labels in its language.
- Labels are short (a name and a few words). The diagram ends with one sentence that says what
  the picture proves (a caption).
- An accessible label (`aria-label` or the sentence before the diagram) says the whole diagram in
  one sentence.
- No script, no external resource. Need a shape the site cannot draw? Prefer a table or a
  numbered list over new CSS: changing the site's design is out of scope.
- Run the humanizer of the language on the caption and the accessible label, not on node names.
