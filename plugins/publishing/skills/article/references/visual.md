# The visual of an article

Only when the site contract sets `articles.visual_guide`. The site then wants one picture per
article, usually at the top of the page and in the posts that link it. The project's guide says the
rest: files, frontmatter, size, how to draw. Read it first; where it differs from this page, the
guide wins.

## Choose what to show

Ask what one picture would make a reader stop and understand: a figure that surprises, a
comparison, a mechanism, a before and after. One idea only. A title set on a background, a logo or a
decorative picture explains nothing.

## Choose where it comes from

1. **A picture of a cited source**, when it shows the subject better than a drawing (a product, a
   map, a chart) **and** its reuse is allowed in writing: an open licence, a press kit that covers this
   use, or a permission the owner has. Read the source's terms of use and keep the trail: the page,
   the sentence that allows it, the date.
   - A credit or a link does not replace a permission.
   - A screenshot of a site is a copy of its content: the same rule applies.
   - Terms silent, unreadable or unclear: draw instead. Never write to the source yourself; when its
     picture is worth asking for, tell the owner whom to ask.
2. **A picture drawn for the article**, in every other case, the way the guide says.

Never a generated picture that could pass for a photograph of something real.

## Draw it honestly

- Every figure in the picture is in the article, with the same value, unit and date.
- Shapes keep the proportions of the figures they stand for. When something is only illustrative
  (random positions, not to scale), the caption says so.
- Few words, large: it is read on a phone, about 340 px wide.
- One version per site language when it carries text.

## Texts

- **Alternative text**: what the picture shows, for someone who cannot see it.
- **Caption**: what it proves, and where its figures come from.

They go through the humanizers with the article, and so do the words drawn in the picture.

## Check

Draw it with `commands.visual` when the contract has it, then **open every picture and look at it**,
at full size and reduced to 340 px wide: nothing cut, nothing overlapping, no word alone on its
line, every text readable. After the build, look at it in the page too. Fix the source of the
drawing, never the exported file.
