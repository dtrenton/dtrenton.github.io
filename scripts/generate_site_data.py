#!/usr/bin/env python3
"""Build the existing CV website from the text-based LaTeX PDF; fail closed."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
PUBLICATIONS = [
    'Refereed Journal Articles', 'Journal Manuscripts Under Revision',
    'Journal Articles (in Preparation)', 'Refereed Conference Proceedings',
    'Refereed Conference Presentations and Poster Sessions',
]
HEADINGS = [
    'Education', 'Research Interests', 'Academic Appointments', 'Professional Experience',
    *PUBLICATIONS, 'Research and Grant Experience',
    'Courses Taught and Other Teaching Experience', 'Supervision of Graduate Assistants',
    'Fellowships', 'Professional and Community Service', 'Technical Skills', 'Academic Affiliations',
]
ALIASES = {'Refereed Presentations and Posters Sessions at Conferences': PUBLICATIONS[-1]}
OPTIONAL_HEADINGS = {'Journal Manuscripts Under Revision'}
GRANT_GROUPS = [
    'Co-Principal Investigator', 'Principal Investigator — Grant Development',
    'Independent Research — Principal Investigator', 'Postdoctoral Research Experience',
    'Grant Development', 'Graduate Research Experience',
]
DATE = re.compile(r'^(Submitted|(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|Spring|Summer|Fall),?\s+)?\d{4}(?:,\s*\d{4})*(?:[–-](?:(?:Present|\d{4}))?)?)(.*)$')
END_DATE = re.compile(r'^(Present|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec),?\s+\d{4})(.*)$')
LABEL = re.compile(r'^\[([A-Za-z]+)(\d+)\]\s*(.+)$')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def joined(lines):
    return re.sub(r'\s+', ' ', ' '.join(lines)).strip()


def read_pdf(path):
    lines, dates, links = [], set(), []
    with pdfplumber.open(path) as pdf:
        require(bool(pdf.pages), 'PDF has no pages')
        for page in pdf.pages:
            text = page.extract_text(x_tolerance=1) or ''
            require(len(text) > 100, 'Unreadable/scanned PDF page; export text from LaTeX')
            for line in text.splitlines():
                if line.startswith('CURRICULUM VITAE'):
                    match = re.search(r'Updated on (\d{2}/\d{2}/\d{4})', line)
                    require(match, 'Missing Updated on date in PDF header')
                    dates.add(match[1])
                    continue
                if line.strip():
                    lines.append(ALIASES.get(line.strip(), line.strip()))
            links.extend(link.get('uri', '') for link in page.hyperlinks)
    require(len(dates) == 1, 'PDF page dates must agree')
    date = dates.pop()
    datetime.strptime(date, '%m/%d/%Y')
    return lines, date, links


def split_sections(lines):
    sections, header, current = {}, [], None
    for line in lines:
        if line in HEADINGS:
            require(line not in sections, f'Duplicate heading: {line}')
            current = sections[line] = []
        elif current is None:
            header.append(line)
        else:
            current.append(line)
    missing = set(HEADINGS) - OPTIONAL_HEADINGS - set(sections)
    require(not missing, f'Missing/changed headings: {missing}')
    require(all(body for heading, body in sections.items() if heading not in OPTIONAL_HEADINGS), 'Empty CV section')
    return header, sections


def dated_rows(lines):
    rows = []
    for line in lines:
        if rows and rows[-1]['date'].endswith(('–', '-')):
            match = END_DATE.match(line)
            require(match, f'Missing end of date range: {line}')
            rows[-1]['date'] += match[1]
            if match[2].strip():
                rows[-1]['lines'].append(match[2].strip())
            continue
        match = DATE.match(line)
        if match:
            rows.append({'date': match[1], 'lines': [match[2].strip()] if match[2].strip() else []})
        else:
            require(rows, f'Expected date before: {line}')
            rows[-1]['lines'].append(line)
    for row in rows:
        row['date'] = row['date'].replace(', ', ' ') if not re.match(r'^\d{4},', row['date']) else row['date']
        require(row['lines'] and not row['date'].endswith(('–', '-')), 'Incomplete dated entry')
    return rows


def groups(lines, is_heading):
    result = []
    for line in lines:
        if is_heading(line):
            result.append((line, []))
        else:
            require(result, f'Unrecognized group heading: {line}')
            result[-1][1].append(line)
    require(all(body for _, body in result), 'Empty group')
    return result


def publications(lines, prefix):
    entries, labels = [], []
    for line in lines:
        match = LABEL.match(line)
        if match:
            require(match[1] == prefix, f'Unexpected publication label: {line}')
            labels.append(f'[{match[1]}{match[2]}]')
            entries.append(match[3])
        else:
            require(entries, f'Unlabeled publication: {line}')
            entries[-1] += ' ' + line
    require(labels == [f'[{prefix}{n}]' for n in range(len(labels), 0, -1)], 'Missing/duplicate publication labels')
    return {'entries': entries, 'labels': labels}


def build_data(pdf_path):
    lines, updated, links = read_pdf(pdf_path)
    header, s = split_sections(lines)
    require(len(header) >= 5, 'Incomplete profile')
    emails = re.findall(r'[\w.+-]+@[\w.-]+\.[A-Za-z]+', joined(header))
    orcid = next((url for url in links if re.fullmatch(r'https://orcid.org/\d{4}-\d{4}-\d{4}-[\dX]{4}', url)), None)
    require(emails and orcid, 'Missing email or ORCID hyperlink in PDF')
    address = header[3].split(', ')
    require(len(address) >= 3, 'Unrecognized affiliation address')
    affiliation = ', '.join([address[0], address[-2], re.sub(r' \d{5}(?:-\d{4})?$', '', address[-1])])
    sections = {}
    education = []
    for row in dated_rows(s['Education']):
        match = re.match(r'(Ph\.D\.|M\.Ed\.|B\.B\.A\.?) in (.+)', row['lines'][0])
        require(match and len(row['lines']) >= 2, 'Unrecognized degree entry')
        institution = joined(row['lines'][1:]).split(',')[0]
        education.append(dict(degree=match[1], field=match[2], institution=institution, year=row['date'], text=joined(row['lines'])))
    sections['education'] = education
    appointments = []
    for row in dated_rows(s['Academic Appointments']):
        text = joined(row['lines'])
        parts = re.split(r', (?=College of|Department of)', text, maxsplit=1)
        require(len(parts) == 2, 'Unrecognized appointment department')
        titles = re.split(r' and (?=Director|Adjunct)', parts[0])
        unit_and_school = re.split(r', (?=(?:The )?University of|Dakota State University)', parts[1], maxsplit=1)
        require(len(unit_and_school) == 2, 'Unrecognized appointment institution')
        # Remove the city/state suffix, retaining a university's own city name.
        school = unit_and_school[1].rsplit(', ', 2)[0]
        appointments.append(dict(status='Current Appointments' if 'Present' in row['date'] else 'Prior Appointment', titles=titles, details=[school, unit_and_school[0]], date=row['date']))
    sections['appointments'] = appointments
    sections['professionalExperience'] = [dict(title=joined(r['lines']), date=r['date']) for r in dated_rows(s['Professional Experience'])]
    sections['publications'] = [dict(subheading=h, **publications(s[h], prefix)) for h, prefix in zip(PUBLICATIONS, ['J', 'R', 'Pr', 'C', 'P']) if s.get(h)]
    grants = []
    for heading, body in groups(s['Research and Grant Experience'], lambda l: l in GRANT_GROUPS):
        entries = []
        for row in dated_rows(body):
            content = row['lines']
            start = next((i for i, line in enumerate(content) if re.match(r'^(Dakota State University|University of|The University of|Louisiana State University|The Citadel)', line)), None)
            require(start is not None and start > 0, 'Missing grant institution')
            end = start + 1
            while end < len(content) and not re.match(r'^(Principal Investigator|National Science|U.S. Department|Awarded funding|Proposed funding|Role:|Status:|UNLV)', content[end]):
                end += 1
            details = []
            for line in content[end:]:
                if re.match(r'^(Principal Investigator|National Science|U.S. Department|Awarded funding|Proposed funding|Role:|Status:|UNLV)', line):
                    details.append(line)
                else:
                    require(details, 'Unexpected grant continuation')
                    details[-1] += ' ' + line
            entries.append(dict(title=joined(content[:start]), institution=joined(content[start:end]), date=row['date'], details=details))
        grants.append(dict(subheading=heading, entries=entries))
    sections['grants'] = grants
    teaching = {'Instructor of Record': [], 'Teaching Assistant': [], 'Professional Development': []}
    for heading, body in groups(s['Courses Taught and Other Teaching Experience'], lambda l: l.startswith('At ') or l == 'Professional Development Workshops'):
        for row in dated_rows(body):
            if heading == 'Professional Development Workshops':
                title, institution = joined(row['lines']).split(', ', 1)
                teaching['Professional Development'].append(' | '.join([title, institution, row['date']]))
            elif row['lines'][0] == 'Teaching Assistant':
                for course in row['lines'][1:]:
                    require(re.match(r'^[A-Z]+ \d+:', course), 'Unrecognized/wrapped TA course; update parser')
                    teaching['Teaching Assistant'].append(' | '.join([course, heading[3:], row['date']]))
            else:
                institution = joined(row['lines'][1:]) if heading == 'At Louisiana Community Colleges' else heading[3:]
                title = row['lines'][0] if heading == 'At Louisiana Community Colleges' else joined(row['lines'])
                teaching['Instructor of Record'].append(' | '.join([title, institution, row['date']]))
    sections['teaching'] = [dict(subheading=h, entries=e) for h, e in teaching.items() if e]
    service = [('Supervision of Graduate Assistants', s['Supervision of Graduate Assistants'])]
    service += groups(s['Professional and Community Service'], lambda l: l.startswith('Service to '))
    sections['service'] = [dict(subheading=h, entries=[dict(text=joined(r['lines']), date=r['date']) for r in dated_rows(body)]) for h, body in service]
    sections['honors'] = [dict(title=joined(r['lines']), date=r['date']) for r in dated_rows(s['Fellowships'])]
    skills = []
    for line in s['Technical Skills']:
        if re.search(r'\((?:advanced|intermediate|expert)\)', line):
            skills.append(line)
        else:
            require(skills, 'Unrecognized technical skill')
            skills[-1] += ' ' + line
    sections['skills'] = skills
    sections['affiliations'] = s['Academic Affiliations']
    require(all(sections.values()), 'Missing extracted section')
    return {'profile': dict(name=header[0], title=header[1], affiliation=affiliation, location='', summary=joined(s['Research Interests']), focus=joined(s['Research Interests']), updated=updated, contact=[dict(label='Affiliation', value=affiliation), dict(label='Email', value=' | '.join(emails)), dict(label='ORCID', value='', url=orcid)], stats=[dict(value=str(sum(len(g['entries']) for g in sections[k])), label=label) for k, label in [('publications','publication entries'),('grants','grant entries'),('teaching','teaching entries'),('service','service entries')]]), 'sections': sections}


def digest(content):
    return hashlib.sha256(content).hexdigest()[:12]


def publication_files(root=ROOT):
    """Keep curated full-text files independent of changing CV labels/order."""
    manifest = json.loads((root / 'assets/publication-files.json').read_text())
    links, files = {}, []
    for doi, entry in manifest.items():
        if not entry.get('enabled', True):
            continue
        require(re.fullmatch(r'10\.\d{4,9}/\S+', doi), f'Invalid paper DOI: {doi}')
        url = entry['url']
        require(entry['label'] in ('Full text (PDF)', 'Publisher PDF'), 'Invalid full-text label')
        if not url.startswith('https://'):
            path = (root / url).resolve()
            require(url.startswith('assets/papers/') and path.is_relative_to((root / 'assets/papers').resolve()), 'Paper must be inside assets/papers')
            require(path.is_file(), f'Missing paper: {url}')
            content = path.read_bytes()
            require(content.startswith(b'%PDF-'), f'Invalid PDF: {url}')
            with pdfplumber.open(path) as pdf:
                require(bool(pdf.pages), f'Empty PDF: {url}')
            files.append(url)
            url += '?v=' + digest(content)
        links[doi.lower()] = {'url': url, 'label': entry['label']}
    return links, files


def build(output):
    pdf_path = ROOT / 'assets/current-cv.pdf'
    data = build_data(pdf_path)
    data['fullText'], paper_files = publication_files()
    # No previous website data is used as a fallback: all CV data comes from PDF.
    encoded = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    js = 'window.SITE_DATA = ' + encoded.rstrip() + ';\n'
    html = (ROOT / 'index.html').read_text()
    html, n = re.subn(r'assets/current[_-]cv\.pdf(?:\?v=[^"\s]+)?', 'assets/current-cv.pdf?v=' + digest(pdf_path.read_bytes()), html)
    require(n == 2, 'Expected two CV download links')
    html = re.sub(r'assets/site-data\.js(?:\?v=[^"\s]+)?', 'assets/site-data.js?v=' + digest(js.encode()), html)
    html = re.sub(r'app\.js\?v=[^"\s]+', 'app.js?v=' + digest((ROOT / 'app.js').read_bytes()), html)
    html = re.sub(r'(data-profile-updated>)[^<]*', lambda m: m[1] + 'Updated on ' + data['profile']['updated'], html)
    viewer = (ROOT / 'cv.html').read_text()
    viewer, n = re.subn(r'assets/current[_-]cv\.pdf(?:\?v=[^"\s]+)?', 'assets/current-cv.pdf?v=' + digest(pdf_path.read_bytes()), viewer)
    require(n == 2, 'Expected viewer PDF link and embedded PDF')
    viewer = re.sub(r'(data-profile-updated>)[^<]*', lambda m: m[1] + 'Updated on ' + data['profile']['updated'], viewer)
    output.mkdir(parents=True, exist_ok=True)
    (output / 'assets').mkdir(exist_ok=True)
    for rel in ['styles.css', 'app.js', 'assets/headshot.jpg', 'assets/current-cv.pdf', *paper_files]:
        target = output / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.resolve() != (ROOT / rel).resolve():
            shutil.copy2(ROOT / rel, target)
    (output / 'assets/site-data.generated.json').write_text(encoded)
    (output / 'assets/site-data.js').write_text(js)
    (output / 'index.html').write_text(html)
    (output / 'cv.html').write_text(viewer)
    print(f"Built {output}: updated {data['profile']['updated']}; " + ', '.join(f"{item['value']} {item['label']}" for item in data['profile']['stats']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / '_site')
    args = parser.parse_args()
    build(args.output.resolve())
