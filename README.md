# arvindraju.in

A quiet personal photo site: large-format black and white photographs, an About page and a Journal. It is a static site built with [Hugo](https://gohugo.io) and the [hugo-theme-gallery](https://github.com/nicokaiser/hugo-theme-gallery) theme, published to GitHub Pages by GitHub Actions on every push.

Photographs are managed in Capture One. A rating and a few keywords decide what appears on the site, so there is no separate website to maintain.

## What it does

- **Selected work**: a justified-row gallery that shuffles the order on every visit.
- **Year on hover**: the shooting year shows when you hover a photograph.
- **Click a photograph**: a viewer opens with an optional personal note, a default line ("Shot on 4x5 negative film · Ebony 45S"), the year and all its keywords.
- **Keywords are filters**: click any keyword to see only the photographs that carry it. A "show all" link clears the filter.
- **Tabs**: Selected work, Journal and About sit where the page title would be, with the current page underlined.
- **Journal**: posts that mix text and photographs, with an optional caption under each photograph.
- **Phones**: everything above works on touch screens.

## How a photograph gets onto the site

1. In Capture One, give the photograph a rating of 4 or 5 stars and a year keyword (for example `2013`). Any other keywords become filters on the site.
2. Export JPEGs to a folder. The export recipe must have **Metadata > Keywords** set to **All** and **Include Rating and Color Tag** ticked. Without this the site never sees the keywords.
3. Run the sync script, which mirrors the export folder into the Hugo content folder:

   ```bash
   python3 tools/sync_hugo.py /path/to/export --site . --min-rating 4 --root-series "Selected work"
   ```

   Useful extras: `--list-tags` (read only, shows every keyword it found) and a dry run option; see the top of the script.
4. Preview locally, then publish:

   ```bash
   hugo server
   git add -A && git commit -m "Update photographs" && git push
   ```

The first load after a push can show blank thumbnails until a hard refresh (Ctrl+F5). That is browser caching of the previous page, not a fault.

## Personal notes on photographs

Per-photograph text goes in the captions file the sync script creates, pre-filled with every file name. Add text next to a name to show it in the viewer; leave it empty and nothing is shown.

To change the default line, set `captionInfo` in `hugo.toml`:

```toml
captionInfo = "Shot on 4x5 negative film · Ebony 45S"
```

To turn off shuffling for one album, add `shuffle: false` to that album's front matter.

## Writing a Journal post

```bash
hugo new journal/my-title/index.md
```

Put the photographs in the same folder and refer to them by file name. Text in quotes after the file name becomes a caption:

```markdown
![A man in a hat with a dog](dog.jpg "An optional caption")
```

Photographs are resized to 1600 px wide automatically. New posts start with `draft: true`. Preview them with `hugo server -D`, and change to `draft: false` to publish.

To turn a Google Slides deck into a post, download it as .pptx and run:

```bash
python3 tools/slides_to_journal.py deck.pptx --site .
```

Photographs and captions come across in slide order, and the post is saved as a draft.

## The About page and tabs

- The About page is `content/about.md`. Its images live in `static/`.
- Tabs are the `[[menus.main]]` entries in `hugo.toml`. Add or remove an entry to add or remove a tab. Order is set by `weight`.
- Layout changes are in `layouts/partials/` (`header.html`, `title.html`, `gallery.html`). Styling is in `assets/css/custom.css`.

## Running it yourself

You need Hugo Extended (the theme compiles Sass). Clone with the theme included:

```bash
git clone --recurse-submodules https://github.com/flycatcher27/portfolio.git
cd portfolio
hugo server
```

Publishing is a GitHub Actions workflow in `.github/workflows/`. In the repository settings, set Pages to build from GitHub Actions, and add your own domain if you have one.

One thing that cost an hour: Sass rejects `min()` that contains `calc()`. Use `width` and `max-width` instead.

## Credits and licence

Theme by Nico Kaiser. Layout changes, scripts and content structure by Arvind Raju, written with Claude.

The code and layouts can be reused freely. The photographs are © Arvind Raju, all rights reserved, so please ask before using them.
