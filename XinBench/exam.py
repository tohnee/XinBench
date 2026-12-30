"""Offline public question export, evaluation of a new file of model answers, and result inspection."""
from recount import all_cases,split_track,summary
from engine.grade import evaluate
from engine.common import *
import argparse
def questions(rows):
    return [{'id':k['id'],'prompt':k['prompt']} for _,_,k in rows]
def score(rows,pred):
    ids={k['id'] for s,l,k in rows}
    require(type(pred)==dict and not set(pred)-ids,'unregistered prediction')
    results=[]
    for s,l,k in rows:
        i=k['id']
        if k.get('format')=='upstream':raise ValueError('Use portable/replay.py or original/grade.py for original answers.')
        if i not in pred:v,msg=False,'no_submission'
        elif type(pred[i])!=str:v,msg=False,'not_text'
        else:v,msg=evaluate(k,pred[i])
        results.append(dict(id=i,submitted=i in pred,receipt=i in pred,generation='complete' if i in pred else 'not_sent',passed=v,reason=msg))
    return {'summary':summary(results),'items':results}
def main():
    p=argparse.ArgumentParser()
    p.add_argument('operation',choices=['export','score']);p.add_argument('track',choices=['engineering','challenge','original']);p.add_argument('path',type=Path)
    a=p.parse_args()
    rows=[r for r in all_cases() if split_track(r[0])==a.track]
    if a.operation=='export':
        with a.path.open('xb') as f:
            for q in questions(rows):f.write(pack(q)+b'\n')
    else:print(json.dumps(score(rows,read(a.path)),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
