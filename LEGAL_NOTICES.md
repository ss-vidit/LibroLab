# LibroLab legal / licensing notes

## Fonts — safe for commercial use

The app requests these fonts from Google Fonts at runtime (they are **not** bundled in the APK):

- **Cormorant Garamond** — Copyright 2015 The Cormorant Project Authors, SIL Open Font License 1.1.
- **Jost** — Copyright 2020 The Jost Project Authors, SIL Open Font License 1.1.

OFL 1.1 permits use, embedding, redistribution, and commercial use. Because the font files are loaded from Google Fonts and not shipped inside the APK, no font files are being redistributed by the app. If you later self-host the font files, include the OFL license text beside them.

License reference: https://openfontlicense.org/

## Three.js — safe for commercial use

- `three.min.js` (r149) — Copyright 2010–2023 Three.js Authors, **MIT License**.
- The minified file already contains the SPDX header: `SPDX-License-Identifier: MIT`.

MIT permits commercial use and redistribution provided the copyright and license notice are retained. The notice is present in the bundled file. A copy of the MIT license is included below for completeness.

## App UI and icon — original

- The interface, layout, colors, animations, and SVG app icon were written specifically for LibroLab.
- The reference screenshot used for visual direction was not copied: no logos, images, code, or text were taken from it.
- General design ideas, typography, and layout patterns are not protected by copyright.

## Book cover placeholder images — replace before commercial release

These four files are currently bundled as fallback/demo cover art:

- `cover-wild.jpg`
- `cover-design.jpg`
- `cover-algorithms.jpg`
- `cover-money.jpg`

They were downloaded from Open Library's cover API and depict **real published book covers**, which are copyrighted by their respective publishers/artists. Open Library provides the metadata/cover URL; it does not grant you the rights to those cover images.

Using them in a freely distributed APK is still "commercial" in the broad sense if the app represents a product or service. Before publishing widely, replace them with:
- original artwork you create,
- licensed stock art, or
- no image at all — the app already has a generated gradient cover fallback.

User-uploaded listing photos are the seller's own content and are their responsibility.

## Infrastructure — not bundled

Build-time tools (`aapt2`, `apksigner`, `bundletool`, JDK) and the Python backend are not distributed inside the APK. Standard-library Python and the BSD-style Python license do not impose distribution obligations on the APK.

## MIT License text (Three.js)

```text
The MIT License

Copyright © 2010-2023 Three.js Authors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
```
