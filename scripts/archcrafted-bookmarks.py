#!/usr/bin/env python3
"""ArchCrafted bookmark picker. Use --sync to force a refresh or --list to print entries."""
import argparse, json, re, time, shutil, subprocess as sp, sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

class Export(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack, self.rows = [], {}
        self.pending = self.tag = None

    def handle_starttag(self, tag, attrs):
        if tag in ('h3','a'):
            self.tag, self.parts = tag, []
            self.href = (dict(attrs).get('href') or '').strip()
        elif tag == 'dl':
            self.stack.append(self.pending)
            self.pending = None

    def handle_data(self, data):
        if self.tag:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == 'dl' and self.stack:
            self.stack.pop()
        if tag != self.tag:
            return
        self.tag = None
        name = ' '.join(''.join(self.parts).split())
        if tag == 'h3':
            self.pending = name
            return
        url = self.href
        try:
            parsed = urlsplit(url)
            if parsed.scheme not in ('http','https') or not parsed.hostname or re.search(r'[\x00-\x20\x7f]',url):
                return
        except ValueError:
            return
        folders = list(filter(None, self.stack))
        folder = ' › '.join(folders) or 'Unfiled'
        self.rows[name or parsed.hostname, folder, url] = parsed.hostname

    def menu_rows(self):
        """Map each complete Noctalia row back to its unmodified URL."""
        rows = {}
        counts = {}
        for (title, folder, url), host in self.rows.items():
            domain = host.removeprefix('www.') or host
            base = f'{title}\t{folder} · {domain}'
            row = base
            # Different paths or accounts can share the same visible label.
            number = counts.get(base, 1)
            while row in rows:
                number += 1
                row = f'{base} · {number}'
            counts[base] = number
            rows[row] = url
        return rows

def output(*args):
    return sp.check_output(args, text=True).strip()

import configparser, html, os, sqlite3, tempfile, fcntl
from contextlib import closing

HOME = Path.home()
BASE = HOME/'.local/share/archcrafted-bookmarks'
CACHE = BASE/'bookmarks.html'
BROWSERS = {'brave':'BraveSoftware/Brave-Browser','chromium':'chromium',
            'chrome':'google-chrome','vivaldi':'vivaldi','microsoft-edge':'microsoft-edge',
            'firefox':'.mozilla/firefox','zen':'.zen'}

def source():
    manual = BASE/'source.txt'
    if manual.exists():
        p = Path(manual.read_text().strip()).expanduser()
        if not p.is_absolute() or p.name not in ('Bookmarks','places.sqlite'):
            raise ValueError('source.txt needs the absolute path of Bookmarks or places.sqlite')
        return p
    desktop = ''
    for args in [('xdg-settings','get','default-web-browser'),('xdg-mime','query','default','x-scheme-handler/https')]:
        try:
            desktop = output(*args).removesuffix('.desktop')
        except (OSError,sp.SubprocessError):
            continue
        if desktop:
            break
    key = next((k for k in BROWSERS if k in desktop.lower()),None)
    if not key:
        raise ValueError(f'Unknown browser {desktop!r}. Set {BASE}/source.txt to a bookmark file path.')
    flat = HOME/'.var/app'/desktop
    if key in ('firefox','zen'):
        roots = [HOME/BROWSERS[key], HOME/'.config'/('mozilla/firefox' if key=='firefox' else 'zen')]
        if flat.is_dir():
            roots = [flat/BROWSERS[key],flat/'config/mozilla/firefox']
        for root in roots:
            cfg = configparser.ConfigParser(interpolation=None)
            cfg.read(root/'profiles.ini')
            choices = [root/cfg[s]['Default'] for s in cfg if s.startswith('Install') and 'Default' in cfg[s]]
            profiles = [s for s in cfg if s.startswith('Profile') and 'Path' in cfg[s]]
            choices += [root/cfg[s]['Path'] for s in profiles if cfg[s].get('Default')=='1' or len(profiles)==1]
            for p in choices:
                if (p/'places.sqlite').is_file():
                    return p/'places.sqlite'
        raise ValueError(f'Cannot identify default Firefox/Zen profile. Set {BASE}/source.txt.')
    root = (flat/'config' if flat.is_dir() else Path(os.environ.get('XDG_CONFIG_HOME',HOME/'.config')))/BROWSERS[key]
    state = root/'Local State'
    profile = json.loads(state.read_text()).get('profile',{}).get('last_used','Default') if state.exists() else 'Default'
    if not profile or Path(profile).name != profile or profile=='..':
        raise ValueError('Invalid browser profile')
    return root/profile/'Bookmarks'

def firefox(path):
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=3)) as con:
        data = list(con.execute("""SELECT b.id,b.parent,b.type,b.title,b.guid,p.url
          FROM moz_bookmarks b LEFT JOIN moz_places p ON b.fk=p.id
          WHERE b.type IN (1,2) ORDER BY b.position"""))
    nodes = {i:dict(name=t or '',type='folder' if typ==2 else 'url',url=url,children=[])
             for i,parent,typ,t,g,url in data}
    for i,parent,typ,t,g,url in data:
        if parent in nodes:
            nodes[parent]['children'].append(nodes[i])
    roots = [nodes[i] for i,_,_,_,g,_ in data if g in ('toolbar_____','menu________','unfiled_____','mobile______')]
    if not roots:
        raise ValueError('Missing Firefox bookmark roots')
    return roots

