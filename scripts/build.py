"""Build the public static reference site from explicit publication snapshots.

Requires the existing Python Markdown package. No raw research archives are inputs.
"""
import argparse
import html
import json
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit

import markdown

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_KEYS = {'id', 'title', 'url', 'principles', 'identifiers', 'year', 'journal',
               'summary_he', 'relevance_he', 'limitation_he', 'kind', 'evidence_status'}
REPO_URL = 'https://github.com/aharonyaircohen/breath-and-silence-site'
SITE_ORIGIN = 'https://aharonyaircohen.github.io'
PRINCIPLES = {
    'P1': ('המוח מתמכר לרעש', 'תגמול, חזרתיות, חיפוש גירוי ואפשרות ללמידה מחדש.'),
    'P2': ('סטרס לא מודע כרוני', 'עומס פנימי והפעלה מתמשכת שאינם תמיד נוכחים בדיווח המודע.'),
    'P3': ('אנרגיה, קשב וחיוניות', 'המחיר המטבולי, היכולת לתפקד ותחושת האנרגיה - שלושה תחומים קשורים, לא מדד אחד.'),
    'P4': ('אימון לשקט ולעומק', 'מה מתרחש בחוויה, מעבר למספר הדקות, ומה ידוע על תפקיד העומק.'),
    'P5': ('שחרור מטען לא מודע', 'שינוי תגובות אוטומטיות ורגשיות בלי לחייב הבנה סיפורית או פורקן.'),
    'P6': ('מצב הבסיס והתגובה לסטרס', 'הבחנה בין הקלה בזמן תרגול, שינוי במנוחה ותגובה בזמן דרישה.'),
    'P7': ('שיפור, שימור ודעיכה', 'מה משתנה בזמן התרגול ומה נשאר בחזרה לשגרה.'),
    'B': ('רקע ובטיחות', 'מקורות רקע, לא הוכחה ליעילות.'),
}
KINDS = {'trial': 'ניסוי', 'observational': 'מחקר תצפיתי', 'review': 'סקירה',
         'theory': 'מודל תיאורטי', 'pilot': 'פיילוט', 'preprint': 'פרה־פרינט',
         'correction': 'תיקון מאמר', 'protocol': 'רישום או פרוטוקול',
         'report': 'דוח', 'background': 'מקור רקע'}
STATUSES = {'measured': 'ממצא מדוד', 'mixed': 'תוצאות מעורבות', 'indirect': 'תמיכה עקיפה',
             'theory': 'מסגרת תיאורטית', 'preliminary': 'ראשוני', 'background': 'רקע בלבד',
             'correction': 'תיקון', 'protocol': 'תכנון, לא תוצאה'}
NAV = [('home', '', 'התחלה'), ('model', 'model/', 'המודל המלא'),
       ('research', 'research/', 'המחקרים'), ('results', 'results/', 'תוצאות'), ('process', 'process/', 'התהליך'),
       ('about', 'about/', 'איך לקרוא')]


def public_model(text, base='/', preview=False):
    """Adapt publication links without changing the author's model principles."""
    text = text.split('\n## Sources')[0]
    text = text.replace('גרסת עבודה פנימית לעיון עם יאיר', 'גרסת עבודה מחקרית לעיון')
    text = text.replace('לא נוסח שיווקי למשתתפים', 'לא הבטחת תוצאה למשתתפים')
    for target in ['research/evidence-map.md', 'research/sources.md']:
        text = text.replace('](' + target + ')', '](' + base + 'research/)')
    text = text.replace('](research/library.json)', '](' + base + 'assets/research.json)')
    # Rewrite absolute production URLs to the current base (preview mode only)
    if preview:
        text = text.replace('](/breath-and-silence-site/research/)', '](' + base + 'research/)')
        text = text.replace('](/breath-and-silence-site/assets/research.json)', '](' + base + 'assets/research.json)')
    return re.sub(r'\[(\d+)\]', lambda m: '<a class="cite" href="' + base +
                  'research/s' + m[1].zfill(3) + '/" aria-label="מקור ' +
                  m[1] + '">[' + m[1] + ']</a>', text)


def public_record(item, summary):
    """Export only explicit public fields, never archive or provenance data."""
    meta = (item.get('metadata') or [{}])[0]
    return {
        'id': item['id'], 'title': item['title'], 'url': item['url'],
        'principles': item.get('principles', []), 'identifiers': item.get('identifiers', {}),
        'year': str(meta.get('pubYear') or ''), 'journal': meta.get('journalTitle') or '',
        **{key: summary.get(key, '') for key in
           ['summary_he', 'relevance_he', 'limitation_he', 'kind', 'evidence_status']},
    }


