"""Read public GitHub sources and prepare a local, temporary profile review."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import secrets
import time
from network import PublicReader, ReviewScans, SourceError
import webbrowser

API = 'https://api.github.com'
OWNER = HOME = USER_URL = ''


def configure(username):
    global OWNER, HOME, USER_URL
    username = username.strip().removeprefix('@')
    if not re.fullmatch(r'(?!.*--)[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?', username):
        raise ValueError('Enter a GitHub username, for example octocat.')
    OWNER = username.lower()
    HOME = 'https://github.com/' + OWNER
    USER_URL = f'{API}/users/{OWNER}'


FIELDS = {'about', 'background', 'projects', 'featured', 'skills'}
NAME = r'[A-Za-z0-9_.-]+'
LIMIT = 2_000_000
BRANCH_PART = re.compile(r'(?!\.)(?!.*\.lock$)[A-Za-z0-9_.-]+')


class Stop(Exception):
    """Show only safe messages."""


read = PublicReader(LIMIT)


class Profile(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pins = []
        self.in_pin = self.pinned = self.popular = False
        self.count = 0

    def handle_data(self, data):
        data = data.strip()
        if data == 'Pinned':
            self.pinned = True
        elif data == 'Popular repositories':
            self.popular = True

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'pinned-item-list-item-content' in attrs.get('class', '').split():
            self.in_pin = True
            self.count += 1
        if self.in_pin and tag == 'a':
            match = re.fullmatch('/' + OWNER + '/(' + NAME + ')', attrs.get('href', ''), re.I)
            if match:
                self.pins.append(match[1])
                self.in_pin = False

    def handle_endtag(self, tag):
        if tag == 'li':
            self.in_pin = False


def _page(fetch, offset, total):
    url = f'{USER_URL}/repos?type=owner&sort=full_name&per_page=100&page={offset//100+1}'
    batch = json.loads(fetch(url))
    if len(batch) != min(100, total-offset):
        raise Stop('Incomplete page. Scan again.')
    for r in batch:
        name = r['name']
        if not all((r['private'] is False, r['owner']['login'].lower()==OWNER,
                    re.fullmatch(NAME,name), name not in ('.','..'))):
            raise Stop('Check repository ownership.')
        yield name.lower(), r


def inventory(fetch):
    total = json.loads(fetch(USER_URL))['public_repos']
    rows = {}
    branch = None
    ids = set()
    for offset in range(0,total,100):
        for key, r in _page(fetch, offset, total):
            name = r['name']
            ids.add(r['id'])
            rows[key] = dict(id=r['id'], name=name, url=HOME+'/'+name, pushed=r['pushed_at'],
                             description=r['description'] or '', language=r.get('language'),
                             archived=r['archived'], fork=r['fork'], topics=r.get('topics',[]))
            if key == OWNER:
                branch = r['default_branch']
    if not (len(ids) == len(rows) == total):
        raise Stop('Inventory changed. Scan again.')
    return rows, branch, total


def _profile_pins(html):
    profile = Profile()
    profile.feed(html)
    if profile.pinned:
        unique = {name.lower() for name in profile.pins}
        if profile.count == len(unique) > 0:
            return profile.pins
    elif profile.popular:
        return []
    raise Stop('Check pins and profile branch.')


def _readme_url(branch):
    valid = all(BRANCH_PART.fullmatch(part) for part in branch.split('/'))
    if not valid or '..' in branch or branch.endswith('.'):
        raise Stop('Check pins and profile branch.')
    return f'https://raw.githubusercontent.com/{OWNER}/{OWNER}/refs/heads/{branch}/README.md'


def scan(fetch=read):
    # Check the public count before and after reading repository pages.
    with ThreadPoolExecutor(max_workers=3) as pool:
        page = pool.submit(fetch, HOME)
        rows, branch, total = inventory(fetch)
        final = pool.submit(fetch, USER_URL)
        if OWNER in rows:
            readme = pool.submit(fetch, _readme_url(branch))
            pins = _profile_pins(page.result())
        else:
            readme = None
            profile = Profile()
            profile.feed(page.result())
            pins = profile.pins if profile.pinned else []
        if json.loads(final.result())['public_repos'] != total:
            raise Stop('Inventory changed. Scan again.')
        md = readme.result() if readme else ''
    if readme and not md.strip():
        raise Stop('Empty profile README.')
    return arrange(rows,pins,md)


def quote_runs(markdown):
    """Group adjacent lines at equal quote depth for wrapped code spans."""
    depth = 0
    lines = []
    for line in markdown.splitlines():
        prefix = re.match(r'(?: {0,3}>[ \t]?)*', line)[0]
        level = prefix.count('>')
        if depth != level:
            yield depth, lines
            lines = []
            depth = level
        lines.append(line[len(prefix):])
    yield depth, lines


def visible_lines(markdown):
    """Keep outer literals active when their contents resemble block quotes."""
    owner = 0
    fence = None
    comment = False
    for depth, lines in quote_runs(markdown):
        if depth < owner:
            fence, comment = None, False
        if fence and depth > owner:
            continue
        if not (comment or fence):
            owner = depth
        fence, comment = yield from visible_block(lines, fence, comment)


# Keep list markers with fence openers and preserve wrapped paragraph spans.
LIST_PREFIX = r' {0,3}(?:(?:[-+*]|\d{1,9}[.)])[ \t]{1,4})*'
BLOCK = re.compile(r'(?m)^([ \t]*$| {0,3}#{1,6}(?:[ \t].*)?$|'
                   + LIST_PREFIX + r'(?:`{3,}|~{3,}).*$| {4,}(?:`{3,}|~{3,})[ \t]*$)')
OPEN = re.compile(LIST_PREFIX + r'(`{3,}[^`]*|~{3,}.*)$')


def visible_block(lines, fence, comment):
    for line in BLOCK.split('\n'.join(lines)):
        if fence:
            closing, outside = fence
            line = line.expandtabs(4)
            if closing.fullmatch(line):
                fence = None
                continue
            exit_point = outside.search(line)
            if not exit_point:
                continue
            fence = None
            line = line[exit_point.start():]
        opening = OPEN.fullmatch(line)
        if opening and not comment:
            token = re.match(r'`+|~+', opening[1])[0]
            prefix = opening.string[:opening.start(1)]
            width = len(prefix.expandtabs(4)) if prefix.strip() else 0
            closing = re.compile(fr' {{{width},{width + 3}}}{token[0]}{{{len(token)},}}[ \t]*')
            # A list ends at the first nonblank line outside its content margin.
            outside = re.compile(fr'(?m)^(?![ \t]{{{width}}})[ \t]*\S')
            fence = closing, outside
            continue
        line, comment = visible_text(line, comment)
        yield from line.splitlines()
    return fence, comment


MARKER = re.compile(r'\\[\\`<]|<!--|`+')


def visible_text(line, comment):
    parts = []
    start = 0
    while start < len(line):
        if comment:
            end = line.find('-->', start)
            if end < 0:
                break
            start = end + 3
            comment = False
            continue
        marker = MARKER.search(line, start)
        if not marker:
            parts.append(line[start:])
            break
        parts.append(line[start:marker.start()])
        start = marker.end()
        if marker[0].startswith('\\'):
            parts.append(marker[0])
            continue
        comment = marker[0] == '<!--'
        if not comment:
            closing = re.compile(r'(?<!`)'+marker[0]+r'(?!`)').search(line, start)
            if closing:
                start = closing.end()
            else:
                parts.append(marker[0])
    return ''.join(parts), comment


def project_blocks(text):
    return re.split(r'\n[ \t]*\n', re.sub(r'\r\n?', '\n', text))


def _placements(md):
    groups, positions = {}, {}
    section = 'Profile'
    title = r"""(?:[ \t]+(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\((?:\\.|[^()\\])*\)))?"""
    destination = re.escape(HOME) + '/(' + NAME + r')/?(?:[?#](?:[^\s<>()]|\([^()\s<>]*\))*)?(?(1)>)'
    inline = re.compile(r'\]\([ \t]*(<)?' + destination + title + r'[ \t]*\)', re.I)
    for line in visible_lines(md):
        if line.startswith('#'):
            section = line.strip('# ')
        for _, name in inline.findall(line):
            key = name.lower()
            groups.setdefault(key, []).append(section)
            positions.setdefault(section, []).append(key)
    return groups, positions


def arrange(rows, pins, md):
    groups, positions = _placements(md)
    order = dict.fromkeys(map(str.lower,pins),'Pinned')
    for key, labels in groups.items():
        order.setdefault(key,labels[0])
    if order.keys() - rows.keys():
        raise Stop('Check links to renamed projects.')
    if OWNER in rows:
        order[OWNER] = 'Profile page'
    order.update(dict.fromkeys(sorted(rows.keys()-order.keys()),'Unplaced'))
    repos = []
    for key, group in order.items():
        labels = groups.get(key,[])
        if len(set(labels)) > 1:
            group = 'Check placement'
        repos.append(dict(rows[key],group=group,groups=labels))
    # Bind descriptions, source identities, groups and pin positions.
    payload = json.dumps([repos,md,pins],sort_keys=True)
    stamp = hashlib.sha256(payload.encode()).hexdigest()
    return dict(repos=repos, stamp=stamp, positions=positions)


def evidence(r):
    s = ' '.join(r['description'].split())
    if not s or len(s)>310 or re.search(r'https?://|[<>\[\]]|\b(TODO|planned|coming soon|deprecated|prototype only)\b',s,re.I):
        return ''
    return s if s.endswith(('!', '?')) else s.rstrip('.')+'.'


def matches(text, r):
    base = r'(?<![^\s(<\[{"‘“])(?:https?://)?(?:www\.)?github\.com/'+OWNER+'/'
    slug = re.escape(r['name'])
    url = re.compile(base+slug+r'(?:\.git)?\.*(?![\w.-])', re.I)
    title = r'\b'+r'[\W_]+'.join(map(re.escape,re.findall('[a-z0-9]+',r['name'],re.I)))+r'\b'
    title = re.compile(title,re.I)
    link = re.compile(r'(?:\[[^]]*\]\()?(?:https?://|github\.com/)\S+',re.I)
    label = display_title(r).casefold()
    found = []
    ambiguous = False
    blocks = project_blocks(text) if isinstance(text,str) else text
    for block in blocks:
        if url.search(block):
            found.append(block)
            links = re.findall(r'github\.com/[\w.-]+/[\w.-]+',block,re.I)
            ambiguous |= len(links)!=1
        elif (title.search(link.sub('',block)) or
              block.strip().split('\n',1)[0].strip().casefold() == label):
            found.append(block)
            ambiguous = True
    return '\n\n'.join(found), ambiguous or len(found)>1


def skill_key(text):
    return ' '.join(text.casefold().replace('-', ' ').split()).removesuffix(' (programming language)')


def skill_choices(skills):
    choices = {}
    for entry in skills.splitlines():
        entry = entry.strip()
        if entry and entry != '-':
            choices.setdefault(skill_key(entry), entry)
    return choices


def skill_links(repo, available, current):
    from operator import itemgetter
    labels = re.findall(r'^Skill:[ \t]*([^\r\n]+)$', current, re.M | re.I)
    linked = skill_choices('\n'.join(labels))
    choices = {key: value for key, value in available.items() if key not in linked}
    keys = list(map(skill_key, repo['topics']))
    description = skill_key(repo['description'])
    language = skill_key(repo['language'] or '')
    matches = []
    for key, label in choices.items():
        if key == language:
            continue
        phrase = r'(?<![\w+#])'+re.escape(key)+r'(?![\w+#])'
        if key in keys:
            matches.append((keys.index(key), label))
        elif re.search(phrase, description):
            matches.append((len(keys), label))
    limit = max(0, 5-len(linked))
    return dict(language=repo['language'], linked=list(linked.values()), choices=list(choices.values()), limit=limit,
                suggested=list(map(itemgetter(1), sorted(matches)[:limit])))


def display_title(repo):
    # Keep the exact slug in URLs and matching, including visibility suffixes.
    slug = repo['name']
    return re.sub(r'[-_]public$', '', slug, flags=re.I).replace('-', ' ').replace('_', ' ').strip() or slug


def skill_label(skill):
    acronyms = {'csv', 'xml', 'json', 'pdf', 'html', 'sql', 'css', 'cli', 'api', 'ai', 'hcm'}
    if not skill.islower():
        return skill
    return ' '.join(word.upper() if word in acronyms else word.capitalize() for word in skill.split())


# Convert only unambiguous instruction patterns. Leave qualifiers and
# unknown constructions intact. Never infer authorship from account ownership.
def project_copy(text):
    verbs = {'filter','split','run','find','create','compare','review','check',
             'convert','export','import','generate','track','save','validate'}
    def coordinated(rest):
        pair = re.fullmatch(r'and (\w+) (.+)', rest)
        if pair and pair[1] in verbs and not re.search(r'\bthen\b', pair[2]):
            return f'and {pair[1]}s {pair[2]}'
        tail = re.fullmatch(r'(.+), then (\w+) (.+)', rest)
        if tail and tail[2] in verbs and not re.search(r'\bthen\b', tail[1]):
            return f'{tail[1]}, then {tail[2]}s {tail[3]}'
        return None

    def sentence(line):
        first, _, rest = line.partition(' ')
        if first.lower() not in verbs or not rest or first != first.capitalize():
            return line
        if re.search(r"\b(you|your|yourself|or|but|don't|do not)\b", rest, re.I):
            return line
        if re.search(r'\b(and|then)\b', rest):
            rest = coordinated(rest)
            if rest is None:
                return line
        elif not re.match(r'(?:a|an|the|each|all|large|multiple|local)\b', rest):
            return line
        return f'{first}s {rest}'

    return ' '.join(sentence(line) for line in re.split(r'(?<=[.!?]) +',text))


def _about_examples(about, work, ranked):
    # Pin order is not evidence that a personal narrative needs replacing.
    remaining = about.lstrip()[len(work.lstrip()):].strip()
    preserve = (re.search(r"\b(?:I|my|we|our)\b", remaining, re.I)
                or len(about.split()) >= 45 or '\n' in about.strip()
                or HOME.casefold() in about.casefold()
                or any(display_title(r).casefold() in about.casefold() for r in ranked))
    return [] if preserve else ranked[:3]


def _about_card(about, work, ranked, featured, add):
    examples = _about_examples(about, work, ranked)
    lines = [about.rstrip()]
    for r in examples:
        lines.append(display_title(r) + '\n' + evidence(r))
    draft = '\n\n'.join([*lines, HOME]) if examples else about
    card = add('About','Selected projects' if examples else 'About',about,draft,HOME,'',not ranked)
    card['sources'] = [r['url'] for r in examples]
    card['portfolio'] = bool(re.search(r'github\.com/'+OWNER+r'/?(?=$|[?#\s),])',featured,re.I))


def cards(repos, data):
    about, work = data['about'], data['background']
    if work.strip() == '-' or not about.lstrip().startswith(work.lstrip()):
        raise Stop('Select your professional opening in About.')
    result = []

    def add(section, title, before, after, url, note, locked=False):
        result.append(dict(section=section,title=title,before=before,after=after,
                           url=url,note=note,locked=locked))
        return result[-1]

    active = [r for r in repos if r['group'] not in ('Unplaced','Profile page')]
    ranked = [r for r in active if all((r['group']!='Check placement',not r['archived'],not r['fork'],evidence(r)))]
    _about_card(about, work, ranked, data['featured'], add)
    project_cards(active, ranked, data, add)
    return result


def project_cards(active, ranked, data, add):
    blocks = project_blocks(data['projects'])
    available = skill_choices(data["skills"])
    for r in active:
        current, unsure = matches(blocks,r)
        managed = re.search('connected app|sync automatically|cannot be edited|managed by|external app',current,re.I)
        locked = any((unsure, r not in ranked, managed))
        note = 'Keep dates and existing associations.' if current else 'Check for a renamed entry.'
        if locked:
            note = 'Check the match manually. Excluded from approved drafts.'
        text = evidence(r)
        if not current and not locked:
            text = project_copy(text)
        card = add('Projects',display_title(r),current,text,r['url'],r['group']+' · '+note,locked)
        if not locked:
            card['skills'] = skill_links(r,available,current)
    _featured_cards(ranked, data['featured'], add)
    _skill_cards(ranked, data['skills'], add)


def _featured_cards(ranked, featured, add):
    featured = project_blocks(featured)
    for r in ranked[:3]:
        if not matches(featured,r)[0]:
            add('Featured',display_title(r),'',project_copy(evidence(r)),r['url'],'')


def _skill_cards(ranked, skills, add):
    seen = set()
    lines = skills.replace('-', ' ').lower().splitlines()
    skills = re.sub(r'[^\S\n]+', ' ', '\n'.join(lines))
    for r in ranked:
        for tag in filter(None,[r['language'],*r['topics']]):
            skill = ' '.join(tag.replace('-',' ').split())
            key = skill.lower()
            if any((key in seen,not re.fullmatch(r'[\w+#. ]{2,35}',skill),
                    re.search(r'(?<![\w+#])'+re.escape(key)+r'(?![\w+#])',skills))):
                continue
            seen.add(key)
            label = skill_label(skill)
            add('Skills',label,'',label,r['url'],'')
            break


def evaluate(action, body, reader=scan):
    if (action,body) == ('scan',{}):
        return reader()
    if action not in {'compare','verify'} or set(body)!=FIELDS|{'stamp'}:
        raise Stop('Check the four sections and selection.')
    if any(not isinstance(v, str) or not v.strip() for v in body.values()):
        raise Stop('Use a dash for an empty list.')
    live = reader()
    if not secrets.compare_digest(body['stamp'], live['stamp']):
        raise Stop('GitHub changed. Review the new order and descriptions.')
    return dict(stamp=live['stamp'], cards=cards(live['repos'], body))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        if args:
            self.close_connection = True

    def reply(self, status, value, mime='application/json'):
        raw = value if isinstance(value, bytes) else json.dumps(value).encode()
        self.send_response(status)
        self.send_header('Content-Type', mime+'; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if (self.headers.get('Host'),self.path) != (self.server.address,self.server.prefix):
            return self.reply(404, {})
        root = Path(__file__).parent
        page = (root / 'index.html').read_bytes()
        for script in ('review.js', 'controls.js', 'insights.js'):
            page = page.replace(('/* ' + script + ' */').encode(), (root / script).read_bytes())
        self.reply(200, page, 'text/html')

    def do_POST(self):
        host = self.server.address
        request = (self.headers.get('Host'), self.headers.get('Origin'),
                   self.headers.get_content_type(), self.path.startswith(self.server.prefix))
        if request != (host, 'http://'+host, 'application/json', True):
            return self.reply(403, {})
        try:
            n = int(self.headers.get('Content-Length', 0))
            if n not in range(1,LIMIT+1):
                raise Stop('Check input size.')
            body = json.loads(self.rfile.read(n))
            action = self.path[len(self.server.prefix):]
            if action != 'end':
                result = {} if action == 'active' else evaluate(action, body, lambda: self.server.scans.get(action, self.server.reader))
                self.server.last = time.monotonic()
        except (Stop, SourceError) as exc:
            return self.reply(409, {'error':str(exc)})
        except Exception:
            return self.reply(503, {'error':'Check network access and GitHub limits.'})
        if action == 'end':
            try:
                self.reply(200, {})
            finally:
                self.server.done = True
            return
        self.reply(200, result)


class LocalReview(ThreadingHTTPServer):
    def __init__(self, reader=scan):
        super().__init__(('127.0.0.1', 0), Handler)
        self.scans = ReviewScans()
        if reader is scan:
            public = PublicReader(LIMIT)
            reader = lambda: scan(public)
        self.reader = reader
        self.timeout = 0.5
        self.address = '127.0.0.1:'+str(self.server_port)
        self.prefix = '/'+secrets.token_urlsafe(24)+'/'
        self.url = 'http://'+self.address+self.prefix
        self.done = False
        self.last = time.monotonic()

    def handle_error(self, request, client_address):
        if self.verify_request(request,client_address):
            request.close()

    def run(self):
        while not self.done and time.monotonic()-self.last < 1920:
            self.handle_request()


DATA = Path.home() / '.local' / 'share' / 'linkedin-studio'


def default_account():
    try:
        return (DATA / 'account.txt').read_text(encoding='utf-8').strip()
    except FileNotFoundError:
        return ''


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--open', action='store_true', help='Open the review')
    cli.add_argument('--check', action='store_true', help='Count public projects and pins')
    cli.add_argument('username', nargs='?', help='Public GitHub username')
    args = cli.parse_args()
    try:
        configure(args.username if args.username is not None else default_account() or input('GitHub username: '))
    except (OSError, EOFError, ValueError, KeyboardInterrupt):
        cli.error('Enter a valid GitHub username.')
    if args.check:
        try:
            repos = scan()['repos']
            print(len(repos), 'public repositories,', sum(r['group']=='Pinned' for r in repos), 'pins')
        except Exception:
            raise SystemExit('Check connectivity, limits and layout.') from None
        return
    with LocalReview() as server:
        print('Open locally. Ctrl+C to stop.', server.url, flush=True)
        if args.open:
            webbrowser.open(server.url)
        try:
            server.run()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