def render(path):
    if path.name=='places.sqlite':
        roots = firefox(path)
    else:
        tree = json.loads(path.read_text(encoding='utf-8'))['roots']
        if not isinstance(tree,dict) or 'bookmark_bar' not in tree:
            raise ValueError('Missing browser bookmark roots')
        roots = list(tree.values())
    lines = ['<!DOCTYPE NETSCAPE-Bookmark-file-1>', '<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">',
             '<TITLE>Bookmarks</TITLE>', '<H1>Bookmarks</H1>', '<DL><p>']
    def walk(node):
        title = html.escape(' '.join(node.get('name','').split()))
        if node['type']=='folder':
            lines.append('<DT><H3>'+title+'</H3>')
            lines.append('<DL><p>')
            for child in node['children']:
                walk(child)
            lines.append('</DL><p>')
        elif node['type']=='url':
            url = node['url']
            if url and re.match(r'^https?://',url,re.I) and not re.search(r'[\x00-\x20\x7f]',url):
                lines.append(f'<DT><A HREF="{html.escape(url)}">{title}</A>')
    for root in roots:
        for node in root['children']:
            walk(node)
    return '\n'.join(lines+['</DL><p>',''])

def write(path,data,mode=0o600):
    if path.exists() and path.read_bytes()==data:
        return
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            tmp.chmod(mode)
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)

def refresh(force=False):
    BASE.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (BASE/'sync.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        # A successful check can leave an unchanged cache with an old mtime.
        status = os.fstat(lock.fileno())
        age = time.time() - status.st_mtime
        if not force and CACHE.is_file() and status.st_size and 0 <= age < 300:
            return
        p = source()
        contents = render(p)
        write(CACHE,contents.encode())
        lock.seek(0)
        lock.truncate()
        lock.write('ok')
        if force:
            print(f"Synced {contents.count('<DT><A ')} web bookmarks from {p} to {CACHE}")

def focus_browser():
    desktop = output('xdg-settings','get','default-web-browser').lower()
    classes = {
        'brave': {'brave','brave-browser','com.brave.browser'},
        'chromium': {'chromium','chromium-browser','org.chromium.chromium'},
        'chrome': {'google-chrome','google-chrome-stable','com.google.chrome'},
        'firefox': {'firefox','org.mozilla.firefox'},
        'vivaldi': {'vivaldi','vivaldi-stable'},
        'zen': {'zen','zen-browser','app.zen_browser.zen'},
    }
    names = next((v for k,v in classes.items() if k in desktop),set())
    windows = [w for w in json.loads(output('hyprctl','-j','clients'))
               if w['class'].lower() in names and w.get('mapped',True)
               and not w.get('hidden') and re.fullmatch(r'0x[\da-fA-F]+',w['address'])]
    if windows:
        def rank(w):
            n = w.get('focusHistoryID',-1)
            return n if n >= 0 else float('inf')
        addr = min(windows,key=rank)['address']
        output('hyprctl','dispatch',f'hl.dsp.focus({{ window = "address:{addr}" }})')

def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    for option in ('sync','list'):
        group.add_argument('--'+option,action='store_true')
    args = cli.parse_args()
    if args.sync:
        return refresh(force=True)
    try:
        refresh()
    except (OSError, ValueError, sqlite3.Error, KeyError, TypeError, configparser.Error) as error:
        if not CACHE.is_file():
            raise
        print('Using cached bookmarks:', error, file=sys.stderr)
    export = Export()
    export.feed(CACHE.read_text(encoding='utf-8'))
    export.close()
    if args.list:
        for title, folder, url in export.rows:
            print(f'[ {folder} ] {title} │ {url}')
        return
    if not export.rows:
        raise ValueError('No web bookmarks in the selected profile.')
    rows = export.menu_rows()
    pick = sp.run(['noctalia','dmenu','-p','Search bookmarks'],
                   input='\n'.join(rows)+'\n',text=True,stdout=sp.PIPE)
    if pick.returncode == 1 and not pick.stdout:
        return
    pick.check_returncode()
    url = rows.get(pick.stdout.rstrip('\n'))
    if url:
        try:
            focus_browser()
        except (OSError,ValueError,sp.SubprocessError) as e:
            print('Workspace focus unavailable:',e)
        sp.run(['xdg-open',url],check=True)

if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,sp.SubprocessError,sqlite3.Error,KeyError,TypeError,configparser.Error) as error:
        print(error,file=sys.stderr)
        if len(sys.argv)==1 and shutil.which('notify-send'):
            sp.run(['notify-send','Bookmarks',str(error)])
        sys.exit(1)