def esc(value):
    return html.escape(str(value), quote=True)


def preview_base_for_route(route: str) -> str:
    """Compute the relative base prefix for a given output route in preview mode.

    Examples:
        'index.html' -> ''
        'model/index.html' -> '../'
        'research/index.html' -> '../'
        'research/s001/index.html' -> '../../'
        '404.html' -> ''
    """
    # Count directory depth (number of path segments before the filename)
    # route is like 'research/s001/index.html' or 'index.html'
    parts = route.split('/')
    depth = len(parts) - 1  # number of directories
    if depth == 0:
        return ''
    return '../' * depth


def shell(title, body, base, active='home', route='', description='דממה חיה: המודל, המחקרים והתהליך. ממצאים, פרשנות והשערות - בנפרד.', preview=False):
    # In preview mode, root-level pages (base='') that are not the home page
    # need explicit 'index.html' for home links (brand and nav 'התחלה')
    is_home_route = route in ('', 'index.html')
    if preview and base == '' and not is_home_route:
        home_href = 'index.html'
    else:
        home_href = base
    nav = ''.join(f'<a href="{home_href if key == "home" else base}{path}"' + (' aria-current="page"' if key == active else '') + f'>{label}</a>' for key, path, label in NAV)
    if preview:
        canonical = ''
        robots_meta = '<meta name="robots" content="noindex, nofollow">'
        og_url = ''
    else:
        canonical = SITE_ORIGIN + base + route
        robots_meta = ''
        og_url = canonical
    return f'''<!doctype html>
<html lang="he" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} | דממה חיה</title><meta name="description" content="{esc(description)}">
<meta name="theme-color" content="#214d3d">{robots_meta}{f'<link rel="canonical" href="{esc(canonical)}">' if canonical else ''}
<meta property="og:type" content="website"><meta property="og:locale" content="he_IL"><meta property="og:title" content="{esc(title)} | דממה חיה"><meta property="og:description" content="{esc(description)}">{f'<meta property="og:url" content="{esc(og_url)}">' if og_url else ''}
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'self'; form-action 'none'">
<link rel="stylesheet" href="{base}assets/site.css"><link rel="icon" href="{base}assets/favicon.svg" type="image/svg+xml"><script src="{base}assets/site.js" defer></script></head>
<body><a class="skip" href="#main">דילוג לתוכן</a><header class="topbar"><div class="wrap topbar-inner"><a class="brand" href="{home_href}">דממה חיה<span>המודל · המחקר · התהליך</span></a><nav class="nav" aria-label="ניווט ראשי">{nav}</nav><details class="mobile-nav"><summary>תפריט</summary><nav aria-label="ניווט בנייד">{nav}</nav></details></div></header>
<main id="main" class="wrap">{body}</main>
<footer class="site-footer"><div class="wrap footer-inner"><p>דממה חיה - אימון לשקט נפשי</p><a href="{REPO_URL}" target="_blank" rel="noopener noreferrer">קוד האתר ותיעוד</a></div></footer></body></html>'''


def page_head(title, description, base, parent=None):
    crumb = f'<a href="{base}">התחלה</a>'
    if parent:
        crumb += f' / <a href="{base}research/">המחקרים</a>'
    return f'<header class="page-head"><div class="breadcrumbs">{crumb}</div><h1>{esc(title)}</h1><p class="lead">{description}</p></header>'


def render_reader(text, title, description, base, active, route, include_page_head=True, preview=False):
    md = markdown.Markdown(extensions=['extra', 'toc'], extension_configs={'toc': {'toc_depth': '1-2', 'title': ''}})
    rendered = md.convert(public_model(text, base, preview))
    toc = getattr(md, 'toc', '').replace('class="toc"', 'class="toc-links"')
    heading = page_head(title, description, base) if include_page_head else ''
    body = heading + '<div class="reader-layout">' + f'<aside class="toc"><details open><summary>במסמך הזה</summary><div>{toc}</div></details></aside><article class="article">{rendered}</article></div>'
    return shell(title, body, base, active, route, preview=preview)


