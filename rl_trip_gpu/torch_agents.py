"""PyTorch masked PPO with GAE. CUDA tensors/networks when a GPU is available."""
import torch,numpy as np,hashlib
from torch import nn
from environment import OBS_SIZE,ACTIONS
DEVICE=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
torch.set_num_threads(2)
class Net(nn.Module):
    def __init__(self,n):super().__init__();self.layers=nn.Sequential(nn.Linear(OBS_SIZE,128),nn.Tanh(),nn.Linear(128,64),nn.Tanh(),nn.Linear(64,n))
    def forward(self,x):return self.layers(x)
class PPO:
    kind='PPO'
    def __init__(self,seed=42,*,inference_only=False):
        torch.manual_seed(seed);self.actor=Net(ACTIONS).to(DEVICE);self.critic=Net(1).to(DEVICE)
        self.opt=None if inference_only else torch.optim.Adam(list(self.actor.parameters())+list(self.critic.parameters()),lr=3e-4)
    def tensor(self,x):return torch.as_tensor(np.asarray(x),dtype=torch.float32,device=DEVICE)
    def distribution(self,x,mask):
        logits=self.actor(x);m=torch.as_tensor(mask,dtype=torch.bool,device=DEVICE)
        return torch.distributions.Categorical(logits=logits.masked_fill(~m,-1e9))
    def act(self,obs,mask,deterministic=False):
        with torch.no_grad():
            x=self.tensor(obs);dist=self.distribution(x,mask);a=dist.probs.argmax() if deterministic else dist.sample()
            return int(a.item()),float(dist.log_prob(a).item()),float(self.critic(x).item())
    def update(self,records,epochs=4,batch_size=256):
        if not records:return
        values=np.array([r['value'] for r in records]);adv=np.zeros(len(records));gae=0.
        for i in reversed(range(len(records))):
            alive=1-int(records[i]['done']);nxt=values[i+1] if i+1<len(records) else 0
            delta=records[i]['reward']+.99*alive*nxt-values[i];gae=delta+.99*.95*alive*gae;adv[i]=gae
        returns=self.tensor(adv+values);adv=self.tensor((adv-adv.mean())/(adv.std()+1e-8))
        x=self.tensor([r['obs'] for r in records]);m=torch.as_tensor(np.array([r['mask'] for r in records]),dtype=torch.bool,device=DEVICE)
        a=torch.as_tensor([r['action'] for r in records],device=DEVICE);old=self.tensor([r['logp'] for r in records])
        for _ in range(epochs):
            order=torch.randperm(len(records),device=DEVICE)
            for start in range(0,len(records),batch_size):
                ids=order[start:start+batch_size];dist=self.distribution(x[ids],m[ids]);ratio=(dist.log_prob(a[ids])-old[ids]).exp()
                policy=-torch.minimum(ratio*adv[ids],ratio.clamp(.8,1.2)*adv[ids]).mean()
                value=.5*(self.critic(x[ids]).squeeze(-1)-returns[ids]).square().mean()
                loss=policy+value-.01*dist.entropy().mean();self.opt.zero_grad();loss.backward()
                nn.utils.clip_grad_norm_(list(self.actor.parameters())+list(self.critic.parameters()),.5);self.opt.step()
    def fingerprint(self):return hashlib.sha256(b''.join(t.detach().cpu().numpy().tobytes() for t in self.actor.parameters())).hexdigest()[:16]
    def save(self,path):torch.save({'actor':self.actor.state_dict(),'critic':self.critic.state_dict()},path)
    @classmethod
    def load(cls,path,*,inference_only=False):
        obj=cls(inference_only=inference_only);d=torch.load(path,map_location=DEVICE,weights_only=True);obj.actor.load_state_dict(d['actor']);obj.critic.load_state_dict(d['critic']);return obj
