#!/usr/bin/env python3
"""Rebuild the site's crawler-facing files from the page and its data.

Writes:
  sitemap.xml      every public page, with last-modified dates (for search engines)
  llms.txt         a Markdown summary of the site (for AI agents; see llmstxt.org)
  blogs/feed.xml   an Atom feed of the blog, with one-line summaries (for feed readers and agents)
  blog pages       the chronological archive shared by the index and individual posts
  index.html       plain-HTML <noscript> copies of the papers and projects, which the
               page otherwise renders with JavaScript that most AI crawlers never run

Run after changing index.html, data/*.js or any blog post:
  python3 tools/build_seo.py           write the files
  python3 tools/build_seo.py --check   exit 1 if any of them is stale (dates ignored)
"""
import datetime
import html
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = 'https://flightvin.github.io'
FEED_URL = SITE + '/blogs/feed.xml'
FEED_LINK = f'<link rel="alternate" type="application/atom+xml" title="Vineeth\'s blog" href="{FEED_URL}">'


# ---------------------------------------------------------------- helpers
def read(rel):
    return (ROOT / rel).read_text(encoding='utf-8')


def load_js_array(rel, name):
    match = re.match(r'^\s*const\s+%s\s*=\s*(.*?);\s*$' % name, read(rel), re.S)
    if not match:
        sys.exit(f'build_seo: could not parse {name} in {rel}')
    return json.loads(match.group(1))


def absolute(url):
    if re.match(r'^(https?:|mailto:)', url):
        return url
    return SITE + (url if url.startswith('/') else '/' + url)


def to_markdown(fragment):
    """Inline HTML -> Markdown: links, bold and italics kept, other tags dropped."""
    return _convert(fragment.replace('*', '\\*'))    # literal asterisks (equal contribution) stay literal


def _convert(fragment):
    def link(m):
        return f'[{_convert(m.group(2))}]({absolute(html.unescape(m.group(1)))})'
    text = re.sub(r'<a\s[^>]*?href="([^"]+)"[^>]*>(.*?)</a>', link, fragment, flags=re.S)
    text = re.sub(r'</?(strong|b)(\s[^>]*)?>', '**', text)
    text = re.sub(r'</?(em|i)(\s[^>]*)?>', '*', text)
    text = re.sub(r'<br\s*/?>', ' ', text)
    text = re.sub(r'<[^>]+>', '', text)
    return re.sub(r'\s+', ' ', html.unescape(text)).strip()


def strip_tags(fragment):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', fragment))).strip()


