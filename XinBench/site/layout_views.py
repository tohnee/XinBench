"""Render the submitted rectangles, never inferred or reference geometry."""
from pathlib import Path
import html,json,hashlib
def draw(p):
    data=json.loads((p/'validation.json').read_bytes())
    if not data.get('converted'):return
    receipt=json.loads((p.parent/'receipt.json').read_bytes())
    assert hashlib.sha256(receipt['answer'].encode()).hexdigest()==data['answer_sha256']
    assert hashlib.sha256((p/'layout.gds').read_bytes()).hexdigest()==data['gds_sha256']
    q=json.loads(receipt['answer']);rects=q['rects'];labels=q['labels']
    x0=min(r[1] for r in rects);x1=max(r[3]for r in rects)
    y0=min(r[2] for r in rects);y1=max(r[4]for r in rects)
    s=min(590/(x1-x0),365/(y1-y0))
    def x(u):return 330+s*(u-(x1+x0)/2)
    def y(v):return 242-s*(v-(y1+y0)/2)
    shapes={1:('#58e3a7',.67),2:('#5889b4',.06),3:('#c6a7fe',.12),4:('#87dfc6',.14),5:('#eaaed0',.16),6:('#f7db85',.08),7:('#faccab',.09),8:('#fbdc93',.08),9:('#ff8561',.84),10:('#fffceb',.88),11:('#4997f2',.56),12:('#f4e6a7',.91),13:('#ffcf60',.57),14:('#f2e6bc',.8),15:('#ce9ded',.6)}
    a=['<svg xmlns="http://www.w3.org/2000/svg" width="660" height="518" viewBox="0 0 660 518">','<rect width="660" height="518" rx="12" fill="#0c2532"/>','<g font-family="Menlo,monospace" fill="#e5f7f4">',f'<text x="23" y="30" font-size="17" font-weight="bold">{html.escape(data["top"])}</text>',f'<text x="638" y="29" text-anchor="end" font-size="12">{x1-x0} × {y1-y0} nm</text>']
    for layer in [2,3,4,5,6,7,8,1,9,*range(11,30),10]:
        c,opacity=shapes.get(layer,('#eabf93',.58))
        for l,u,v,r,t in rects:
            if l!=layer:continue
            a.append(f'<rect x="{x(u):.4f}" y="{y(t):.4f}" width="{(r-u)*s:.4f}" height="{(t-v)*s:.4f}" stroke="{c}" stroke-width=".75" stroke-opacity=".85" fill="{c}" fill-opacity="{opacity}"><title>L{l}  {u},{v}  {r},{t}</title></rect>')
    for l,u,v,txt in labels:
        a.append(f'<text x="{x(u):.3f}" y="{y(v)+4:.3f}" stroke="#0c2532" stroke-width="3" paint-order="stroke" text-anchor="middle" font-size="13" font-weight="bold">{html.escape(txt)}</text>')
    for j,(k,txt) in enumerate([(1,'active'),(9,'poly'),(10,'contact'),(11,'M1'),(13,'M2')]):
        a.append(f'<rect x="{23+85*j}" y="473" width="9" height="9" fill="{shapes[k][0]}"/><text x="{38+85*j}" y="482" font-size="11">{txt}</text>')
    n=100
    while s*n<45:n*=2
    a.append(f'<path d="M{630-s*n:.2f} 470 H630" stroke="#f3ffff" stroke-width="2"/><text x="630" y="491" font-size="11" text-anchor="end">{n} nm</text>')
    a.append('</g></svg>')
    (p/'view.svg').write_text('\n'.join(a)+'\n')
if __name__=='__main__':
    for p in (Path(__file__).resolve().parents[1]/'results/00-layout').glob('*/physical/validation.json'):draw(p.parent)
