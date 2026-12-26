"""Build only the legacy Pages redirect. All instructions live in the README."""
import argparse
from pathlib import Path
import re

from rule_catalog import REPOSITORY
from update_rule_catalog import sync_catalog_files

ROOT = Path(__file__).resolve().parents[1]
REPO = f'https://github.com/{REPOSITORY}'


def setup_prompt(readme):
    begin, end = '<a id="agent-prompt"></a>', '<a id="rule-subscriptions"></a>'
    section = readme.partition(begin)[2].partition(end)[0]
    blocks = re.findall(r'^```text\n(.+?)\n```$', section, re.MULTILINE | re.DOTALL)
    if (readme.count(begin) != 1 or readme.count(end) != 1 or len(blocks) != 1
            or not blocks[0].strip() or readme.index(begin) > readme.index(end)):
        raise ValueError('Expected one setup prompt in the README introduction')
    return blocks[0]


def render():
    sync_catalog_files(ROOT)
    setup_prompt((ROOT / 'README.md').read_text(encoding='utf-8'))
    layout = (ROOT / 'site/index.html').read_text(encoding='utf-8')
    return layout.replace('%%REPO%%', REPO)


def build(output):
    html = render()
    output.mkdir(parents=True, exist_ok=False)
    (output / '.nojekyll').touch()
    (output / 'index.html').write_bytes(html.encode('utf-8'))
    (output / 'app.js').write_bytes((ROOT / 'site/app.js').read_bytes())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='new directory for the static site')
    build(parser.parse_args().output)
