The template for this website was appropriated and modified from the source code of [Jon Barron's public academic website](https://jonbarron.info/). Significant custom JavaScript and CSS have been added to tailor the design and functionality.

## Search engines and AI agents

`sitemap.xml`, `llms.txt`, the blog's Atom feed (`blogs/feed.xml`), the chronological archive in the blog pages, the feed links in each page and the `<noscript>` copies of the papers and projects in `index.html` are generated. After changing `index.html`, `data/*.js` or a blog post, run:

```bash
python3 tools/build_seo.py
```

`python3 tests/test_seo.py` fails if they are out of date.
