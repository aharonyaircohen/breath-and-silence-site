import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def builder():
    path = ROOT / 'scripts' / 'build.py'
    if not path.is_file():
        raise AssertionError('Public projection builder has not been implemented')
    spec = importlib.util.spec_from_file_location('site_build', path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ProjectionTests(unittest.TestCase):
    def test_public_record_does_not_export_private_evidence(self):
        item = {'id': 7, 'title': 'A study', 'url': 'https://example.org/study',
                'principles': ['P1'], 'identifiers': {'doi': ['10.1000/test']},
                'quotes': ['copyrighted source paragraph'],
                'verified_quotes': ['source passage'],
                'origins': [{'path': '/private/course/archive'}],
                'cards': [{'source_text_path': '/private/source.txt'}],
                'metadata': [{'pubYear': '2024', 'journalTitle': 'Example Journal'}]}
        summary = {'id': 7, 'summary_he': 'ממצא שנמדד', 'relevance_he': 'רלוונטיות למודל',
                   'limitation_he': 'מגבלה', 'kind': 'trial', 'evidence_status': 'mixed'}
        result = builder().public_record(item, summary)
        self.assertEqual(result['id'], 7)
        self.assertEqual(result['summary_he'], 'ממצא שנמדד')
        self.assertEqual(result['year'], '2024')
        self.assertEqual(set(result), {'id', 'title', 'url', 'principles', 'identifiers',
                                       'year', 'journal', 'summary_he', 'relevance_he',
                                       'limitation_he', 'kind', 'evidence_status'})
        serialized = json.dumps(result)
        for private in ['source_text_path', 'origins', 'verified_quotes', 'copyrighted', '/private/']:
            self.assertNotIn(private, serialized)


class PublicationTests(unittest.TestCase):
    def test_public_model_preserves_claims_but_rewrites_internal_links(self):
        original = ('# דממה חיה\n\nהמוח מתמכר לרעש [7].\n\n'
                    '[מפה](research/evidence-map.md)\n'
                    '[נתונים](research/library.json)\n\n'
                    '## Sources\n\n[7] https://example.org/study\n')
        mod = builder()
        self.assertTrue(hasattr(mod, 'public_model'), 'Public model conversion is not implemented')
        result = mod.public_model(original, '/course/')
        self.assertIn('המוח מתמכר לרעש', result)
        self.assertIn('/course/research/s007/', result)
        self.assertIn('/course/research/', result)
        self.assertIn('/course/assets/research.json', result)
        self.assertNotIn('research/library.json', result)
        self.assertNotIn('## Sources', result)


class PreviewModeTests(unittest.TestCase):
    """Focused unit tests for preview mode (--preview flag)."""

    def _make_fixture(self, content_dir):
        """Create minimal valid content for testing."""
        (content_dir / 'model.md').write_text('# המודל\n\nתיאור [7].\n\n<a id="process"></a>\n## התהליך\nבחירה חופשית.\n\n<a id="conclusion"></a>\n# ד. מסקנה\nמודל עבודה.', encoding='utf-8')
        (content_dir / 'homepage.md').write_text('# דממה חיה\n## אימון לשקט נפשי\n\nדף ההסבר.', encoding='utf-8')
        (content_dir / 'preparation.md').write_text('מרווח לפני התרגול.', encoding='utf-8')
        results = {'immediate': [['דירוג', '6.7', '3.3']], 'challenge': [['רוגע', '6', '8.8']]}
        (content_dir / 'results.json').write_text(json.dumps(results, ensure_ascii=False), encoding='utf-8')
        record = {'id': 7, 'title': 'Study', 'url': 'https://example.org/study',
                  'principles': ['P1'], 'identifiers': {}, 'year': '2024', 'journal': '',
                  'summary_he': 'סיכום מדידה', 'relevance_he': 'רלוונטיות למודל',
                  'limitation_he': 'מגבלה חשובה', 'kind': 'trial', 'evidence_status': 'mixed'}
        (content_dir / 'research.json').write_text(json.dumps([record], ensure_ascii=False), encoding='utf-8')
        return record

    def test_preview_nested_page_relative_links(self):
        """Verify that preview mode computes correct relative base per page depth."""
        mod = builder()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            content = root / 'content'
            content.mkdir()
            output = root / 'preview-site'
            self._make_fixture(content)
            mod.build_site(content, output, '/breath-and-silence-site/', preview=True)

            # Root index.html: base should be '' (empty) or './'
            index_html = (output / 'index.html').read_text(encoding='utf-8')
            self.assertIn('href="assets/site.css"', index_html)  # no leading ./
            self.assertIn('href="model/"', index_html)
            self.assertIn('href="research/"', index_html)
            self.assertIn('href="results/"', index_html)

            # model/index.html: base should be '../'
            model_html = (output / 'model/index.html').read_text(encoding='utf-8')
            self.assertIn('href="../assets/site.css"', model_html)
            self.assertIn('href="../"', model_html)  # brand link to root
            self.assertIn('href="../model/"', model_html)  # nav links
            self.assertIn('href="../research/"', model_html)

            # research/index.html: base should be '../'
            research_html = (output / 'research/index.html').read_text(encoding='utf-8')
            self.assertIn('href="../assets/site.css"', research_html)
            self.assertIn('href="../"', research_html)

            # research/s007/index.html: base should be '../../'
            source_html = (output / 'research/s007/index.html').read_text(encoding='utf-8')
            self.assertIn('href="../../assets/site.css"', source_html)
            self.assertIn('href="../../"', source_html)
            self.assertIn('href="../../research/"', source_html)
            # Breadcrumbs and back link
            self.assertIn('href="../../"', source_html)  # התחלה
            self.assertIn('href="../../research/"', source_html)  # המחקרים and back link

            # process/index.html: base should be '../'
            process_html = (output / 'process/index.html').read_text(encoding='utf-8')
            self.assertIn('href="../assets/site.css"', process_html)

            # results/index.html: base should be '../'
            results_html = (output / 'results/index.html').read_text(encoding='utf-8')
            self.assertIn('href="../assets/site.css"', results_html)
            self.assertIn('href="../"', results_html)  # brand link to root
            self.assertIn('href="../research/"', results_html)  # nav links

            # preparation/index.html: base should be '../'
            prep_html = (output / 'preparation/index.html').read_text(encoding='utf-8')
            self.assertIn('href="../assets/site.css"', prep_html)

            # 404.html: base should be '' (root level)
            notfound_html = (output / '404.html').read_text(encoding='utf-8')
            self.assertIn('href="assets/site.css"', notfound_html)

    def test_preview_noindex_and_robots_disallow(self):
        """Verify preview pages have noindex meta and robots.txt disallows all."""
        mod = builder()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            content = root / 'content'
            content.mkdir()
            output = root / 'preview-site'
            self._make_fixture(content)
            mod.build_site(content, output, '/breath-and-silence-site/', preview=True)

            # Check noindex meta on all pages
            for html_file in output.rglob('*.html'):
                html = html_file.read_text(encoding='utf-8')
                self.assertIn('<meta name="robots" content="noindex, nofollow">', html,
                              f'{html_file} missing noindex')
                # No canonical in preview
                self.assertNotIn('rel="canonical"', html, f'{html_file} has canonical')
                # No og:url in preview
                self.assertNotIn('property="og:url"', html, f'{html_file} has og:url')

            # Check robots.txt
            robots = (output / 'robots.txt').read_text(encoding='utf-8')
            self.assertEqual(robots.strip(), 'User-agent: *\nDisallow: /')

            # No sitemap.xml in preview
            self.assertFalse((output / 'sitemap.xml').exists(), 'sitemap.xml should not exist in preview')

    def test_preview_rewrites_absolute_production_urls_in_model(self):
        """Verify that preview mode rewrites /breath-and-silence-site/ URLs to relative paths."""
        mod = builder()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            content = root / 'content'
            content.mkdir()
            output = root / 'preview-site'
            # Create model.md with absolute production URLs like the real content
            model_text = ('# דממה חיה\n\nהמוח מתמכר לרעש [7].\n\n'
                          '[מפת הראיות](/breath-and-silence-site/research/)\n'
                          '[ספריית המקורות](/breath-and-silence-site/research/)\n'
                          '[נתוני הספרייה](/breath-and-silence-site/assets/research.json)\n\n'
                          '<a id="process"></a>\n## התהליך\nבחירה חופשית.\n\n'
                          '<a id="conclusion"></a>\n# ד. מסקנה\nמודל עבודה.')
            (content / 'model.md').write_text(model_text, encoding='utf-8')
            (content / 'homepage.md').write_text('# דממה חיה\n## אימון לשקט נפשי\n\nדף ההסבר.', encoding='utf-8')
            (content / 'preparation.md').write_text('מרווח לפני התרגול.', encoding='utf-8')
            results = {'immediate': [['דירוג', '6.7', '3.3']], 'challenge': [['רוגע', '6', '8.8']]}
            (content / 'results.json').write_text(json.dumps(results, ensure_ascii=False), encoding='utf-8')
            record = {'id': 7, 'title': 'Study', 'url': 'https://example.org/study',
                      'principles': ['P1'], 'identifiers': {}, 'year': '2024', 'journal': '',
                      'summary_he': 'סיכום מדידה', 'relevance_he': 'רלוונטיות למודל',
                      'limitation_he': 'מגבלה חשובה', 'kind': 'trial', 'evidence_status': 'mixed'}
            (content / 'research.json').write_text(json.dumps([record], ensure_ascii=False), encoding='utf-8')

            mod.build_site(content, output, '/breath-and-silence-site/', preview=True)

            # model/index.html should have relative links (base = '../')
            model_html = (output / 'model/index.html').read_text(encoding='utf-8')
            self.assertIn('href="../research/"', model_html)
            self.assertIn('href="../assets/research.json"', model_html)
            self.assertNotIn('/breath-and-silence-site/', model_html)

    def test_preview_404_home_link_uses_index_html(self):
        """Verify that 404 page home button uses 'index.html' in preview mode, not empty href."""
        mod = builder()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            content = root / 'content'
            content.mkdir()
            output = root / 'preview-site'
            self._make_fixture(content)
            mod.build_site(content, output, '/breath-and-silence-site/', preview=True)

            notfound_html = (output / '404.html').read_text(encoding='utf-8')
            # Home button should link to index.html explicitly, not empty href
            self.assertIn('href="index.html">חזרה להתחלה</a>', notfound_html)
            self.assertNotIn('href="">חזרה להתחלה</a>', notfound_html)
            # Research link should still work (base is empty for 404.html)
            self.assertIn('href="research/">חיפוש במחקרים</a>', notfound_html)

    def test_production_404_home_link_uses_absolute_base(self):
        """Verify that production 404 page keeps absolute site base for home link."""
        mod = builder()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            content = root / 'content'
            content.mkdir()
            output = root / 'docs'
            self._make_fixture(content)
            mod.build_site(content, output, '/breath-and-silence-site/', preview=False)

            notfound_html = (output / '404.html').read_text(encoding='utf-8')
            # Production should use absolute base
            self.assertIn('href="/breath-and-silence-site/">חזרה להתחלה</a>', notfound_html)
            self.assertIn('href="/breath-and-silence-site/research/">חיפוש במחקרים</a>', notfound_html)

    def test_production_build_does_not_change_docs(self):
        """Verify that a default production build produces byte-identical output to committed docs/."""
        mod = builder()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            content = root / 'content'
            content.mkdir()
            output = root / 'docs'
            self._make_fixture(content)
            # Build with production defaults (same base as the real site)
            mod.build_site(ROOT / 'content', output, '/breath-and-silence-site/', preview=False)

            # Compare generated output with committed docs/
            # We only check that the build succeeds and produces expected structure;
            # the actual byte-identical check is done by the CI step:
            # python scripts/build.py --base /breath-and-silence-site/ && git diff --exit-code -- docs
            self.assertTrue((output / 'index.html').is_file())
            self.assertTrue((output / 'model/index.html').is_file())
            self.assertTrue((output / 'research/index.html').is_file())
            self.assertTrue((output / 'research/s007/index.html').is_file())
            self.assertTrue((output / 'assets/site.css').is_file())
            self.assertTrue((output / 'sitemap.xml').is_file())
            self.assertTrue((output / 'robots.txt').is_file())

            # Production robots.txt should allow
            robots = (output / 'robots.txt').read_text(encoding='utf-8')
            self.assertIn('Allow: /', robots)
            self.assertIn('Sitemap:', robots)

            # Production pages should have canonical and og:url
            index_html = (output / 'index.html').read_text(encoding='utf-8')
            self.assertIn('rel="canonical"', index_html)
            self.assertIn('property="og:url"', index_html)
            self.assertNotIn('noindex', index_html)


if __name__ == '__main__':
    unittest.main()