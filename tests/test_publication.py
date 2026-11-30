"""Acceptance checks against the actual approved public content, not private archives."""
from html.parser import HTMLParser
import json
from pathlib import Path
import tempfile
import unittest
from urllib.parse import unquote, urlsplit

from test_build import builder

ROOT = Path(__file__).resolve().parents[1]
BASE = '/breath-and-silence-site/'

# Approved 11:14 method wording (method-wording-approved-2026-11-30.md). Kept
# verbatim so a later edit to the public snapshot cannot silently drift.
TEXT1 = (
    '«דממה חיה» היא שיטה של עבודת נשימה פעילה, מעמיקה, מדורגת ורציפה, שבניתי בשביל כניסה לשקט. «אתגר מסע בנשימה» הוא התהליך הראשון שלה: שבעה ערבים רצופים של מפגשים חיים.',
    'זו לא הרפיה. נושמים באופן פעיל ועוצמתי, בתהליך מדורג שנבנה ערב אחרי ערב, ובכל פעם נכנסים עמוק יותר. משם נכנסים לדממה, ובסוף חוזרים בהדרגה לשגרה.',
    'עבודה עוצמתית דורשת אחריות: כל משתתף עובד לפי הגבולות שלו, ואפשר להאט, לדלג על חלק או לעצור בכל רגע.',
    'למה שבעה ערבים ברצף? אחרי הרבה תהליכים, טיפולים, קורסים ומחקר, ראיתי שוב ושוב שרגיעה שאחרי מפגש חד־פעמי נוטה להתפוגג מהר. לכן כאן לא עושים תהליך אחד. חוזרים כל ערב, שבוע שלם, כדי שהשקט ייעשה מוכר יותר.',
)
TEXT2 = ('המחקרים שאספנו לא בדקו את «דממה חיה» עצמה, אבל הם נוגעים ברכיבים שלה. '
         'במחקרים על נשימה איטית נמצאה הפחתה מתונה ברגשות שליליים בטווח הקצר. '
         'בתוכניות מדיטציה ומיינדפולנס של תרגול יומי במשך חמישה ימים עד שבוע נמדד שיפור בקשב, '
         'בחלק ממדדי מצב הרוח ובחיוניות. לגבי דעיכה, האנלוגיה הקרובה היא חופשה. '
         'אצל מי שתיארו את החופשה שלהם כרגועה מאוד, היתרון באושר דעך לרמה שלפני החופשה '
         'בתוך כשמונה שבועות. אצל מתרגלים מנוסים, חופשה או ריטריט שכללו מדיטציה נקשרו '
         'לפחות עייפות ולרווחה טובה יותר כעבור עשרה שבועות, יותר מחופשה בלי מדיטציה. '
         'במחקרים שאספנו אין השוואה בין מפגש אחד לשבוע רצוף, ולכן הממצאים האלה לא מוכיחים '
         'מה יקרה בשיטה ולא מבטיחים שינוי קבוע. למחקרים המלאים: קישור ל-/research/.')
FIELD_INSIGHT = TEXT1[3]

# Approved 2026-11-30 home-page components wording, kept verbatim.
APPROVED_COMPONENTS_PARAGRAPH = 'אחרי עבודת הנשימה הפעילה בא שלב קצר של חיבור בדמיון לילד הפנימי, ואז שהייה בדממה. שלושת החלקים האלה עובדים ברצף אחד, לא כתרגילים נפרדים.'
REMOVED_COMPONENTS_PREFIX = 'לב האימון הוא להכיר שקט עמוק'

