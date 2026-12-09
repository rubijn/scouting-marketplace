# Writing the article

The note was written for its owner. The article is read by someone who arrived from a link, has
two minutes, and does not know the field. It is a new text, derived from the note and from the
sources the note cites: take what the reader needs from them, and cut the rest, even when it is
true. The editorial line (`references/editorial-line.md`, or the project's own) is the rule; this
file is the how-to.

## Shape: two minutes first, the rest for whoever wants more

- **The summary on top**, about 150 words (120 to 180), readable at level 101 whatever the
  article's level: what it is, why it matters now, what to remember. No heading above it.
- **An example early**, in the first or second section: a concrete case the reader can picture.
  An invented one is announced ("Here is an illustration", « Prenons un cas imaginaire ») and has
  no real name or number.
- **Then sections that climb**, each a little more technical, up to the article's `level`, and
  no further.
- **Length**: 1,200 to 1,800 words per language, counted on the body without code blocks and
  without lone punctuation such as table pipes.

## Neutral body

- Every fact has a source, and the reader can tell which: "according to its README", "he told
  Scientific American".
- An opinion belongs to someone and is written as theirs ("Conrey expects…"), never as a fact.
  No unattributed "best", "worst", "to avoid".
- Instead of a ranking, a **choice guide**: "if your situation is X → Y", built from what each
  option declares.
- **A claim nobody has checked independently** is written as announced: who says it, and where
  independent checking stands, with a date.
- **An interested source** (the company or person the claim is about) is never alone behind an
  important claim. Give the independent checks first.
- No "I" in the body. "We" is fine for a calculation or a manipulation done for the article.
- **"My take" / « Mon avis »**: optional, last, in a callout `> [!note] My take`, 3 to 5 lines
  in the first person, with its limit ("Read, not tested"). Only an opinion the owner actually
  expressed; never written to fill the space.
- Say what the facts are worth: when they were read, what was not tested, how fast the topic
  moves.

## Plain reading

- **Short sentences**: about 20 words on average; split a sentence that carries two ideas.
- **One idea per paragraph**, two to four sentences.
- **Explain each technical word the first time**, in the same sentence or the next: "an MCP
  server (a small program that gives an AI assistant access to one tool)". Then use that word
  only, no synonym.
- **Explicit headings**: a heading says what the section tells ("Haiku is enough for most
  tasks"), not its category ("Analysis").
- Tables are fine for comparisons. Every column header is self-explanatory, and the paragraph
  before the table says what to look for in it.
- Keep numbers, names, versions, dates and links exactly as in the sources.

## Cut the machinery

What the owner needed and the reader does not: how the note was produced ("filed as its own
note", "fetched with…", "the daily note says"), directives quoted from the owner, `TODO`s,
links to notes the reader cannot open, work context. Personal context stays out of the body and
becomes generic in "My take", as the publishing rule of the editorial line says.

## Each language is written, not translated

Every language of the site gets a version written for its readers from the same facts. The rules
below are for French, the most common second language of such a site; apply the same spirit to
any other.

For French:

- Rebuild sentences in French order; do not follow the English one clause by clause.
- Use the French word when it exists and is current ("mémoire", "outil", "fenêtre de
  contexte"); keep the English term when French readers actually use it (prompt, token, open
  source), and gloss it the first time.
- Quotes from English sources are translated into French inside « guillemets ».
- Typography: « guillemets » with non-breaking spaces inside, a non-breaking space before
  `: ; ? !`, decimal comma (1,5), narrow non-breaking spaces in large numbers (31 929), dates as
  « 12 novembre 2026 », no comma before « et » in a list.
- Headings in sentence case, not Title Case.
- The FR title and summary are written too, not machine-translated from the EN ones.

## Humanizers

Run them after writing, once per text (body, title, summary, diagram captions), in embedded
mode: `humanizer` for English, `humaniseur-fr` for French (register « courant »). A language
with no humanizer installed gets a careful reread instead; say so in the report. A second pass
flattens the text: do not repeat it. Their advice to add opinions or "soul" does not apply to
the neutral body. If one rewrites a fact, a number, a name or a link, keep the original wording.
