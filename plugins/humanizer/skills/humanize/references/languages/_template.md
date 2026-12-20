# Language profile: <Language> (`<code>`)

Loaded by the `humanize` skill when the text to rewrite is in <Language>. The shared rules are in
`../core.md`; this file holds only what is specific to <Language>. On typography and vocabulary this file
wins over the core; on facts and register the core wins.

**Typography in short:** <spacing around punctuation, quotation marks by register, dashes, number and date
format, capitalisation of headings>.

Sources: <the style guides, studies or editors this profile is built on, with links and licences>.

## Context

What is different about AI text in <Language>: how formal professional writing normally is (so that
formal is not mistaken for AI), the influence of English-first models (calques), what native readers
notice first.

## Patterns

One section per pattern, numbered, each with:

- **Triggers:** the words or constructions to look for, in <Language>;
- **Problem:** why it reads as machine-made;
- **Before / After:** a short example in <Language>, the After never adding a fact absent from the Before.

Cover at least: inflated significance, promotional language, vague attributions, the language's own AI
vocabulary (measured frequencies when a source gives them), calques from English, copula avoidance,
negative parallelisms, rule of three, synonym cycling, dash and quotation habits, mechanical bold and
lists, chatbot artifacts, filler, hedging, generic conclusions, structural uniformity.

## What not to flag

The false positives of <Language>: connectors, formal vocabulary or typography that humans use as much as
models do.

## Voice in <Language>

How human writing sounds at each register: rhythm, first person, irony, regional or colloquial forms,
abbreviations, what never to force into formal text.

## Last checks

Mechanical scans to run on the final version (for example a dash scan, mixed quotation marks,
zero-width characters).
