### Fixed

- **A document whose reading you checked no longer stays under *Needs a look* for a page without text.** A page
  left without text (often just a blank page, as in a thesis) is one of the points the Reading panel lists, but the
  list of documents kept the document under *Needs a look*, with its amber mark, after *Checked: it reads well
  enough*. Marking the reading as checked now covers that page too: the fact stays in the document's panel, without
  the mark. A new reading asks again.
- **A page without text asks you to install Tesseract only when it is missing.** With Tesseract installed, the note
  still said *Ask IT to install Tesseract to read it*; now it says the pages may be blank, or that text recognition
  could not read them.
- **Search by meaning stays within the page.** One passage with a long unbroken run of characters (a web address, or a
  table read as one line) made every result card wider than the window, so titles and text ran off its right edge
  and the page scrolled sideways. The cards now keep to the page's width, and such a run breaks inside its card.

### Changes that can alter your results

- **Search reads your evidence first.** In a project with theory or working documents, a theory book (*Thinking in
  systems*) came up among the passages found, as if it were evidence. The documents picker on the Search page now
  starts at *in the evidence (N)*; *in all documents*, *in the theory documents* and *in your working documents* are
  a choice away, as is any one document, and the choice is kept in the page's address. When a search reads them, a
  line or passage of a theory or working document carries its *Theory* or *Working document* tag. A project with no
  such documents searches as before. Words nearby and the Excel and CSV downloads follow the same choice.
