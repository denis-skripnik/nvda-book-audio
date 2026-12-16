# Book Audio 0.1.10 — Preview

Adds Simplified Chinese interface translations and localized help, contributed by [Alan86024](https://github.com/Alan86024) in [PR #1](https://github.com/denis-skripnik/nvda-book-audio/pull/1).

Chinese (China) and Hans language settings now select the Chinese catalog in both the add-on interface and the private synthesis worker. Russian stays Russian; unsupported languages, including Traditional Chinese, retain the English fallback. The add-on listing also includes a Chinese description.

The contribution contains translation and documentation data only. Review checked the PO/MO agreement, all 109 message entries, formatting placeholders, file-picker filters and inert HTML. No executable code, external scripts, resources or new dependencies were included in the contribution. Integration adds language selection and regression coverage.

Native Chinese controls, worker status/errors, real MP3 creation and the packaged catalog/help are tested without installing or restarting the main NVDA. Audio settings, supported bitrates and book-splitting rules are unchanged.
