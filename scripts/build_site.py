"""Render the Pages site from the checked-in README and canonical rule catalog."""
import argparse
from html import escape
import json
from pathlib import Path
import re

from rule_catalog import BASE_URL, BUSINESS, CLIENT_FORMATS, FORMATS, GUARD, REPOSITORY
from update_rule_catalog import subscription, sync_catalog_files

ROOT = Path(__file__).resolve().parents[1]
OWNER, PROJECT = REPOSITORY.split('/')
SITE = f'https://{OWNER}.github.io/{PROJECT}/'
STATIC = ('app.js', 'style.css', 'assets/mark.svg', 'assets/routes.svg',
          'assets/routes-mobile.svg', 'assets/share.png', 'assets/icon.png')


def setup_prompt(readme):
    section = readme.partition('<a id="agent-prompt"></a>')[2]
    section, end, _ = section.partition('<a id="rule-subscriptions"></a>')
    blocks = re.findall(r'^```text\n(.+?)\n```$', section, re.MULTILINE | re.DOTALL)
    if not end or len(blocks) != 1 or not blocks[0].strip():
        raise ValueError('Expected one setup prompt in the README introduction')
    return blocks[0]


def catalog():
    clients = {}
    for client, fmt in CLIENT_FORMATS.items():
        rules = []
        for i, rule in enumerate((GUARD, *BUSINESS)):
            path = rule.path(fmt)
            rules.append({
                'order': f'{i:02}' if i else '防护', 'id': rule.id, 'name': rule.label,
                'action': rule.action, 'url': BASE_URL + path, 'file': path.split('/')[-1],
            })
        clients[client] = {
            'agent': f'https://raw.githubusercontent.com/{REPOSITORY}/master/subscriptions/{client}.json',
            'docs': subscription(client)['adapter_url'], 'ext': FORMATS[fmt][1:].upper(), 'rules': rules,
        }
    return clients


def render():
    sync_catalog_files(ROOT)
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    layout = (ROOT / 'site/index.html').read_text(encoding='utf-8')
    values = {
        'REPO': f'https://github.com/{REPOSITORY}', 'BASE': BASE_URL, 'SITE': SITE,
        'PROMPT': escape(setup_prompt(readme)),
        # An HTML parser recognizes </script> even in a JSON string.
        'CAT': json.dumps(catalog(), ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c'),
    }
    return re.sub(r'%%([A-Z]+)%%', lambda m: values[m[1]], layout)


def build(output):
    """Write only public files. Never merge a deployment with a previous build."""
    html = render()
    output.mkdir(parents=True, exist_ok=False)
    (output / 'assets').mkdir()
    (output / '.nojekyll').touch()
    (output / 'index.html').write_bytes(html.encode('utf-8'))
    for name in STATIC:
        (output / name).write_bytes((ROOT / 'site' / name).read_bytes())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='new directory for the static site')
    build(parser.parse_args().output)
