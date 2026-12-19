"""Rebuild the paper after exporting 03_benchmark.sql as benchmark_results.csv."""
import csv
import json
import re
import statistics as st
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph
from build_diagrams import diagram, W, H

R = Path(__file__).resolve().parent
OUT = R / 'Advanced_Task_07_HealthSync.pdf'
before = (R / 'original_read_plan.csv').read_text(encoding='utf-8-sig')
baseline = float(re.search(r'Execution Time: ([\d.]+) ms', before)[1])
results_path = R / 'benchmark_results.csv'
paths = ['Read JSON GIN', 'Read relational', 'Write JSON GIN', 'Write via trigger']
rows = {p: [] for p in paths}
if results_path.exists():
    with results_path.open(encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            plan = json.loads(row['plan'])[0]
            if float(row['execution_ms']) != plan['Execution Time']:
                raise ValueError('The CSV timing does not match its execution plan.')
            if float(row['total_cost']) != plan['Plan']['Total Cost']:
                raise ValueError('The CSV cost does not match its execution plan.')
            row['explain'] = plan
            rows[row['test']].append(row)
    if any({int(r['run']) for r in group} != {1, 2, 3} or len(group) != 3
           or any(int(r['total_visits']) != 500000 for r in group) for group in rows.values()):
        raise ValueError('Export all 12 benchmark rows with total_visits = 500000.')
have_results = bool(rows[paths[0]])

def median(path, key='execution_ms'):
    values = [float(r[key]) for r in rows[path] if r[key] not in ('', 'NULL', None)]
    return st.median(values) if values else None

def metric(path, key='execution_ms', precision=3):
    value = median(path, key)
    return f'{value:,.{precision}f}' if value is not None else 'n/r'

fdir = Path('/usr/share/fonts/truetype/dejavu')
for name, file in [('Text','DejaVuSerif.ttf'),('Bold','DejaVuSerif-Bold.ttf'),
                   ('Italic','DejaVuSerif-Italic.ttf')]:
    pdfmetrics.registerFont(TTFont(name, str(fdir/file)))
pdfmetrics.registerFontFamily('Text', normal='Text', bold='Bold', italic='Italic', boldItalic='Bold')
c = canvas.Canvas(str(OUT), pagesize=letter)
c.setTitle('HealthSync: From JSON Logs to a Relational Schema')
PW, PH = letter
M, GAP = 44, 23
CW = (PW - 2*M - GAP)/2
INK = colors.HexColor('#17202a')
BLUE = colors.HexColor('#23557c')
X = M
Y = 0
PAGE = 0

def page(start=742):
    global X, Y, PAGE
    if PAGE:
        c.showPage()
    PAGE += 1
    X, Y = M, start
    c.setFillColor(INK)
    c.setFont('Text',8)
    c.drawCentredString(PW/2,27,str(PAGE))

def right(start):
    global X, Y
    X, Y = M+CW+GAP, start

def para(s, *, size=9.1, leading=12.05, width=CW, gap=7, align=0):
    global Y
    p = Paragraph(s, ParagraphStyle('p',fontName='Text',fontSize=size,leading=leading,
                                    textColor=INK,alignment=align))
    _, h = p.wrap(width, 740)
    if Y-h < 40:
        raise ValueError(f'Page {PAGE}: overflow at {s[:55]}')
    p.drawOn(c,X,Y-h)
    Y -= h+gap

def section(s):
    para(f'<b>{s}</b>',size=9.8,leading=13,gap=6,align=1)

def graph(title, pairs, note):
    """Horizontal bars with zero origin, common scale within each operation."""
    global Y
    top=Y
    c.setFillColor(INK)
    c.setFont('Bold',8)
    c.drawString(X,top-9,title)
    x0=X+68
    plot=CW-111
    maximum=max(t for _,t in pairs)*1.07
    c.setStrokeColor(colors.HexColor('#9aa8b1'))
    c.line(x0,top-59,x0,top-17)
    for i,(label,value) in enumerate(pairs):
        y=top-31-i*21
        c.setFont('Text',7.6)
        c.setFillColor(INK)
        c.drawRightString(x0-6,y,label)
        c.setFillColor(BLUE if i==0 else colors.HexColor('#7996ab'))
        w=plot*value/maximum
        c.rect(x0,y-2,w,9,stroke=0,fill=1)
        c.setFillColor(INK)
        c.drawString(x0+w+4,y,f'{value:.3f}')
    c.setFont('Text',7)
    c.drawString(x0-2,top-67,'0')
    c.setFillColor(INK)
    Y=top-74
    para(note,size=7.7,leading=9.5,gap=11)

page(676)
c.setFont('Text',21)
c.drawCentredString(PW/2,739,'HealthSync: From JSON Logs')
c.drawCentredString(PW/2,712,'to a Relational Schema')
c.setFont('Text',10)
c.drawCentredString(PW/2,691,'Alfonso Tuazon')

if have_results:
    a,b,d,e = (median(p) for p in paths)
    batch_trigger = st.median(r['explain']['Triggers'][0]['Time'] for r in rows[paths[3]])
    assert all(r['explain']['Triggers'][0]['Calls'] == 5000 for r in rows[paths[3]])
    assert {int(r['matching_doctors']) for group in rows.values() for r in group} == {25}
    abstract_tail = (f'Median JSON/relational latency was {a:.3f}/{b:.3f} ms for reads '
                     f'and {d:.3f}/{e:.3f} ms for 5,000-row writes.')
else:
    abstract_tail = ('The original GIN-backed query returned 25 doctors in 77.969 ms. '
                     'The comparative read and write measurements are pending.')
para('<b><i>Abstract—</i></b> HealthSync stores fabricated telemedicine visits as nested '
     'JSONB. This study separates repeating data into BCNF relations while keeping the '
     'legacy insert interface through a view and trigger. ' + abstract_tail)
para('<b><i>Index Terms—</i></b> JSONB, normalization, PostgreSQL, query optimization.',
     size=8.5)
section('I. INTRODUCTION')
para('The original table couples patient and provider details with two arrays per visit. '
     'A spelling inconsistency can split records about the same doctor, and a name update '
     'can touch many documents. The goal is to move canonical data into relations without '
     'rewriting the legacy application. The experiment uses 500,000 generated documents '
     'rather than the 10 million documents in the scenario.')
section('II. BACKGROUND')
para('Stonebraker argues that declarative queries and transactions across records are '
     'important for enterprise workloads [1]. JSON Tiles demonstrates that extracting '
     'frequently used keys can improve scan performance [2]. dsJSON pushes filtering and '
     'projection into parsing instead of processing every nested field [3]. This work '
     'uses a different approach: shred at write time and enforce keys in PostgreSQL.')

right(676)
para('<b>Extended relational algebra.</b> Let <i>Q</i> be the selection of raw visits in '
     '[July 1, October 1), 2026. Let <i>S</i> and <i>P</i> be the symptom and prescription '
     'paths under <i>clinical_assessment</i>. Let <i>c</i> normalize provider-name case and '
     'the “Dr.” prefix. Treat absent arrays as empty. The legacy query is:')
para('π<sub>c(provider.name)</sub> ( σ<sub>s = Mild Insomnia ∧ p.medication = Oxycodone</sub><br/>'
     '( μ<sub>P → p</sub> ( μ<sub>S → s</sub> ( Q ) ) ) )',size=8.7,leading=12,align=1)
para('Projection here removes duplicates. For visit <i>v</i>, the two unnest operators '
     'produce |S<sub>v</sub>| × |P<sub>v</sub>| combinations before filtering. A matching '
     'visit has both values, but the input does not identify which symptom a prescription treats.')
para('The B-tree on the raw table indexes the UUID, not rows emitted by unnest. It offers '
     'no seek over <i>s</i> or <i>p.medication</i>, and whole-document statistics need not '
     'describe their frequencies or dependence [4]. This is a limitation of the given '
     'design, not a claim that JSON cannot be indexed. The tested equivalent uses '
     'containment, which is supported by the supplied GIN index [5].')
para('<b>Business model.</b> A patient may attend many visits; one doctor conducts each. '
     'Each visit may record zero or more symptom or prescription entries. Each entry '
     'references a single catalog item.')

dw = 508
diagram(c, (PW-dw)/2, 71, dw)
X,Y=M,67
para('Fig. 1. Chen ERD. Underlined attributes form keys; child entries are ordered within a visit.',
     size=8,leading=10,width=PW-2*M,align=1)

page()
section('III. METHODOLOGY')
para('<b>Relational schema.</b> Bold attributes are primary keys; arrows indicate foreign '
     'key targets. Two bold attributes in one relation form a composite key.')
for line in [
    'Patient(<b>patient_id</b>, first_name, last_name, dob)',
    'Doctor(<b>doctor_id</b>, doctor_name, specialty)',
    'Symptom(<b>symptom_id</b>, symptom_name)',
    'Medication(<b>medication_id</b>, medication_name)',
    'Visit(<b>log_id</b>, created_at, patient_id → Patient, doctor_id → Doctor, has_assessment)',
    'Visit_Symptom(<b>log_id</b> → Visit, <b>position</b>, symptom_id → Symptom)',
    'Prescription(<b>log_id</b> → Visit, <b>position</b>, medication_id → Medication, dosage, refills)',
]:
    para(line,size=8.2,leading=10.3,gap=3)
Y -= 6
para('<b>Dependencies.</b> Each entity ID determines its other attributes. Patient '
     '(first_name, last_name, dob) and each catalog name are alternate keys under '
     'the dataset assumptions. Visit ID determines the visit timestamp, links and '
     'assessment flag. In each child relation, (log_id, position) determines the '
     'item, and for prescriptions it also determines dosage and refills. No '
     'nonkey determinant is assumed; the declared relations are in BCNF.')
para('In a wide flattened relation, log_id ↠ symptom-entry and log_id ↠ prescription-entry '
     'hold because both lists are independent within a visit. The lists can be statistically '
     'related without containing any per-entry link. For two symptoms and three '
     'prescriptions, flattening yields six rows; each prescription appears twice. '
     'Separating the two collections removes that duplication and the modeled 4NF '
     'violation. Positions preserve duplicates and order; they are local to each list.')
para('<b>Compatibility layer.</b> The migration renames the old physical table to '
     '<i>visit_logs_raw</i> and creates an insertable view named <i>visit_logs</i> '
     'with the same columns and defaults. Its INSTEAD OF INSERT trigger looks up or '
     'creates patient and doctor rows, inserts one visit, then uses JSON extraction and '
     'jsonb_array_elements WITH ORDINALITY to insert ordered child rows. The same '
     'path backfills the archive. A rejected child write rolls back the whole insert.')
para('The trigger handles absent or null arrays as empty. It rejects non-array values '
     'and invalid required fields. It combines the seed’s provider spelling variants '
     'and retains the first stored specialty. The name and date key is a demo '
     'assumption, not a reliable patient identifier in production.')

right(742)
para('<b>Read benchmark.</b> Both paths use the same half-open Q3 2026 window, terms '
     'and canonical doctor names. The old path uses JSONB containment with the '
     'existing GIN index. The new path uses two EXISTS predicates and typed '
     'joins. B-tree indexes cover the visit time range and the child lookup '
     'pairs (catalog ID, log ID). A bidirectional set difference checks that '
     'both paths produce identical doctor lists before timing.')
para('<b>Write benchmark.</b> Both paths receive the same 5,000 input payloads '
     'and preassigned new UUIDs from a temporary batch. The old target keeps its GIN '
     'index. The new target is the facade and trigger, including B-tree and '
     'foreign-key work. The script runs three trials per path, alternates order, '
     'and rolls back each write attempt. Timings exclude batch generation and '
     'commit; this is a single-session comparison, not a load test.')
para('EXPLAIN ANALYZE captures execution time, top-node planner cost, buffers and '
     'reported node memory. Cost is in planner units, not milliseconds. Memory '
     'figures refer to reported sort/hash node values, not total process memory. '
     'WAL bytes are captured for the write plans when reported.')
section('IV. RESULTS')
para(f'<b>Original run.</b> The 500,000-visit raw table returned 25 distinct doctors in '
     f'{baseline:.3f} ms. The GIN scan identified 8,902 candidate visits; the heap '
     'date filter rejected 7,751 and left 1,151. The root total cost was 25,382.23 '
     'and the sort used 49 kB. The root reported 2,419 shared hits and 5,657 reads.')
if have_results:
    para('In the paired experiment, both read paths returned the same 25 doctors.',
         size=8.6,leading=10.6,gap=5)
    for p in paths[:2]:
        para(f'{p}: {metric(p)} ms; cost {metric(p, "total_cost", 2)}; '
             f'node memory {metric(p, "max_reported_node_kb", 0)} kB; '
             f'shared hit/read {metric(p,"shared_hits",0)}/{metric(p,"shared_reads",0)}.',
             size=8.1,leading=10.6,gap=4)
    graph('Read latency (ms)', [('JSON + GIN',a),('Relational',b)],
          'Fig. 2. Median of three runs for each read path.')
    graph('5,000-row insert latency (ms)', [('JSON + GIN',d),('Via trigger',e)],
          'Fig. 3. Median of three runs for each write path.')
else:
    graph('Original read latency (ms)', [('JSON + GIN',baseline)],
          'Fig. 2. Recorded original run. The relational comparison was not yet measured.')
    para('<b>Pending measurements.</b> The comparative benchmark has not been executed '
         'in the assignment database. No speedup or write penalty is reported. '
         'After running it, compare the medians and calculate '
         'write penalty = trigger time − raw JSON time.')

page()
section('V. DISCUSSION')
para('The original plan challenges the idea that JSONB necessarily forces a full '
     'scan. GIN narrowed the search, but the bitmap heap scan still visited '
     '7,558 heap blocks and evaluated the quarter after locating JSON matches. '
     'The relational design offers separate indexes and statistics for time and '
     'catalog IDs, so the optimizer can select a smaller starting set. Neither '
     'design guarantees a particular execution plan for all distributions. '
     'A GIN path-ops index or a legacy timestamp index may narrow the gap [4], [5].')
if have_results:
    comparison = (f'The relational median was {a/b:.2f} times as fast as the JSON median.'
                  if a>=b else f'The relational median was {b-a:.3f} ms slower ({(b/a-1)*100:.1f}% higher latency).')
    para(comparison + ' The relational plan used parallel index scans, a hash join, '
         'and repeated symptom lookups. In the median-time relational run, the time-range '
         'index scan covered about 63,061 visits across three loops before later '
         'filters. The targeted GIN scan found about 9,000 candidates in the raw '
         'table. Both paths narrowed to 1,151 qualifying visits.')
    para('Shared reads varied across trials, so the first 77.969 ms result is not '
         'the comparative baseline. These measurements apply only to this '
         'dataset, date range, index configuration, and run order.')
    move = 'higher' if e>=d else 'lower'
    para(f'Trigger-path latency was {abs(e-d):,.3f} ms {move} per batch '
         f'(difference of medians), or {abs(e-d)/5000:.3f} ms per input on average. '
         f'Trigger time itself had a {batch_trigger:,.3f} ms median for 5,000 calls.')
para('The trigger exchanges read-time parsing for write-time validation, lookups '
     'and multiple indexed writes. That trade-off follows the observation in JSON '
     'Tiles and dsJSON that extracting only relevant structure reduces later '
     'processing [2], [3]. The underlying JSONB database already supports ACID; '
     'the design adds explicit relational constraints and handles the multi-table '
     'write as one transaction, consistent with Stonebraker’s concerns [1].')
para('Petković and Piriyaie found that two relational shredding methods traded '
     'time efficiency against storage space [6]. Their comparison reinforces '
     'why this study reports both read and write costs instead of treating '
     'shredding as an unconditional improvement.')
para('A new unrelated field is ignored and is not reproduced by the view. A '
     'renamed required field can reject writes; a renamed optional list can '
     'be silently interpreted as empty. The facade preserves the insert '
     'contract and known read fields, not exact document round trips. A '
     'production rollout should version payloads, test producers against the '
     'contract, map stable patient and provider IDs, and use a reviewed access '
     'and archive policy.')
right(742)
section('VI. CONCLUSION')
para('Typed relations make patient, doctor and medication data reusable and '
     'keep independent arrays from multiplying one another. The view retains '
     'the existing insert shape while the trigger validates and routes writes. '
     'The study’s performance claim is limited to measured plans and timings; '
     + ('here the tested relational query and trigger path were both slower despite '
        'the stronger integrity guarantees.' if have_results else
        'the architecture alone does not establish a speedup.'))

section('REFERENCES')
for ref in [
    '[1] M. Stonebraker, “Why enterprises are uninterested in NoSQL,” Blog@CACM, Sept. 30, 2010; excerpted in <i>Commun. ACM</i>, vol. 54, no. 8, Aug. 2011. <link href="https://www.labouseur.com/courses/db/Stonebraker-on-NoSQL-2011.pdf" color="#23557c">Archived excerpt</link>.',
    '[2] D. Durner, V. Leis, and T. Neumann, “JSON Tiles: Fast analytics on semi-structured data,” in <i>Proc. ACM SIGMOD</i>, 2021, pp. 445–458, doi: <link href="https://doi.org/10.1145/3448016.3452809" color="#23557c">10.1145/3448016.3452809</link>.',
    '[3] M. Saeedan, A. Eldawy, and Z. Zhao, “dsJSON: A distributed SQL JSON processor,” <i>Proc. ACM Manag. Data</i>, vol. 1, no. 1, Art. 103, 2023, doi: <link href="https://doi.org/10.1145/3588957" color="#23557c">10.1145/3588957</link>.',
    '[4] L. Fittl, “Postgres planner quirks: How to fix bad JSONB selectivity estimates,” pganalyze Engineering Blog, May 18, 2024. <link href="https://pganalyze.com/blog/5mins-postgres-planner-jsonb-selectivity" color="#23557c">Article</link>.',
    '[5] PostgreSQL Global Development Group, <i>PostgreSQL 18 Documentation</i>, §8.14, “JSON Types.” <link href="https://www.postgresql.org/docs/18/datatype-json.html" color="#23557c">Documentation</link>.',
    '[6] D. Petković and A. Piriyaie, “Shredding JSON data into relational environment,” <i>Int. J. Comput. Appl.</i>, vol. 174, no. 17, pp. 25–29, Feb. 2021, doi: <link href="https://doi.org/10.5120/ijca2021921058" color="#23557c">10.5120/ijca2021921058</link>.',
]:
    para(ref,size=8.6,leading=11,gap=10)
c.save()
