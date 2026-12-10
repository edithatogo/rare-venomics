"""Independently reconstruct tables from micromark HTML and labelled lists."""
from html.parser import HTMLParser
from pathlib import Path
import collections
import hashlib
import json
import re


class Node:
    def __init__(self, tag='', attrs=()):
        self.tag, self.attrs, self.children = tag, dict(attrs), []


class Parser(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.root = Node('root')
        self.stack = [self.root]
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in {'br', 'hr', 'img', 'input', 'meta', 'link'}:
            self.stack.append(node)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                self.stack = self.stack[:index]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def nodes(node, tag):
    if not isinstance(node, Node):
        return []
    found = [node] if node.tag == tag else []
    for child in node.children:
        found.extend(nodes(child, tag))
    return found


def inline(node):
    if isinstance(node, str):
        return node
    text = ''.join(inline(child) for child in node.children)
    if node.tag == 'a':
        return text + ' [href=' + node.attrs.get('href', '') + ']'
    if node.tag == 'img':
        return ' [image=' + node.attrs.get('src', '') + ';alt=' + node.attrs.get('alt', '') + ']'
    if node.tag == 'br':
        return ' '
    return text


def norm(text):
    return re.sub(r'\s+', ' ', text).strip()


def table(node):
    return [[norm(inline(cell)) for cell in row.children
             if isinstance(cell, Node) and cell.tag in {'th', 'td'}]
            for row in nodes(node, 'tr')]


root = Path(__file__).resolve().parent
data = json.loads((root / 'independent-micromark-render.json').read_text())
report = []
for filename, rendered in sorted(data.items()):
    after = Parser(rendered['after']).root
    lists = nodes(after, 'ol')
    unchanged_tables = nodes(after, 'table')
    used = set()
    used_unchanged = set()
    results = []
    originals = nodes(Parser(rendered['before']).root, 'table')
    for original_index, original in enumerate(originals):
        source = table(original)
        headers, expected_rows = source[0], source[1:]
        unchanged_matches = [index for index, candidate in enumerate(unchanged_tables)
                             if index not in used_unchanged and table(candidate) == source]
        if unchanged_matches:
            used_unchanged.add(unchanged_matches[0])
            results.append({'original_table_index': original_index, 'matched': True,
                            'mode': 'unchanged_table', 'rows': len(expected_rows),
                            'columns': len(headers)})
            continue
        matches = []
        for index, item_list in enumerate(lists):
            if index in used:
                continue
            items = [child for child in item_list.children
                     if isinstance(child, Node) and child.tag == 'li']
            if len(items) != len(expected_rows):
                continue
            observed, valid = [], True
            for item in items:
                paragraphs = [child for child in item.children
                              if isinstance(child, Node) and child.tag == 'p']
                if len(paragraphs) != len(headers):
                    valid = False
                    break
                row = []
                for header, paragraph in zip(headers, paragraphs):
                    text, prefix = norm(inline(paragraph)), header + ':'
                    if not text.startswith(prefix):
                        valid = False
                        break
                    row.append(text[len(prefix):].strip())
                if not valid:
                    break
                observed.append(row)
            if valid and observed == expected_rows:
                matches.append(index)
        if matches:
            used.add(matches[0])
        results.append({'original_table_index': original_index,
                        'rows': len(expected_rows), 'columns': len(headers),
                        'mode': 'labelled_record',
                        'matched': bool(matches), 'candidate_record_lists': matches,
                        'independent_semantic_sha256': hashlib.sha256(
                            json.dumps(source, ensure_ascii=False).encode()).hexdigest()})
    report.append({'file': filename, 'tables': len(results),
                   'passed': sum(item['matched'] for item in results),
                   'results': results,
                   'candidate_sha256': hashlib.sha256((root / 'consumer' / filename).read_bytes()).hexdigest(),
                   'before_sha256': hashlib.sha256((root / 'markdown-before' / filename).read_bytes()).hexdigest()})
result = {'method': 'Independent micromark GFM rendering, then independent HTMLParser reconstruction of all original tables against unchanged tables or header-labelled ordered records. Exact rendered cell text, links and image targets compared; whitespace and emphasis ignored. One-to-one occurrence matching; no implementer header values, line spans or cell-mapping digests used.',
          'tables': sum(item['tables'] for item in report),
          'passed': sum(item['passed'] for item in report), 'files': report,
          'converted': sum(row['mode'] == 'labelled_record' and row['matched']
                           for item in report for row in item['results']),
          'reviewer_source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
(root / 'independent-table-reconstruction-final.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({'tables': result['tables'], 'passed': result['passed'],
                  'converted': result['converted'],
                  'unmatched': [item['file'] for item in report if item['passed'] != item['tables']]}))
raise SystemExit(int(result['tables'] != result['passed']))
