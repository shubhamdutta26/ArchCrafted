"""Offline checks for the user guides. Only execute fixed, read-only help commands."""
from pathlib import Path
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
GUIDES = [ROOT / 'README.md', ROOT / 'CHANGELOG.md', *sorted(DOCS.glob('*.md'))]


def headings(text):
    # Simple ATX headings used by the linked sections in these guides.
    for heading in re.findall(r'^#{1,6} +(.+)$', text, re.M):
        yield re.sub(r'[^\w -]', '', heading.lower()).replace(' ', '-')


class Documentation(unittest.TestCase):
    def test_local_links(self):
        for source in GUIDES:
            for url in re.findall(r'\]\(([^\s)]+)\)', source.read_text()):
                if re.match(r'^[a-z]+:', url):
                    continue
                path, _, fragment = url.partition('#')
                target = source.parent / path if path else source
                with self.subTest(source=source.name, link=url):
                    self.assertTrue(target.exists(), f'Missing target {target}')
                    if fragment and target.suffix == '.md':
                        self.assertIn(fragment, set(headings(target.read_text())))

    def test_entry_points(self):
        start = (DOCS / 'START-HERE.md').read_text()
        for command in ('bash install.sh --install --profile personal', 'archcrafted-update --plan',
                        'archcrafted-update --finish', 'archcrafted-doctor --issues'):
            self.assertIn(command, start)
        upstream = (ROOT / 'scripts/repository_updates.py').read_text()
        repo, branch = re.search(r"^UPSTREAM = '([^:]+):([^']+)'", upstream, re.M).groups()
        self.assertIn(f'git clone --branch {branch} https://github.com/{repo}.git', start)
        for command, script in [('bash install.sh', 'install.sh'),
                                ('archcrafted-update', 'scripts/archcrafted-update.sh'),
                                ('archcrafted-checkupdates', 'scripts/archcrafted-checkupdates.sh'),
                                ('archcrafted-doctor', 'scripts/archcrafted-doctor.sh')]:
            help_text = subprocess.check_output(['bash', script, '--help'], cwd=ROOT, text=True)
            supported = set(re.findall(r'--[a-z][-a-z]*', help_text))
            for source in GUIDES:
                for option in re.findall(r'(?<![\w-])' + re.escape(command) + r' +(--[a-z][-a-z]*)',
                                         source.read_text()):
                    with self.subTest(source=source.name, command=command, option=option):
                        self.assertIn(option, supported)

    def test_release_instructions(self):
        version = (ROOT / 'VERSION').read_text().strip()
        release = (DOCS / 'RELEASE.md').read_text()
        self.assertIn(f'**v{version}**', (ROOT / 'README.md').read_text())
        self.assertIn(f'v{version}', release.splitlines()[0])
        self.assertIn(f'## {version}', (ROOT / 'CHANGELOG.md').read_text().splitlines())
        ci = (ROOT / '.github/workflows/ci.yml').read_text()
        commands = re.findall(r'^ +((?:bash|python3) tests/\S+)\s*$', ci, re.M)
        self.assertIn('bash tests/run.sh', commands)
        checklist = release.split('## Local verification', 1)[1].splitlines()
        for command in commands:
            self.assertIn(command, checklist)


if __name__ == '__main__':
    unittest.main()