def render_home(text, base, preview=False):
    return render_reader(text, 'אימון לשקט נפשי',
                         'מה נדרש כדי ששקט עמוק יהפוך לשגרה?',
                         base, 'home', '', include_page_head=False, preview=preview)


RESULT_GROUPS = {
    'immediate': ('מיד אחרי תרגול', 'סך הכול השוואות: 7', 'מיד בסיום התרגול', ''),
    'challenge': ('אחרי שבוע האתגר', 'סך הכול משתתפים: 6', 'יום עד יומיים אחרי האתגר',
                  'בהרגשה גופנית כללית נכללו 5 משתתפים שענו בשני השאלונים.'),
}
RESULT_SCORE = re.compile(r'(?:10|[0-9](?:\.[0-9])?)')

# Disclaimer for results page - audit fix A
RESULTS_DISCLAIMER = (
    'הבהרה: הממוצעים מבוססים על דיווח עצמי. '
    'מיד אחרי תרגול מוצגות 7 השוואות; '
    'אחרי שבוע האתגר הממוצעים מבוססים על 6 משתתפים, '
    'ובהרגשה גופנית כללית נכללו 5 משתתפים שענו בשני השאלונים. '
    'ללא קבוצת ביקורת וללא מעקב. '
    'אין לראות בהם ממצא מבוקר או ראיה לשינוי מובטח.'
)


def render_results(results, base, preview=False):
    if not isinstance(results, dict) or results.keys() != RESULT_GROUPS.keys():
        raise ValueError('Results input must contain only the approved aggregate groups')
    groups = []
    for key, (title, count, end_label, note) in RESULT_GROUPS.items():
        rows = results[key]
        if not isinstance(rows, list) or not rows:
            raise ValueError('Results group must have aggregate rows')
        stages = (('opening', 'פתיחה'), ('ending', end_label))
        legend = ''.join(f'<li class="result-{stage}">{esc(label)}</li>' for stage, label in stages)
        measures = []
        for row in rows:
            if (not isinstance(row, list) or len(row) != 3 or any(not isinstance(item, str) for item in row)
                    or not row[0].strip() or any(not RESULT_SCORE.fullmatch(score) for score in row[1:])):
                raise ValueError('Results row must be a measure label and two valid aggregate scores')
            name, *scores = row
            values = []
            for (stage, label), score in zip(stages, scores, strict=True):
                units, _, tenths = score.partition('.')
                width = 10 * int(units) + int(tenths or '0')
                # The SVG is only the decorative bar, not the label or number.
                values.append(f'<div class="result-bar"><dt class="result-sr">{esc(label)}</dt>'
                              f'<dd class="result-{stage}" dir="ltr">'
                              '<svg aria-hidden="true" focusable="false" viewBox="0 0 100 10" preserveAspectRatio="none">'
                              f'<rect class="result-fill" width="{width}" height="10" rx="1" /></svg>'
                              f'<data value="{esc(score)}">{esc(score)}</data></dd></div>')
            measures.append(f'<li class="result-measure"><h3>{esc(name)}</h3>'
                            f'<dl>{"".join(values)}</dl></li>')
        foot = f'<p class="result-note">{esc(note)}</p>' if note else ''
        groups.append(f'<section class="result-group" aria-labelledby="result-{key}">'
                      f'<h2 id="result-{key}">{esc(title)}</h2><p class="result-count">{esc(count)}</p>'
                      f'<ul class="result-legend" aria-hidden="true">{legend}</ul>'
                      f'<ul class="result-measures">{"".join(measures)}</ul>{foot}</section>')
    disclaimer_html = f'<p class="results-disclaimer">{esc(RESULTS_DISCLAIMER)}</p>'
    body = '<article class="results-page"><h1>תוצאות</h1>' + ''.join(groups) + disclaimer_html + '</article>'
    return shell('תוצאות', body, base, 'results', 'results/', preview=preview)


def tags(record):
    is_background = record['evidence_status'] == 'background' or record['kind'] == 'background'
    status = STATUSES['background'] if is_background else STATUSES.get(record['evidence_status'], '')
    kind = KINDS.get(record['kind'], '')
    tags_html = f'<span class="source-id" dir="ltr">S{record["id"]:03d}</span>'
    if kind:
        tags_html += f'<span class="tag">{esc(kind)}</span>'
    if status:
        status_class = 'tag background' if is_background else 'tag neutral'
        tags_html += f'<span class="{status_class}">{esc(status)}</span>'
    if record['year']:
        tags_html += f'<span class="muted">{esc(record["year"])}</span>'
    return tags_html


