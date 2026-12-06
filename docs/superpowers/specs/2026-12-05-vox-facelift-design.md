# SoloCUPS 2.1: Vox-style face lift and fixes

## Why
The app is due for a face lift and a check-over. It should feel like it belongs with Vox while keeping
its own red cup identity. Usability comes first: it has to work and look right on any desktop, not
just KDE.

## Goals
- Vox's look, in SoloCUPS colors: softer, rounder cards with a gentle shadow, gradient fills,
  Vox-style section labels, a nav rail on the left and a status bar along the bottom.
- New theme set (below).
- Fix the bugs found in the review.

## Non-goals
- No rewrite: it stays one PyQt6 file.
- No new printer features (classes, firewall, policies stay on the ideas list).

## Anti-goals
- Nothing that only works on KDE. Every theme has to look right on GNOME, XFCE and others.
- It must not look like a Vox add-on: the red cup stays.

## Approaches considered (for the see-through Glass theme)
1. Real blur through KDE's library: best look, KDE only.
2. Fake blur using the wallpaper picture: works everywhere, looks off when the window moves.
3. **No Glass (picked).** The user wants it to work the same on every desktop.

## Themes
| Theme | Look |
|---|---|
| Match system (kept) | Night or Light, following the desktop's light/dark mode |
| Night (new default) | Near-black with a faint warm red tint, red gradient fills |
| Light | Soft warm white with white cards, deeper red |
| Gold | Vox's Gold: near black with warm gold fills |
| Wallpaper (kept) | Night, with the color from the desktop picture |

Saved settings migrate: "default" becomes Night.

## Layout (my call, from Vox)
![Night](mockups/night.png)

Light: `mockups/light.png`. Gold: `mockups/gold.png`.

- Rail: Printers, Queue, Add at the top, Settings at the bottom, like Vox.
- Section labels: small spaced capitals plus a muted hint, like Vox's "INPUTS hardware".
- Cards: 20px corners, soft drop shadow (Qt's built-in shadow effect, works everywhere).
- Status bar: CUPS state, printer and job counts, version. The "say" messages show there too.
- Below about 760px wide, the rail labels hide and it shows icons only.

## Fixes
1. Run CUPS commands with `LC_ALL=C` so parsing works on non-English systems.
2. Run commands with no terminal attached (`stdin` closed, new session) so a password prompt can't
   hang a background task.
3. Skip a refresh while the previous one is still running; drop results older than the latest.
4. Merge the two PKGBUILDs into one that's ready for the AUR (license installed, current maintainer,
   real checksum at release time).
5. Remove the test page temp file after printing; update stale comments.

## Left to the builder
Exact color values (checked for readable contrast), spacing, shadow strength, the rail icons
(Lucide, like the rest).

## Testing
CUPS is now installed on the dev machine: test start/stop, adding a printer, the queue and each theme by
running the app. Check non-English parsing with `LANG=de_DE.UTF-8` if that locale is available, or by
feeding German sample output to the parsers.
