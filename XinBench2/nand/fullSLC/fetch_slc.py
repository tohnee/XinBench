"""Download only the two omitted SLC figures through the same ScienceDB public UI."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
import fetch
if __name__=='__main__':
    fetch.ROOT=ROOT;fetch.out=ROOT/'raw';fetch.out.mkdir(exist_ok=True)
    fetch.NAMES=['Bit_Error_Map_Cl_SLC.fig','Bit_Error_Map_Cl_SLC_1.fig']
    fetch.main()
