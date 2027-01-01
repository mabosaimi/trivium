# explorer

One static page that shows a release to a visitor. The reference run's newest releases are at https://mabosaimi.github.io/trivium/.

It proves from a browser what the other example proves from a terminal: an app needs only a release's files. It has no server, no build step and no package, and it loads nothing from another host. It reads `manifest.json`, `things.jsonl.gz`, `changes.json`, `credits.json` and each pool's `.jsonl.gz`, and it refuses a release whose `format` it does not know.

A visitor can:

- find a thing by its name or an accepted spelling, folded as the engine folds a text;
- browse by category and kind;
- open a thing: its names, kind, category and regions, its place, and the parts of its score;
- see what the release added and removed;
- play "which is better known?", which needs fame alone.

Ties between things come with the facts file, which no release holds yet. The page says so and shows none.

The page speaks Arabic and English, and shows a list in any other language with English words around it. It keeps nothing and sends nothing back.

## Try it

Serve the repo's root, then name a release folder. Here it is the one the quick start writes:

```
python3 -m http.server --bind 127.0.0.1
```

Open `http://127.0.0.1:8000/examples/explorer/?release=../../out/release-0001/`. Opened as a file the page shows nothing: a browser loads its modules only over http.

Without `?release=` the page looks in the folders [index.html](index.html) lists: `releases/<profile>/` beside it, one for each profile in [profiles/](../../profiles/). [tools/site.py](../../tools/site.py) gathers that layout from the releases on GitHub, and [explorer.yml](../../.github/workflows/explorer.yml) publishes it.

## Files

- [index.html](index.html), [explorer.css](explorer.css), [icon.svg](icon.svg): the page, and the list of release folders.
- [release.js](release.js): reads a release folder. Every file and field the page reads is named there.
- [fold.js](fold.js): the engine's folding of a text.
- [model.js](model.js): places, search, a thing's detail, the pair for the game. It draws nothing.
- [strings.js](strings.js): the page's words in each language.
- [dom.js](dom.js), [views.js](views.js), [app.js](app.js): what is drawn, and the address it follows.
- [package.json](package.json): tells Node these files are modules, for the tests. Nothing is installed.

[tests/test_explorer.py](../../tests/test_explorer.py) runs the folding, the reader and the model under Node. What is drawn is seen only in a browser.