def generate_model_sources(model_text, records, base):
    """Generate a compact source list from citation IDs found in model text."""
    # Find all citation patterns like [10], [51], [122] etc.
    cite_ids = set()
    for match in re.finditer(r'\[(\d+)\]', model_text):
        cite_ids.add(int(match.group(1)))

    # Build a lookup dict
    records_by_id = {r['id']: r for r in records}

    # Generate list for cited IDs that exist in records
    source_lines = []
    for cid in sorted(cite_ids):
        if cid in records_by_id:
            r = records_by_id[cid]
            sid = f'S{r["id"]:03d}'
            source_lines.append(f'{sid} — {esc(r["title"])} — <a href="{base}research/s{r["id"]:03d}/">{esc(r["title"])}</a>')

    if source_lines:
        return '<div class="model-sources"><p>רשימת המקורות שלהלן כוללת את הפריטים המצוטטים בגוף המסמך:</p><ul>' + ''.join(f'<li>{line}</li>' for line in source_lines) + '</ul></div>'
    return ''


def render_catalog(records, base, preview=False):
    cards = []
    for r in records:
        search = ' '.join(str(r.get(k, '')) for k in ['title', 'summary_he', 'relevance_he', 'limitation_he', 'year', 'journal'])
        search += ' ' + ' '.join(PRINCIPLES.get(p, ('', ''))[0] for p in r['principles'])
        cards.append(f'''<article class="source-card" data-search="{esc(search)}" data-principles="{esc(' '.join(r['principles']))}" data-kind="{esc(r['kind'])}"><div class="source-meta">{tags(r)}</div><h2><a href="{base}research/s{r['id']:03d}/"><bdi>{esc(r['title'])}</bdi></a></h2>''' + (f'<p>{esc(r["summary_he"])}</p>' if r['summary_he'] else '') + (f'<p class="muted"><strong>גבול הממצא:</strong> {esc(r["limitation_he"])}</p>' if r['limitation_he'] else '') + f'<a class="more" href="{base}research/s{r["id"]:03d}/">פרטי המקור והקשר למודל ←</a></article>')
    poptions = ''.join(f'<option value="{p}">{p} - {esc(t)}</option>' for p, (t, _) in PRINCIPLES.items())
    kop = ''.join(f'<option value="{k}">{esc(v)}</option>' for k, v in KINDS.items())
    body = page_head('המחקרים ומפת הראיות', 'המקורות מאורגנים לפי העקרונות שהם עוזרים לבחון. שיוך לעיקרון מציין רלוונטיות - לא בהכרח תמיכה חיובית או הוכחה סיבתית.', base) + f'''<div class="research-layout"><p class="legend">״ממצא מדוד״ מתאר מדידה שדווחה, לא דירוג איכות גבוה. ״תוצאות מעורבות״ שומר גם תוצאות אפס. פרוטוקול אינו תוצאה, תיקון אינו ניסוי נוסף ומקור רקע אינו ביסוס ראשי.</p><form id="source-filter" class="filters" role="search"><label for="search">חיפוש במקורות<input id="search" type="search" placeholder="למשל: עומק, חיוניות, קבלה, Dispenza" autocomplete="off"></label><label for="principle">עיקרון במודל<select id="principle"><option value="">כל העקרונות</option>{poptions}</select></label><label for="kind">סוג המקור<select id="kind"><option value="">כל הסוגים</option>{kop}</select></label><button type="reset" class="reset">איפוס</button></form><div class="results-line"><span id="result-count" role="status" aria-live="polite">{len(records)} מתוך {len(records)} מקורות</span><a href="{base}assets/research.json" download>נתוני המאגר</a></div><noscript><p class="noscript">המקורות זמינים במלואם גם בלי JavaScript; החיפוש והסינון דורשים הפעלתו.</p></noscript><p id="empty-results" class="empty" hidden>לא נמצאו מקורות התואמים לחיפוש. אפשר לנסות מונח אחר או לאפס את המסננים.</p><div id="sources">{''.join(cards)}</div></div>'''
    return shell('המחקרים ומפת הראיות', body, base, 'research', 'research/', preview=preview)


