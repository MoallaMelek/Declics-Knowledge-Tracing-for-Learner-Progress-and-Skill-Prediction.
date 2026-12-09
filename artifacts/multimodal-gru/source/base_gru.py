import torch
from torch import nn

class EnhancedGRU(nn.Module):
    """GRU + outcome counts + train-only item context and known query item."""
    def __init__(self, K, item_count, hidden=48, context=256):
        super().__init__(); self.K = K; self.context = context
        self.item = nn.Embedding(item_count, 12, padding_idx=0)
        self.encoder = nn.GRU(4*K + 13, hidden, batch_first=True)
        self.output = nn.Sequential(nn.Linear(hidden + 12 + 1 + 2*K, hidden), nn.ReLU(), nn.Linear(hidden, K))

    def forward(self, x, previous_item, current_item, difficulty):
        memory = torch.cat([x, self.item(previous_item), difficulty[:, :, :1]], -1)
        hidden, _ = self.encoder(memory)
        return self.output(torch.cat([hidden, self.item(current_item), difficulty[:, :, 1:], x[:, :, 2*self.K:]], -1))
