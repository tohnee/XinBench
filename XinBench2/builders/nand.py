from .base import *
import sys
def gen(first,last):
    rows=read(ROOT/'nand/items.json')[first-1:last]
    require([r['id'] for r in rows]==['XB2-NAND-%02d'%i for i in range(first,last+1)])
    for r in rows:r.update(material='embedded_experiment',kind='exact',family='3D NAND')
    return rows
if __name__=='__main__':
    if sys.argv[1]=='a':freeze(gen(1,4),'03-nand')
    elif sys.argv[1]=='b':freeze(gen(5,6),'04-nand')
