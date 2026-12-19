#!/usr/bin/env python3
"""Rebuild the site's crawler-facing files from the page and its data.

Writes:
  sitemap.xml  every public page, with last-modified dates (for search engines)
  llms.txt     a Markdown summary of the site (for AI agents; see llmstxt.org)
  index.html   plain-HTML <noscript> copies of the papers and projects, which the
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
            'date': re.search(r'<time datetime="([^"]+)"', text).group(1)[:10],
            'description': html.unescape(re.search(r'<meta name="description" content="([^"]*)"', text).group(1)),
            'url': f'{SITE}/blogs/{page.parent.name}/',
            'path': f'blogs/{page.parent.name}/index.html',
        })
    return sorted(posts, key=lambda p: (p['date'], p['slug']), reverse=True)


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
    pattern = re.compile(r'(<!-- seo:%s -->).*?(<!-- /seo:%s -->)' % (name, name), re.S)
    if not pattern.search(index):
        sys.exit(f'build_seo: marker <!-- seo:{name} --> missing from index.html')
    return pattern.sub(lambda m: m.group(1) + '\n    ' + block + '\n    ' + m.group(2), index)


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
    out += ['', '## Blog', '', f'All posts: {SITE}/blogs/', '']
    for post in posts:
        out.append(f'- [{post["title"]}]({post["url"]}) ({post["date"]}): {post["description"]}')
    return '\n'.join(out) + '\n'


def build_sitemap(posts):
    entries = [(f'{SITE}/', lastmod('index.html', 'data/papers.js', 'data/projects.js')),
               (f'{SITE}/blogs/', lastmod('blogs/index.html'))]
    entries += [(post['url'], lastmod(post['path'])) for post in posts]
    entries.append((f'{SITE}/data/resume.pdf', lastmod('data/resume.pdf')))
    urls = '\n'.join(f'  <url>\n    <loc>{html.escape(loc)}</loc>\n    <lastmod>{date}</lastmod>\n  </url>'
                     for loc, date in entries)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + '\n</urlset>\n')


def main(argv):
    check = '--check' in argv
    papers = load_js_array('data/papers.js', 'papersData')
    projects = load_js_array('data/projects.js', 'projectsData')
    posts = blog_posts()

    index_old = read('index.html')
    index_new = fill_marker(index_old, 'papers', papers_noscript(papers))
    index_new = fill_marker(index_new, 'projects', projects_noscript(projects))
    llms_new = build_llms(homepage(index_new), papers, projects, posts)

    if check:
        sitemap_path = ROOT / 'sitemap.xml'
        sitemap_old = sitemap_path.read_text(encoding='utf-8') if sitemap_path.exists() else ''
        llms_path = ROOT / 'llms.txt'
        llms_old = llms_path.read_text(encoding='utf-8') if llms_path.exists() else ''
        undated = lambda s: re.sub(r'\s*<lastmod>[^<]*</lastmod>', '', s)
        stale = [name for name, old, new in (('index.html', index_old, index_new), ('llms.txt', llms_old, llms_new),
                                             ('sitemap.xml', undated(sitemap_old), undated(build_sitemap(posts))))
                 if old != new]
        if stale:
            print('Stale: ' + ', '.join(stale) + '. Run: python3 tools/build_seo.py')
            return 1
        print(f'Up to date: sitemap.xml ({len(posts) + 3} URLs), llms.txt, index.html noscript copies.')
        return 0

    (ROOT / 'index.html').write_text(index_new, encoding='utf-8')     # before dating the homepage
    (ROOT / 'llms.txt').write_text(llms_new, encoding='utf-8')
    (ROOT / 'sitemap.xml').write_text(build_sitemap(posts), encoding='utf-8')
    print(f'Wrote sitemap.xml ({len(posts) + 3} URLs), llms.txt and the noscript copies in index.html.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
