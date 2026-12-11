"""Export real experiment figures and a precise architecture diagram."""
from pathlib import Path
import pandas as pd,matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch

def figures():
    out=Path('outputs');out.mkdir(exist_ok=True)
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    d=pd.read_csv(out/'training.csv');fig,ax=plt.subplots(1,2,figsize=(10,3.5));ax[0].plot(d.episode,d.reward.rolling(50,min_periods=1).mean(),color='#28694c');ax[0].set(title='Training reward · 50-episode moving mean',xlabel='Training episode',ylabel='Simulator reward');v=d.dropna(subset=['validation_reward']);ax[1].plot(v.episode,v.validation_reward,'o-',color='#af7c31');ax[1].set(title='Checkpoint selection · validation',xlabel='Training episode',ylabel='Mean simulator reward');fig.tight_layout();fig.savefig(out/'training_curve.png',dpi=200);plt.close(fig)
    m=pd.read_csv(out/'test_metrics.csv');fig,ax=plt.subplots(figsize=(6,3.5));ax.bar(m.method,m.reward,color=['#acc3a7','#28694c','#d3ab69']);ax.set(title='Held-out synthetic scenarios · mean reward',ylabel='Simulator utility (not user satisfaction)');fig.tight_layout();fig.savefig(out/'test_comparison.png',dpi=200);plt.close(fig)
    fig,ax=plt.subplots(figsize=(11,7));ax.set(xlim=(0,11),ylim=(0,7));ax.axis('off')
    boxes={'input':(0.4,5.5,2.6,1,'Web input\nGPS / origin · budget · interests'),'data':(4,5.5,2.6,1,'Data adapters\nOSM · ORS · user quotes'),'env':(4,3.7,2.6,1,'Trip environment\nCost/time masks · reward'),'ppo':(0.4,3.7,2.6,1,'PyTorch PPO\nCUDA when available'),'plan':(7.8,3.7,2.6,1,'Hybrid itinerary\nPPO / greedy quality gate'),'gen':(7.8,5.5,2.6,1,'Generative explanation\nRetrieved text + plan'),'feedback':(7.8,1.8,2.6,1,'Actual spend + ratings\nCost correction · preferences'),'eval':(0.4,1.8,2.6,1,'160 train / 40 validation\n60 test scenarios'),'update':(4,1.8,2.6,1,'Feedback PPO update\nSampled plan + validation gate')}
    for key,(x,y,w,h,t) in boxes.items():
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.06',facecolor='#edf4e9',edgecolor='#28694c',linewidth=1.4));ax.text(x+w/2,y+h/2,t,ha='center',va='center',fontsize=9)
    def arrow(a,b):
        x,y,w,h,_=boxes[a];X,Y,W,H,_=boxes[b];dx=(X+W/2)-(x+w/2);dy=(Y+H/2)-(y+h/2)
        start=(x+w if dx>0 else x,y+h/2) if abs(dx)>abs(dy) else (x+w/2,y+h if dy>0 else y)
        end=(X if dx>0 else X+W,Y+H/2) if abs(dx)>abs(dy) else (X+W/2,Y if dy>0 else Y+H)
        ax.add_patch(FancyArrowPatch(start,end,arrowstyle='-|>',mutation_scale=13,color='#516c5b',linewidth=1.4))
    for a,b in [('input','data'),('data','env'),('ppo','env'),('env','plan'),('plan','gen'),('plan','feedback'),('feedback','update'),('update','ppo'),('eval','ppo')]:arrow(a,b)
    ax.text(5.5,.6,'RL-Trip Planner: training, constrained planning and feedback adaptation',ha='center',fontweight='bold',fontsize=12)
    fig.tight_layout();fig.savefig(out/'architecture.png',dpi=200,bbox_inches='tight');fig.savefig(out/'architecture.svg',bbox_inches='tight');plt.close(fig)
if __name__=='__main__':figures();print('Saved architecture and measured experiment figures in outputs/.')