def lastmod(*rels):
    """Date a file last changed: today if it has uncommitted edits, else its last commit."""
    today = datetime.date.today().isoformat()
    dates = []
    for rel in rels:
        try:
            dirty = subprocess.run(['git', 'status', '--porcelain', '--', rel], cwd=ROOT,
                                   capture_output=True, text=True, check=True).stdout.strip()
            committed = subprocess.run(['git', 'log', '-1', '--format=%cs', '--', rel], cwd=ROOT,
                                       capture_output=True, text=True, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            return today
        dates.append(today if dirty or not committed else committed)
    return max(dates)


# ---------------------------------------------------------------- sources
def blog_posts():
    posts = []
    for page in sorted((ROOT / 'blogs').glob('*/index.html')):
        text = page.read_text(encoding='utf-8')
        posts.append({
            'slug': page.parent.name,
            'title': strip_tags(re.search(r'<h1 class="blog-title">(.*?)</h1>', text, re.S).group(1)),
            'datetime': re.search(r'<time datetime="([^"]+)"', text).group(1),
            'date': re.search(r'<time datetime="([^"]+)"', text).group(1)[:10],
            'description': html.unescape(re.search(r'<meta name="description" content="([^"]*)"', text).group(1)),
            'url': f'{SITE}/blogs/{page.parent.name}/',
            'path': f'blogs/{page.parent.name}/index.html',
        })
    return sorted(posts, key=lambda p: (p['datetime'], p['slug']), reverse=True)


def homepage(index):
    bio_cell = re.search(r'<td class="bio-text"[^>]*>(.*?)</td>', index, re.S).group(1)
    paragraphs = re.findall(r'<p>(.*?)</p>', bio_cell, re.S)
    links_bar = re.search(r'<p style="text-align:center">(.*?)</p>', bio_cell, re.S).group(1)
    news = re.findall(r'<li>(.*?)</li>', re.search(r'<ul id="news-list".*?</ul>', index, re.S).group(0), re.S)
    misc = re.findall(r'<div class="misc-title">(.*?)</div>\s*<div class="misc-content">(.*?)</div>', index, re.S)
    return {
        'description': html.unescape(re.search(r'<meta name="description" content="([^"]*)"', index).group(1)),
        'bio': [to_markdown(p) for p in paragraphs],
        'links': re.findall(r'<a href="([^"]+)">(.*?)</a>', links_bar),
        'news': [to_markdown(item) for item in news],
        'misc': [(strip_tags(title), [to_markdown(line) for line in re.split(r'<br\s*/?>', body) if strip_tags(line)])
                 for title, body in misc],
    }


# ---------------------------------------------------------------- outputs
def papers_noscript(papers):
    items = []
    for paper in papers:
        venue = f'<em>{html.escape(paper["venue"])}</em>, {html.escape(paper["year"])}'
        if paper.get('paperType'):
            venue += f' ({html.escape(paper["paperType"])})'
        links = ' / '.join(f'<a href="{html.escape(link["url"])}">{html.escape(link["label"])}</a>'
                           for link in paper.get('links', []))
        items.append(
            f'        <li><a href="{html.escape(paper["titleUrl"])}"><strong>{html.escape(paper["title"])}</strong></a><br>\n'
            f'          {paper["authors"]}<br>\n'
            f'          {venue}<br>\n'
            f'          {paper["description"]}<br>\n'
            f'          {links}</li>')
    return '<noscript>\n      <ul class="noscript-list">\n' + '\n'.join(items) + '\n      </ul>\n    </noscript>'


def projects_noscript(projects):
    items = []
    for project in projects:
        links = ' / '.join(f'<a href="{html.escape(link["url"])}">{html.escape(link["label"])}</a>'
                           for link in project.get('links', []))
        items.append(
            f'        <li><a href="{html.escape(project["titleUrl"])}"><strong>{html.escape(project["title"])}</strong></a>'
            f' ({links})<br>\n          {html.escape(project["description"])}</li>')
    return '<noscript>\n      <ul class="noscript-list">\n' + '\n'.join(items) + '\n      </ul>\n    </noscript>'


def fill_marker(index, name, block):
    pattern = re.compile(r'^([ \t]*)(<!-- seo:%s -->).*?(<!-- /seo:%s -->)' % (name, name), re.M | re.S)
    if not pattern.search(index):
        sys.exit(f'build_seo: marker <!-- seo:{name} --> missing from index.html')
    return pattern.sub(lambda m: f'{m[1]}{m[2]}\n{m[1]}{block}\n{m[1]}{m[3]}', index)


def build_blog_archive(posts, current_slug=None):
    prefix = '../' if current_slug else ''
    items = []
    for post in posts:
        date = post['date']
        current = ' aria-current="page"' if post['slug'] == current_slug else ''
        href = html.escape(f'{prefix}{post["slug"]}/')
        title = html.escape(post['title'])
        items.append(
            f'            <li><time class="news-date" datetime="{date}">{date}</time> '
            f'&nbsp;<a href="{href}"{current}>{title}</a></li>')
    return (
        '<aside class="blog-content blog-archive-panel" aria-label="Blog archive">\n'
        '        <hr class="wp-block-separator has-alpha-channel-opacity" />\n'
        '        <details id="blog-date-archive">\n'
        '          <summary>All posts by date</summary>\n'
        '          <h3 class="blog-archive-heading">All posts by date</h3>\n'
        '          <ul class="blog-archive">\n'
        + '\n'.join(items)
        + '\n          </ul>\n'
        '        </details>\n'
        '      </aside>')


def build_llms(home, papers, projects, posts):
    out = ['# Vineeth Bhat', '', f'> {home["description"]}', '']
    out += [p + '\n' for p in home['bio']]
    out.append('Links: ' + ' | '.join(f'[{strip_tags(label)}]({absolute(href)})' for href, label in home['links']))
    out += ['', '## News', ''] + [f'- {item}' for item in home['news']]
    out += ['', '## Research', '', 'Papers marked "salient" are the most representative.', '']
    for paper in papers:
        venue = f'*{paper["venue"]}*, {paper["year"]}' + (f' ({paper["paperType"]})' if paper.get('paperType') else '')
        links = ', '.join(f'[{link["label"]}]({link["url"]})' for link in paper.get('links', []))
        flag = ' Salient.' if paper.get('highlight') else ''
        out.append(f'- [{paper["title"]}]({paper["titleUrl"]}): {to_markdown(paper["authors"])}. {venue}.{flag} '
                   f'{to_markdown(paper["description"])} Links: {links}.')
    out += ['', '## Projects', '']
    for project in projects:
        out.append(f'- [{project["title"]}]({project["titleUrl"]}): {project["description"]}')
    out += ['', '## Service and teaching', '']
    for title, lines in home['misc']:
        out.append(f'- {title}: ' + '; '.join(lines))
    out += ['', '## Blog', '', f'All posts: {SITE}/blogs/ (Atom feed: {FEED_URL})', '']
    for post in posts:
        out.append(f'- [{post["title"]}]({post["url"]}) ({post["date"]}): {post["description"]}')
    return '\n'.join(out) + '\n'


def build_feed(posts):
    """Atom feed. Dates come from the posts themselves (not git), so the file only changes with the content."""
    def stamp(value):                                    # post times carry no zone; publish them as UTC
        return value if re.search(r'(Z|[+-]\d\d:\d\d)$', value) else value + 'Z'
    entries = []
    for post in posts:
        entries.append(
            '  <entry>\n'
            f'    <title>{html.escape(post["title"], quote=False)}</title>\n'
            f'    <link rel="alternate" type="text/html" href="{post["url"]}"/>\n'
            f'    <id>{post["url"]}</id>\n'
            f'    <published>{stamp(post["datetime"])}</published>\n'
            f'    <updated>{stamp(post["datetime"])}</updated>\n'
            f'    <summary type="text">{html.escape(post["description"], quote=False)}</summary>\n'
            '  </entry>')
    newest = stamp(max(post['datetime'] for post in posts))
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="en">\n'
            "  <title>Vineeth's blog</title>\n"
            "  <subtitle>Vineeth Bhat's notes and blogs on machine learning and systems.</subtitle>\n"
            f'  <link rel="self" type="application/atom+xml" href="{FEED_URL}"/>\n'
            f'  <link rel="alternate" type="text/html" href="{SITE}/blogs/"/>\n'
            f'  <id>{SITE}/blogs/</id>\n'
            f'  <updated>{newest}</updated>\n'
            f'  <author>\n    <name>Vineeth Bhat</name>\n    <uri>{SITE}/</uri>\n  </author>\n'
            f'  <icon>{SITE}/images/favicon/apple-touch-icon.png</icon>\n'
            + '\n'.join(entries) + '\n</feed>\n')


