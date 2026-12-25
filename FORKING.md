# Making your own photo site from this one

This is a quiet photo site built with Hugo. You export photographs from your editor, run one command, and they appear on the site. A rating and a few keywords decide where each photograph goes. Follow the steps in order. The first run takes about an hour, and after that adding photographs takes minutes.

**Important:** the photographs and the About text in this repository belong to Arvind Raju. Step 3 removes them. Please don't publish them under your own name.

## 1. Fork and clone

Click **Fork** on the GitHub page, then clone your fork with its theme included:

```bash
git clone --recurse-submodules https://github.com/<your-username>/<repo-name>.git
cd <repo-name>
```

## 2. Install the tools

You need three things:
- **Hugo, Extended edition.** See gohugo.io/installation. Check with `hugo version`, which must say "extended".
- **Git.**
- **Python 3.** Nothing extra to install.

On Windows, install WSL (Ubuntu) and do everything inside it. Keep your photographs outside the repository, for example in a folder called `export`.

## 3. Remove Arvind's content

```bash
git rm -rq content/selected-work static/about-portrait.jpg static/about-camera.jpg
git rm -rq content/journal/*/ 2>/dev/null || true
ls static/CNAME 2>/dev/null && git rm -q static/CNAME
git commit -m "Remove the original photographer's content"
```

Keep `content/journal/_index.md` and `content/about.md`. They are the page shells.

## 4. Make it yours

- **`hugo.toml`:** set `baseURL`, the site `title`, the author name, and `captionInfo`, which is the default line under every photograph (for example "Shot on 35mm film · Leica M6"). Rename the tabs under `[[menus.main]]` if you like.
- **Series:** find the `[[params.series]]` blocks near the bottom. Delete the ones for Bangalore Parks and Foundry. You can add your own later (see step 8), or leave none and no Series line shows.
- **`content/about.md`:** rewrite it in your own words, with your own picture.
- **`README.md`:** replace the credits and licence line with your own.
- **`tools/sync.sh`:** change the export folder path on the second line. Remove `--always-include Foundry`, or replace it with a keyword of yours.

## 5. Export your photographs

Export JPEGs, 2048 px on the long edge, quality 80, into your export folder. The site reads two things embedded in each file, so your export settings matter:

- **Star rating.** Rate each photograph. **5 stars** appear on the main page. **4 stars** appear only inside a series.
- **Keywords.** Give every photograph one **year keyword** such as `2019`. This shows on hover. Any other keywords (a place, a subject) become clickable filters.

In **Capture One**, set the export recipe's Metadata to Keywords: All, and tick "Include Rating and Color Tag". In **Lightroom**, set Export > Metadata to "All Metadata". Without this the site sees no keywords and no ratings.

## 6. Check, then sync

```bash
python3 tools/sync_hugo.py <export-folder> --site . --list-tags
```

This only reads. It lists every photograph with its rating and keywords, so you can spot misspellings and missing years. Then:

```bash
bash tools/sync.sh
hugo server
```

Open `localhost:1313`. Per-photograph notes go in the `captions.txt` file the sync creates in your export folder, in the form `filename.jpg | your text`. A line with no text shows nothing.

## 7. Publish on GitHub Pages

1. In your repository, go to **Settings > Pages** and set the source to **GitHub Actions**.
2. Push your work:
   ```bash
   git add -A && git commit -m "My photographs" && git push
   ```
3. Open the **Actions** tab. The build runs on every push and takes a couple of minutes. When it is green, your site is live at `https://<your-username>.github.io/<repo-name>/`.
4. Check the workflow in `.github/workflows/` and make sure `baseURL` in `hugo.toml` matches your address. A wrong `baseURL` is the usual cause of broken pictures and styling.

For your own domain, add it under Settings > Pages > Custom domain, point your DNS at GitHub as it describes, then update `baseURL`.

## 8. Everyday use

- **Add photographs:** rate, keyword, export, then `bash tools/sync.sh`, preview and push.
- **Add a series:** a series is just a keyword. In `hugo.toml` add:
  ```toml
  [[params.series]]
    name = "Harbour"
    keywords = ["Harbour", "Docks"]
    intro = "A short paragraph shown at the top of the series."
  ```
  A series can gather several keywords. Series that match no photographs stay hidden.
- **Write a Journal post:** `hugo new journal/my-title/index.md`, put photographs in the same folder, and write in plain text. Posts start as drafts, so change `draft: true` to `false` to publish. Preview drafts with `hugo server -D`.
- **Turn a slideshow into a post:** download a deck as .pptx and run `python3 tools/slides_to_journal.py deck.pptx --site .`

## 9. Things that trip people up

- Blank thumbnails after a push mean your browser is showing a cached page. Press Ctrl+F5.
- Yellow "deprecated" warnings from Hugo are harmless.
- Don't put your export folder inside the repository, because the originals are large.
- A photograph with no rating is skipped by the sync, with a warning.

Questions about the setup: open an issue on the repository.
