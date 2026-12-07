"""Small separate GRU for continuous PD; historical EnhancedGRU checkpoints are never loaded here."""
import torch
from torch import nn
from torch.nn import functional as F


class MultimodalGRU(nn.Module):
    def __init__(self,history_dim,context_dim,hidden=12,use_time=False,task='PD'):
        super().__init__();self.history_dim=history_dim;self.context_dim=context_dim
        self.hidden=hidden;self.use_time=use_time;self.task=task
        if task not in ('PD','independent_timing_classification'):raise ValueError('Unknown target')
        self.item=nn.Embedding(5,3,padding_idx=0)
        self.cell=nn.GRUCell(history_dim,hidden)
        self.decay=nn.Parameter(torch.zeros(hidden)) if use_time else None
        self.head=nn.Sequential(nn.Linear(hidden+context_dim+3,hidden),nn.Tanh(),nn.Dropout(.1),nn.Linear(hidden,1))

    def forward(self,x,mask,context,item,gaps=None,trace=False):
        if x.ndim!=3 or mask.shape!=x.shape[:2] or context.shape!=(x.shape[0],self.context_dim):
            raise ValueError('Input dimensions disagree with the saved contract')
        h=x.new_zeros(x.shape[0],self.hidden);states=[]
        for t in range(x.shape[1]):
            previous=h
            if self.use_time and gaps is not None:
                if gaps.shape!=(*x.shape[:2],2):raise ValueError('Gap/mask dimensions')
                if torch.any(gaps[...,0]<0) or not torch.isfinite(gaps).all():raise ValueError('Invalid gap input')
                h=h*torch.exp(-F.softplus(self.decay)[None]*gaps[:,t,:1]*gaps[:,t,1:])
            gi=F.linear(x[:,t],self.cell.weight_ih,self.cell.bias_ih)
            gh=F.linear(h,self.cell.weight_hh,self.cell.bias_hh)
            ir,iz,inn=gi.chunk(3,-1);hr,hz,hn=gh.chunk(3,-1)
            r=torch.sigmoid(ir+hr);z=torch.sigmoid(iz+hz);n=torch.tanh(inn+r*hn)
            updated=(1-z)*n+z*h
            h=torch.where(mask[:,t,None],updated,previous)
            if trace:states.append({'reset':r.detach(),'update':z.detach(),'candidate':n.detach(),'hidden':h.detach(),'active':mask[:,t].detach()})
        raw=self.head(torch.cat([h,context,self.item(item)],-1)).squeeze(-1)
        prediction=F.softplus(raw) if self.task=='PD' else raw
        return (prediction,states) if trace else prediction


def batch(samples,device='cpu'):
    B=len(samples);T=max(len(s['history']) for s in samples);D=samples[0]['history'].shape[1]
    x=torch.zeros(B,T,D,device=device);mask=torch.zeros(B,T,dtype=torch.bool,device=device);gaps=torch.zeros(B,T,2,device=device)
    for i,s in enumerate(samples):
        n=len(s['history']);x[i,:n]=torch.as_tensor(s['history'],device=device);mask[i,:n]=True;gaps[i,:n]=torch.as_tensor(s['gaps'],device=device)
    return x,mask,torch.tensor([s['context'].tolist() for s in samples],device=device),torch.tensor([s['item'] for s in samples],device=device),gaps


def eligible_for_checkpoint(checkpoint,*,learner,target,information,has_coordination):
    if checkpoint.get('target')!=target or checkpoint.get('information')!=information:
        return False,'target_or_information_mismatch'
    if checkpoint.get('heldout_learner')!=learner or learner in checkpoint.get('train_learners',[]) or learner in checkpoint.get('validation_learners',[]):
        return False,'not_an_eligible_heldout_model'
    if 'C' in information and not has_coordination:return False,'coordination_unavailable'
    if target!='median_finite_PD':return False,'independent_timing_labels_not_available'
    return True,'exploratory_out_of_participant_prediction'
