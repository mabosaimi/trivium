# quiz-cli

A terminal session that shows names from a release and records who got them.

It exists to prove one thing: an app needs only a release's files. It imports nothing from trivium and nothing outside Python's standard library. It reads `manifest.json`, `things.jsonl.gz` and one pool file, and it writes answer records in the shape `docs/design.md` §11 describes.

```
python examples/quiz-cli/quiz_cli.py --release out/release-0001 --pool names --rounds 5 --answers answers.jsonl
```

For each name, type `g` for "got it" and anything else to pass. It refuses a release whose `format` it does not know.