def render_source(r, base, preview=False):
    sid = f'S{r["id"]:03d}'
    links = ''.join(f'<a href="{base}research/?p={esc(p)}">{esc(p)} - {esc(PRINCIPLES.get(p, (p, ""))[0])}</a>' for p in r['principles'])
    ids = []
    for kind, values in r['identifiers'].items():
        if values:
            ids.append(f'<dt>{esc(kind.upper())}</dt><dd dir="ltr">{esc(" ; ".join(values))}</dd>')
    # Audit fix E: add background notice in heading for background items
    bg_notice = '<span class="background-notice"> — רקע בלבד</span>' if (r['evidence_status'] == 'background' or r['kind'] == 'background') else ''
    content = f'''<div class="source-detail"><header class="page-head"><div class="breadcrumbs"><a href="{base}">התחלה</a> / <a href="{base}research/">המחקרים</a> / <span dir="ltr">{sid}</span></div><div class="source-meta">{tags(r)}</div><h1><bdi>{esc(r['title'])}</bdi>{bg_notice}</h1><p><a href="{esc(r['url'])}" target="_blank" rel="noopener noreferrer">פתיחת המקור המקורי ↗</a></p></header><section><h2>מה מתועד במקור?</h2><p>{esc(r['summary_he'])}</p></section><section><h2>הקשר למודל</h2><p>{esc(r['relevance_he'])}</p><div class="principle-links">{links}</div></section><section><h2>המגבלה שחשוב לשמור</h2><p>{esc(r['limitation_he'])}</p></section><section><h2>זיהוי ביבליוגרפי</h2><dl><dt>מספר מקור</dt><dd dir="ltr">{sid}</dd><dt>שנה</dt><dd>{esc(r['year'] or 'לא צוינה ברשומה')}</dd><dt>פרסום</dt><dd><bdi>{esc(r['journal'] or 'ראו בקישור למקור')}</bdi></dd>{''.join(ids)}</dl></section><div class="note"><p>הסיכום מציג מה שנמדד ואת הרלוונטיות האפשרית. הוא אינו אישור לכל טענות המחברים, הוכחה לכל המודל או הנחיה לאמץ פרוטוקול מחקרי.</p></div><a href="{base}research/">← חזרה לכל המקורות</a></div>'''
    return shell(sid + ' - ' + r['title'], content, base, 'research', f'research/s{r["id"]:03d}/', preview=preview)


def render_about(base, preview=False):
    body = page_head('איך לקרוא את המידע', 'ממצאים, פרשנות והשערות - באותו מרחב, אך לא באותה רמת ודאות.', base) + '''<article class="about-content"><h2>שלוש שכבות של טענה</h2><p><strong>ממצא:</strong> מה שהמחקר מדד ומצא באוכלוסייה, בהשוואה ובזמן המסוימים. <strong>פרשנות:</strong> הדרך שבה הממצא עשוי להתחבר לעיקרון במודל. <strong>השערה:</strong> קשר מוצע שנותר לבדיקה, כגון תפקידו הסיבתי הייחודי של עומק השקט.</p><h2>איכות המחקר וישירותו אינן אותו דבר</h2><p>ניסוי מבוקר יכול לבדוק רכיב רחוק מהתהליך שלנו, ופיילוט קטן יכול להיות קרוב מאוד לחוויה המדוברת. לכן אין ציון יחיד שמחליף קריאת שיטה, תוצאה ומגבלה. פרסום בכתב עת אינו אישור לכל פרשנות; זיקה מסחרית אינה פסילה אוטומטית, אך היא מידע רלוונטי.</p><h2>מה נכלל במאגר?</h2><p>ניסויים, מחקרים תצפיתיים, סקירות, מודלים תיאורטיים, פיילוטים, פרה־פרינטים, דיווחים חווייתיים, תיקוני מאמרים ופרוטוקולים. פריטים מהסבבים השונים אוחדו לפי מזהים וכותרות; מקורות רקע נשמרו אך מסומנים ואינם מוצגים כניסויים תומכים.</p><h2>מה נשמר במילים המקוריות?</h2><p>״המוח מתמכר לרעש״, ״סטרס לא מודע כרוני״ ו״שחרור מטען לא מודע״ הם מונחי המודל של יאיר. השימוש בהם אינו אבחנה קלינית של כל אדם. ״המון אנרגיה״ הוא ניסוח איכותני, ולא מדידה של רוב תקציב האנרגיה.</p><h2>בחירה ובטיחות</h2><p>המידע אינו תחליף לייעוץ או לטיפול, ואינו פרוטוקול נשימה. אין חובה לעצום עיניים, לחוות עומק, לשתף, לקבל מגע או להגיע לפורקן. דימוי של הילד הפנימי אינו ראיה לזיכרון היסטורי. במצוקה יש לפנות לתמיכה אנושית מתאימה, לא להעמיק תרגיל כדי ״להצליח״.</p><h2>פרטיות</h2><p>האתר אינו מכיל נתוני משתתפים ואינו אוסף תשובות לסקר או פרטים אישיים. החיפוש מתבצע בדפדפן ללא שליחת מונחי החיפוש לשירות חיפוש. אין בו כלי אנליטיקה חיצוני. GitHub עשויה לתעד בקשות אירוח בהתאם למדיניותה.</p><h2>מקור ושינויים</h2><p>האתר הוא תוצר פרסום נבחר של חומרי הקורס. הוא כולל סיכומים וקישורים למאמרים המקוריים, לא הפצה של ארכיון הטקסטים המלאים. שינוי במסקנה אמור לשמור גם את הממצא המגביל ולא להחליף בשקט את המודל או להבטיח תוצאה.</p></article>'''
    return shell('איך לקרוא את המידע', body, base, 'about', 'about/', preview=preview)