# Approved 2026-11-30 daily-quiet, S011 and S072 wording, kept verbatim.
DAILY_QUIET_PARAGRAPH = (
    'שיחה קשה יכולה לדרוש מאיתנו דריכות וקשב. כשהיא נגמרת, אפשר להמשיך לנהל אותה בראש, '
    'או לחזור להיות פנויים למה שקורה עכשיו. זה אחד המקומות שבהם האימון מכוון לשינוי: '
    'להיות מעורבים כשצריך, ולדעת לחזור לשקט כשכבר אין במה לטפל.'
)
REMOVED_DAILY_QUIET_SENTENCE = (
    'שקט כזה נותן מקום לנינוחות בגוף, לשמחה ולחיוניות גם בתוך יום פעיל.'
)
S011_RELEVANCE_BEFORE = (
    'מסייע לחקור את התיאום בין גוף למוח במהלך למידה חוזרת של מצב רגוע.'
)
S011_RELEVANCE_AFTER = (
    'מסייע לחקור את התיאום בין גוף למוח במהלך חמישה ימי אימון, בהשוואה להרפיה.'
)
S072_FINDING_BEFORE = (
    'עשרה שבועות אחרי החזרה, ריטריט או חופשה שכללה מדיטציה נקשרו לפחות עייפות '
    'ולרווחה טובה יותר מחופשה ללא מדיטציה.'
)
S072_FINDING_AFTER = (
    'עשרה שבועות אחרי החזרה, אצל מתרגלי מדיטציה מנוסים, ריטריט או חופשה שכללה מדיטציה '
    'נקשרו לפחות עייפות ולרווחה טובה יותר מחופשה ללא מדיטציה.'
)
S072_PARAGRAPH_AFTER = (
    'במחקר שהשווה ריטריטים וחופשות, ' + S072_FINDING_AFTER + ' '
    'בחזרה לשגרה מתברר ההבדל בין הפוגה להרגל חדש. '
    'לשם מכוונת החזרתיות בדממה חיה: שהשקט יהיה נגיש גם ביום רגיל.'
)

# Locked page-level results disclaimer. Counts come from scripts/build.py
# RESULT_GROUPS and the existing on-page captions/notes, never from invented n values.
EXPECTED_RESULTS_DISCLAIMER = (
    'הבהרה: הממוצעים מבוססים על דיווח עצמי. '
    'מיד אחרי תרגול מוצגות 7 השוואות; '
    'אחרי שבוע האתגר הממוצעים מבוססים על 5 משתתפים, '
    'ובהרגשה גופנית כללית נכללו 4 משתתפים שענו בשני השאלונים. '
    'ללא קבוצת ביקורת וללא מעקב. '
    'אין לראות בהם ממצא מבוקר או ראיה לשינוי מובטח.'
)


class ParagraphText(HTMLParser):
    """Collect text of each rendered paragraph, including text inside links."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.paragraphs = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag == 'p':
            self.current = []

    def handle_data(self, data):
        if self.current is not None:
            self.current.append(data)

    def handle_endtag(self, tag):
        if tag == 'p' and self.current is not None:
            self.paragraphs.append(''.join(self.current))
            self.current = None


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = set()
        self.unsafe_scripts = []
        self.inline_handlers = []

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if 'id' in data:
            self.ids.add(data['id'])
        if tag in ['a', 'link', 'script', 'img']:
            value = data.get('href') if tag in ['a', 'link'] else data.get('src')
            if value:
                self.links.append(value)
        if tag == 'script' and data.get('src') != BASE + 'assets/site.js':
            self.unsafe_scripts.append(data)
        self.inline_handlers.extend(k for k in data if k.lower().startswith('on'))


class SourceMetaSpans(HTMLParser):
    """Collect spans grouped by each rendered .source-meta block."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.metas = []
        self.meta_depth = 0
        self.span = None

    def handle_starttag(self, tag, attrs):
        classes = dict(attrs).get('class', '').split()
        if tag == 'div' and 'source-meta' in classes:
            self.metas.append([])
            self.meta_depth = 1
            return
        if not self.meta_depth:
            return
        if tag == 'div':
            self.meta_depth += 1
        elif tag == 'span' and self.span is None:
            self.span = (classes, '')

    def handle_data(self, data):
        if self.span is not None:
            classes, text = self.span
            self.span = (classes, text + data)

    def handle_endtag(self, tag):
        if not self.meta_depth:
            return
        if tag == 'span' and self.span is not None:
            self.metas[-1].append(self.span)
            self.span = None
        elif tag == 'div':
            self.meta_depth -= 1
            if self.meta_depth == 0:
                self.span = None


