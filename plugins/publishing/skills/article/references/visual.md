# The visual of an article

Only when the site contract sets `articles.visual_guide`. The site then wants one picture per
article, usually at the top of the page and in the posts that link it. The project's guide says the
rest: files, frontmatter, size, how to draw. Read it first; where it differs from this page, the
guide wins.

## Choose what to show

Ask what one picture would make a reader stop: the subject itself, a figure that surprises, a
comparison, a mechanism, a before and after. One idea only. It shows the subject of the article or
something the article talks about: a satellite for an article on satellites, never a generic robot for
an article on AI. A title set on a background or a logo shows nothing.

## Choose where it comes from

1. **A real picture of the subject**, when the site may use it:
   - **by someone else**, from a cited source or a free library (Wikimedia Commons, NASA, Unsplash…),
     when its reuse is allowed in writing: a licence, a press kit that covers this use, or a permission
     the owner has. Read the terms of **that picture**, on its own page, not the library's in general.
     Keep the trail: the page, the sentence that allows it, the date;
   - **by the owner**, a photo they took. Never go looking for one on their machine: ask. Ask again
     before showing a recognisable person, a badge, a screen or a workplace.
2. **A picture drawn for the article**, the way the guide says, when a figure or a mechanism says more
   than a photo, or when no real picture can be used.

For a picture by someone else:

- A credit or a link does not replace a permission.
- A screenshot of a site is a copy of its content: the same rule applies, whoever took it.
- Credit the author, name the licence and say what was changed ("Jane Doe, CC BY 4.0, cropped"), with a
  link to the picture's page. A "no derivatives" licence forbids the crop; a "non-commercial" one needs
  the owner's agreement.
- Terms silent, unreadable or unclear: take another picture, or draw. Never write to the author yourself;
  when the picture is worth asking for, tell the owner whom to ask.

Remove a photo's metadata before it enters the repository: it may say where it was taken.

When the picture shows an example and not the very thing, the caption says what it is. Never a generated
picture that could pass for a photograph of something real.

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