def with_feed_link(text):
    """Feed readers find the feed from any page via this <link> right after the canonical one."""
    if FEED_LINK in text:
        return text
    match = re.search(r'( *)<link rel="canonical" href="[^"]*">\n', text)
    if not match:
        sys.exit('build_seo: a page has no canonical link to place the feed link after')
    return text[:match.end()] + match.group(1) + FEED_LINK + '\n' + text[match.end():]


def build_sitemap(posts):
    entries = [(f'{SITE}/', lastmod('index.html', 'data/papers.js', 'data/projects.js')),
               (f'{SITE}/blogs/', lastmod('blogs/index.html'))]
    entries += [(post['url'], lastmod(post['path'])) for post in posts]
    entries.append((f'{SITE}/data/Vineeth_Bhat_Resume.pdf', lastmod('data/Vineeth_Bhat_Resume.pdf')))
    urls = '\n'.join(f'  <url>\n    <loc>{html.escape(loc)}</loc>\n    <lastmod>{date}</lastmod>\n  </url>'
                     for loc, date in entries)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + '\n</urlset>\n')


def main(argv):
    check = '--check' in argv
    papers = load_js_array('data/papers.js', 'papersData')
    projects = load_js_array('data/projects.js', 'projectsData')
    posts = blog_posts()

    feed_new = build_feed(posts)
    pages = ['blogs/index.html'] + [post['path'] for post in posts]      # pages other than the homepage
    pages_old = {rel: read(rel) for rel in pages}
    pages_new = {rel: with_feed_link(text) for rel, text in pages_old.items()}
    blog_index = 'blogs/index.html'
    pages_new[blog_index] = fill_marker(pages_new[blog_index], 'blog-archive', build_blog_archive(posts))
    for post in posts:
        path = post['path']
        pages_new[path] = fill_marker(pages_new[path], 'blog-archive', build_blog_archive(posts, post['slug']))

    index_old = read('index.html')
    index_new = with_feed_link(index_old)
    index_new = fill_marker(index_new, 'papers', papers_noscript(papers))
    index_new = fill_marker(index_new, 'projects', projects_noscript(projects))
    llms_new = build_llms(homepage(index_new), papers, projects, posts)

    if check:
        sitemap_path = ROOT / 'sitemap.xml'
        sitemap_old = sitemap_path.read_text(encoding='utf-8') if sitemap_path.exists() else ''
        llms_path = ROOT / 'llms.txt'
        llms_old = llms_path.read_text(encoding='utf-8') if llms_path.exists() else ''
        undated = lambda s: re.sub(r'\s*<lastmod>[^<]*</lastmod>', '', s)
        feed_path = ROOT / 'blogs' / 'feed.xml'
        feed_old = feed_path.read_text(encoding='utf-8') if feed_path.exists() else ''
        stale = [name for name, old, new in (('index.html', index_old, index_new), ('llms.txt', llms_old, llms_new),
                                             ('sitemap.xml', undated(sitemap_old), undated(build_sitemap(posts))),
                                             ('blogs/feed.xml', feed_old, feed_new))
                 if old != new]
        stale += [rel for rel in pages if pages_old[rel] != pages_new[rel]]
        if stale:
            print('Stale: ' + ', '.join(stale) + '. Run: python3 tools/build_seo.py')
            return 1
        print(f'Up to date: sitemap.xml ({len(posts) + 3} URLs), llms.txt, blogs/feed.xml ({len(posts)} posts), '
              'noscript copies and feed links.')
        return 0

    for rel, text in pages_new.items():
        if text != pages_old[rel]:
            (ROOT / rel).write_text(text, encoding='utf-8')
    (ROOT / 'index.html').write_text(index_new, encoding='utf-8')     # before dating the homepage
    (ROOT / 'blogs' / 'feed.xml').write_text(feed_new, encoding='utf-8')
    (ROOT / 'llms.txt').write_text(llms_new, encoding='utf-8')
    (ROOT / 'sitemap.xml').write_text(build_sitemap(posts), encoding='utf-8')
    print(f'Wrote sitemap.xml ({len(posts) + 3} URLs), llms.txt, blogs/feed.xml ({len(posts)} posts), '
          'and the noscript copies and feed links in the pages.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
