from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image,ImageOps,ImageDraw
R=Path(__file__).resolve().parent.parent.parent
O=R/'outputs/paper_figures';O.mkdir(exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.titlesize':11,'axes.labelsize':9,'axes.spines.top':False,'axes.spines.right':False,'figure.facecolor':'white','savefig.facecolor':'white'})
colors=['#526b80','#c28743','#378575','#93638c']
files=[]
def save(fig,name,note):
 fig.text(.01,.012,note,fontsize=7,color='#444444')
 fig.tight_layout(rect=[0,.065,1,1])
 for ext in ['png','pdf','svg']:fig.savefig(O/(name+'.'+ext),dpi=300)
 plt.close(fig);files.append(name)
for label,folder,name in [('Original Chennai experiment',R/'outputs','fig01_original_learning'),('CSV-based city-disjoint simulation',R/'outputs/india_experiment','fig02_india_learning')]:
 h=pd.read_csv(folder/'training.csv');v=h.dropna(subset=['validation_reward']);best=v.loc[v.validation_reward.idxmax()]
 fig,ax=plt.subplots(1,2,figsize=(9,3.5));ax[0].plot(h.episode,h.reward,color='#ccd6dc',lw=.5,label='Episode reward');ax[0].plot(h.episode,h.reward.rolling(50,min_periods=1).mean(),color=colors[0],lw=1.4,label='50-episode mean');ax[0].set(xlabel='Training episode',ylabel='Simulator reward',title='(a) Training');ax[0].legend(fontsize=7)
 ax[1].plot(v.episode,v.validation_reward,'o-',color=colors[2],markersize=4);ax[1].scatter([best.episode],[best.validation_reward],marker='*',s=120,color=colors[1],zorder=5,label=f'Selected: episode {int(best.episode)}');ax[1].set(xlabel='Training episode',ylabel='Mean validation reward',title='(b) Checkpoint selection');ax[1].legend(fontsize=7)
 save(fig,name,label+' | Single saved CPU run; reward is not classification accuracy.')
a=pd.read_csv(R/'outputs/test_metrics.csv').set_index('method').loc[['Greedy','PPO','Hybrid']]
b=pd.read_csv(R/'outputs/india_experiment/metrics.csv').set_index('method').loc[['Greedy','Original PPO','India PPO','India Hybrid']]
fig,axes=plt.subplots(1,2,figsize=(9,3.8))
for ax,df,title in [(axes[0],a,'(a) Chennai: 60 test requests'),(axes[1],b,'(b) CSV simulation: 33 test cities')]:
 bars=ax.bar(np.arange(len(df)),df.reward,color=colors[:len(df)],width=.65);ax.set_xticks(np.arange(len(df)),df.index,rotation=20,ha='right');ax.set(ylabel='Mean simulator reward',title=title,ylim=(0,df.reward.max()*1.23));ax.bar_label(bars,fmt='%.4f',fontsize=8,padding=3)
save(fig,'fig03_policy_comparison','Separate environments: compare methods within each panel, not reward magnitudes across panels. No multi-seed uncertainty estimated.')
fig,axes=plt.subplots(2,2,figsize=(9,6))
for col,(df,label) in enumerate([(a,'Chennai'),(b,'CSV simulation')]):
 for row,metric in enumerate(['plan_found','places']):
  ax=axes[row,col];values=df[metric]*(100 if metric=='plan_found' else 1);bars=ax.bar(np.arange(len(df)),values,color=colors[:len(df)]);ax.set_xticks(np.arange(len(df)),df.index,rotation=25,ha='right');ax.set_title(label);ax.set_ylabel('Nonempty feasible plans (%)' if metric=='plan_found' else 'Mean scheduled visits');ax.set_ylim(0,115 if metric=='plan_found' else max(values)*1.25);ax.bar_label(bars,fmt='%.1f' if metric=='plan_found' else '%.3f',fontsize=8,padding=3)
save(fig,'fig04_feasibility_coverage','Feasibility uses estimated costs/time. All methods recorded zero estimated budget violations in these tests; no real-world guarantee.')
meta=json.loads((R/'outputs/india_experiment/metadata.json').read_text());directory=json.loads((R/'datasets/excel_attractions.json').read_text());states={}
for dest in directory['destinations']:states[dest['state']]=states.get(dest['state'],0)+len(dest['attractions'])
fig,axes=plt.subplots(1,2,figsize=(9,4.5));counts=[len(meta['splits'][x]) for x in ['train','validation','test']];bars=axes[0].bar(['Train','Validation','Test'],counts,color=colors[:3]);axes[0].bar_label(bars);axes[0].set(ylabel='City labels',title='(a) CSV training experiment',ylim=(0,max(counts)*1.2))
top=pd.Series(states).sort_values().tail(10);axes[1].barh(top.index,top.values,color=colors[2]);axes[1].set(xlabel='Destination–attraction mappings',title='(b) Workbook directory: top 10 states/UTs');axes[1].tick_params(axis='y',labelsize=8)
save(fig,'fig05_dataset_coverage','CSV: 323 usable records, 214 city labels. Workbook: 452 destinations, 6,761 mappings; mappings are not unique attractions or training episodes.')
pred=pd.read_csv(R/'outputs/india_experiment/predictions.csv');pivot=pred.pivot(index='city',columns='method',values='reward');diff=pivot['India PPO']-pivot['Greedy'];diff=diff.sort_values()
fig,axes=plt.subplots(1,2,figsize=(9,3.8))
counts=[int((diff>1e-9).sum()),int((diff.abs()<=1e-9).sum()),int((diff< -1e-9).sum())]
bars=axes[0].bar(['PPO higher','Equal reward','PPO lower'],counts,color=[colors[2],colors[0],colors[1]])
axes[0].bar_label(bars,padding=3);axes[0].set(title='(a) Paired outcomes: 33 test cities',ylabel='Number of city cases',ylim=(0,35));axes[0].tick_params(axis='x',labelsize=8)
axes[1].axis('off');axes[1].set_title('(b) All nonzero reward differences')
nonzero=diff[diff.abs()>1e-9]
table=axes[1].table(cellText=[[city,f'{delta:+.6f}'] for city,delta in nonzero.items()],colLabels=['City','India PPO − Greedy'],cellLoc='center',loc='center',colWidths=[.46,.54])
table.auto_set_font_size(False);table.set_fontsize(10);table.scale(1,2)
for (row,col),cell in table.get_celld().items():
 cell.set_edgecolor('#dddddd')
 if row==0:cell.set_facecolor('#e9eef1');cell.set_text_props(weight='bold')
save(fig,'fig06_paired_reward','Single run with simulated geography. 30 cases have equal reward (not necessarily identical routes). Values are simulator reward differences.')
thumbs=[]
for name in files:
 im=Image.open(O/(name+'.png')).convert('RGB');im.thumbnail((900,520));tile=Image.new('RGB',(920,560),'#eeeeee');tile.paste(im,((920-im.width)//2,30));ImageDraw.Draw(tile).text((10,5),name,fill='black');thumbs.append(tile)
canvas=Image.new('RGB',(1840,1680),'white')
for i,tile in enumerate(thumbs):canvas.paste(tile,((i%2)*920,(i//2)*560))
canvas.save(O/'preview.png')
(O/'figure_sources.json').write_text(json.dumps({'fig01':'outputs/training.csv','fig02':'outputs/india_experiment/training.csv','fig03':['outputs/test_metrics.csv','outputs/india_experiment/metrics.csv'],'fig04':['outputs/test_metrics.csv','outputs/india_experiment/metrics.csv'],'fig05':['outputs/india_experiment/metadata.json','datasets/excel_attractions.json'],'fig06':'outputs/india_experiment/predictions.csv'},indent=2))
print('Created',len(files),'figures in PNG, PDF and SVG.')