def source_meta_spans(html):
    parser = SourceMetaSpans()
    parser.feed(html)
    return parser.metas


class ApprovedPublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.output = Path(cls.temp.name) / 'site'
        cls.records = json.loads((ROOT / 'content/research.json').read_text())
        cls.mod = builder()
        cls.result = cls.mod.build_site(ROOT / 'content', cls.output, BASE)
        cls.pages = {}
        for file in cls.output.rglob('*.html'):
            parsed = Page()
            parsed.feed(file.read_text())
            cls.pages[file] = parsed

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_complete_catalog_and_public_fields(self):
        self.assertEqual(self.result['sources'], len(self.records))
        self.assertEqual(len({r['id'] for r in self.records}), len(self.records))
        self.assertEqual(json.loads((self.output / 'assets/research.json').read_text()), self.records)
        for r in self.records:
            self.assertEqual(set(r), self.mod.PUBLIC_KEYS)
            self.assertIn(r['kind'], self.mod.KINDS)
            self.assertIn(r['evidence_status'], self.mod.STATUSES)
            for key in ['summary_he', 'relevance_he', 'limitation_he']:
                self.assertTrue(r[key].strip(), (r['id'], key))
            self.assertTrue((self.output / f'research/s{r["id"]:03d}/index.html').is_file())

    def test_dispenza_sources_are_discoverable_in_both_languages(self):
        by_id = {r['id']: r for r in self.records}
        for source_id in [28, 39, 79, 80]:
            record = by_id[source_id]
            searchable = ' '.join(record[k] for k in ['title', 'summary_he', 'relevance_he', 'limitation_he']).casefold()
            self.assertIn('dispenza', searchable, source_id)
            self.assertIn('דיספנזה', searchable, source_id)

    def test_homepage_explains_the_training_before_research(self):
        path = self.output / 'index.html'
        article = path.read_text().split('<article class="article">', 1)[1].split('</article>', 1)[0]
        self.assertIn('מה נדרש כדי ששקט עמוק יהפוך לשגרה?', article)
        self.assertRegex(article, r'הנשימה[^\n]+לילד הפנימי[^\n]+דממה')
        self.assertIn('דממה ללא מחשבה', article)
        self.assertNotIn('20 דקות', article)
        self.assertNotIn('קפאין', article)
        self.assertLess(article.index('לילד הפנימי'), article.index('href="https://'))
        self.assertIn('process/', self.pages[path].links)
        self.assertIn('research/', self.pages[path].links)

    def test_experiment_plan_is_outside_public_reading_paths(self):
        self.assertNotIn(self.output / 'experiment/index.html', self.pages)
        for route in ('index.html', 'model/index.html', 'process/index.html'):
            path = self.output / route
            self.assertNotIn(BASE + 'experiment/', self.pages[path].links)
            text = path.read_text()
            for phrase in ('תוכנית מדידה מוצעת', 'יימדדו בנפרד', 'נבדוק רוגע', 'קשר כזה בסקר'):
                self.assertNotIn(phrase, text, (route, phrase))
        self.assertNotIn(BASE + 'experiment/', (self.output / 'sitemap.xml').read_text())
        (self.output / 'experiment').mkdir()
        stale = self.output / 'experiment/index.html'
        stale.write_text('Old public plan')
        manifest = self.output / 'site-manifest.json'
        manifest.write_text(json.dumps(json.loads(manifest.read_text()) + ['experiment/index.html']))
        self.mod.build_site(ROOT / 'content', self.output, BASE)
        self.assertFalse(stale.exists())

    def test_preparation_is_linked_from_process_and_preserves_caffeine_sources(self):
        path = self.output / 'preparation/index.html'
        self.assertIn(path, self.pages)
        self.assertIn('../preparation/', self.pages[self.output / 'process/index.html'].links)
        self.assertIn('הבחירה אישית ואינה תנאי להשתתפות', path.read_text())
        for pmid in (12460875, 15882556, 2195579, 2912010, 31900579, 36870101):
            self.assertIn(f'https://pubmed.ncbi.nlm.nih.gov/{pmid}/', self.pages[path].links)

    def test_local_links_assets_and_anchors(self):
        problems = []
        for file, parsed in self.pages.items():
            for link in parsed.links:
                u = urlsplit(link)
                if u.scheme or u.netloc:
                    continue
                if u.path.startswith(BASE):
                    target = self.output / unquote(u.path[len(BASE):])
                elif u.path.startswith('/'):
                    problems.append((str(file), link, 'outside project base'))
                    continue
                else:
                    target = file.parent / unquote(u.path) if u.path else file
                if target.is_dir():
                    target /= 'index.html'
                if not target.is_file():
                    problems.append((str(file), link, 'missing file'))
                elif u.fragment and target in self.pages and unquote(u.fragment) not in self.pages[target].ids:
                    problems.append((str(file), link, 'missing anchor'))
        self.assertEqual(problems, [])

    def test_no_private_archive_or_unexpected_executable_html(self):
        for file in self.output.rglob('*'):
            if not file.is_file() or file.suffix not in ['.json', '.html']:
                continue
            text = file.read_text()
            for token in ['/root/', 'cache/scratch', 'source_text_path', 'original_source_text_path',
                          '"verified_quotes"', '"origins"', '"cards"']:
                self.assertNotIn(token, text, (str(file), token))
        for file, page in self.pages.items():
            text = file.read_text()
            self.assertIn('lang="he"', text)
            self.assertIn('dir="rtl"', text)
            self.assertEqual(page.unsafe_scripts, [], str(file))
            self.assertEqual(page.inline_handlers, [], str(file))

    def test_results_disclaimer_text_is_locked(self):
        html = (self.output / 'results/index.html').read_text()
        self.assertIn(
            f'<p class="results-disclaimer">{EXPECTED_RESULTS_DISCLAIMER}</p>',
            html,
        )
        self.assertEqual(html.count('class="results-disclaimer"'), 1)
        for phrase in (
            'מיד אחרי תרגול מוצגות 7 השוואות;',
            'אחרי שבוע האתגר הממוצעים מבוססים על 5 משתתפים,',
            'ובהרגשה גופנית כללית נכללו 4 משתתפים שענו בשני השאלונים.',
        ):
            self.assertIn(phrase, EXPECTED_RESULTS_DISCLAIMER)
        for hedge in (
            'דיווח עצמי', 'ללא קבוצת ביקורת', 'וללא מעקב',
            'אין לראות בהם ממצא מבוקר', 'ראיה לשינוי מובטח',
        ):
            self.assertIn(hedge, EXPECTED_RESULTS_DISCLAIMER)
        self.assertNotIn('7 משתתפים', html)

    def test_approved_1124_wording_and_research_link(self):
        path = self.output / 'index.html'
        home = path.read_text()
        parsed = ParagraphText()
        parsed.feed(home)
        text1_start = parsed.paragraphs.index(TEXT1[0])
        self.assertEqual(parsed.paragraphs[text1_start:text1_start + len(TEXT1)], list(TEXT1))
        self.assertIn(TEXT2 + '\n(מקורות: S108, S010, S051, S074, S072)', parsed.paragraphs)
        self.assertLess(home.index(TEXT1[3]), home.index('מה אומר המחקר</h2>'))
        self.assertLess(home.index('מה אומר המחקר</h2>'), home.index(TEXT2[:40]))
        self.assertIn('למחקרים המלאים: <a href="research/">קישור ל-/research/</a>.', home)
        self.assertIn('research/', self.pages[path].links)
        for source_id in ('S108', 'S010', 'S051', 'S074', 'S072'):
            self.assertIn(source_id, home)

    def test_components_paragraph_matches_approved_wording(self):
        home = (self.output / 'index.html').read_text()
        article = home.split('<article class="article">', 1)[1].split('</article>', 1)[0]
        heading = 'איך המרכיבים מתחברים לדממה חיה</h2>'
        paragraph = f'<p>{APPROVED_COMPONENTS_PARAGRAPH}</p>'
        self.assertIn(heading, article)
        self.assertEqual(article.count(paragraph), 1)
        self.assertLess(article.index(heading), article.index(paragraph))
        self.assertLess(article.index(paragraph), article.index('איך רעש נעשה הרגל</h2>'))
        parsed = ParagraphText()
        parsed.feed(home)
        self.assertEqual(parsed.paragraphs.count(APPROVED_COMPONENTS_PARAGRAPH), 1)
        self.assertNotIn(REMOVED_COMPONENTS_PREFIX, home)
        self.assertFalse(any(REMOVED_COMPONENTS_PREFIX in p for p in parsed.paragraphs))

    def test_daily_quiet_section_has_approved_wording_without_deleted_sentence(self):
        home = (self.output / 'index.html').read_text()
        section = home.split('שקט שנגיש גם ביומיום</h2>', 1)[1].split('<h2', 1)[0]
        self.assertIn(f'<p>{DAILY_QUIET_PARAGRAPH}</p>', section)
        self.assertIn('לחזור לשקט', section)
        self.assertNotIn('לחזור למנוחה', section)
        self.assertNotIn(REMOVED_DAILY_QUIET_SENTENCE, home)
        parsed = ParagraphText()
        parsed.feed(home)
        self.assertEqual(parsed.paragraphs.count(DAILY_QUIET_PARAGRAPH), 1)

    def test_s011_relevance_he_is_approved_on_published_detail_page(self):
        by_id = {r['id']: r for r in self.records}
        self.assertEqual(by_id[11]['relevance_he'], S011_RELEVANCE_AFTER)
        detail = (self.output / 'research/s011/index.html').read_text()
        self.assertEqual(detail.count(f'<p>{S011_RELEVANCE_AFTER}</p>'), 1)
        self.assertNotIn(S011_RELEVANCE_BEFORE, detail)
        self.assertNotIn(S011_RELEVANCE_BEFORE, (self.output / 'assets/research.json').read_text())

    def test_s072_citation_paragraph_names_experienced_meditators(self):
        home = (self.output / 'index.html').read_text()
        parsed = ParagraphText()
        parsed.feed(home)
        citation = [p for p in parsed.paragraphs if 'מחקר שהשווה ריטריטים וחופשות' in p]
        self.assertEqual(citation, [S072_PARAGRAPH_AFTER])
        self.assertIn('אצל מתרגלי מדיטציה מנוסים', citation[0])
        self.assertNotIn(S072_FINDING_BEFORE, home)

    def test_text2_paragraph_and_sources_line_stay_byte_identical(self):
        home = (self.output / 'index.html').read_text()
        expected = ('<p>' + TEXT2.replace(
            'קישור ל-/research/', '<a href="research/">קישור ל-/research/</a>'
        ) + '\n(מקורות: S108, S010, S051, S074, S072)</p>')
        self.assertEqual(home.count(expected), 1)
        section = home.split('מה אומר המחקר</h2>', 1)[1].split('<h2', 1)[0].strip()
        self.assertEqual(section, expected)
        self.assertIn('אצל מתרגלים מנוסים,', section)
        self.assertNotIn('אצל מתרגלי מדיטציה מנוסים', section)

    def test_model_opener_and_single_generated_source_list(self):
        model = (self.output / 'model/index.html').read_text()
        self.assertIn('מסמך זה הוא הבסיס של שיטת «דממה חיה».', model)
        self.assertIn('«אתגר מסע בנשימה» הוא התהליך הראשון שנבנה עליו', model)
        self.assertNotIn('שיטת «דממה חיה**.', model)
        sentence = 'רשימת המקורות שלהלן כוללת את הפריטים המצוטטים בגוף המסמך:'
        self.assertEqual(model.count(sentence), 1)
        self.assertIn('<div class="model-sources">', model)
        generated = model.split('<div class="model-sources">', 1)[1]
        self.assertIn(f'href="{BASE}research/s108/"', generated)

    def test_p7_evidence_cites_s108_and_field_insight_stays_separate(self):
        model = (self.output / 'model/index.html').read_text()
        heading = model.index('>12. P7 - שיפור, שימור ודעיכה</h2>')
        field_start = model.index('<strong>תובנת שדה (לא ממצא מחקרי):</strong>')
        evidence = model[heading:field_start]
        self.assertIn(f'href="{BASE}research/s108/"', evidence)
        self.assertIn('[108]', evidence)
        parsed = ParagraphText()
        parsed.feed(model)
        field_paragraphs = [p for p in parsed.paragraphs if FIELD_INSIGHT in p]
        self.assertEqual(field_paragraphs, ['תובנת שדה (לא ממצא מחקרי):\n' + FIELD_INSIGHT])
        self.assertNotIn('[108]', field_paragraphs[0])
        self.assertNotIn('חמישה ימי IBMT', field_paragraphs[0])

    def test_background_items_are_labeled_and_styles_are_published(self):
        catalog = (self.output / 'research/index.html').read_text()
        for source_id in ('S025', 'S006'):
            marker = f'<span class="source-id" dir="ltr">{source_id}</span>'
            card = catalog[catalog.index(marker):]
            self.assertIn('<span class="tag background">רקע בלבד</span>', card[:600])
            detail = (self.output / f'research/s{int(source_id[1:]):03d}/index.html').read_text()
            self.assertIn('<span class="background-notice"> — רקע בלבד</span>', detail)
        css = (self.output / 'assets/site.css').read_text()
        self.assertEqual(css, (ROOT / 'assets/site.css').read_text())
        for selector in ('.tag.background', '.background-notice', '.results-disclaimer', '.model-sources'):
            self.assertIn(selector, css)

    def test_background_status_badge_is_single_per_source_meta(self):
        catalog = (self.output / 'research/index.html').read_text()
        catalog_metas = {}
        for spans in source_meta_spans(catalog):
            ids = [text.strip() for classes, text in spans if 'source-id' in classes]
            self.assertEqual(len(ids), 1, spans)
            self.assertNotIn(ids[0], catalog_metas)
            catalog_metas[ids[0]] = spans
        self.assertEqual(len(catalog_metas), len(self.records))
        self.assertTrue({'S025', 'S006'} <= catalog_metas.keys())

        for record in self.records:
            sid = f'S{record["id"]:03d}'
            detail = (self.output / f'research/s{record["id"]:03d}/index.html').read_text()
            detail_metas = source_meta_spans(detail)
            self.assertEqual(len(detail_metas), 1, sid)
            is_background = (record['evidence_status'] == 'background'
                             or record['kind'] == 'background')
            for location, spans in (('catalog', catalog_metas[sid]), ('detail', detail_metas[0])):
                badge_spans = [(classes, text.strip()) for classes, text in spans
                               if classes == ['tag', 'background']]
                phrase_spans = [(classes, text.strip()) for classes, text in spans
                                if text.strip() == 'רקע בלבד']
                kind_labels = [text for classes, text in spans if classes == ['tag']]
                if is_background:
                    self.assertEqual(len(badge_spans), 1, (sid, location, spans))
                    self.assertEqual(badge_spans[0][1], 'רקע בלבד')
                    self.assertEqual(phrase_spans, [(['tag', 'background'], 'רקע בלבד')],
                                     (sid, location, spans))
                    self.assertIn(self.mod.KINDS[record['kind']], kind_labels,
                                  (sid, location, spans))
                else:
                    self.assertEqual(badge_spans, [], (sid, location, spans))
                    self.assertEqual(phrase_spans, [], (sid, location, spans))


if __name__ == '__main__':
    unittest.main()
