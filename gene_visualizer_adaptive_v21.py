"""Standalone GenoFetch v2.1 region-aware visualization."""
from io import BytesIO
import warnings
from collections import defaultdict
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Patch
from matplotlib.ticker import StrMethodFormatter

COLORS = {'exon':'#93c5fd','CDS':'#2563eb','five_prime_UTR':'#f59e0b','three_prime_UTR':'#ea580c'}

def make_adaptive_structure(chromosome, region_start, region_end, annotations,
                            output_format='png', dpi=200, max_tracks=30):
    fmt = output_format.lower()
    if fmt not in {'png','jpg','svg'}:
        raise ValueError('Unsupported output format')
    if type(dpi) is not int or not 150 <= dpi <= 600:
        raise ValueError('DPI must be an integer from 150 to 600')
    if type(max_tracks) is not int or not 1 <= max_tracks <= 30:
        raise ValueError('max_tracks must be an integer from 1 to 30')
    s,e = int(region_start),int(region_end)
    if s < 1 or e < s:
        raise ValueError('Invalid genomic coordinates')
    rows=[]
    for r in annotations:
        if str(r.get('chromosome')) != str(chromosome):
            continue
        a,b=int(r['feature_start']),int(r['feature_end'])
        if 1 <= a <= b and a <= e and b >= s:
            rows.append((r,a,b))
    tracks=[t for t in rows if t[0].get('feature_type') in {'mRNA','transcript'} and t[0].get('feature_id')]
    mode='Transcript-based' if tracks else 'Gene-based'
    if not tracks:
        tracks=[t for t in rows if t[0].get('feature_type')=='gene']
    if not tracks:
        return None,'Not available'
    if len(tracks)>max_tracks:
        raise ValueError(f'{len(tracks)} tracks exceed limit {max_tracks}; select a smaller region')
    tracks.sort(key=lambda t:(t[1],str(t[0].get('feature_id',''))))
    children=defaultdict(list)
    for r,a,b in rows:
        for parent in str(r.get('parent','')).split(','):
            if parent.strip(): children[parent.strip()].append((r,a,b))
    fig,ax=plt.subplots(figsize=(13,max(4,len(tracks)*0.8+2)))
    try:
        for i,(r,a,b) in enumerate(tracks):
            y=len(tracks)-i
            left,right=max(a,s),min(b,e)
            fid=r.get('feature_id','')
            strand=r.get('strand','.')
            cl,cr=a<s,b>e
            status='PARTIAL (both ends)' if cl and cr else 'PARTIAL (left)' if cl else 'PARTIAL (right)' if cr else 'COMPLETE'
            if mode=='Gene-based':
                ax.add_patch(Rectangle((left,y-.22),right-left+1,.44,facecolor=COLORS['exon'],edgecolor='#64748b'))
                kinds=['CDS']
            else:
                ax.plot([left,right],[y,y],color='#64748b',linewidth=2)
                kinds=list(COLORS)
            for kind in kinds:
                for child,ca,cb in children.get(fid,[]):
                    if child.get('feature_type')!=kind: continue
                    if ca < a or cb > b:
                        warnings.warn(
                            f"Child {child.get('feature_id', '')} ({ca}-{cb}) outside parent {fid} ({a}-{b}); display clipped or omitted",
                            UserWarning, stacklevel=2)
                    x,z=max(ca,s,a),min(cb,e,b)
                    if x<=z:
                        ax.add_patch(Rectangle((x,y-.17),z-x+1,.34,facecolor=COLORS[kind],edgecolor='white',linewidth=.4,zorder=3))
            if strand in {'+','-'} and right>left:
                length=min(100,max(1,(right-left)//5))
                x0,x1=(right-length,right) if strand=='+' else (left+length,left)
                ax.annotate('',xy=(x1,y-.32),xytext=(x0,y-.32),arrowprops={'arrowstyle':'->','color':'#475569'})
            for clipped,x,marker in [(cl,left,'<'),(cr,right,'>')]:
                if clipped: ax.plot(x,y,marker=marker,color='#dc2626',markersize=8,zorder=5)
            name=(r.get('name') or fid or 'Unnamed gene') if mode=='Gene-based' else fid
            ax.text(-.03,y,f'{name} ({strand})\n{status}',transform=ax.get_yaxis_transform(),ha='right',va='center',fontsize=9,color='#b45309' if cl or cr else '#166534')
        ax.set_xlim(s,e+1); ax.set_ylim(.3,len(tracks)+.9); ax.set_yticks([])
        ax.set_xlabel('Genomic coordinate (bp)'); ax.xaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
        ax.set_title(f'GenoFetch v2.1 | {mode} Structure\n{chromosome}: {s:,}-{e:,}')
        ax.grid(axis='x',alpha=.2)
        legend=[Patch(color=COLORS[k],label=k) for k in (COLORS if mode=='Transcript-based' else ['CDS'])]
        if mode=='Gene-based': legend.insert(0,Patch(color=COLORS['exon'],label='Gene'))
        legend.append(Patch(color='#dc2626',label='Clipped boundary'))
        ax.legend(handles=legend,loc='upper left',bbox_to_anchor=(1.01,1))
        fig.subplots_adjust(left=.30,right=.80)
        with BytesIO() as buf:
            fig.savefig(buf,format=fmt,dpi=dpi,bbox_inches='tight',facecolor='white')
            return buf.getvalue(),mode
    finally:
        plt.close(fig)
