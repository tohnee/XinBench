"""Verify catalogue identities, independent source pins and public access state without network."""
from registry import *
import sys
def sources():
    spec=read(ROOT/'dataset/manifest.json');out={}
    for k in ['sem','gaa','nand']:
        desc=spec[k];src=read(ROOT/'dataset'/(k+'.json'));ui=read(ROOT/'dataset'/(k+'-web.json'))
        require(src['page']==ui['url']==desc['public'] and src['id']==desc['id'])
        visible={e['fileName']:e['size'] for e in src['list']if e['isFile']}
        require(all(visible[n]==z for n,z in desc['required'].items()))
        require(ui['selected'] in visible and ui['download_count']==0 and any('暂无权限' in s for s in ui['before']))
        out[k]=dict(name=desc['name'],id=desc['id'],cstr=src['dataBaoShiMap']['cstr'],url=ui['url'],probed=ui['selected'],at=ui['checked'],
                    expected=desc['required'],image_spec=desc.get('images'),state='guest_login_required',downloaded=0,questions=0)
    return out
if __name__=='__main__':
    dest=ROOT/'dataset/status.json';r=sources()
    if '--check'in sys.argv:require(read(dest)==r)
    else:write(dest,r)
    print({k:(v['state'],v['probed']) for k,v in r.items()})
