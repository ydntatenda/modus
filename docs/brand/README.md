# Modus brand

The mark is option B, "Path": three nodes of a workflow joined by one line that sketches an m. The first two nodes are ink and the last is blue, the step a team hands on. It is the closest of the options to what the product builds, a workflow drawn as steps.

## Files

- `modus-mark.svg` and `modus-mark-dark.svg`: the mark on its own, for light and dark backgrounds.
- `modus-logo.svg` and `modus-logo-dark.svg`: the horizontal lockup. The wordmark "modus" is Geist SemiBold (600) at -0.035em tracking, converted to outlines so it renders the same without the font installed.
- `favicon.svg`: a slightly heavier mark for small sizes that switches to the light ink when the browser is in dark mode. `frontend/public/favicon.svg` is a copy.
- `apple-touch-icon.png`: 180 by 180, the mark on the page grey. `frontend/public/apple-touch-icon.png` is a copy.

In the app the mark is drawn by `frontend/src/components/Logo.tsx` and nowhere else; its ink nodes use `currentColor`, so it follows the theme. To try another mark, change the path and nodes there and regenerate the files here. The mark is one path and three circles on a 40 by 40 grid, so a swap is small.

## Colour

Ink `#1d1d1f` on the page grey `#f5f5f7`, with white cards. Brand blue `#2e4fff` is kept for the logo accent, the "hand to AI" category, focus rings and links. Amber (`#e0a040` for bars, darker `#9a5b00` for text) marks "AI assists". "Stays with a person" is neutral grey on purpose. Everything else is a tint of the ink. Dark mode swaps ink and background (`#f5f5f7` on `#141414`, cards `#1e1f24`) and keeps the same blue, with a lighter tint for blue text so it stays readable.

The full token set, with both themes, is in `frontend/src/styles/tokens.css` and mirrored in `frontend/tailwind.config.js`.

## Type

Geist (400, 500 and 600) for everything, and Geist Mono only for numbers in tables and durations. Headings are set tight at -0.03em, and numbers use tabular figures. Both are self-hosted through Fontsource under the SIL Open Font Licence; the PDF exports bundle the same files from `backend/app/core/fonts/`.

## Copy

Sentence case for headings, navigation, buttons and labels: a capital first letter, the rest lowercase except proper nouns and "AI".
