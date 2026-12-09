


def forward(self, L_self_buffers_w_ : torch.Tensor, L_x_ : torch.Tensor):
    l_self_buffers_w_ = L_self_buffers_w_
    l_x_ = L_x_
    mul = l_x_ * l_self_buffers_w_;  l_x_ = l_self_buffers_w_ = None
    add = mul + 2.0;  mul = None
    return (add,)
    