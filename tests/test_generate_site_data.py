import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.generate_site_data import ROOT, build, build_data, dated_rows, publications, read_pdf, split_sections


class CVBuildTests(unittest.TestCase):
    def test_publication_files_validate_and_version_local_pdfs(self):
        from scripts.generate_site_data import publication_files, digest
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            papers = root / 'assets/papers'
            papers.mkdir(parents=True)
            content = (ROOT / 'assets/current-cv.pdf').read_bytes()
            (papers / 'sample.pdf').write_bytes(content)
            manifest_path = root / 'assets/publication-files.json'
            manifest = {'10.1234/example': {'url': 'assets/papers/sample.pdf', 'label': 'Full text (PDF)'}}
            manifest_path.write_text(json.dumps(manifest))
            links, files = publication_files(root)
            self.assertEqual(files, ['assets/papers/sample.pdf'])
            self.assertTrue(links['10.1234/example']['url'].endswith(digest(content)))
            (papers / 'sample.pdf').write_text('not a PDF')
            with self.assertRaisesRegex(ValueError, 'Invalid PDF'):
                publication_files(root)
            manifest['10.1234/example']['enabled'] = False
            manifest_path.write_text(json.dumps(manifest))
            self.assertEqual(publication_files(root), ({}, []))

    def test_revision_section_can_be_absent_or_empty(self):
        from scripts.generate_site_data import HEADINGS
        lines = ['Name']
        for heading in HEADINGS:
            if heading != 'Journal Manuscripts Under Revision':
                lines.extend([heading, 'Example entry'])
        _, sections = split_sections(lines)
        self.assertNotIn('Journal Manuscripts Under Revision', sections)
        lines.append('Journal Manuscripts Under Revision')
        _, sections = split_sections(lines)
        self.assertEqual(sections['Journal Manuscripts Under Revision'], [])

    def test_current_pdf_sections_and_publication_labels(self):
        data = build_data(ROOT / 'assets/current-cv.pdf')
        lines, updated, _ = read_pdf(ROOT / 'assets/current-cv.pdf')
        self.assertEqual(updated, data['profile']['updated'])
        import re
        source_labels = [re.match(r'^\[[A-Za-z]+\d+\]', line)[0] for line in lines if re.match(r'^\[[A-Za-z]+\d+\]', line)]
        output_labels = [label for g in data['sections']['publications'] for label in g['labels']]
        self.assertEqual(source_labels, output_labels)
        _, source_sections = split_sections(lines)
        self.assertEqual([g["key"] for g in data["documentSections"]], list(source_sections))
        rendered_labels = [b["label"] for g in data["documentSections"] for b in g["blocks"] if b["type"] == "publication"]
        self.assertEqual(source_labels, rendered_labels)
        self.assertTrue(data['sections']['honors'][0]['date'])
        self.assertTrue(data['profile']['contact'][2]['url'].startswith('https://orcid.org/'))

    def test_document_retains_all_sections_text_and_typography(self):
        import html
        import re
        from collections import Counter
        data = build_data(ROOT / 'assets/current-cv.pdf')
        _, source = split_sections(read_pdf(ROOT / 'assets/current-cv.pdf')[0])
        def characters(text):
            return Counter(re.sub(r'\s+', '', html.unescape(re.sub('<[^>]+>', '', text))))
        for section in data['documentSections']:
            rendered = ''.join(block.get('date', '') + block.get('label', '') + block['html']
                               for block in section['blocks'])
            self.assertEqual(characters(''.join(source[section['key']])), characters(rendered), section['key'])
        journal = next(s for s in data['documentSections'] if s['key'] == 'Refereed Journal Articles')
        self.assertIn('<strong>Dawson, T. W.</strong>', journal['blocks'][0]['html'])
        self.assertIn('<em>Education Sciences</em>', journal['blocks'][0]['html'])
        teaching = next(s for s in data['documentSections'] if s['key'] == 'Courses Taught and Other Teaching Experience')
        self.assertEqual(sum(b['type'] == 'subheading' for b in teaching['blocks']), 6)
        self.assertEqual(len(data['sections']['supervision']), 4)

    def test_missing_heading_fails(self):
        with self.assertRaisesRegex(ValueError, 'Missing/changed headings'):
            split_sections(['Name', 'Education', '2022 Ph.D.'])

    def test_missing_publication_fails(self):
        with self.assertRaisesRegex(ValueError, 'publication labels'):
            publications(['[J3] First', '[J1] Third'], 'J')

    def test_split_date_and_continuation(self):
        result = dated_rows(['Jun, 2024– Researcher', 'Dec, 2024 Department', 'continued institution'])
        self.assertEqual(result, [{'date': 'Jun 2024–Dec 2024', 'lines': ['Researcher', 'Department', 'continued institution']}])
        with self.assertRaises(ValueError):
            dated_rows(['Jun, 2024– Researcher', 'unexpected end'])

    def test_output_consistency_and_failure_preserves_previous_build(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            build(output)
            old_html = (output / 'index.html').read_text()
            data = json.loads((output / 'assets/site-data.generated.json').read_text())
            js = (output / 'assets/site-data.js').read_text()
            self.assertEqual(json.loads(js.removeprefix('window.SITE_DATA = ').strip().removesuffix(';')), data)
            self.assertNotIn('current_cv.pdf', old_html)
            self.assertEqual(old_html.count('assets/current-cv.pdf?v='), 2)
            self.assertIn('Updated on ' + data['profile']['updated'], old_html)
            viewer = (output / 'cv.html').read_text()
            from scripts.generate_site_data import digest
            pdf_url = 'assets/current-cv.pdf?v=' + digest((ROOT / 'assets/current-cv.pdf').read_bytes())
            self.assertEqual(viewer.count(pdf_url), 2)
            self.assertIn('Updated on ' + data['profile']['updated'], viewer)
            self.assertEqual(viewer.count('data-goatcounter="https://dtrenton.goatcounter.com/count"'), 1)
            self.assertEqual(old_html.count('data-goatcounter-click="cv-download"'), 2)
            self.assertEqual((output / 'styles.css').read_bytes(), (ROOT / 'styles.css').read_bytes())
            with patch('scripts.generate_site_data.build_data', side_effect=ValueError('bad PDF')):
                with self.assertRaises(ValueError):
                    build(output)
            self.assertEqual(old_html, (output / 'index.html').read_text())


if __name__ == '__main__':
    unittest.main()
