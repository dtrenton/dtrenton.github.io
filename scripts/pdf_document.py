"""Preserve the CV's reading order and inline typography for the web view."""
import html
import re
import pdfplumber


def rich_text(chars):
    parts = []
    previous = None
    # pdfplumber repeats the same glyph object when expanding fi/ff ligatures.
    unique = {id(char): char for char in chars}
    for char in sorted(unique.values(), key=lambda c: c['x0']):
        text = char['text']
        if previous and char['x0'] - previous['x1'] > 1:
            parts.append(' ')
        text = html.escape(text)
        font = char['fontname'].lower()
        if 'italic' in font or 'oblique' in font:
            text = '<em>' + text + '</em>'
        if 'bold' in font:
            text = '<strong>' + text + '</strong>'
        parts.append(text)
        previous = char
    result = ''.join(parts)
    # Coalesce adjacent styled characters, including interword spaces.
    for tag in ('strong', 'em'):
        result = re.sub(fr'</{tag}>(\s*)<{tag}>', r'\1', result)
    return result


def document_sections(path, headings, aliases):
    sections = []
    current = None
    row = None
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for line in page.extract_text_lines(x_tolerance=1):
                text = line['text'].strip()
                if text.startswith('CURRICULUM VITAE'):
                    continue
                canonical = aliases.get(text, text)
                if canonical in headings:
                    current = {'heading': text, 'key': canonical, 'blocks': []}
                    sections.append(current)
                    row = None
                    continue
                if current is None:
                    continue
                chars = line['chars']
                label = re.match(r'^\[[A-Za-z]+\d+\]', text)
                if label:
                    closing = next(i for i, c in enumerate(chars) if c['text'] == ']')
                    row = {'type': 'publication', 'label': label[0], 'html': rich_text(chars[closing + 1:]).strip()}
                    current['blocks'].append(row)
                elif row and row['type'] == 'publication':
                    row['html'] += ' ' + rich_text(chars)
                elif current['key'] == 'Research Interests':
                    if not row:
                        row = {'type': 'paragraph', 'html': ''}
                        current['blocks'].append(row)
                    row['html'] += (' ' if row['html'] else '') + rich_text(chars)
                elif current['key'] in ('Technical Skills', 'Academic Affiliations'):
                    current['blocks'].append({'type': 'paragraph', 'html': rich_text(chars)})
                else:
                    # The LaTeX CV uses a date column to the left of x=122pt;
                    # education bodies begin at 126pt, other bodies at 135–142pt.
                    date_chars = [c for c in chars if c['x0'] < 122]
                    body_chars = [c for c in chars if c['x0'] >= 122]
                    date = ''.join(c['text'] for c in date_chars).strip()
                    starts_date = bool(re.match(r'^(Submitted|\d{4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|Spring|Summer|Fall),?\s*\d{4})', date))
                    continuation = row and row['type'] == 'dated' and row.get('openDate')
                    if continuation:
                        row['date'] += '<br>' + rich_text(date_chars)
                        row['openDate'] = False
                        if body_chars:
                            row['html'] += '<br>' + rich_text(body_chars)
                    elif starts_date:
                        row = {'type': 'dated', 'date': rich_text(date_chars), 'html': rich_text(body_chars), 'openDate': date.endswith(('–', '-'))}
                        current['blocks'].append(row)
                    elif line['x0'] >= 122 and row and row['type'] == 'dated':
                        row['html'] += '<br>' + rich_text(chars)
                    else:
                        row = None
                        current['blocks'].append({'type': 'subheading', 'html': rich_text(chars)})
    for section in sections:
        for block in section['blocks']:
            block.pop('openDate', None)
    return sections
