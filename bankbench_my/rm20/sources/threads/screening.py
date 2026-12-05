import csv, json, os, hashlib

SRC = os.path.expanduser('~/Downloads/threads-grounding-2026-12-05')
OUT = '/tmp/bb_wt/bankbench_my/rm20/sources/threads'
os.makedirs(OUT + '/derived', exist_ok=True)


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


stats = json.load(open(SRC + '/out/stats.json'))
json.dump(stats, open(OUT + '/derived/stats.json', 'w'), indent=2, sort_keys=True)

rows = list(csv.DictReader(open(SRC + '/out/template_coverage.csv', encoding='utf-8')))
with open(OUT + '/derived/template_coverage.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['template', 'grounded_posts', 'personas_seen', 'coverage_note'])
    for r in rows:
        note = 'absent in crawl' if int(r['grounded_posts'] or 0) == 0 else ''
        w.writerow([r['template'], r['grounded_posts'], r['personas_seen'], note])

files = ['out/stats.json', 'out/template_coverage.csv', 'out/threads_posts.csv',
         'out/incidents_news.csv', 'out/register_evidence.csv',
         'data/threads.jsonl', 'data/articles.jsonl']
with open(OUT + '/INPUTS.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['file', 'sha256', 'committed'])
    for rel in files:
        p = os.path.join(SRC, rel)
        if os.path.exists(p):
            w.writerow([rel, sha(p), 'no'])

print('written:', sorted(os.listdir(OUT)), sorted(os.listdir(OUT + '/derived')))