def build_site(content_dir, output, base='/', preview=False):
    content_dir, output = Path(content_dir), Path(output)
    # Validate and normalize base for production mode
    if not preview:
        base = '/' + base.strip('/') + '/' if base.strip('/') else '/'
        if not re.fullmatch(r'/[A-Za-z0-9/_-]*', base):
            raise ValueError('Invalid site base path')
    records = json.loads((content_dir / 'research.json').read_text(encoding='utf-8'))
    if not isinstance(records, list) or any(not isinstance(r, dict) or set(r) != PUBLIC_KEYS for r in records):
        raise ValueError('Research input must contain only the complete public field allowlist')
    ids = [r['id'] for r in records]
    if any(type(i) is not int or i < 1 for i in ids) or len(ids) != len(set(ids)):
        raise ValueError('Research IDs must be unique positive integers')
    for r in records:
        source = urlsplit(r['url'])
        if source.scheme not in ['http', 'https'] or not source.hostname:
            raise ValueError('Research source URL must use http or https and have a hostname')
    model = (content_dir / 'model.md').read_text(encoding='utf-8')
    homepage = (content_dir / 'homepage.md').read_text(encoding='utf-8')
    preparation = (content_dir / 'preparation.md').read_text(encoding='utf-8')
    manifest = output / 'site-manifest.json'
    old_generated = json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else []
    if not isinstance(old_generated, list) or any(not isinstance(p, str) for p in old_generated):
        raise ValueError('Invalid generated-file manifest')
    for name in old_generated:
        if Path(name).is_absolute() or '..' in Path(name).parts or not (output / name).resolve().is_relative_to(output.resolve()):
            raise ValueError('Generated-file manifest must remain inside the output directory')
    output.mkdir(parents=True, exist_ok=True)
    assets = output / 'assets'
    assets.mkdir(exist_ok=True)
    for name in ['site.css', 'site.js', 'favicon.svg']:
        shutil.copyfile(ROOT / 'assets' / name, assets / name)
    (assets / 'research.json').write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')

    # Prepare pages with per-route base prefix for preview mode
    if preview:
        # Compute per-route base prefixes
        route_bases = {}
        # We'll compute these as we build the pages dict
        pages = {}
    else:
        pages = {}

    # Build pages that don't depend on route-specific base first
    # For production, base is the same for all pages
    # For preview, we need per-route base

    # First pass: collect all routes
    all_routes = [
        'index.html',
        'model/index.html',
        'research/index.html',
        'results/index.html',
        'about/index.html',
        'process/index.html',
        'preparation/index.html',
        '404.html',
    ]
    for r in records:
        all_routes.append(f'research/s{r["id"]:03d}/index.html')

    # Compute per-route base for preview
    if preview:
        route_bases = {route: preview_base_for_route(route) for route in all_routes}

    # Now render all pages with their specific base
    def get_base(route):
        return route_bases.get(route, '') if preview else base

    results = render_results(json.loads((content_dir / 'results.json').read_text(encoding='utf-8')),
                             get_base('results/index.html'), preview)

    model_rendered = render_reader(model, 'מסמך היסוד המלא', 'שבעת עקרונות המודל והמחקרים הקשורים אליהם.',
                                    get_base('model/index.html'), 'model', 'model/', preview=preview)
    # Audit fix B: append generated source list to model page (public_model strips after ## Sources)
    model_sources_html = generate_model_sources(model, records, get_base('model/index.html'))
    if model_sources_html:
        # Insert before </main> in the shell
        model_rendered = model_rendered.replace('</main>', model_sources_html + '</main>')

    pages = {
        'index.html': render_home(homepage, get_base('index.html'), preview),
        'model/index.html': model_rendered,
        'research/index.html': render_catalog(records, get_base('research/index.html'), preview),
        'results/index.html': results,
        'about/index.html': render_about(get_base('about/index.html'), preview),
    }
    process = model.partition('<a id="process"></a>')[2].split('<a id="conclusion"></a>', 1)[0]
    pages['process/index.html'] = render_reader(process, 'מה קורה במפגש', 'נשימה, חיבור לילד הפנימי ושהייה בדממה.',
                                                 get_base('process/index.html'), 'process', 'process/', preview=preview)
    pages['preparation/index.html'] = render_reader(preparation, 'לקראת המפגש', 'בחירות פשוטות שאפשר לנסות לקראת התרגול.',
                                                     get_base('preparation/index.html'), '', 'preparation/', preview=preview)
    # In preview mode, root-level pages have empty base; use explicit 'index.html' for home link
    base_404 = get_base('404.html')
    home_href = base_404 if base_404 else ('index.html' if preview else '/')
    # For breadcrumb in preview, root-level pages need explicit 'index.html'
    breadcrumb_base = home_href if preview and base_404 == '' else base_404
    # Production 404 must stay byte-identical to committed file:
    # - canonical/og:url at site root (route='')
    # - home nav aria-current="page" (active='home')
    # Preview 404 uses active='404' and route='404.html' for correct preview URLs
    active_404 = '404' if preview else 'home'
    route_404 = '404.html' if preview else ''
    pages['404.html'] = shell('העמוד לא נמצא', page_head('העמוד לא נמצא', 'אפשר לחזור למסמך המודל או לחפש במאגר המחקרים.', breadcrumb_base) + f'<div class="actions"><a class="button" href="{home_href}">חזרה להתחלה</a><a class="button secondary" href="{base_404}research/">חיפוש במחקרים</a></div>', base_404, active=active_404, route=route_404, preview=preview)
    for r in records:
        route = f'research/s{r["id"]:03d}/index.html'
        pages[route] = render_source(r, get_base(route), preview)

    for route, content in pages.items():
        target = output / route
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding='utf-8')
    (output / '.nojekyll').write_text('', encoding='utf-8')
    if not preview:
        urls = [SITE_ORIGIN + base + (p[:-10] if p.endswith('index.html') else p) for p in pages if p != '404.html']
        (output / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join('<url><loc>' + esc(u) + '</loc></url>' for u in urls) + '</urlset>', encoding='utf-8')
        (output / 'robots.txt').write_text('User-agent: *\nAllow: /\nSitemap: ' + SITE_ORIGIN + base + 'sitemap.xml\n', encoding='utf-8')
    else:
        # Preview: no sitemap, restrictive robots
        (output / 'robots.txt').write_text('User-agent: *\nDisallow: /\n', encoding='utf-8')
    generated = set(pages) | {'.nojekyll', 'robots.txt', 'assets/site.css',
                              'assets/site.js', 'assets/favicon.svg', 'assets/research.json'}
    if not preview:
        generated |= {'sitemap.xml'}
    for name in set(old_generated) - generated:
        stale = output / name
        if stale.is_file():
            stale.unlink()
            folder = stale.parent
            while folder != output and folder.is_relative_to(output):
                try:
                    folder.rmdir()
                except OSError:
                    break
                folder = folder.parent
    manifest.write_text(json.dumps(sorted(generated), ensure_ascii=False, indent=2), encoding='utf-8')
    return {'pages': len(pages), 'sources': len(records)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--content', type=Path, default=ROOT / 'content')
    parser.add_argument('--output', type=Path, default=ROOT / 'docs')
    parser.add_argument('--base', default='/breath-and-silence-site/')
    parser.add_argument('--preview', action='store_true', help='Build preview with relative URLs and noindex')
    args = parser.parse_args()
    print(json.dumps(build_site(args.content, args.output, args.base, args.preview), ensure_ascii=False))


if __name__ == '__main__':
    main()